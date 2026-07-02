import sqlite3

import pandas as pd
from loguru import logger

DELETE_INDEX_ALTER_TEMPLATE = "DROP TABLE IF EXISTS index_qa_index_alter_{sense_name};"
DELETE_ORG_TEMPLATE = "DROP TABLE IF EXISTS index_qa_org_{sense_name};"
DELETE_INDEX_KNOWLEDGE = "DROP TABLE IF EXISTS index_qa_knowledge;"

CREATE_INDEX_ALTER_TEMPLATE = """
CREATE TABLE IF NOT EXISTS index_qa_index_alter_{sense_name} (
    type TEXT NOT NULL,
    id CHAR(50) PRIMARY KEY UNIQUE,
    name TEXT NOT NULL,
    class TEXT NOT NULL,
    name_alter TEXT NOT NULL,
    lev_num TEXT NOT NULL
);
"""

CREATE_ORG_TEMPLATE = """
CREATE TABLE IF NOT EXISTS  index_qa_org_{sense_name} (
    type TEXT NOT NULL,
    id CHAR(50) PRIMARY KEY UNIQUE,
    name TEXT NOT NULL,
    name_alter TEXT NOT NULL,
    org_info TEXT NOT NULL,
    org_lev CHAR(50) NOT NULL
);
"""

CREATE_INDEX_KNOWLEDGE = """
CREATE TABLE IF NOT EXISTS index_qa_knowledge (
    statis_dt CHAR(10) NOT NULL,
    knowledge_type CHAR(10) NOT NULL,
    doc_id CHAR(50) NOT NULL,
    doc_name CHAR(100) NOT NULL,
    is_valid CHAR(5) NOT NULL,
    label_1_name CHAR(50) NOT NULL,
    label_1_id CHAR(50) NOT NULL,
    label_2_name CHAR(50) ,
    label_2_id CHAR(50) ,
    label_3_name CHAR(50) ,
    label_3_id CHAR(50) ,
    label_4_name CHAR(50) ,
    label_4_id CHAR(50) ,
    knowledge_id CHAR(100) NOT NULL,
    knowledge_content TEXT NOT NULL,
    knowledge_sup TEXT ,
    knowledge_scope TEXT ,
    search_method CHAR(50) ,
    data_source CHAR(50) ,
    dep_name CHAR(50) ,
    backup_field1 TEXT ,
    backup_field2 TEXT ,
    backup_field3 TEXT ,
    backup_field4 TEXT ,
    backup_field5 TEXT 
);
"""


def insert_alter(sense_name, cursor, conn):
    # 管会默认值
    alter_data = pd.read_excel(f'data/sqlite_data/index_qa_index_alter_{sense_name}.xlsx', dtype=str)
    # 默认值库格式化
    item_list_alter = []
    for i, row in alter_data.iterrows():
        cur_info = {
            'id': row['编号'],
            'type': 'item_alter',
            'class': row['类别'],
            'name_alter': row['默认词'],
            'name': row['同义词'],
            'lev_num': row['优先级'],
        }
        item_list_alter.append(cur_info)
    cursor.execute(f"DELETE FROM  index_qa_index_alter_{sense_name}")
    for data in item_list_alter:
        cursor.execute(
            f"INSERT INTO index_qa_index_alter_{sense_name}(type, id,name, class,name_alter,lev_num) VALUES(:type,:id,:name,:class,:name_alter,:lev_num)",
            data)
    # 提交事务
    conn.commit()


def insert_org(sense_name, cursor, conn):
    # 管会默认值
    org_data = pd.read_excel(f'data/sqlite_data/index_qa_org_{sense_name}.xlsx', dtype=str)
    # 机构库格式化
    item_list_org = []
    for i, row in org_data.iterrows():
        cur_info = {
            'type': 'item_org',
            'id': row['机构号'],
            'name': row['机构名称'],
            'name_alter': row['机构别称'],
            'org_info': row['机构信息'],
            'org_lev': row['机构层级'],
        }
        item_list_org.append(cur_info)
    # 插入数据到已有的数据表中
    cursor.execute(f"DELETE FROM  index_qa_org_{sense_name}")
    for data in item_list_org:
        cursor.execute(
            f"REPLACE INTO index_qa_org_{sense_name}(type, id,name, name_alter,org_info,org_lev) VALUES(:type,:id,:name,:name_alter,:org_info,:org_lev)",
            data)
    # 提交事务
    conn.commit()


def insert_knowledge(conn):
    knowledge_data = pd.read_excel(io='data/向量数据库加载内容0722.xlsx', dtype=str)
    new_column = ['statis_dt','knowledge_type','doc_id','doc_name','is_valid','label_1_name','label_1_id','label_2_name','label_2_id','label_3_name','label_3_id','label_4_name','label_4_id','knowledge_id','knowledge_content','knowledge_sup','knowledge_scope','search_method','data_source','dep_name','backup_field1','backup_field2','backup_field3','backup_field4','backup_field5']
    knowledge_data.columns = new_column
    knowledge_data.to_sql('index_qa_knowledge', conn, if_exists='append', index=False)
    conn.commit()


def create_sqlite_db(conn):
    # conn = sqlite3.connect('data/index_qa_database.db')
    # 创建一个游标对象
    c = conn.cursor()
    try:
        # 删表
        c.execute(DELETE_INDEX_ALTER_TEMPLATE.format(sense_name='all'))
        c.execute(DELETE_INDEX_ALTER_TEMPLATE.format(sense_name='ncma_index'))
        c.execute(DELETE_ORG_TEMPLATE.format(sense_name='ncma_index'))
        c.execute(DELETE_ORG_TEMPLATE.format(sense_name='tj_ty_index'))
        c.execute(DELETE_ORG_TEMPLATE.format(sense_name='jg_index'))
        c.execute(DELETE_INDEX_KNOWLEDGE)
        # 建表
        # 创建全局同义词表
        c.execute(CREATE_INDEX_ALTER_TEMPLATE.format(sense_name='all'))
        # 创建管会同义表
        c.execute(CREATE_INDEX_ALTER_TEMPLATE.format(sense_name='ncma_index'))
        # 创建管会机构表
        c.execute(CREATE_ORG_TEMPLATE.format(sense_name='ncma_index'))
        # 同业机构库
        c.execute(CREATE_ORG_TEMPLATE.format(sense_name='tj_ty_index'))
        # 监管机构库
        c.execute(CREATE_ORG_TEMPLATE.format(sense_name='jg_index'))

        c.execute(CREATE_INDEX_KNOWLEDGE)
        logger.info(f"CREATE SQLITE TABLE SUCCESS")
    except Exception as e:
        logger.warning(f"CREATE SQLITE TABLE ERROR: {e}")
    finally:
        # 关闭数据库连接
        c.close()
        # conn.close()


def insert_sqlite_db(conn):
    cursor = conn.cursor()
    try:
        insert_alter(sense_name='all', cursor=cursor, conn=conn)
        insert_alter(sense_name='ncma_index', cursor=cursor, conn=conn)
        insert_org(sense_name='ncma_index', cursor=cursor, conn=conn)
        insert_org(sense_name='tj_ty_index', cursor=cursor, conn=conn)
        insert_org(sense_name='jg_index', cursor=cursor, conn=conn)
        insert_knowledge(conn=conn)
        logger.info(f"INSERT SQLITE TABLE SUCCESS")
    except Exception as e:
        logger.warning(f"INSERT SQLITE TABLE ERROR: {e}")
    finally:
        # 关闭数据库连接
        cursor.close()


def init_sqlite_db():
    conn = sqlite3.connect('data/index_qa_database.db')
    try:
        # 建表
        create_sqlite_db(conn)
        # 插数
        insert_sqlite_db(conn)
    finally:
        conn.close()
    logger.info(f"SQLITE 初始化完成")
