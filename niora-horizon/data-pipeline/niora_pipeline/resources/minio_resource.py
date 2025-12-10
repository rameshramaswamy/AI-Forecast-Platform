from dagster import ConfigurableResource
import s3fs

class MinIOResource(ConfigurableResource):
    endpoint_url: str = "http://minio:9000"
    key_id: str = "minioadmin"
    secret_key: str = "minioadmin"
    bucket: str = "niora-raw-zone"

    def get_fs(self):
        return s3fs.S3FileSystem(
            key=self.key_id,
            secret=self.secret_key,
            client_kwargs={'endpoint_url': self.endpoint_url}
        )