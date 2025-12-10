import time
import mlflow
import structlog
import pandas as pd
from concurrent.futures import ProcessPoolExecutor, as_completed

from app.core.config import settings
from app.data.loader import get_unique_facilities, get_db_engine
from app.data.sink import bulk_save_forecasts
from app.core.arena import ModelArena

logger = structlog.get_logger()

def process_facility_arena(facility_id: str, run_id: str):
    """
    Worker: Loads data for a facility, enters the Arena, saves the winner's forecast.
    """
    logger.info("arena_facility_start", facility=facility_id)
    
    # 1. Load Data
    engine = get_db_engine()
    query = f"SELECT sku_id, ds, y FROM v_training_data WHERE facility_id = '{facility_id}'"
    df = pd.read_sql(query, engine)
    
    if df.empty or len(df) < 20:
        return

    # 2. The Battle
    arena = ModelArena(facility_id)
    final_forecasts = arena.battle(df, run_id)
    
    if final_forecasts.empty:
        return

    # 3. Standardization
    # Ensure all columns exist and are named correctly for DB
    required_cols = ['sku_id', 'forecast_date', 'p50', 'p10', 'p90', 'model_version']
    
    # normalize columns if needed (baseline vs challenger differences handled in arena, 
    # but good to be safe)
    if 'unique_id' in final_forecasts.columns:
        final_forecasts = final_forecasts.rename(columns={'unique_id': 'sku_id', 'ds': 'forecast_date'})
    
    final_forecasts['run_id'] = run_id
    final_forecasts['facility_id'] = facility_id
    
    # Fill N/As
    final_forecasts[['p50', 'p10', 'p90']] = final_forecasts[['p50', 'p10', 'p90']].clip(lower=0).fillna(0)

    # 4. Save
    bulk_save_forecasts([final_forecasts[required_cols + ['run_id', 'facility_id']]])
    
    logger.info("arena_facility_complete", facility=facility_id, skus=len(final_forecasts))


def run_arena_job():
    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    mlflow.set_experiment("niora_arena_competition")
    
    run_id = f"arena_{int(time.time())}"
    
    with mlflow.start_run(run_name=run_id):
        logger.info("job_start", run_id=run_id)
        facilities = get_unique_facilities()
        
        # Parallel Execution at Facility Level
        with ProcessPoolExecutor(max_workers=settings.MAX_WORKERS) as executor:
            futures = [executor.submit(process_facility_arena, fac, run_id) for fac in facilities]
            
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    logger.error("arena_worker_failed", error=str(e))

if __name__ == "__main__":
    run_arena_job()