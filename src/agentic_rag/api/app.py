from fastapi import FastAPI

from agentic_rag.api.routers import chat, classify, health


def create_app() -> FastAPI:
    app = FastAPI(title="agentic_rag")
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(classify.router)
    return app


app = create_app()
