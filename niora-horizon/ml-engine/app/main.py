import time
import mlflow
import structlog
import pandas as pd
from concurrent.futures import ProcessPoolExecutor, as_completed
import io

from app.core.config import settings
from app.data.loader import get_unique_facilities, load_facility_data, get_db_engine
from app.data.sink import bulk_save_forecasts
from app.models.vectorized import VectorizedForecaster

logger = structlog.get_logger()

def save_alerts(alerts: list[dict]):
    """Bulk writes alerts to DB"""
    if not alerts:
        return
    df = pd.DataFrame(alerts)
    engine = get_db_engine()
    df.to_sql('model_alerts', engine, if_exists='append', index=False)

def process_facility_vectorized(facility_id: str, run_id: str):
    """
    Processes an entire facility using Vectorized ARIMA/ETS.
    """
    logger.info("vectorized_processing_start", facility=facility_id)
    
    # 1. Load Data (Polars -> Pandas)
    # load_facility_data now returns a Dict, but for StatsForecast we want one big DataFrame
    # Let's adjust loader usage or concatenate here.
    # Re-using the logic: fetch all rows for facility
    engine = get_db_engine()
    query = f"SELECT sku_id, ds, y FROM v_training_data WHERE facility_id = '{facility_id}'"
    df = pd.read_sql(query, engine)
    
    if df.empty or len(df) < 10:
        return

    # 2. Vectorized Training & Prediction
    forecaster = VectorizedForecaster(facility_id)
    
    try:
        preds = forecaster.forecast(df, horizon=90)
    except Exception as e:
        logger.error("vectorized_failed", facility=facility_id, error=str(e))
        return

    # 3. Post-Processing & Alerting
    preds['run_id'] = run_id
    preds['facility_id'] = facility_id
    preds['model_version'] = 'statsforecast_arima_v1'
    preds['p50'] = preds['yhat']
    preds['p10'] = preds['yhat_lower']
    preds['p90'] = preds['yhat_upper']
    
    # Simple Heuristic Alerting (since we don't have backtest inside forecast() for speed)
    # Check for flatlines (Model died)
    alerts = []
    for sku, grp in preds.groupby('sku_id'):
        if grp['p50'].std() < 0.01 and grp['p50'].mean() > 0:
            alerts.append({
                "run_id": run_id, "sku_id": sku, "facility_id": facility_id,
                "alert_type": "FLATLINE_FORECAST",
                "metric_value": 0.0,
                "message": "Model predicted constant value for non-zero history"
            })
    
    save_alerts(alerts)

    # 4. Save
    cols = ['run_id', 'sku_id', 'facility_id', 'ds', 'p50', 'p10', 'p90', 'model_version']
    # Renaming 'ds' to 'forecast_date' maps to DB schema
    final_df = preds.rename(columns={'ds': 'forecast_date'})[cols]
    
    bulk_save_forecasts([final_df]) # Sink expects a list of DFs
    
    logger.info("vectorized_processing_complete", facility=facility_id, count=len(final_df))

def run_inference_job():
    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    mlflow.set_experiment("niora_vectorized_forecast")
    run_id = f"batch_{int(time.time())}"
    
    facilities = get_unique_facilities()
    
    with ProcessPoolExecutor(max_workers=settings.MAX_WORKERS) as executor:
        futures = [executor.submit(process_facility_vectorized, fac, run_id) for fac in facilities]
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                logger.error("facility_job_failed", error=str(e))

if __name__ == "__main__":
    run_inference_job()