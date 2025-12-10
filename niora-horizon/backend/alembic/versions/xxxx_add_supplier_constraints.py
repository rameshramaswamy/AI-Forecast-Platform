def upgrade() -> None:
    # pack_size: Must buy in multiples of this (e.g., 100)
    op.add_column('inventory_policies', sa.Column('pack_size', sa.Integer(), server_default='1'))
    # supplier_moq: Minimum total units supplier accepts
    op.add_column('inventory_policies', sa.Column('supplier_moq', sa.Integer(), server_default='0'))

def downgrade() -> None:
    op.drop_column('inventory_policies', 'pack_size')
    op.drop_column('inventory_policies', 'supplier_moq')