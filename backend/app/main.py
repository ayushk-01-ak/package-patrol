from contextlib import asynccontextmanager
from fastapi import FastAPI

from backend.app.api import health, runs, approval, mcp
from backend.app.config import get_settings
from backend.app.persistence import Database


settings = get_settings()
database = Database(settings.database)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title="Package Patrol Backend",
    version="0.1.0",
    description="Secure dependency recovery execution infrastructure",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(runs.router)
app.include_router(approval.router)
app.include_router(mcp.router)
