import json
from typing import Any

from core import execute_query
from log import logger
from response import ResponseCode, ResponseMessage


def run(inputs: Any) -> dict[str, Any]:
    """数据库查询算子入口函数。

    受控执行 MySQL/GoldenDB 只读查询，返回结构化结果。
    SQL 使用 ``:param_name`` 占位符进行参数化查询，算子内部自动转换。

    Args:
        inputs: 输入参数字典，需包含 db_config、sql_text、query_policy，
                可选 query_params。

    Returns:
        标准响应字典，包含 code、msg、data 三个字段。
    """
    try:
        if not isinstance(inputs, dict):
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": f"{ResponseMessage.PARAM_FAIL}：inputs 必须是对象",
                "data": {},
            }

        db_config = inputs.get("db_config")
        sql_text = str(inputs.get("sql_text") or "")
        query_params = inputs.get("query_params", {})
        query_policy = inputs.get("query_policy")

        if db_config is None or not sql_text or query_policy is None:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": f"{ResponseMessage.PARAM_FAIL}：db_config、sql_text、query_policy 为必填项",
                "data": {},
            }

        result = execute_query(db_config, sql_text, query_params, query_policy)
        return {
            "code": ResponseCode.PARTIAL_SUCCESS if result.get("truncated") else ResponseCode.SUCCESS,
            "msg": ResponseMessage.PARTIAL_SUCCESS if result.get("truncated") else ResponseMessage.SUCCESS,
            "data": result,
        }
    except Exception as exc:
        logger.exception("run() 函数执行异常")
        message = str(exc).strip() or ResponseMessage.BUSINESS_FAIL
        status_code = ResponseCode.PARAM_FAIL if isinstance(exc, ValueError) else ResponseCode.BUSINESS_FAIL
        status_message = ResponseMessage.PARAM_FAIL if status_code == ResponseCode.PARAM_FAIL else ResponseMessage.BUSINESS_FAIL
        return {
            "code": status_code,
            "msg": f"{status_message}：{message}",
            "data": {},
        }


if __name__ == "__main__":
    demo_input = {
        "db_config": {
            "driver": "mysql",
            "host": "172.18.132.71",
            "port": 3306,
            "database": "znwd",
            "license": "U2++FjvUHFX5SVUPTjXsMNWBRu7T1/YuoQ//pRiorNV2k7kv4FGLltg5ZNP/nTl8J6weWrZBkUICOzTMyopnllWhheU783nuZs60rv8mWyE=",
            "charset": "utf8mb4",
        },
        "sql_text": "select id, name from znwd.qa_eval_task where status = :status and start_time > :start_time limit 3",
        "query_params": [
            {
                "param_name": "status",
                "param_type": "string",
                "param_value": "COMPLETED",
            },
            {
                "param_name": "start_time",
                "param_type": "string",
                "param_value": "2026-01-15 00:00:00",
            },
        ],
        "query_policy": {
            "allowed_tables": [
                {
                    "schema": "znwd",
                    "table": "qa_eval_task",
                }
            ],
            "max_rows": 200,
            "timeout_seconds": 30,
            "max_field_length": 2000,
        },
    }

    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
