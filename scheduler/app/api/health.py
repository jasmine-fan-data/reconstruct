from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    return {
        "status": "ok",
        "app": "qa-langgraph-scheduler",
        "version": "v0.1.0",
    }
