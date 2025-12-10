"""create_forecasts_and_features"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

def upgrade() -> None:
    # 1. FORECASTS TABLE
    # Stores the output of our ML models
    op.create_table(
        'forecasts',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('run_id', sa.String(), nullable=False, index=True), # To track batch runs
        sa.Column('sku_id', sa.String(), nullable=False),
        sa.Column('facility_id', sa.String(), nullable=False),
        sa.Column('forecast_date', sa.Date(), nullable=False), # The target date
        sa.Column('p50', sa.Float(), nullable=False), # Median prediction
        sa.Column('p10', sa.Float(), nullable=False), # Lower bound (Optimistic risk)
        sa.Column('p90', sa.Float(), nullable=False), # Upper bound (Safety stock calc)
        sa.Column('model_version', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
    )
    # Composite index for fast retrieval by dashboard
    op.create_index('idx_forecast_lookup', 'forecasts', ['facility_id', 'sku_id', 'forecast_date'])

    # 2. FEATURE STORE (Lightweight View)
    # Aggregates daily data for the model to consume
    # Uses the materialized view 'drug_sales_daily' from Stage 2
    op.execute("""
        CREATE OR REPLACE VIEW v_training_data AS
        SELECT 
            day as ds,
            sku_id,
            facility_id,
            total_quantity as y
        FROM drug_sales_daily
        WHERE total_quantity > 0 -- Simple filter for sparse data
    """)

def downgrade() -> None:
    op.execute("DROP VIEW v_training_data")
    op.drop_table('forecasts')