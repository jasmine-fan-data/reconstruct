"""
推荐问模式路由模块
"""

from fastapi import APIRouter, Request
from loguru import logger
from starlette.responses import JSONResponse

from src.target_query import target_query

router = APIRouter()


@router.post("/targeted_query")
async def targeted_query(request: Request):
    input_json = await request.json()
    emp_id = input_json.get('emp_id')
    chat_id = input_json.get('session_id')
    # channel_type：call、web、web_new
    channel_type = input_json.get('channel_type')
    current_step = input_json.get('current_step')
    scene_type = input_json.get('scene_type')
    params = input_json.get('params')

    # 日志前缀
    logger_prefix = f"{chat_id}|"

    logger.info(
        logger_prefix + f"用户号：{emp_id}|渠道类型：{channel_type}|场景类型：{scene_type}|当前步骤：{current_step}|参数：{params}")

    return target_query(emp_id, scene_type, current_step, params)
