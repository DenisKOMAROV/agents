from fastapi import FastAPI

from agentic_rag.api.routers import agent, chat, classify, health, langgraph_agent


def create_app() -> FastAPI:
    app = FastAPI(title="agentic_rag")
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(classify.router)
    app.include_router(agent.router)
    app.include_router(langgraph_agent.router)
    return app


app = create_app()
