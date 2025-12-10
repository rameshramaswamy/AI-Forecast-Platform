import polars as pl
from sqlalchemy import text
from app.data.loader import get_db_engine # Reuse existing connection factory

def get_unique_facilities():
    """Returns list of unique facility_ids to iterate over."""
    engine = get_db_engine()
    with engine.connect() as conn:
        result = conn.execute(text("SELECT DISTINCT facility_id FROM v_training_data"))
        return [row[0] for row in result]

def load_facility_data(facility_id: str) -> dict[str, pl.DataFrame]:
    """
    Fetches ALL history for a single facility in one query.
    Returns a dictionary mapping sku_id -> DataFrame.
    """
    engine = get_db_engine()
    
    # POLARS OPTIMIZATION: Read entire facility history at once
    # We use read_database with a filter
    query = f"SELECT sku_id, ds, y FROM v_training_data WHERE facility_id = '{facility_id}'"
    
    try:
        df = pl.read_database(
            query=query,
            connection=engine.url, # Polars needs the URL string, not the engine object
            schema_overrides={"ds": pl.Date, "y": pl.Int32}
        )
        
        # Partition by SKU in memory (extremely fast in Polars)
        partitioned = df.partition_by("sku_id", as_dict=True)
        return partitioned
        
    except Exception as e:
        # Fallback for empty results
        return {}