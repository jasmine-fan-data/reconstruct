from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import runtime, health


def create_app() -> FastAPI:
    app = FastAPI(
        title="LangGraph Scheduler",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(runtime.router)

    return app


app = create_app()
