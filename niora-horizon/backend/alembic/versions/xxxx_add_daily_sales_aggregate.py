def upgrade() -> None:
    # OPTIMIZATION: Create a continuous aggregate view
    # This automatically maintains daily sums of quantity and revenue
    op.execute("""
        CREATE MATERIALIZED VIEW drug_sales_daily
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 day', timestamp) AS day,
            sku_id,
            facility_id,
            SUM(quantity) as total_quantity,
            SUM(quantity * unit_price) as total_revenue,
            COUNT(*) as transaction_count
        FROM drug_sales
        GROUP BY day, sku_id, facility_id;
    """)
    
    # Add a refresh policy (e.g., update the view every hour for data from the last 3 days)
    op.execute("""
        SELECT add_continuous_aggregate_policy('drug_sales_daily',
            start_offset => INTERVAL '3 days',
            end_offset => INTERVAL '1 hour',
            schedule_interval => INTERVAL '1 hour');
    """)

def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW drug_sales_daily")