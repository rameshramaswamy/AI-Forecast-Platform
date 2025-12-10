def upgrade() -> None:
    # 1. Rename old table (backup)
    op.rename_table('forecasts', 'forecasts_old')
    
    # 2. Create New Partitioned Table
    # Note: partition_by='RANGE (forecast_date)'
    op.execute("""
        CREATE TABLE forecasts (
            id SERIAL, -- IDs are not unique across partitions usually, but fine here
            run_id VARCHAR NOT NULL,
            sku_id VARCHAR NOT NULL,
            facility_id VARCHAR NOT NULL,
            forecast_date DATE NOT NULL,
            p50 FLOAT NOT NULL,
            p10 FLOAT NOT NULL,
            p90 FLOAT NOT NULL,
            model_version VARCHAR NOT NULL,
            created_at TIMESTAMPTZ DEFAULT now(),
            mae_score FLOAT, -- OPTIMIZATION: Store the accuracy metric
            PRIMARY KEY (forecast_date, sku_id, facility_id, run_id) 
        ) PARTITION BY RANGE (forecast_date);
    """)
    
    # 3. Create Default Partitions (e.g., Next 12 months)
    # In Prod, use pg_partman. Here we create manually for the prototype.
    op.execute("CREATE TABLE forecasts_y2025_m01 PARTITION OF forecasts FOR VALUES FROM ('2025-01-01') TO ('2025-02-01')")
    op.execute("CREATE TABLE forecasts_y2025_m02 PARTITION OF forecasts FOR VALUES FROM ('2025-02-01') TO ('2025-03-01')")
    op.execute("CREATE TABLE forecasts_y2025_m03 PARTITION OF forecasts FOR VALUES FROM ('2025-03-01') TO ('2025-04-01')")
    # ... Create a catch-all for future
    op.execute("CREATE TABLE forecasts_default PARTITION OF forecasts DEFAULT")
    
    # 4. Indexes (Must be on partitions or the master)
    op.create_index('idx_forecast_run', 'forecasts', ['run_id'])

def downgrade() -> None:
    op.drop_table('forecasts')
    op.rename_table('forecasts_old', 'forecasts')