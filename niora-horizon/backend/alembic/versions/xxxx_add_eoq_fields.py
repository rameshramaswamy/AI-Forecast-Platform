def upgrade() -> None:
    # Add columns for Economic Order Quantity (EOQ) calculation
    op.add_column('inventory_policies', sa.Column('ordering_cost', sa.Float(), server_default='50.0')) # e.g. $50 per PO
    op.add_column('inventory_policies', sa.Column('holding_cost_pct', sa.Float(), server_default='0.20')) # 20% of price/year
    
    # Add ABC Classification (Strategic importance)
    op.add_column('inventory_policies', sa.Column('abc_class', sa.String(), server_default='B')) # A, B, C

def downgrade() -> None:
    op.drop_column('inventory_policies', 'ordering_cost')
    op.drop_column('inventory_policies', 'holding_cost_pct')
    op.drop_column('inventory_policies', 'abc_class')