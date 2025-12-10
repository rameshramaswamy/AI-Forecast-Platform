import time
import uuid
import structlog
import pandas as pd
import numpy as np
from datetime import date
from concurrent.futures import ProcessPoolExecutor, as_completed

from app.core.config import settings
from app.data.loader import fetch_optimization_data
from app.data.sink import bulk_save_recommendations
from app.logic.inventory import AdvancedInventorySolver
from app.logic.risk import VectorizedRiskEngine
from sqlalchemy import create_engine, text

logger = structlog.get_logger()

def get_facilities():
    engine = create_engine(settings.DATABASE_URL)
    with engine.connect() as conn:
        return [r[0] for r in conn.execute(text("SELECT DISTINCT facility_id FROM inventory_policies"))]

def process_facility(facility_id: str, run_id: str):
    logger.info("opt_facility_start", facility=facility_id)
    
    # 1. High-Speed Load
    # Returns Polars DF, convert to Pandas for easy iteration grouping
    pl_df = fetch_optimization_data(facility_id)
    if pl_df.is_empty():
        return []
    
    df = pl_df.to_pandas()
    results = []
    
    # 2. Process per SKU
    for sku, group in df.groupby('sku_id'):
        policy = group.iloc[0]
        
        # A. Inventory Math (EOQ/ROP)
        inv_result = AdvancedInventorySolver.solve(
            forecast_df=group,
            policy=policy,
            unit_price=policy['unit_price']
        )
        
        # B. Vectorized Risk Simulation (Monte Carlo)
        # Prepare arrays
        lt_window = group.head(int(policy['lead_time_days']))
        means = lt_window['p50'].values
        # Derive approx std_dev from P90-P10
        std_devs = (lt_window['p90'].values - lt_window['p10'].values) / 3.29
        
        risk_prob = VectorizedRiskEngine.calculate_stockout_risk(
            means=means,
            std_devs=std_devs,
            current_stock=policy['current_stock_on_hand'],
            simulations=2000
        )
        
        # C. Override Status based on Risk
        final_status = inv_result['status']
        if risk_prob > 0.50:
            final_status = "URGENT"
        
        results.append({
            "run_id": run_id,
            "sku_id": sku,
            "facility_id": facility_id,
            "generated_at": date.today(),
            "reorder_point": inv_result['reorder_point'],
            "safety_stock": inv_result['safety_stock'],
            "recommended_order_qty": inv_result['recommended_order_qty'],
            "stockout_risk_prob": round(risk_prob, 4),
            "status": final_status
        })
        
    # 3. Bulk Save
    bulk_save_recommendations(results)
    logger.info("opt_facility_complete", facility=facility_id, count=len(results))

def run_job():
    run_id = f"opt_{int(time.time())}"
    facilities = get_facilities()
    
    # Parallelize by Facility
    with ProcessPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(process_facility, fac, run_id) for fac in facilities]
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                logger.error("job_failed", error=str(e))

if __name__ == "__main__":
    run_job()