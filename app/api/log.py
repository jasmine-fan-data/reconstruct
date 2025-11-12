from fastapi import APIRouter, Query
from app.models.flow_schema import APIResponse
from app.core.db_client import get_db_client

router = APIRouter(prefix="/runtime/graph", tags=["logs"])


@router.get("/logs", response_model=APIResponse)
def get_logs(run_id: str = Query(..., description="run_id")):
    db = get_db_client()
    data = db.get_run_logs(run_id)
    return APIResponse(code=200, message="ok", data=data)
