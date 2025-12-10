import polars as pl
from app.core.config import settings

def fetch_optimization_data(facility_id: str) -> pl.DataFrame:
    """
    Fetches Joined Forecast + Inventory Policy + Prices for a facility.
    Returns Polars DataFrame (High Performance).
    """
    # Query combines 3 sources: Forecasts, Policies, and Prices (from sales history or master data)
    # Note: We approximate unit_price from the max price in sales history view for this example
    query = f"""
        WITH latest_run AS (
            SELECT run_id FROM forecasts 
            WHERE facility_id = '{facility_id}' 
            ORDER BY created_at DESC LIMIT 1
        ),
        prices AS (
            -- Get latest price per SKU
            SELECT DISTINCT ON (sku_id) sku_id, unit_price
            FROM drug_sales
            WHERE facility_id = '{facility_id}'
            ORDER BY sku_id, timestamp DESC
        )
        SELECT 
            f.sku_id, 
            f.forecast_date, 
            f.p50, f.p10, f.p90,
            p.lead_time_days,
            p.service_level_target,
            p.current_stock_on_hand,
            p.min_order_qty,
            p.ordering_cost,
            p.holding_cost_pct,
            COALESCE(pr.unit_price, 1.0) as unit_price
        FROM forecasts f
        JOIN latest_run lr ON f.run_id = lr.run_id
        JOIN inventory_policies p ON f.sku_id = p.sku_id AND f.facility_id = p.facility_id
        LEFT JOIN prices pr ON f.sku_id = pr.sku_id
        WHERE f.facility_id = '{facility_id}'
          AND f.forecast_date >= CURRENT_DATE
        ORDER BY f.sku_id, f.forecast_date ASC
    """
    
    return pl.read_database(query, settings.DATABASE_URL)