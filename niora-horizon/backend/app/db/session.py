from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.core.config import settings
from tenacity import retry, stop_after_attempt, wait_fixed
import structlog

logger = structlog.get_logger()

# Use Async Engine for High Concurrency
engine = create_async_engine(
    settings.SQLALCHEMY_DATABASE_URI.replace("postgresql://", "postgresql+asyncpg://"),
    pool_pre_ping=True,  # Health check connections before use
    pool_size=20,        # Handle concurrent hospital requests
    max_overflow=10,
    echo=False,
)

SessionLocal = sessionmaker(
    autocommit=False, autoflush=False, bind=engine, class_=AsyncSession
)

@retry(stop=stop_after_attempt(5), wait=wait_fixed(2))
async def get_db_connection_test():
    async with engine.begin() as conn:
        await conn.run_sync(lambda x: x.execute("SELECT 1"))
        logger.info("Database connection established.")

async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()