from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import runtime


def create_app():
    app = FastAPI()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_headers=["*"],
        allow_methods=["*"]
    )
    app.include_router(runtime.router)
    return app


app = create_app()
