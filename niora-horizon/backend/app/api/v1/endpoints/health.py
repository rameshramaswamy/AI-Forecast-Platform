from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db.session import get_db
from app.core.limiter import limiter
from fastapi import Request

router = APIRouter()

@router.get("/health")
@limiter.limit("5/minute") 
def health_check(db: Session = Depends(get_db)):
    """
    Checks API health and Database connectivity.
    """
    try:
        # Simple query to check DB connection
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "degraded", "database": "disconnected", "error": str(e)}