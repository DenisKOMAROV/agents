from fastapi import FastAPI

from agentic_rag.api.routers import chat, health


def create_app() -> FastAPI:
    app = FastAPI(title="agentic_rag")
    app.include_router(health.router)
    app.include_router(chat.router)
    return app


app = create_app()
