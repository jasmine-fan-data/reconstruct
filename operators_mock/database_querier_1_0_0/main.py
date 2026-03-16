from core import execute_query
from log import logger
from response import ResponseCode, ResponseMessage
import json

def run(inputs):
    """
    主入口函数，解析参数并执行查询。
    """
    try:
        goldendb_config = inputs.get('goldendb_config', {})
        sql = inputs.get('sql', '')
        
        if not goldendb_config or not sql:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": RponseMessage.PARAM_FAIL,
                "data": {}
            }
        
        required_fields = ['host', 'port', 'user', 'password', 'database']
        missing_fields = [field for field in required_fields if not goldendb_config.get(field)]

        if missing_fields:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": RponseMessage.PARAM_FAIL,
                "data": {}
            }

        if not sql.strip().lower().startswith("select"):
            raise ValueError("Only SELECT queries are allowed.")

        result = execute_query(goldendb_config, sql)

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }

    except Exception as e:
        # 记录异常堆栈
        logger.exception("run() 函数执行异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == "__main__":
    demo_input = {
        "goldendb_config": {
        "host": "21.36.14.105",
        "port": 8888,
        "database": "applet_backend",
        "user": "kep",
        "password": "jdlas3wb5WXDQMtK5AdCt2JaeKlcmG4c4R8EYmmBpvpCylQ7xtLFtOmP+Zyc8272",
        "password_is_base64": True
        },
        "sql": "SELECT id, name, salary FROM employees WHERE department = Engineering AND salary > 80000"
    }

    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))

   
    