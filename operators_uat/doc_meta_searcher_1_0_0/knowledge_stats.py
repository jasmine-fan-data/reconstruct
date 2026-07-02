import base64
import pymysql

from typing import List, Dict, Any


def sql_condition(sql, states_args):
    department = states_args['department']
    start_time = states_args['start_time']
    end_time = states_args['end_time']
    file_type = states_args['file_type']
    brand_prefix = states_args['brand_prefix']

    params = []
    # 添加部门条件
    if department:
        sql += " AND JSON_EXTRACT(file_asset, '$.department') = %s"
        params.append(department)

    # 添加知识专栏条件
    if brand_prefix:
        sql += f""" AND JSON_EXTRACT(file_asset, '$."\labels"."\知识专栏"') = %s"""
        params.append(brand_prefix)

    # 添加时间范围条件
    if start_time:
        sql += " AND upload_time_mills >= %s"
        params.append(start_time)
    if end_time:
        sql += " AND upload_time_mills <= %s"
        params.append(end_time)

    # 添加文件类型条件
    if file_type:
        sql += " AND JSON_EXTRACT(file_asset, '$.file_type') = %s"
        params.append(file_type)
    return sql, params


def query_knowledge_type_stats(goldendb_config, brand_prefix, states_args):
    decoded_password = base64.b64decode(goldendb_config["password"]).decode('utf-8')
    conn = pymysql.connect(
        host=goldendb_config["host"],
        port=goldendb_config["port"],
        user=goldendb_config["user"],
        passwd=decoded_password,
        db=goldendb_config["database"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )

    sql = f"""select 
        file_asset->>'$."labels"."知识类型"' AS knowledge_type,
        COUNT(DISTINCT file_asset->>'$."file_name"') AS type_count
    from documents 
    where knowledge_base_id = '{states_args["knowledge_base_id"]}'
     and JSON_EXTRACT(file_asset, '$."labels"."知识专栏"') = '{brand_prefix}'
"""
    result = []
    last_scene = ''
    try:
        with conn.cursor() as cursor:
            sql, params = sql_condition(sql, states_args)
            sql += "GROUP BY knowledge_type "
            sql += "ORDER by type_count DESC;"
            cursor.execute(sql, params)
            result = cursor.fetchall()

    except pymysql.MySQLError as e:
        print(e)

    finally:
        # 关闭连接
        conn.close()

    return result


def query_column_total_files(goldendb_config, brand_prefix, states_args):
    decoded_password = base64.b64decode(goldendb_config["password"]).decode('utf-8')
    conn = pymysql.connect(
        host=goldendb_config["host"],
        port=goldendb_config["port"],
        user=goldendb_config["user"],
        passwd=decoded_password,
        db=goldendb_config["database"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )

    sql = f"""select 
        COUNT(DISTINCT file_asset->>'$."file_name"') AS file_count
    from documents 
    where knowledge_base_id = '{states_args["knowledge_base_id"]}'
     """
    result = []
    last_scene = ''
    try:
        with conn.cursor() as cursor:
            sql, params = sql_condition(sql, states_args)
            cursor.execute(sql, params)
            result = cursor.fetchall()

    except pymysql.MySQLError as e:
        print(e)

    finally:
        # 关闭连接
        conn.close()

    if len(result) > 0:
        result = [{"total": result[0]["file_count"]}]

    return result


def get_knowledge_stats(states_args, brand_prefix, goldendb_config) -> Dict[str, Any]:
    """
    返回数据库中各类文章统计信息：
    - 总文档计数（数智普惠专栏）
    - 各知识类型计数（制度、行业、案例、产品、流程等）
    """
    print("[知识统计] 汇总统计信息……")
    r1 = query_column_total_files(goldendb_config, brand_prefix, states_args)
    r2 = query_knowledge_type_stats(goldendb_config, brand_prefix, states_args)
    items: List[Dict[str, Any]] = []
    if r1:
        items.extend(r1)
    if r2:
        items.extend(r2)
    return items


def list_by_knowledge_type(states_args, knowledge_type, num=20, goldendb_config={}, brand_prefix=""):
    decoded_password = base64.b64decode(goldendb_config["password"]).decode('utf-8')
    conn = pymysql.connect(
        host=goldendb_config["host"],
        port=goldendb_config["port"],
        user=goldendb_config["user"],
        passwd=decoded_password,
        db=goldendb_config["database"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )

    sql = f"""select 
        id as doc_id,
        name as doc_name, 
        file_asset as meta_data
    from documents 
    where knowledge_base_id = '{states_args["knowledge_base_id"]}'
"""
    result = []
    last_scene = ''
    try:
        with conn.cursor() as cursor:
            sql, params = sql_condition(sql, states_args)
            if knowledge_type:
                sql += f""" AND JSON_EXTRACT(file_asset, '$."\labels"."\知识类型"') = %s"""
                params.append(knowledge_type)
            sql += f"""ORDER BY RAND() limit {num};"""
            cursor.execute(sql, params)
            result = cursor.fetchall()

    except pymysql.MySQLError as e:
        print(e)

    finally:
        # 关闭连接
        conn.close()

    return result


def list_knowledge_by_category(states_args, category: str, limit: int = 20, brand_prefix: str="", goldendb_config: dict={}):
    if category not in ["制度", "行业", "案例", "产品", "流程"]:
        return "注意：目前支持的支持类型为：[制度，行业， 案例， 产品， 流程]"
    knowledge_list = list_by_knowledge_type(states_args, category, num=limit, brand_prefix=brand_prefix,goldendb_config=goldendb_config)
    articles = {"success": True, "items": knowledge_list}
    return articles




