from dagster import sensor, RunRequest, SensorEvaluationContext
from .resources.minio_resource import MinIOResource
from .assets.cleaning import process_pending_files

@sensor(
    job_name="ingestion_job", # You'll need to define a job wrapper
    minimum_interval_seconds=30
)
def s3_new_file_sensor(context: SensorEvaluationContext, minio: MinIOResource):
    # This logic checks for new files. 
    # Since our asset handles "check against manifest", we can simply trigger 
    # the job periodically if files exist, or just use a Schedule.
    # True Event-Driven requires S3 Event Notifications (SQS), which is Stage 3.
    # For Stage 2, a polling sensor is standard.
    
    fs = minio.get_fs()
    files = fs.glob(f"{minio.bucket}/raw/**/*.csv")
    
    if files:
        # Trigger the pipeline to process pending files
        yield RunRequest(run_key=None, run_config={})