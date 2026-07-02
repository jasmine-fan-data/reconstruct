from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from loguru import logger

from src.index_qa_func import index_qa_func
from src.system_mode import system_mode

router = APIRouter()


@router.post("/get_indexqa_answer")
async def get_index_qa_answer(request: Request):
    input_json = await request.json()
    query = input_json.get('query')
    emp_id = input_json.get('emp_id')
    chat_id = input_json.get('session_id')
    chat_label = input_json.get('type')
    channel_type = input_json.get('channel_type')
    user_sense = input_json.get('user_sense')
    # 会话状态（可不传），取值104时为追问状态，此时传入query应为单个或多个指标组合（以竖线分隔），如“净利润|营业收入”
    status_code = input_json.get('status_code')     

    # 日志前缀
    logger_prefix = f"{chat_id}|"

    # 调用日期开始
    logger.info(logger_prefix + f"用户号：{emp_id}|渠道类型：{channel_type}|tab类型：{chat_label}|问题：{query} 权限 ：{user_sense}")

    # 管理员清单
    manager_list = ['12052565', '12092412']

    if query.startswith("system mode") and emp_id in manager_list:
        # 系统模式
        stream = system_mode(query, chat_label, chat_id, emp_id)
    else:
        # 正常返回
        stream = index_qa_func(channel_type, chat_label, chat_id, query, emp_id, logger_prefix, user_sense, if_test=False, status_code=status_code)

    return StreamingResponse(stream, media_type='text/event-stream')
