from datetime import datetime, timedelta

import pymysql
from loguru import logger

from error_tracker import add_error
from utils import log_execution_time

__all__ = [
    "get_sys_conf",
    "insert_sys_conf",
    "delete_sys_conf",
    "get_chat_id",
    "get_chat_history",
    "insert_chat_history",
    "delete_chat_history",
    "get_user_department",
    "get_query_list"
]


def create_chat_history(conn):
    # drop_sql = """DROP TABLE IF EXISTS `index_qa_talk_history`"""
    create_sql = """CREATE TABLE IF NOT EXISTS `index_qa_talk_history` (
            `id` INT AUTO_INCREMENT PRIMARY KEY,
            `start_time` TIMESTAMP,
            `channel` varchar(20),
            `chat_label` varchar(20),
            `session_id` varchar(100),
            `user_id` varchar(20),
            `llm_part_name` varchar(20),
            `content` TEXT,
            `last_ans` TEXT,
            `remark1` TEXT,
            `remark2` TEXT,
            `end_time` TIMESTAMP
        ) COLLATE='utf8mb4_general_ci' ENGINE=InnoDB;
        """

    # drop_sql_bi = """DROP TABLE IF EXISTS `index_qa_bi_token_info`"""
    create_sql_bi = """CREATE TABLE IF NOT EXISTS  `index_qa_bi_token_info` (
    `create_time` TIMESTAMP,
    `uid` varchar(50),
    `work_id` varchar(50),
    `token` varchar(2000)
    ) COLLATE='utf8mb4_general_ci' ENGINE=InnoDB;
    """
    # drop_sql_conf = """DROP TABLE IF EXISTS `index_qa_system_config`"""
    create_sql_conf = """CREATE TABLE IF NOT EXISTS  `index_qa_system_config` (
        `create_time` TIMESTAMP,
        `config_id` varchar(50),
        `config_name` varchar(200),
        `value` varchar(500),
        `remark1` varchar(200),
        `remark2` varchar(200)
        ) COLLATE='utf8mb4_general_ci' ENGINE=InnoDB;
        """
    # 创建连接
    try:
        with conn.cursor() as cursor:
            # cursor.execute(drop_sql)
            cursor.execute(create_sql)
            # cursor.execute(drop_sql_bi)
            cursor.execute(create_sql_bi)
            # cursor.execute(drop_sql_conf)
            cursor.execute(create_sql_conf)
        conn.commit()
        logger.info(f"Mysql 建表成功")
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: create_chat_history: {e}")


@log_execution_time
def get_sys_conf(conn, config_id):
    select_sql = """
        SELECT 
        `create_time`,
        `config_id`,
        `config_name`,
        `value`,
        `remark1`,
        `remark2`
        FROM `index_qa_system_config` 
        WHERE `config_id` = %s
        ORDER BY `create_time` DESC
        LIMIT 1
        """
    result = None
    try:
        with conn.cursor() as cursor:
            cursor.execute(select_sql, config_id)
            result = cursor.fetchone()
        conn.commit()
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: get_sys_conf: {e}")
    return result


@log_execution_time
def insert_sys_conf(conn, chat_id, emp_id, config_id, config_name, value, remark1, remark2):
    insert_sql = """
    INSERT INTO `index_qa_system_config` (`create_time`, `config_id`,`config_name`,`value`,`remark1`,`remark2`)  
    VALUES (%s, %s, %s, %s, %s, %s);
    """
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        with conn.cursor() as cursor:
            cursor.execute(insert_sql, (current_time, config_id, config_name, value, remark1, remark2))
            conn.commit()
        logger.info(f"chat_id:{chat_id} 登录人员:{emp_id} - 系统配置插入完成[{config_name}]:'{value}'")
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: 系统配置插入失败: {e}")


@log_execution_time
def delete_sys_conf(conn, chat_id, emp_id, config_id):
    delete_sql = """
    DELETE FROM `index_qa_system_config` 
    WHERE config_id = %s;
    """
    try:
        with conn.cursor() as cursor:
            cursor.execute(delete_sql, config_id)
            conn.commit()
        logger.info(f"chat_id:{chat_id} 登录人员:{emp_id} - 系统配置删除完成[{config_id}]")
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: 系统配置删除失败: {e}")


@log_execution_time
def get_chat_id(conn, chat_label, chat_id):
    select_sql = """
        SELECT `session_id` 
        FROM `index_qa_talk_history` 
        WHERE `chat_label` = %s
        AND `session_id` = %s
        LIMIT 1
        """
    result = None
    try:
        with conn.cursor() as cursor:
            cursor.execute(select_sql, (chat_label, chat_id))
            result = cursor.fetchone()
        conn.commit()
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: get_chat_id: {e}")
    return result


@log_execution_time
def get_user_department(conn, chat_id):
    select_sql = """
        SELECT `department` 
        FROM `cus_user` 
        WHERE `user_code` = %s
        ORDER BY `create_time` DESC
        LIMIT 1
        """
    result = None
    try:
        with conn.cursor() as cursor:
            cursor.execute(select_sql, chat_id)
            result = cursor.fetchone()
        conn.commit()
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: get_user_department: {e}")
    return result


@log_execution_time
def get_chat_history(conn, llm_part_name, chat_label, session_id, user_id):
    select_sql = """
    SELECT *
    FROM `index_qa_talk_history` 
    WHERE `chat_label` = %s
    AND `session_id` = %s
    AND `user_id` = %s
    AND `llm_part_name` = %s
    AND `end_time` < %s
    ORDER BY `end_time` DESC
    LIMIT 1
    """
    results = {}
    res_name = ['id', 'start_time', 'channel', 'chat_label', 'session_id', 'user_id', 'llm_part_name', 'content',
                'last_ans', 'remark1', 'remark2', 'end_time', 'order_id', 'token_usage', 'token_usage_signal']
    # 获取当前时间
    # 创建连接
    try:
        with conn.cursor() as cursor:
            for item in llm_part_name:
                cursor.execute(select_sql,
                               (chat_label, session_id, user_id, item, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
                result = cursor.fetchone()
                if result:
                    result_dict = dict(zip(res_name, result))
                    result_json = {item: result_dict}
                else:
                    result_json = {item: {}}
                results = {**results, **result_json}
        conn.commit()
        logger.info(f"Mysql 会话历史查询成功")
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: get_chat_history: {e}")
    return results


@log_execution_time
def insert_chat_history(conn, start_time, channel, chat_label, session_id, user_id, llm_part_name, content, last_json,
                        end_time, order_id, usage_token, usage_token_curr):
    insert_sql = """
    INSERT INTO `index_qa_talk_history` (`start_time`,`channel`,`chat_label`,`session_id`,`user_id`,`llm_part_name`,`content`,`last_ans`,`remark1`,`remark2`,`end_time`,`order_id`,`token_usage`,`token_usage_curr`)  
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
    """
    try:
        with conn.cursor() as cursor:
            for item, content_item, order_id_item, usage_token_item, usage_token_curr_item in zip(llm_part_name, content, order_id, usage_token, usage_token_curr):
                if content_item:
                    cursor.execute(insert_sql, (
                        start_time, channel, chat_label, session_id, user_id, item, content_item, last_json, '', '',
                        end_time, order_id_item, usage_token_item, usage_token_curr_item))
                    conn.commit()
                else:
                    cursor.execute(insert_sql, (
                        start_time, channel, chat_label, session_id, user_id, item, '', '', '', '', end_time, 1, 0, 0))
                    conn.commit()

        logger.info(f"chat_id:{session_id} 登录人员:{user_id} - 历史插入完成")
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: insert_chat_history: {e}")


@log_execution_time
def delete_chat_history(conn, user_id):
    now_time = datetime.now()
    before_15_days = now_time - timedelta(days=15)
    before_15_days = before_15_days.strftime('%Y-%m-%d %H:%M:%S')
    del_sql = """
    DELETE FROM `index_qa_talk_history` WHERE `end_time` < %s;
    """
    try:
        with conn.cursor() as cursor:
            del_num = cursor.execute(del_sql, before_15_days)
            conn.commit()
        logger.info(f"登录人员:{user_id} - {before_15_days}前历史自动删除完成，涉及{del_num}条")
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: del_chat_history: {e}")

@log_execution_time
def get_query_list(conn, department,limit):
    select_sql = """
        SELECT `query` 
        FROM `index_qa_recommend_query` 
        WHERE `department` = %s
        ORDER BY `id` ASC
        LIMIT 
        """
    select_sql=f"{select_sql} {limit}"
    result = None
    try:
        with conn.cursor() as cursor:
            cursor.execute(select_sql,department)
            result = cursor.fetchall()
            conn.commit()
    except pymysql.MySQLError as e:
        add_error(e)
        logger.warning(f"Mysql Error: index_qa_recommend_query: {e}")
    return result