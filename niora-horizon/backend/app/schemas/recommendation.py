from pydantic import BaseModel
from datetime import date

class RecommendationResponse(BaseModel):
    sku_id: str
    facility_id: str
    generated_at: date
    reorder_point: int
    safety_stock: int
    recommended_order_qty: int
    stockout_risk_prob: float
    status: str