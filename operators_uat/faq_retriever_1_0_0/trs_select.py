#!/usr/bin/python
# -*- coding:utf-8
from params import *
import json
import datetime
import requests
from loguru import logger
from bs4 import BeautifulSoup
import random
import numpy as np
from esf_sdk_util import *
import base64
from Cryptodome.Cipher import AES
from Cryptodome.Util.Padding import unpad
from hybaseapi import ConnectParams, SearchParams, TRSConnection


def execute_select(base_expr, vector_params,query, k, log_prefix,wd_type,querytype='text'):
    '''
    查询trs向量数据库
    :param base_expr: 基础查询过滤条件
    :param query: query或query的embedding
    :param k: 返回前k条数据
    trs向量库检索
    '''
    ""
    trs_url = vector_params["TRS_DATABASE_HOSTS"].split(";")
    trs_db_urls = [':'.join(i.split(':')[:-1]) for i in trs_url]  #取出trsdb的url
    trs_db_port = [i.split(':')[-1] for i in trs_url][0]
    try:
        b1 = base64.b64decode(vector_params["TRS_DATABASE_LICENSE"])
        aes_key = base64.b64decode("YOGzIwUprLGuknUriwkVyw==")
        cipher = AES.new(aes_key, AES.MODE_ECB)
        decrypted = unpad(cipher.decrypt(b1), AES.block_size, style="pkcs7")
        decoded_json = base64.b64decode(decrypted).decode("utf-8")
        decoded_dict = json.loads(decoded_json)
    except Exception:
        raise Exception("license解析失败,请填写正常的license")    
    trs_db_user = decoded_dict.get("hybaseUsername")
    trs_db_pd = decoded_dict.get("hybasePasswd")
    trs_db_db = vector_params["TRS_DATABASE_DB"]
    trs_db_table = vector_params["index"]
    param = SearchParams()
    param.setSortMethod("-RELEVANCE")  # 设置结果排序方式为相关度排序 -倒排
    param.setProperty("search.booleanfilter.query", base_expr)
    param.setProperty("search.read.strong.consistency", "false")  # 设置不开启强一致性
    #param.setTimeOut(60)
    logger.info(log_prefix + f"向量库查询筛选条件： {base_expr}")
    if querytype=='embedding':
        param.setProperty("search.vector.candidates", str(100))  # 设置候选节点数(按需，可以不设,默认为recordNum的值)
        query = "feature:\"" + query + "\""
        
    success = False
    for url in trs_db_urls:
        trs_url = f"{url}:{trs_db_port}"
        try:
            conn = TRSConnection(trs_url, trs_db_user, trs_db_pd, ConnectParams())
            result_set = conn.executeSelect(f"{trs_db_db}.{trs_db_table}", query, 0, 2*k, param)
            logger.info(log_prefix + f"Successfully connected to {trs_url}")
            # 知识问答结构化查询结果
            if result_set.size() > 0 and wd_type == 'knowledge_base':
                result_list = []
                i = 0
                while i < result_set.size():
                    result_set.moveNext()
                    re = result_set.get()
                    result_dict = {}
                    metadata_dict = {}
                    metadata_dict["doc_id"] = re.getString("doc_id")
                    metadata_dict["name"] = re.getString("doc_name")
                    metadata_dict["corpus"] = re.getString("corpus")
                    metadata_dict["sharing_scope"] = re.getString("sharing_scope")
                    metadata_dict["department"] = re.getString("department")
                    metadata_dict["knowledge_field"] = re.getString("knowledge_field")
                    metadata_dict["knowledge_type"] = re.getString("knowledge_type")
                    metadata_dict["knowledge_column"] = re.getString("knowledge_column")
                    metadata_dict["type"] = re.getString("type")
                    metadata_dict["is_valid"] = re.getString("status")
                    metadata_dict["datetime"] = re.getString("source_timestamp")

                    metadata_dict["chunk_id"] = re.getString("chunk_id")
                    metadata_dict["faq_associated_info"] = re.getString("faq_associated_info")
                    metadata_dict["file_info_path"] = re.getString("file_info_path")
                    metadata_dict["knowledge_1st_lev"] = re.getString("knowledge_1st_lev")
                    metadata_dict["knowledge_2nd_lev"] = re.getString("knowledge_2nd_lev")
                    metadata_dict["knowledge_3rd_lev"] = re.getString("knowledge_3rd_lev")
                    metadata_dict["knowledge_4th_lev"] = re.getString("knowledge_4th_lev")
                    metadata_dict["knowledge_batch"] = re.getString("knowledge_batch")
                    metadata_dict["knowledge_column_1st_lev"] = re.getString("knowledge_column_1st_lev")
                    metadata_dict["knowledge_column_2nd_lev"] = re.getString("knowledge_column_2nd_lev")
                    metadata_dict["knowledge_column_3rd_lev"] = re.getString("knowledge_column_3rd_lev")
                    metadata_dict["knowledge_column_4th_lev"] = re.getString("knowledge_column_4th_lev")
                    metadata_dict["knowledge_validity_period"] = re.getString("knowledge_validity_period")
                    metadata_dict["multimodal_info_path"] = re.getString("multimodal_info_path")
                    metadata_dict["scene"] = re.getString("scene")
                    metadata_dict["source_system"] = re.getString("source_system")

                    result_dict["content_no"] = re.getString("chunk_id")
                    result_dict["content"] = re.getString("content")
                    result_dict["score"] = re.getRelevance()
                    result_dict["metadata"] = metadata_dict
                    result_list.append(result_dict)
                    i += 1
                ret_val_0 = {ret.get('content_no', ''):  ret for ret in result_list}
                #ret_val = list(ret_val_0.values())
                ret_val_1 = list(ret_val_0.values())
                ret_val = sorted(ret_val_1, key=lambda x: x["score"], reverse=True)[:k] 

                # 指标问答结构化查询结果
            elif result_set.size() > 0 and wd_type == 'index_base':
                result_list = []
                i = 0
                while i < result_set.size():
                    result_set.moveNext()
                    re = result_set.get()
                    result_dict = {}
                    metadata_dict_tmp = eval(re.getString("extra"))
                    metadata_dict = {}
                    metadata_dict["doc_id"] = metadata_dict_tmp.get("knowledge_id","")
                    metadata_dict["name"] = metadata_dict_tmp.get("doc_name","")
                    metadata_dict["corpus"] = metadata_dict_tmp.get("knowledge_sup","")
                    metadata_dict["sharing_scope"] = ""
                    metadata_dict["department"] = metadata_dict_tmp.get("label_1_name","")
                    metadata_dict["knowledge_field"] = metadata_dict_tmp.get("label_2_name","")
                    metadata_dict["knowledge_type"] = metadata_dict_tmp.get("label_3_name","")
                    metadata_dict["knowledge_column"] = metadata_dict_tmp.get("label_4_name","")
                    metadata_dict["type"] = metadata_dict_tmp.get("knowledge_type","")
                    metadata_dict["is_valid"] = metadata_dict_tmp.get("is_valid","")
                    metadata_dict["datetime"] = metadata_dict_tmp.get("statis_dt","")

                    result_dict['retriever_from'] = "faq_res"
                    result_dict["content_no"] = metadata_dict_tmp.get("knowledge_id","")
                    result_dict["content"] = re.getString("text")
                    result_dict["score"] = re.getRelevance()
                    result_dict["metadata"] = metadata_dict
                    result_list.append(result_dict)
                    i += 1
                #ret_val = {ret.get('knowledge_content', ''): [ret.get('relevance', 0.001), ret] for ret in result_list}
                ret_val_0 = {ret.get('content_no', ''): ret for ret in result_list}
                ret_val_1 = list(ret_val_0.values())
                ret_val = sorted(ret_val_1, key=lambda x: x["score"], reverse=True)[:k] 
            else:
                # trs向量检索返回为空
                logger.error(log_prefix + f"trs向量库检索结果返回为空'")
                ret_val = {}

            success = True
            break  # 成功后退出循环
        except Exception as e:
            logger.info(log_prefix + f"Failed to connect to {trs_url}:{e}")
            continue  # 尝试下一个url
    if not success:
        logger.info(log_prefix + "trs向量库 ALL URL are unavailable.")
        return None
    conn.close()  # 关闭数据库连接
    return ret_val



def query_embedding(query,emb_model_connection,log_prefix):
    '''
    query向量化
    :param query: 待embedding query
    :param user_id:
    :param log_prefix:
    :return:  向量化后的query字符串
    '''

    emb_body = {
        "input": [query]
    }

    try:
        esf_requests = EsfRequests(emb_model_connection)
        result = esf_requests.post(body=json.dumps(emb_body))
        if result:
            result_embedding = np.array(result['data'][0]['embedding'], dtype=np.float32)
            embeddings_str = ",".join([str(n) for n in result_embedding])

        else:
            embeddings_str = ""
        return embeddings_str
    except Exception as e:
        logger.error(log_prefix + f'query-embedding esf失败:{e}')        


