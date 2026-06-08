"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.routes import chat, complaints, operations, rag
from app.config import get_settings
from app.db.models import init_db, seed_demo_data
from app.rag import ingest_knowledge_base
from app.utils.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    settings = get_settings()
    try:
        init_db()
        seed_demo_data(settings.store_id)
    except Exception as exc:
        from app.utils.logging import logger

        logger.warning(f"MySQL unavailable, running in limited mode: {exc}")

    knowledge_dir = Path("data/knowledge")
    if knowledge_dir.exists():
        try:
            ingest_knowledge_base(knowledge_dir)
        except Exception as exc:
            from app.utils.logging import logger

            logger.warning(f"Knowledge ingest skipped: {exc}")

    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="餐饮多Agent智能运营助手",
        description="RAG + LangGraph 多智能体餐饮门店运营系统",
        version=__version__,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(chat.router)
    app.include_router(rag.router)
    app.include_router(operations.router)
    app.include_router(complaints.router)

    static_dir = Path(__file__).resolve().parent.parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        @app.get("/")
        async def index():
            return FileResponse(static_dir / "index.html")

    @app.get("/health")
    async def health():
        return {"status": "ok", "version": __version__, "store_id": settings.store_id}

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app", host=s.app_host, port=s.app_port, reload=s.app_debug)
