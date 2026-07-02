from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from loguru import logger

from src.index_qa_func import index_qa_func

router = APIRouter()


@router.post("/get_indexqa_answer_batch")
async def get_index_qa_answer_batch(request: Request):
    input_json = await request.json()
    query = input_json.get('query')
    emp_id = input_json.get('emp_id')
    chat_id = input_json.get('session_id')
    chat_label = input_json.get('type')
    channel_type = input_json.get('channel_type')
    user_sense = input_json.get('user_sense')
    # 日志前缀
    logger_prefix = f"{chat_id}|"

    # 调用日期开始
    logger.info(logger_prefix + f"用户号：{emp_id}|渠道类型：{channel_type}|tab类型：{chat_label}|问题：{query}")

    stream = index_qa_func(channel_type, chat_label, chat_id, query, emp_id, logger_prefix, user_sense, if_test=True)

    return StreamingResponse(stream, media_type='text/event-stream')
