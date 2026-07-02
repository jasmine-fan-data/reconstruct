"""
推荐问模式路由模块
"""

import pymysql
from fastapi import APIRouter, Request
from loguru import logger

from conf.all_params import db_config
from src.mysql_conn import get_user_department , get_query_list

router = APIRouter()


@router.post("/get_indexqa_query")
async def get_index_qa_query(request: Request):
    input_json = await request.json()
    emp_id = input_json.get('emp_id')
    # 问答场景type包含ncma_index和ty_index
    chat_label = input_json.get('type')
    # 问答渠道channel_type包含call和web和web_new
    channel_type = input_json.get('channel_type')
    # 问题类型query_type，目前仅为hot_query
    query_type = input_json.get('query_type')

    with pymysql.connect(**db_config) as conn:
        user_departments = get_user_department(conn, emp_id)
        user_department = user_departments[0] if user_departments else None
        if user_department == None:
            user_department = ''
        if channel_type == 'call':
            limit = 6
        else:
            limit = 8
        if '分行' in user_department:
            department ='分行'
        else:
            department = '总行'
        query = get_query_list(conn, department,limit)
    querylist = {'query': [que[0].replace('{user_department}', user_department) for que in query]}
    logger.info(
        f"登录人员:{emp_id}  - 渠道类型：{channel_type} - tab类型：{chat_label} - 问题类型：{query_type}  -返回问题：{querylist}")
    return querylist
