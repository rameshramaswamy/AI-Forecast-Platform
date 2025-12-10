def upgrade() -> None:
    op.create_table(
        'etl_manifest',
        sa.Column('filename', sa.String(), primary_key=True),
        sa.Column('processed_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('status', sa.String(), nullable=False), # 'SUCCESS', 'FAILED'
        sa.Column('row_count', sa.Integer(), nullable=False)
    )

def downgrade() -> None:
    op.drop_table('etl_manifest')