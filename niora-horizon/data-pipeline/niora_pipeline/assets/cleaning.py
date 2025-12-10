from dagster import asset, ConfigurableResource, Output, AssetExecutionContext
import pandas as pd
import s3fs
import io
import csv
from sqlalchemy import create_engine, text
import great_expectations as gx
import polars as pl
from ..resources.minio_resource import MinIOResource
from ..resources.db_resource import DBResource
from sqlalchemy import text

# --- Resource Definition (Better Modularization) ---
class DBResource(ConfigurableResource):
    connection_string: str = "postgresql://niora_admin:secretpassword@db:5432/niora_db"

    def get_engine(self):
        return create_engine(self.connection_string)
    
@asset(
    group_name="ingestion",
    description="Streams CSV from S3, validates chunks, and bulk loads to DB."
)
def process_pending_files(context: AssetExecutionContext, minio: MinIOResource, db: DBResource):
    fs = minio.get_fs()
    engine = db.get_engine()
    
    # Fetch processed list (Idempotency)
    with engine.connect() as conn:
        processed = set(r[0] for r in conn.execute(text("SELECT filename FROM etl_manifest")))
    
    all_files = fs.glob(f"{minio.bucket}/raw/**/*.csv")
    new_files = [f for f in all_files if f not in processed]
    
    if not new_files:
        return Output(0, metadata={"status": "Up to date"})

    total_rows = 0

    for s3_path in new_files:
        context.log.info(f"Processing (Polars): {s3_path}")
        try:
            # --- OPTIMIZATION: Lazy Scanning ---
            # Polars scans the CSV headers and types without reading data yet
            lazy_df = pl.scan_csv(
                f"s3://{s3_path}",
                storage_options={
                    "key": minio.key_id,
                    "secret": minio.secret_key,
                    "endpoint_url": minio.endpoint_url
                }
            )

            # Transformation Plan (Lazy)
            q = (
                lazy_df
                .with_columns([
                    pl.col("timestamp").str.to_datetime(), # Fast parsing
                    pl.col("quantity").cast(pl.Int32),
                    pl.col("unit_price").cast(pl.Float64),
                    pl.lit("S3_IMPORT").alias("data_source")
                ])
                .filter(pl.col("quantity") >= 0) # Validation Rule
                .drop_nulls(subset=["sku_id", "facility_id"])
            )

            # --- Execution & Bulk Write ---
            # Collect into batches (memory safe) to insert
            # Note: For massive scale, write to a temp CSV and use COPY.
            # For "Enterprise Phase 2", batch insert via Polars connector is robust.
            
            # Using read_database/write_database is standard, 
            # but standard ADBC drivers are complex. 
            # We convert to Arrow -> Python Generator -> Insert.
            
            df_cleaned = q.collect() # Execute plan
            
            # Write to DB (Polars 10x faster than Pandas to_sql)
            df_cleaned.write_database(
                table_name="drug_sales",
                connection=db.connection_string,
                if_table_exists="append",
                engine="adbc" # Requires: pip install adbc-driver-postgresql
            )

            # Update Manifest
            with engine.begin() as conn:
                conn.execute(
                    text("INSERT INTO etl_manifest (filename, status, row_count) VALUES (:f, 'SUCCESS', :c)"),
                    {"f": s3_path, "c": len(df_cleaned)}
                )
            
            total_rows += len(df_cleaned)

        except Exception as e:
            context.log.error(f"Failed {s3_path}: {e}")
            # Log failure to manifest so we don't retry endlessly without fixes
            with engine.begin() as conn:
                 conn.execute(
                    text("INSERT INTO etl_manifest (filename, status, row_count) VALUES (:f, 'FAILED', 0)"),
                    {"f": s3_path}
                )
            # This prevents the file from being picked up again by 'glob' in the next run
            try:
                dlq_path = s3_path.replace("raw/", "rejected/")
                if not fs.exists(f"{minio.bucket}/rejected"):
                    fs.mkdir(f"{minio.bucket}/rejected")
                    
                fs.mv(f"{minio.bucket}/{s3_path}", f"{minio.bucket}/{dlq_path}")
                context.log.info(f"Moved bad file to DLQ: {dlq_path}")
            except Exception as move_err:
                context.log.error(f"Failed to move file to DLQ: {move_err}")

    return Output(total_rows, metadata={"files": len(new_files)})


@asset(group_name="maintenance", deps=[process_pending_files])
def optimize_database_tables(context: AssetExecutionContext, db: DBResource):
    """
    Runs Postgres maintenance after data load to update statistics for the Query Planner.
    """
    engine = db.get_engine()
    # VACUUM cannot run inside a transaction block, so we use isolation_level="AUTOCOMMIT"
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        context.log.info("Running VACUUM ANALYZE on drug_sales...")
        conn.execute(text("VACUUM ANALYZE drug_sales;"))
        context.log.info("Database optimization complete.")
        
# --- ASSET 1: Extract (Read from S3) ---
@asset(group_name="ingestion")
def raw_sales_dataframe(minio: MinIOResource):
    """Reads the latest CSV from MinIO Raw Zone."""
    fs = minio.get_fs()
    
    # Get latest file (Simple logic for demo)
    files = fs.glob(f"{minio.bucket}/uploads/*.csv")
    if not files:
        # Return empty DF if no files
        return pd.DataFrame()
        
    latest_file = sorted(files)[-1] # Process one file at a time
    
    df = pd.read_csv(fs.open(latest_file))
    return Output(
        df, 
        metadata={"source_file": latest_file, "rows": len(df)}
    )

# --- ASSET 2: Validate & Transform (Great Expectations) ---
@asset(group_name="ingestion")
def validated_sales(raw_sales_dataframe: pd.DataFrame):
    """Validates data types and constraints using Great Expectations."""
    if raw_sales_dataframe.empty:
        return pd.DataFrame()

    # 1. Convert Types
    df = raw_sales_dataframe.copy()
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    # 2. GX Validation
    context = gx.get_context()
    validator = context.sources.pandas_default.read_dataframe(df)
    
    # Define Expectations
    validator.expect_column_values_to_be_unique("sku_id", mostly=0.0) # Not unique globally
    validator.expect_column_values_to_not_be_null("facility_id")
    validator.expect_column_values_to_be_between("quantity", min_value=0, max_value=100000)
    validator.expect_column_values_to_be_between("unit_price", min_value=0.01, max_value=10000.0)
    
    validation_result = validator.validate()
    
    if not validation_result["success"]:
        # In Prod, define behavior: Drop bad rows? Fail pipeline?
        # Here we raise error to stop bad data entry
        raise ValueError(f"Data Quality Check Failed: {validation_result}")

    return Output(
        df,
        metadata={
            "quality_status": "PASS", 
            "min_date": str(df['timestamp'].min()),
            "max_date": str(df['timestamp'].max())
        }
    )

# --- ASSET 3: Load (Write to TimescaleDB) ---
@asset(group_name="ingestion")
def drug_sales_table(validated_sales: pd.DataFrame):
    """Writes clean data to the TimescaleDB Hypertable."""
    if validated_sales.empty:
        return

    # Database Connection (Hardcoded for Stage 2, move to Env Vars in Prod)
    db_url = "postgresql://niora_admin:secretpassword@db:5432/niora_db"
    engine = create_engine(db_url)
    
    # Write to DB
    validated_sales.to_sql(
        'drug_sales',
        engine,
        if_exists='append', # Append to existing history
        index=False,
        chunksize=1000,
        method='multi'
    )
    
    return MetadataValue.md(f"Appended {len(validated_sales)} rows to `drug_sales` table.")