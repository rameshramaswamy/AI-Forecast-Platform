from sqlalchemy import Column, Integer, String, DateTime, Float, Index
from sqlalchemy.sql import func
from app.db.base import Base

class DrugSale(Base):
    __tablename__ = "drug_sales"

    id = Column(Integer, primary_key=True, index=True)
    sku_id = Column(String, index=True, nullable=False)
    facility_id = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Compound index for fast queries on specific drugs at specific locations over time
    __table_args__ = (
        Index('idx_sku_facility_time', 'sku_id', 'facility_id', 'timestamp'),
    )