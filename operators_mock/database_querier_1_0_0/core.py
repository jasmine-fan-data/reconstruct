import pymysql
import base64
from pymysql.cursors import DictCursor

def execute_query(goldendb_config, sql):
    """
    核心查询函数：根据参数连接数据库，执行 SQL，返回结果字典。
    """
    try:
        # decoded_password = base64.b64decode(goldendb_config['password']).decode('utf-8')
        
        # conn = pymysql.connect(
        #     host=goldendb_config['host'],
        #     port=goldendb_config['port'],
        #     user=goldendb_config['user'],
        #     password=decoded_password,
        #     database=goldendb_config['database'],
        #     charset="utf8mb4",
        #     cursorclass=DictCursor
        # )

        
        # with conn.cursor() as cursor:
        #     cursor.execute(query)
        #     result = cursor.fetchall()
        #     rowcount = cursor.rowcount

        # return {
        #     'data': result,
        #     'rowcount': rowcount,
        # }

        return {
            "rows": """[
                { "id": 101, "name": "Alice", "salary": 95000 },
                { "id": 102, "name": "Bob", "salary": 88000 }
            ]""",
            "rowCount": 2
        }
    
    except Exception as e:
        logger.exception("execute_query failed")
        raise e

    finally:
        conn.close()
    

