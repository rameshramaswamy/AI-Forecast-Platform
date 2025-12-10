def upgrade() -> None:
    op.create_table(
        'model_alerts',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('run_id', sa.String(), nullable=False),
        sa.Column('sku_id', sa.String(), nullable=False),
        sa.Column('facility_id', sa.String(), nullable=False),
        sa.Column('alert_type', sa.String(), nullable=False), # e.g. 'HIGH_ERROR', 'DATA_DRIFT'
        sa.Column('metric_value', sa.Float(), nullable=False),
        sa.Column('message', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'))
    )

def downgrade() -> None:
    op.drop_table('model_alerts')