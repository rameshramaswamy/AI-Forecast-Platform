import os
import aioboto3
from datetime import datetime
from fastapi import UploadFile, HTTPException
from app.core.logging import logger

class S3Service:
    def __init__(self):
        self.endpoint_url = os.getenv("S3_ENDPOINT", "http://minio:9000")
        self.access_key = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
        self.secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin")
        self.bucket_name = os.getenv("S3_BUCKET_RAW", "niora-raw-zone")
        self.session = aioboto3.Session()

    async def upload_stream(self, file: UploadFile, file_id: str) -> str:
        """
        Streams file to S3 in chunks. Memory efficient for large files.
        """
        # Partitioning Strategy: raw/YYYY/MM/DD/file_id.csv
        today = datetime.utcnow()
        partition_path = f"raw/{today.year}/{today.month:02d}/{today.day:02d}"
        object_name = f"{partition_path}/{file_id}_{file.filename}"

        try:
            async with self.session.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key
            ) as s3:
                # Ensure bucket exists (Check once per app lifecycle in Prod, but safe here)
                try:
                    await s3.head_bucket(Bucket=self.bucket_name)
                except Exception:
                    await s3.create_bucket(Bucket=self.bucket_name)

                # Upload
                await s3.upload_fileobj(
                    file.file, 
                    self.bucket_name, 
                    object_name,
                    ExtraArgs={
                        'ServerSideEncryption': 'AES256', # Enforce Encryption
                        'ContentType': 'text/csv'
                    }
                )
                
            return object_name
        except Exception as e:
            logger.error("s3_upload_failed", error=str(e))
            raise HTTPException(status_code=500, detail="Storage service unavailable.")

storage_service = S3Service()