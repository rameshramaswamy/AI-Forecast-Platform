def upgrade() -> None:
    # 1. Enable Compression on the Hypertable
    op.execute("""
        ALTER TABLE drug_sales SET (
            timescaledb.compress,
            timescaledb.compress_segmentby = 'sku_id, facility_id', -- Compress by drug/location
            timescaledb.compress_orderby = 'timestamp DESC'
        );
    """)

    # 2. Add Policy: Automatically compress chunks older than 7 days
    # (Data is still queryable, just read-only and much faster for analytics)
    op.execute("""
        SELECT add_compression_policy('drug_sales', INTERVAL '7 days');
    """)

def downgrade() -> None:
    op.execute("SELECT remove_compression_policy('drug_sales');")
    op.execute("ALTER TABLE drug_sales SET (timescaledb.compress = false);")