# -*- coding: utf-8 -*-

import uuid
from fastapi import APIRouter, HTTPException
from loguru import logger

from ..core.build.build_service import OperatorBuildService
from ..models.schemas import APIResponse
from ..models.build_models import OperatorBuildRequest, BuildStatus

router = APIRouter(prefix="/runtime/build", tags=["wheel_builder"])
build_service = OperatorBuildService()


@router.post("/operators_wheel", response_model=APIResponse)
async def build_operators_wheel(req: OperatorBuildRequest) -> APIResponse:
    """
    构建算子Wheel包并上传到OBS
    """
    trace_id = f"build_{uuid.uuid4().hex[:8]}"

    logger.info(f"开始构建算子Wheel包, Trace ID: {trace_id}")
    logger.info(f"构建版本: {req.build_version}")
    logger.info(f"算子数量: {len(req.operators)}")

    try:
        # 修改这里：传递 trace_id 参数
        response = await build_service.build_operators_wheel(req, trace_id)

        if response.status == BuildStatus.SUCCESS:
            return APIResponse(
                code=200,
                message="Wheel包构建成功",
                data=response.dict()
            )
        else:
            error_msg = response.error_message or "Wheel包构建失败"
            return APIResponse(
                code=500,
                message=error_msg,
                data=response.dict()
            )

    except Exception as e:
        logger.error(f"Wheel包构建失败: {e}")
        error_response = {
            "build_id": f"build_{uuid.uuid4().hex[:8]}",
            "status": BuildStatus.FAILED,
            "wheel_path": "",
            "wheel_name": "",
            "build_version": req.build_version,
            "operator_count": len(req.operators),
            "duration_ms": 0,
            "error_message": str(e)
        }

        raise HTTPException(
            status_code=500,
            detail={
                "code": 500,
                "message": f"Wheel包构建失败: {str(e)}",
                "data": error_response
            }
        )