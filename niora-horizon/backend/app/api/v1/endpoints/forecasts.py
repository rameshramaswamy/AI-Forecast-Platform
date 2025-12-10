from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import date

from app.api import deps
from app.db.session import get_db
from app.models.user import User
from app.schemas.forecast import ForecastResponse, ForecastPoint
from app.services.cache import cache_service

router = APIRouter()

@router.get("/{sku_id}", response_model=ForecastResponse)
async def get_forecast(
    sku_id: str,
    current_user: User = Depends(deps.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get probabilistic forecast for a specific SKU.
    Enforces Row-Level Security based on User's facility.
    Uses Redis Caching.
    """
    # 1. Determine Facility (RLS)
    facility_id = current_user.facility_id
    if not facility_id and current_user.role != 'super_admin':
        raise HTTPException(400, "User not assigned to a facility")
    
    # If Super Admin, require facility query param (simplified for now to default to one)
    if not facility_id: 
        facility_id = "HOSP_ACCRA_GEN" # Fallback/Demo logic

    # 2. Check Cache
    cache_key = f"forecast:{facility_id}:{sku_id}:{date.today()}"
    cached_data = await cache_service.get(cache_key)
    if cached_data:
        return cached_data

    # 3. Query DB (Partitioned Table)
    # We select the latest run_id for this SKU/Facility/Date
    query = text("""
        SELECT forecast_date, p50, p10, p90
        FROM forecasts
        WHERE sku_id = :sku 
          AND facility_id = :fac
          AND forecast_date >= CURRENT_DATE
        ORDER BY forecast_date ASC
    """)
    
    result = await db.execute(query, {"sku": sku_id, "fac": facility_id})
    rows = result.fetchall()

    if not rows:
        raise HTTPException(404, "No forecast found for this SKU")

    # 4. Format Response
    points = [
        ForecastPoint(
            date=row.forecast_date,
            predicted_qty=row.p50,
            confidence_interval_lower=row.p10,
            confidence_interval_upper=row.p90
        ) for row in rows
    ]
    
    response_obj = ForecastResponse(
        sku_id=sku_id,
        facility_id=facility_id,
        generated_at=str(date.today()),
        forecast_horizon=points
    )

    # 5. Set Cache (Async)
    await cache_service.set(cache_key, response_obj.model_dump(mode='json'))

    return response_obj