from pydantic import BaseModel
from typing import List
from datetime import date

class ForecastPoint(BaseModel):
    date: date
    predicted_qty: float
    confidence_interval_lower: float
    confidence_interval_upper: float

class ForecastResponse(BaseModel):
    sku_id: str
    facility_id: str
    generated_at: str
    forecast_horizon: List[ForecastPoint]