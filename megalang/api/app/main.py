from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.routers import auth as auth_router
from app.routers import concepts as concepts_router
from app.routers import decks as decks_router
from app.routers import translate as translate_router

settings = get_settings()

app = FastAPI(
    title="MegaLang API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(auth_router.router)
api_v1.include_router(decks_router.router)
api_v1.include_router(concepts_router.router)
api_v1.include_router(translate_router.router)
app.include_router(api_v1)


@app.get("/healthz", tags=["meta"])
async def healthz(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    db_status = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        db_status = f"error: {exc.__class__.__name__}"
    return {"status": "ok", "db": db_status, "env": settings.app_env}
