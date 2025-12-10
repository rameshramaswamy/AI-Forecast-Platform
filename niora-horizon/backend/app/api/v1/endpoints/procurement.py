from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List

from app.api import deps
from app.db.session import get_db
from app.models.user import User
from app.schemas.recommendation import RecommendationResponse

router = APIRouter()

@router.get("/recommendations", response_model=List[RecommendationResponse])
async def get_procurement_plan(
    current_user: User = Depends(deps.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns the latest procurement plan for the user's facility.
    """
    facility_id = current_user.facility_id
    if not facility_id:
        facility_id = "HOSP_ACCRA_GEN" # Fallback

    query = text("""
        SELECT * FROM procurement_recommendations
        WHERE facility_id = :fac
        AND run_id = (
            SELECT run_id FROM procurement_recommendations 
            WHERE facility_id = :fac 
            ORDER BY id DESC LIMIT 1
        )
        ORDER BY stockout_risk_prob DESC
    """)
    
    result = await db.execute(query, {"fac": facility_id})
    return result.mappings().all()