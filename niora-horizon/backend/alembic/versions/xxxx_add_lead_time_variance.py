def upgrade() -> None:
    # Add variance column (standard deviation of lead time in days)
    op.add_column('inventory_policies', sa.Column('lead_time_std_dev', sa.Float(), server_default='2.0'))

def downgrade() -> None:
    op.drop_column('inventory_policies', 'lead_time_std_dev')