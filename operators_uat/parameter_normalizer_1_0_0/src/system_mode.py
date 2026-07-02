import json

import pymysql
from loguru import logger

from conf.all_params import db_config
from error_tracker import add_error
from src.mysql_conn import get_sys_conf, insert_sys_conf, delete_sys_conf


def system_mode1(chat_label, chat_id, emp_id):
    conn = pymysql.connect(**db_config)
    logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - 创建mysql连接")
    try:
        with conn.cursor() as cursor:
            # 删除历史token
            delete_history = """
                        DELETE FROM `index_qa_bi_token_info` 
                        """
            del_res = cursor.execute(delete_history)
            conn.commit()
            logger.info(f'BI token历史清除成功，{del_res}条')
            yield json.dumps({"text": "BI token历史清除成功"}, ensure_ascii=False) + "\n\n"
    except Exception as e:
        add_error(e)
        logger.warning(f'BI token历史清除失败,{e}')
        yield json.dumps({"text": "BI token历史清除失败"}, ensure_ascii=False) + "\n\n"
    finally:
        yield json.dumps({"text": "[DONE]"}, ensure_ascii=False) + "\n\n"
        conn.close()
        logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - mysql连接关闭")


def system_mode2(chat_label, chat_id, emp_id):
    config_id = 'bi_001'
    config_name = 'is_web_bi_show'
    conn = pymysql.connect(**db_config)
    logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - 创建mysql连接")
    try:
        res_now = get_sys_conf(conn, config_id)
        if res_now:
            delete_sys_conf(conn, chat_id, emp_id, config_id)
            res_value = res_now[3]
            if res_value == '1':
                insert_sys_conf(conn, chat_id, emp_id, config_id, config_name, '0', '', '')
                yield json.dumps({"text": "关闭BI链接展示-成功\n"}, ensure_ascii=False) + "\n\n"
            else:
                insert_sys_conf(conn, chat_id, emp_id, config_id, config_name, '1', '', '')
                yield json.dumps({"text": "开启BI链接展示-成功\n"}, ensure_ascii=False) + "\n\n"
        else:
            insert_sys_conf(conn, chat_id, emp_id, config_id, config_name, '0', '', '')
            yield json.dumps({"text": "关闭BI链接展示-成功\n"}, ensure_ascii=False) + "\n\n"
    except Exception as e:
        add_error(e)
        logger.warning(f'调整BI链接展示-失败-{e}')
    finally:
        res_fin = get_sys_conf(conn, config_id)
        if res_fin:
            res_value = res_fin[3]
            if res_value == '1':
                yield json.dumps({"text": "当前BI链接展示-打开"}, ensure_ascii=False) + "\n\n"
            elif res_value == '0':
                yield json.dumps({"text": "当前BI链接展示-关闭"}, ensure_ascii=False) + "\n\n"
            else:
                yield json.dumps({"text": "当前BI链接展示-异常"}, ensure_ascii=False) + "\n\n"
                logger.warning(f'BI链接展示-异常')
        else:
            yield json.dumps({"text": "当前BI链接展示-异常"}, ensure_ascii=False) + "\n\n"
            logger.warning(f'BI链接展示-异常')
        yield json.dumps({"text": "[DONE]"}, ensure_ascii=False) + "\n\n"
        # 关闭数据库连接
        conn.close()
        logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - mysql连接关闭")


def change_bi_status(conn, chat_id, emp_id, config_id, config_name, status_value: str):
    scene_mapping = {
        "is_web_bi_show_ncma": "管会场景",
        "is_web_bi_show_ty": "同业场景",
        "is_web_bi_show_cwfx": "行业场景",
        "is_web_bi_show_cwfxkq": "客群场景",
    }
    status_mapping = {"1": "打开", "0": "关闭"}
    scene_name = scene_mapping.get(config_name, "")
    status = status_mapping.get(status_value, "") if status_value else ""
    try:
        res_now = get_sys_conf(conn, config_id)
        if res_now:
            res_value = res_now[3]
            if status_value:
                if res_value != status_value:
                    delete_sys_conf(conn, chat_id, emp_id, config_id)
                    insert_sys_conf(conn, chat_id, emp_id, config_id, config_name, status_value, '', '')
        else:
            insert_sys_conf(conn, chat_id, emp_id, config_id, config_name, status_value, '', '')
        yield json.dumps({"text": f"{scene_name}{status}BI链接展示-成功\n"}, ensure_ascii=False) + "\n\n"
    except Exception as e:
        add_error(e)
        logger.warning(f'调整BI链接展示-失败-{e}')
    finally:
        res_fin = get_sys_conf(conn, config_id)
        if res_fin:
            res_value = res_fin[3]
            status = status_mapping.get(res_value)
            if status:
                yield json.dumps({"text": f"当前{scene_name}BI链接展示-{status}"}, ensure_ascii=False) + "\n\n"
            else:
                yield json.dumps({"text": "当前BI链接展示-异常"}, ensure_ascii=False) + "\n\n"
                logger.warning(f'BI链接展示-异常')
        else:
            yield json.dumps({"text": "当前BI链接展示-异常"}, ensure_ascii=False) + "\n\n"
            logger.warning(f'BI链接展示-异常')


def system_mode3(query, chat_label, chat_id, emp_id):
    conn = pymysql.connect(**db_config)
    logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - 创建mysql连接")
    if "OPEN" in query:
        status_value = "1"
    elif "CLOSE" in query:
        status_value = "0"
    else:
        status_value = ""
    if "管会BI" in query:
        config_id = 'bi_002'
        config_name = 'is_web_bi_show_ncma'
        yield from change_bi_status(conn, chat_id, emp_id, config_id, config_name, status_value)
    if "同业BI" in query:
        config_id = 'bi_003'
        config_name = 'is_web_bi_show_ty'
        yield from change_bi_status(conn, chat_id, emp_id, config_id, config_name, status_value)
    if "行业BI" in query:
        config_id = 'bi_004'
        config_name = 'is_web_bi_show_cwfx'
        yield from change_bi_status(conn, chat_id, emp_id, config_id, config_name, status_value)
    if "客群BI" in query:
        config_id = 'bi_005'
        config_name = 'is_web_bi_show_cwfxkq'
        yield from change_bi_status(conn, chat_id, emp_id, config_id, config_name, status_value)
    yield json.dumps({"text": "[DONE]"}, ensure_ascii=False) + "\n\n"
    # 关闭数据库连接
    conn.close()
    logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - mysql连接关闭")

def parse_and_extract_fields(query):
    try:
        # 检查查询字符串是否包含有效范围
        start = query.find('[')
        end = query.find(']')
        if start == -1 or end == -1 or start >= end:
            return "缺少必要字段，请检查输入"

        content = query[start + 1:end]
        result = [item.strip() for item in content.split(',')]

        if result[0] == '3':
            # 检查字段数量是否足够
            if len(result) < 5:
                return "缺少必要字段，请检查输入"

            if len(result) == 5:
                # 提取字段
                query_id = result[1]
                new_query = result[2]
                dept = result[3]
                sense = result[4]

                return query_id, new_query, dept, sense

            if len(result) > 5:
                query_id = result[1]
                new_query = '，'.join(result[2:-2])
                dept = result[-2]
                sense = result[-1]

                return query_id, new_query, dept, sense

        if result[0] == '4':
            return 'query data'

    except Exception as e:
        add_error(e)
        return "缺少必要字段，请检查输入"

def system_mode4(query, chat_label, chat_id, emp_id):
    conn = pymysql.connect(**db_config)
    logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - 创建mysql连接")
    parse_result = parse_and_extract_fields(query)
    if isinstance(parse_result, str):
        if parse_result == 'query data':
            try:
                with conn.cursor() as cursor:
                    # 查询数据
                    query_sql = """SELECT * FROM index_qa_recommend_query;"""
                    cursor.execute(query_sql)
                    recommend_query = cursor.fetchall()
                    logger.info(f'查询数据成功')
                    yield json.dumps({"text": f"数据查询成功:{recommend_query}"}, ensure_ascii=False) + "\n\n"
            except Exception as e:
                add_error(e)
                logger.warning(f'数据查询失败,{e}')
                yield json.dumps({"text": "数据查询失败"}, ensure_ascii=False) + "\n\n"
            finally:
                yield json.dumps({"text": "[DONE]"}, ensure_ascii=False) + "\n\n"
                conn.close()
                logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - mysql连接关闭")
        else:
            yield json.dumps({"text": "缺少必要字段，请检查输入"}, ensure_ascii=False) + "\n\n"
    else:
        query_id, new_query, dept, sense = parse_result
        try:
            with conn.cursor() as cursor:
                # 查询数据
                query_sql = """SELECT query FROM index_qa_recommend_query WHERE id = %s;"""
                cursor.execute(query_sql, (query_id,))
                origin_query = cursor.fetchone()[0]

                # 更新数据
                update_sql = """
                    UPDATE `index_qa_recommend_query` 
                    SET query = %s, 
                        department = %s, 
                        query_sense = %s 
                    WHERE id = %s;
                """
                cursor.execute(update_sql, (new_query, dept, sense, query_id))
                conn.commit()
                logger.info(f'更新成功，原始数据:{origin_query}, 更新后数据:{new_query}')
                yield json.dumps({"text": f"数据更新成功, 原始数据:{origin_query}, 更新后数据:{new_query}"}, ensure_ascii=False) + "\n\n"
        except Exception as e:
            add_error(e)
            logger.warning(f'数据更新失败,{e}')
            yield json.dumps({"text": "数据更新失败"}, ensure_ascii=False) + "\n\n"
        finally:
            yield json.dumps({"text": "[DONE]"}, ensure_ascii=False) + "\n\n"
            conn.close()
            logger.info(f"chat_label:{chat_label} chat_id:{chat_id} 登录人员:{emp_id} - mysql连接关闭")


def system_mode(query, chat_label, chat_id, emp_id):
    system_mode_list = """
    请选择,可选系统配置:
    
    system mode1 : 清除BI TOKEN，输入样例：'system mode1' 
    system mode2 : BI展示链接开关，输入样例：'system mode2' 
    system mode3 : 单场景BI展示链接开关，包含管会、同业、行业、客群，输入样例：'system mode3 管会BI OPEN'
    system mode4 : 查询、修改建议问题，查询输入样例：'system mode4 [4]'；修改输入样例：'system mode4 [3, 1, 2023年12月总资产报酬率行业均值排名前6，以及销售毛利率行业均值排名前5，分别是哪些行业？, 总行, cwfx_index]'。数据说明：[]中的数据以英文逗号分隔，依次为:3是修改模式, 1是数据id, 修改后的query, 部门, 场景。
    """

    yield json.dumps({"text": system_mode_list}, ensure_ascii=False) + "\n\n"
    if query == 'system mode':
        yield json.dumps({"text": "[DONE]"}, ensure_ascii=False) + "\n\n"
    elif query == 'system mode1':
        for i in system_mode1(chat_label, chat_id, emp_id):
            yield i
    elif query == 'system mode2':
        for i in system_mode2(chat_label, chat_id, emp_id):
            yield i
    elif query.startswith('system mode3'):
        for i in system_mode3(query, chat_label, chat_id, emp_id):
            yield i
    elif query.startswith('system mode4'):
        for i in system_mode4(query, chat_label, chat_id, emp_id):
            yield i
    else:
        yield json.dumps({"text": "暂无该配置，请重新选择"}, ensure_ascii=False) + "\n\n"
        yield json.dumps({"text": "[DONE]"}, ensure_ascii=False) + "\n\n"


if __name__ == '__main__':
    query = "system mode4 管会BI CLOSE"
    chat_label = 'tj_ty_index'
    chat_id = 'test723453587'
    emp_id = '12040308'
    res = system_mode4(query, chat_label, chat_id, emp_id)
    for j in res:
        print(j)
