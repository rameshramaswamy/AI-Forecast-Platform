import pandas as pd
from sqlalchemy import text
from app.data.loader import get_db_engine
from datetime import datetime
from app.core.config import settings

def save_forecasts(predictions: pd.DataFrame, sku_id: str, facility_id: str, run_id: str):
    """Writes forecast results to DB."""
    if predictions.empty:
        return

    data_to_insert = []
    for _, row in predictions.iterrows():
        data_to_insert.append({
            "run_id": run_id,
            "sku_id": sku_id,
            "facility_id": facility_id,
            "forecast_date": row['ds'],
            "p50": max(0, row['yhat']),          # No negative sales
            "p10": max(0, row['yhat_lower']),
            "p90": max(0, row['yhat_upper']),
            "model_version": "prophet_v1"
        })

    df_insert = pd.DataFrame(data_to_insert)
    
    engine = get_db_engine()
    # Bulk insert using pandas
    df_insert.to_sql('forecasts', engine, if_exists='append', index=False)


def bulk_save_forecasts(predictions_buffer: list[pd.DataFrame]):
    """
    Writes a list of DataFrames to DB in one massive transaction using COPY.
    """
    if not predictions_buffer:
        return

    # 1. Concatenate all predictions into one DF
    final_df = pd.concat(predictions_buffer, ignore_index=True)
    
    if final_df.empty:
        return

    # 2. Prepare CSV buffer in memory
    output = io.StringIO()
    final_df.to_csv(output, sep='\t', header=False, index=False)
    output.seek(0)

    # 3. COPY command
    engine = get_db_engine()
    # Pgbouncer transaction mode works best with raw connections
    conn = engine.raw_connection()
    try:
        with conn.cursor() as cursor:
            cursor.copy_expert(
                sql="COPY forecasts (run_id, sku_id, facility_id, forecast_date, p50, p10, p90, model_version) FROM STDIN WITH CSV DELIMITER E'\t' NULL ''",
                file=output
            )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()