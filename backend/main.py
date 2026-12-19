from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.database import SessionLocal, init_db
from backend.routers import core, workflows
from backend.seed.seed_data import seed_all


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_all(db, force=False)
    finally:
        db.close()
    yield


app = FastAPI(
    title="AP Guardian AI 2.0",
    description="Multimodal Autonomous Financial Investigation, Fraud Detection & Self-Learning Agent powered by Hindsight, LangGraph, MCP, and Neo4j.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(core.router)
app.include_router(workflows.router)
