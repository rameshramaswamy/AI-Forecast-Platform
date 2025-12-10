import datetime
import time
import uuid
import structlog
import pandas as pd
from sqlalchemy import text
from app.data.loader import fetch_latest_forecasts, get_engine
from app.logic.inventory import InventorySolver
from app.logic.risk import MonteCarloSimulator

logger = structlog.get_logger()

def get_facilities():
    engine = get_engine()
    with engine.connect() as conn:
        return [r[0] for r in conn.execute(text("SELECT DISTINCT facility_id FROM inventory_policies"))]

def run_optimization_job():
    run_id = f"opt_{int(time.time())}"
    logger.info("optimization_start", run_id=run_id)
    
    facilities = get_facilities()
    
    results = []
    
    for fac in facilities:
        logger.info("processing_facility", facility=fac)
        
        # 1. Fetch Data
        df = fetch_latest_forecasts(fac)
        if df.empty: continue
        STALE_THRESHOLD = datetime.timedelta(days=7)
        now = datetime.now(datetime.timezone.utc)        
        # Group by SKU to process each drug
        for sku, group in df.groupby('sku_id'):
            policy = group.iloc[0] # Static params are same for all rows of sku
            last_update = policy.get('updated_at')
            if last_update and (now - last_update) > STALE_THRESHOLD:
                results.append({
                    "run_id": run_id,
                    "sku_id": sku,
                    "facility_id": fac,
                    "generated_at": datetime.date.today(),
                    "reorder_point": 0,
                    "recommended_order_qty": 0,
                    "stockout_risk_prob": 1.0, # Flag as high risk
                    "status": "DATA_STALE",
                    "reason_code": f"Inventory data > {STALE_THRESHOLD.days} days old"
                })
                continue
            # 2. Solve Inventory Parameters
            params = InventorySolver.calculate_reorder_point(
                group, 
                policy['lead_time_days'], 
                policy['service_level_target']
            )
            
            # 3. Calculate Order
            order_qty = InventorySolver.recommend_order(
                policy['current_stock_on_hand'], 
                params['rop'], 
                policy['min_order_qty']
            )
            
            # 4. Assess Risk (Monte Carlo)
            # Risk of stocking out within Lead Time if NO order is placed
            risk_prob = MonteCarloSimulator.simulate_stockout_risk(
                group, 
                policy['current_stock_on_hand'],
                policy['lead_time_days']
            )
            
            status = "OK"
            if risk_prob > 0.5: status = "URGENT"
            elif order_qty > 0: status = "ORDER_NEEDED"
            
            results.append({
                "run_id": run_id,
                "sku_id": sku,
                "facility_id": fac,
                "generated_at": pd.Timestamp.now().date(),
                "reorder_point": params['rop'],
                "safety_stock": params['ss'],
                "recommended_order_qty": order_qty,
                "stockout_risk_prob": round(risk_prob, 2),
                "status": status
            })

    # 5. Bulk Write
    if results:
        engine = get_engine()
        pd.DataFrame(results).to_sql('procurement_recommendations', engine, if_exists='append', index=False)
        logger.info("optimization_complete", recommendations=len(results))

if __name__ == "__main__":
    run_optimization_job()