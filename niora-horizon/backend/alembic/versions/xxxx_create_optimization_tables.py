def upgrade() -> None:
    # 1. INVENTORY PARAMETERS (Policy Config)
    # Defines how aggressive/conservative procurement should be per drug
    op.create_table(
        'inventory_policies',
        sa.Column('sku_id', sa.String(), nullable=False),
        sa.Column('facility_id', sa.String(), nullable=False),
        sa.Column('lead_time_days', sa.Integer(), server_default='14', nullable=False),
        sa.Column('service_level_target', sa.Float(), server_default='0.95', nullable=False), # 95% availability
        sa.Column('min_order_qty', sa.Integer(), server_default='10', nullable=False),
        sa.Column('current_stock_on_hand', sa.Integer(), server_default='0', nullable=False), # Snapshot for demo
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('sku_id', 'facility_id')
    )

    # 2. RECOMMENDATIONS (The Output)
    op.create_table(
        'procurement_recommendations',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('run_id', sa.String(), nullable=False),
        sa.Column('sku_id', sa.String(), nullable=False),
        sa.Column('facility_id', sa.String(), nullable=False),
        sa.Column('generated_at', sa.Date(), nullable=False),
        
        # Actionable Output
        sa.Column('reorder_point', sa.Integer(), nullable=False),
        sa.Column('safety_stock', sa.Integer(), nullable=False),
        sa.Column('recommended_order_qty', sa.Integer(), nullable=False),
        
        # Risk Assessment
        sa.Column('stockout_risk_prob', sa.Float(), nullable=False), # 0.0 to 1.0
        sa.Column('status', sa.String(), nullable=False), # 'URGENT', 'OK', 'OVERSTOCK'
        
        sa.ForeignKeyConstraint(['sku_id', 'facility_id'], ['inventory_policies.sku_id', 'inventory_policies.facility_id']),
    )
    op.create_index('idx_rec_lookup', 'procurement_recommendations', ['facility_id', 'generated_at'])

def downgrade() -> None:
    op.drop_table('procurement_recommendations')
    op.drop_table('inventory_policies')