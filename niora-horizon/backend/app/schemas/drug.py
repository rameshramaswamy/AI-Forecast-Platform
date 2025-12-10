from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime

class DrugSaleBase(BaseModel):
    """Canonical representation of a drug sale event."""
    sku_id: str = Field(..., description="Unique Stock Keeping Unit ID", min_length=3)
    facility_id: str = Field(..., description="Hospital or Clinic ID")
    timestamp: datetime = Field(..., description="Time of sale")
    quantity: int = Field(..., gt=0, description="Units sold")
    unit_price: float = Field(..., gt=0, description="Price per unit in local currency")

    @field_validator('timestamp')
    def timestamp_not_future(cls, v):
        if v > datetime.now():
            raise ValueError('Sale timestamp cannot be in the future')
        return v

class DrugSaleCreate(DrugSaleBase):
    pass

class DrugSaleResponse(DrugSaleBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True