from dagster import ConfigurableResource
from sqlalchemy import create_engine
from contextlib import contextmanager

class DBResource(ConfigurableResource):
    connection_string: str
    pool_size: int = 5

    def get_engine(self):
        return create_engine(
            self.connection_string, 
            pool_size=self.pool_size, 
            max_overflow=0
        )