from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "Niora ML Engine"
    
    # Database
    DATABASE_URL: str = "postgresql://niora_admin:secretpassword@pgbouncer:6432/niora_db"
    
    # MLOps
    MLFLOW_TRACKING_URI: str = "http://mlflow:5000"
    EXPERIMENT_NAME: str = "niora_baseline_forecast"
    
    # Compute Resources
    MAX_WORKERS: int = 4
    CHUNK_SIZE: int = 100 # Process 100 SKUs at a time to manage RAM

    class Config:
        env_file = ".env"

settings = Settings()