from fastapi import APIRouter, UploadFile, File, HTTPException
from app.services.storage import storage_service
from app.core.logging import logger
import uuid
import io

router = APIRouter()

# Define the expected strict contract
EXPECTED_COLUMNS = {"sku_id", "facility_id", "timestamp", "quantity", "unit_price"}

@router.post("/upload")
async def upload_sales_data(file: UploadFile = File(...)):
    if not file.filename.endswith('.csv'):
        raise HTTPException(400, "Only CSV files are allowed")

    upload_id = uuid.uuid4().hex
    
    # --- OPTIMIZATION: Peek at Headers ---
    # Read the first 1024 bytes to find the header line
    first_chunk = await file.read(1024)
    await file.seek(0) # Reset cursor for the S3 uploader
    
    try:
        # Decode and parse just the first line
        content = first_chunk.decode('utf-8')
        first_line = content.split('\n')[0]
        # Handle potential quoting in CSV headers
        headers = set(h.strip().strip('"') for h in first_line.split(','))
        
        # Check subset: The CSV MUST contain the required columns (it can have extra ones)
        if not EXPECTED_COLUMNS.issubset(headers):
            missing = EXPECTED_COLUMNS - headers
            logger.warning("ingest_schema_mismatch", missing=missing)
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid Schema. Missing columns: {list(missing)}"
            )
            
    except UnicodeDecodeError:
        raise HTTPException(400, "File is not valid UTF-8 CSV")
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error("header_validation_error", error=str(e))
        raise HTTPException(400, "Could not validate file headers.")

    # --- Proceed to S3 Upload ---
    s3_path = await storage_service.upload_stream(file, upload_id)
    
    logger.info("ingest_success", id=upload_id, path=s3_path)
    return {"status": "uploaded", "file_id": upload_id}