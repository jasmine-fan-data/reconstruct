"""
rerank模式路由模块
"""

from fastapi import APIRouter, Request
from loguru import logger
from src.retrieve_func import retrieve_index_all_esf
router = APIRouter()


@router.post("/bge_rerank_esf")
async def get_index_qa_query(request: Request):
    input_json = await request.json()
    query = input_json.get('query')
    emp_id = input_json.get('emp_id')
    query_retrieve_res_temp,ret = retrieve_index_all_esf(emp_id, query, 15)

    logger.info(f"问题：{query},rerank返回{ret}")
    return ret
