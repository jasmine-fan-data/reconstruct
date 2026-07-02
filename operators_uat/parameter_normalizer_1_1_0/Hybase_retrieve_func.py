import datetime as dt
import json
import random
# import sqlite3
import jieba
import requests
from bs4 import BeautifulSoup
import uuid
from conf.all_params import *
from error_tracker import add_error
from log import logger, trace_log
from utils.model_util import EsfRequests
import base64
import json
import numpy as np
from Cryptodome.Cipher import AES
from Cryptodome.Util.Padding import unpad
from hybaseapi.TRSConnection import TRSConnection
from hybaseapi.ConnectParams import ConnectParams
from hybaseapi.SearchParams import SearchParams
from utils import log_execution_time
from utils.decrypt_license import decrypt_license

__all__ = [
    'embedding_module',
    'retrieve_index',
    'Hybase_retrieve',
    'bge_rerank',
    'retrieve_index_all',
    'retrieve_faq',
    'retrieve_org'
]


# 默认阈值配置
DEFAULT_RETRIEVE_SCORE = 0.80
DEFAULT_RERANK_THRESHOLD = 0.5
DEFAULT_RERANK_NUM = 3
DEFAULT_RETRIEVE_NUM = 10
DEFAULT_RETRIEVE_SCORE_PARAM_ID = 0



@trace_log
def embedding_module(query, emp_id, embedding_service: dict = None):
    """
    向量化模块

    参数:
        query: 查询文本
        emp_id: 员工ID
        embedding_service: embedding服务配置 (可选)
            {
                "ModelSDKUrl": "xxx",
                "SourceSysId": "xxx",
                "ConsumerId": "xxx",
                "ServiceAdr": "xxx",
                "ServiceAction": "xxx",
                "ApiName": "xxx"
            }
    """
    embeddings_str = ""
    try:
        # 构建model_connection配置
        if embedding_service:
            model_connection = {"embedding_service": embedding_service}
        else:
            model_connection = {
                "embedding_service": {
                    "ModelSDKUrl": call_esf_url,
                    "SourceSysId": esf_source_sys_id,
                    "ConsumerId": esf_consumer_sys_id,
                    "ServiceAdr": call_esf_url,
                    "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
                    "ApiName": emb_api_name,
                }
            }

        # 构建OpenAI格式请求体
        emb_body = {"input": [query]}

        # 调用EsfRequests
        esf_requests = EsfRequests(model_connection)
        result = esf_requests.post(body=json.dumps(emb_body))

        # 解析返回结果
        if result and "data" in result and len(result["data"]) > 0:
            embedding = result["data"][0].get("embedding", [])
            if embedding:
                result_embedding = np.array(embedding, dtype=np.float32)
                embeddings_str = ",".join([str(n) for n in result_embedding])
                logger.info("embedding插件调用返回正常")
            else:
                logger.info("embedding插件调用返回为空")
        else:
            logger.info("embedding插件返回异常")

    except Exception as e:
        add_error(e)
        logger.exception(f'embedding插件调用异常: {e}')

    return embeddings_str


@trace_log
def Hybase_retrieve(emp_id, query, filter_expr, vector_store: dict = None,
                    embedding_service: dict = None, index_config: list = None):
    """
    海贝向量数据库检索

    参数:
        emp_id: 员工ID
        query: 查询文本
        filter_expr: 过滤表达式
        retrieve_num: 检索数量
        vector_store: 向量库配置 (可选)
            {
                "TRS_DATABASE_HOSTS": "xxx",
                "TRS_DATABASE_DB": "xxx",
                "TRS_DATABASE_LICENSE": "xxx"
            }
        embedding_service: embedding服务配置 (可选)
        retrieve_score: 检索分数阈值 (可选)
        index_config: 索引配置 (可选)
            [{"index_name": "xxx", "retrieve_num": 10}]
    """
    # 使用传入配置或默认配置
    if vector_store:
        db_hosts = vector_store.get("TRS_DATABASE_HOSTS", hybase_url)
        db_name = vector_store.get("TRS_DATABASE_DB", hybase_db)
        license_str = vector_store.get("TRS_DATABASE_LICENSE", "")
        if license_str:
            credentials = decrypt_license(license_str)
            db_user = credentials.get("hybaseUsername", hybase_user)
            db_pwd = credentials.get("hybasePasswd", hybase_pwd)
        else:
            db_user = hybase_user
            db_pwd = hybase_pwd
    else:
        db_hosts = hybase_url
        db_name = hybase_db
        db_user = hybase_user
        db_pwd = hybase_pwd

    # 从 index_config 获取索引名和召回数量
    # 如果获取步到召回数量，就按照不限制
    if index_config and len(index_config) > 0:
        db_table = index_config[0].get("index_name")
        logger.info(f"db_table:{db_table}")
        index_name = f"{db_name}.{db_table}"
        retrieve_num = index_config[0].get("top_k")
    else:
        raise ValueError("输入的indexconfig数据格式有误")

    ret_val = {}
    param = SearchParams()
    param.setSortMethod("-RELEVANCE")
    param.setProperty("search.booleanfilter.query", filter_expr)
    param.setProperty("search.read.strong.consistency", "false")
    param.setProperty("search.vector.candidates", str(100))

    embeddings_str = embedding_module(query, emp_id, embedding_service)
    if embeddings_str:
        parts = [v.strip() for v in embeddings_str.split(',')]
        if len(parts) != 1024:
            logger.info("query向量化结果不为1024维向量")
            return ret_val
        retrieve_query = "feature:\"" + embeddings_str + "\""
        logger.info("向量化成功")
        try:
            conn = TRSConnection(db_hosts, db_user, db_pwd, ConnectParams())
            logger.info("连接Hybase成功")
        except Exception as e:
            add_error(e)
            ret_val = {}
            logger.info(f"海贝数据库获取链接失败{e}")
        try:
            logger.info("开始海贝召回")
            logger.info(f"当前召回数{retrieve_num}")
            logger.info(f"查询向量表{index_name}")
            logger.info(f"过滤表达式{filter_expr}")

            result_set = conn.executeSelect(index_name, retrieve_query, 0, retrieve_num, param)
            
            if result_set.size() > 0:
                result_list = []
                i = 0
                while i < result_set.size():
                    result_set.moveNext()
                    re = result_set.get()
                    result_dict = {}
                    result_dict['knowledge_content'] = re.getString("text")
                    result_dict["relevance"] = re.getRelevance()
                    result_dict["metadata"] = re.getString("extra")
                    result_list.append(result_dict)
                    i += 1
                ret_val = {ret.get('knowledge_content', ''): [ret.get('relevance', 0.001), ret] for ret in result_list}
                logger.info(f'查询向量数据库成功')
            else:
                logger.info('海贝数据库检索结果为空')
                ret_val = {}
            conn.close()
        except Exception as e:
            add_error(e)
            ret_val = {}
            logger.info(f"海贝数据库查询失败{e}")
    else:
        logger.info('向量化结果为空')
        return ret_val

    return ret_val




@trace_log
def Hybase_text_retrieve(
    emp_id, 
    query, 
    vector_store: dict = None,
    index_config: list = None
    ):
    """
    海贝向量数据库检索

    参数:
        emp_id: 员工ID
        vector_store: 向量库配置 (可选)
            {
                "TRS_DATABASE_HOSTS": "xxx",
                "TRS_DATABASE_DB": "xxx",
                "TRS_DATABASE_LICENSE": "xxx"
            }
        embedding_service: embedding服务配置 (可选)
        index_config: 索引配置 (可选)
            [{"index_name": "xxx", "retrieve_num": 10}]
    """
    # 使用传入配置或默认配置
    if vector_store:
        db_hosts = vector_store.get("TRS_DATABASE_HOSTS", hybase_url)
        db_name = vector_store.get("TRS_DATABASE_DB", hybase_db)
        license_str = vector_store.get("TRS_DATABASE_LICENSE", "")
        if license_str:
            credentials = decrypt_license(license_str)
            db_user = credentials.get("hybaseUsername", hybase_user)
            db_pwd = credentials.get("hybasePasswd", hybase_pwd)
        else:
            db_user = hybase_user
            db_pwd = hybase_pwd
    else:
        db_hosts = hybase_url
        db_name = hybase_db
        db_user = hybase_user
        db_pwd = hybase_pwd

    # 从 index_config 获取索引名和召回数量
    # 如果获取步到召回数量，就按照不限制
    if index_config and len(index_config) > 0:
        db_table = index_config[0].get("index_name") #由于表不同，需要单独配置索引，默认配在第二个
        logger.info(f"db_table:{db_table}")
        index_name = f"{db_name}.{db_table}"
        retrieve_num = 10000 #默认配10000，防止召回量不足
    else:
        raise ValueError("输入的indexconfig数据格式有误")

    ret_val = {}
    param = SearchParams()
    param.setSortMethod("-RELEVANCE")
    param.setProperty("search.read.strong.consistency", "false")
    param.setProperty("search.vector.candidates", str(100))

    try:
        conn = TRSConnection(db_hosts, db_user, db_pwd, ConnectParams())
        logger.info("连接Hybase成功")
    except Exception as e:
        add_error(e)
        ret_val = {}
        logger.info(f"海贝数据库获取链接失败{e}")
    try:
        result_set = conn.executeSelect(index_name, query, 0, retrieve_num, param)
        if result_set.size() > 0:
            result_list = []
            i = 0
            while i < result_set.size():
                result_set.moveNext()
                re = result_set.get()
                result_dict = {}
                result_dict['knowledge_content'] = re.getString("text")
                result_dict["relevance"] = re.getRelevance()
                result_dict["metadata"] = re.getString("extra")
                result_list.append(result_dict)
                i += 1
            ret_val = {ret.get('knowledge_content', ''): [ret.get('relevance', 0.001), ret] for ret in result_list}
            logger.info(f'查询向量数据库成功')
        else:
            logger.info('海贝数据库检索结果为空')
            ret_val = {}
        conn.close()
    except Exception as e:
        add_error(e)
        ret_val = {}
        logger.info(f"海贝数据库查询失败{e}")

    return ret_val


def bge_rerank(emp_id, query, emb_ret, rerank_num, embedding_service: dict = None, rerank_threshold: float = None):
    """
    BGE重排序

    参数:
        emp_id: 员工ID
        query: 查询文本
        emb_ret: embedding检索结果
        rerank_num: 重排序返回数量
        embedding_service: embedding服务配置 (可选)
        rerank_threshold: 重排序阈值 (可选)
    """
    # 使用传入配置或默认配置
    source_sys_id = embedding_service.get("SourceSysId", esf_source_sys_id) if embedding_service else esf_source_sys_id
    consumer_sys_id = embedding_service.get("ConsumerId", esf_consumer_sys_id) if embedding_service else esf_consumer_sys_id
    service_adr = embedding_service.get("ServiceAdr", call_esf_url) if embedding_service else call_esf_url
    service_action = embedding_service.get("ServiceAction", "AIIfcCptyGtwStmSvc") if embedding_service else "AIIfcCptyGtwStmSvc"

    # 使用传入阈值或默认阈值
    threshold = rerank_threshold if rerank_threshold is not None else DEFAULT_RERANK_THRESHOLD

    hybrid = set(emb_ret)
    pairs = [(query, ret) for ret in hybrid]
    logger.info(f'pairs:{pairs}')
    if pairs:
        current_date = dt.date.today().strftime('%Y%m%d')
        current_time = dt.datetime.now().time().strftime('%H%M%S')
        send_global_seq_no = current_date + dt.datetime.now().strftime('%H%M%S%f') + str(random.randint(10, 99))
        pairs_list = json.dumps({"pairs": pairs, "threshold": threshold})
        rerank_xml = API_PARAM_RERANK_NEW.format(esf_api=esf_api,
                                             current_date=current_date,
                                             current_time=current_time,
                                             consumer_sys_id=consumer_sys_id,
                                             source_sys_id=source_sys_id,
                                             send_global_seq_no=send_global_seq_no,
                                             pairs_list=pairs_list,
                                             api_name=rerank_api_name
                                             )
        headers = {'Content-Type': 'application/json;charset=utf-8'}
        params = {
            "requestId": uuid.uuid4().hex,
            "sessionId": current_date,
            "question": "重排序",
            "empId": str(emp_id),
            "sysType": "DOCUMENT-RETRIEVAL",
            "objectMap": {
                "serviceAdr": "S120021484",
                "serviceAction": service_action,
                "globalSeqNo": send_global_seq_no,
                "tranDate": current_date,
                "tranTime": current_time,
                "requestXml": rerank_xml.encode('utf-8').decode('unicode_escape')
            }
        }

        logger.info(f"发送rerank esf接口：{service_adr} \t {params}")
        try:
            response = requests.post(service_adr, data=json.dumps(params), headers=headers)
        except Exception as e:
            add_error(e)
            logger.info(f'rerank插件调用出错:{e}')
            return []
        else:
            logger.info(f"esf api接口收到的rerank信息：{response.text}")
            if not response.json()['success']:
                return []
            soup = BeautifulSoup(response.json()['data'], features="xml")
            body_content = soup.find('body')
            result_list = []
            receive_code = 100
            if body_content:
                receive_code = 101
                result_list = body_content.text
                logger.info(f"状态码101，接口失败")
            else:
                if soup.find('ReturnCode').text == '000000000000':
                    receive_msg = soup.find('UnvslKV').text
                    if receive_msg:
                        receive_msg_json = json.loads(receive_msg)
                        result_list = [ret[0] for ret in receive_msg_json['result'][:rerank_num]]
                        logger.info(f"result_list：{result_list}")
                    else:
                        receive_code = 103
                        result_list = 'rerank接口结果返回为空'
                        logger.info(f"状态码103，rerank接口结果返回为空")
                else:
                    receive_code = 102
                    result_list = 'rerank接口ESF结果获取失败'
                    logger.info(f"状态码102，ESF结果获取失败")
            return result_list
    else:
        return []


@log_execution_time
def retrieve_index(emp_id, query, retrieve_num, chat_label, vector_store: dict = None,
                   embedding_service: dict = None, score_threshold: float = None, rerank_num: int = None, index_config: list = None):
    """
    指标检索

    参数:
        emp_id: 员工ID
        query: 查询文本
        retrieve_num: 检索数量
        chat_label: 场景标签
        vector_store: 向量库配置 (可选)
        embedding_service: embedding服务配置 (可选)
        score_threshold: 检索分数阈值 (可选)
        rerank_num: 重排序返回数量 (可选)
        index_config: 索引配置 (可选)
    """
    # threshold = score_threshold if score_threshold is not None else DEFAULT_RETRIEVE_SCORE
    # rerank_n = rerank_num if rerank_num is not None else DEFAULT_RERANK_NUM

    filter_expr = f'extra:\"knowledge_type\\\"\\: \\\"INDEX\"'
    res = Hybase_retrieve(emp_id, query, filter_expr, retrieve_num, vector_store, embedding_service, index_config=index_config)
    emb_ret_name = []
    emb_ret_id = []
    emb_ret_meter = []
    for item in res:
        if res[item][0] >= score_threshold:
            item_value = eval(res[item][1]['metadata'])
            emb_ret_name.append(item_value['knowledge_content'])
            emb_ret_id.append(item_value['knowledge_id'])
            emb_ret_meter.append(item_value['backup_field1'])
    emb_ret_com = {ret_name: ret_id for ret_name, ret_id in zip(emb_ret_name, emb_ret_id)}
    emb_ret_meter_com = {ret_id: ret_meter for ret_id, ret_meter in zip(emb_ret_id, emb_ret_meter)}
    ret = bge_rerank(emp_id, query, emb_ret_name, rerank_num, embedding_service)
    return emb_ret_com, ret, emb_ret_meter_com


@log_execution_time
def retrieve_index_all(emp_id, query, vector_store: dict = None, embedding_service: dict = None,
                       score_threshold: float = None, rerank_num: int = None, retrieve_num: int = None, index_config: list = None):
    """
    全量指标检索

    参数:
        emp_id: 员工ID
        query: 查询文本
        vector_store: 向量库配置 (可选)
        embedding_service: embedding服务配置 (可选)
        score_threshold: 检索分数阈值 (可选)
        rerank_num: 重排序返回数量 (可选)
        retrieve_num: 检索数量 (可选)
        index_config: 索引配置 (可选)
    """
    threshold = score_threshold if score_threshold is not None else DEFAULT_RETRIEVE_SCORE
    rerank_n = rerank_num if rerank_num is not None else DEFAULT_RERANK_NUM
    retrieve_n = retrieve_num if retrieve_num is not None else DEFAULT_RETRIEVE_NUM

    filter_expr = r'extra:"knowledge_type\"\: \"INDEX"'
    res = Hybase_retrieve(emp_id, query, filter_expr, retrieve_n, vector_store, embedding_service, index_config=index_config)
    new_res = [d for d in res if res[d][0] >= threshold]

    max_relevance = max([res[d][0] for d in res], default=10)
    need_confirm = max_relevance < threshold

    emb_ret_name = new_res
    ret = bge_rerank(emp_id, query, emb_ret_name, rerank_n, embedding_service)
    fin_res = [eval(res[d][1]['metadata']) for d in res if d in ret]

    confirm_index = ret[0] if ret else None
    return fin_res, confirm_index, need_confirm


@log_execution_time
def retrieve_faq(emp_id, query, vector_store: dict = None, embedding_service: dict = None,
                 score_threshold: float = None, retrieve_num: int = None, index_config: list = None):
    """
    FAQ检索

    参数:
        emp_id: 员工ID
        query: 查询文本
        vector_store: 向量库配置 (可选)
        embedding_service: embedding服务配置 (可选)
        score_threshold: 检索分数阈值 (可选)
        retrieve_num: 检索数量 (可选)
        index_config: 索引配置 (可选)
    """
    threshold = score_threshold if score_threshold is not None else DEFAULT_RETRIEVE_SCORE
    retrieve_n = retrieve_num if retrieve_num is not None else DEFAULT_RETRIEVE_NUM

    filter_expr = r'extra:"knowledge_type\"\: \"QA"'
    try:
        res_dict = Hybase_retrieve(emp_id, query, filter_expr, retrieve_n, vector_store, embedding_service, index_config=index_config)
        if len(res_dict) <= 0:
            return None
        res_key_list = list(res_dict.keys())
        res = res_key_list[0]
        res_value = eval(res_dict[res][1]['metadata'])
        ans = res_value["knowledge_sup"] if res_dict[res][0] > threshold else None
    except Exception as e:
        add_error(e)
        logger.info(f'向量召回结果出错:{e}')
        ans = None
    return ans

@log_execution_time
@trace_log
def retrieve_org(emp_id, org_name: str, filter_expr, vector_store: dict = None,
                 embedding_service: dict = None,  index_config: list = None):
    """
    组织机构检索

    参数:
        emp_id: 员工ID
        org_name: 组织名称
        filter_expr: 过滤表达式
        vector_store: 向量库配置 (可选)
        embedding_service: embedding服务配置 (可选)
        score_threshold: 检索分数阈值 (可选)
        retrieve_num: 检索数量 (可选)
        index_config: 索引配置 (可选)
    """
    score_threshold = DEFAULT_RETRIEVE_SCORE
    
    # retrieve_n = retrieve_num if retrieve_num is not None else DEFAULT_RETRIEVE_NUM

    res = Hybase_retrieve(emp_id, org_name, filter_expr, vector_store, embedding_service, index_config=index_config)
    org_list = []
    org_id_list = []
    for item in res:
        if res[item][0] > score_threshold:
            item_value = eval(res[item][1]['metadata'])
            org_list.append(item_value['knowledge_content'])
            org_id_list.append(item_value['knowledge_id'])
        else:
            continue
    return org_list, org_id_list


@log_execution_time
@trace_log
def retrieve_up_org_with_id(emp_id,vector_store, index_config, org_id):

    query = f"""extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"knowledge_id\\\": \\\"{org_id}\\\"\" \")"""
    print(query)
    res = Hybase_text_retrieve(
        emp_id,
        query,
        vector_store=vector_store,
        index_config=index_config
    )
    up_org_list = []
    up_org_id_list = []
    for item in res:
        item_value = eval(res[item][1]['metadata'])
        up_org_list.append(item_value['knowledge_scope'])
        up_org_id_list.append(item_value['knowledge_id'])

    return up_org_id_list, up_org_list


@log_execution_time
@trace_log
def retrieve_level_with_id(emp_id,vector_store, index_config, org_id):
    query = f"""extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"knowledge_id\\\": \\\"{org_id}\\\"\" \")"""
    res = Hybase_text_retrieve(
        emp_id,
        query,
        vector_store=vector_store,
        index_config=index_config
    )
    org_level_list = []
    org_id_list = []
    for item in res:
        item_value = eval(res[item][1]['metadata'])
        org_level_list.append(item_value['label_3_id'])
        org_id_list.append(item_value['knowledge_id'])

    return org_id_list, org_level_list


@log_execution_time
@trace_log
def retrieve_down_org_with_name(emp_id,vector_store, index_config, org_name):
    try:
        query = f"""extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"knowledge_scope\\\": \\\"{org_name}\\\"\" AND \"\\\"label_1_id\\\": \\\"ncma_index\\\"\")"""
        res = Hybase_text_retrieve(
            emp_id,
            query,
            vector_store=vector_store,
            index_config=index_config
        )
        sub_org_name_list = []
        sub_org_id_list = []
        for item in res:
            item_value = eval(res[item][1]['metadata'])
            sub_org_name_list.append(item_value['knowledge_content'])
            sub_org_id_list.append(item_value['knowledge_id'])

        return sub_org_id_list, sub_org_name_list
    except Exception as e:
        query = f"""extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"knowledge_scope\\\": \\\"{org_name}\\\"\" AND \"\\\"label_1_id\\\": \\\"rtbn_index\\\"\")"""
        res = Hybase_text_retrieve(
            emp_id,
            query,
            vector_store=vector_store,
            index_config=index_config
        )
        sub_org_name_list = []
        sub_org_id_list = []
        for item in res:
            item_value = eval(res[item][1]['metadata'])
            sub_org_name_list.append(item_value['knowledge_content'])
            sub_org_id_list.append(item_value['knowledge_id'])

