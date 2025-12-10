from dagster import Definitions, define_asset_job, load_assets_from_modules
from .assets import cleaning
from .resources.minio_resource import MinIOResource
from .resources.db_resource import DBResource

all_assets = load_assets_from_modules([cleaning])

# Define the Job
ingestion_job = define_asset_job(
    name="ingestion_job",
    selection=[cleaning.process_pending_files]
)

defs = Definitions(
    assets=all_assets,
    jobs=[ingestion_job],
    resources={
        "minio": MinIOResource(),
        "db": DBResource()
    },
)