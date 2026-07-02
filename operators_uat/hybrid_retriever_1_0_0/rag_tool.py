import base64
import json
from xml.sax.saxutils import escape
import datetime
import random
import re
import requests
from bs4 import BeautifulSoup
from loguru import logger
from params import *
import sys
import numpy as np
import os
import time
from trs_select import execute_select, query_embedding



 #适用于faq的向量召回       
def rag_embedding_qa_raw_trs(query, vector_param,emb_model_connection,emb_filter_expr, k, wd_type,log_prefix):
    '''
    query FQA检索： query向量化--trs向量检索
    :param query:  输入的问题
    :emb_filter_expr: 额外过滤条件
    :param k: 返回前K 条
    :param log_prefix:
    :return:
    '''
    
    if wd_type == 'knowledge_base':
        try:
            base_expr = "type : \"QA\" AND status: 1 " + emb_filter_expr
            # 第一步 query向量化
            embeddings_str = query_embedding('Q：' + query, emb_model_connection,log_prefix)
            vector_param['query'] = embeddings_str
            if embeddings_str and len(embeddings_str) > 0:
                # 第二步 trs向量库查询
                ret_val = execute_select(base_expr, vector_param,embeddings_str, k, log_prefix,wd_type,'embedding')
                logger.info(log_prefix + "FAQ-知识问答检索结果：" + str(ret_val)) 
                if ret_val and len(ret_val) > 0:
                    # 数据处理：将corpus改为“问：|答：”格式
                    for value in ret_val:
                        if (value['content'][:2] == 'Q：') | (value['content'][:2] == 'Q:') | (
                                value['metadata']['corpus'][2:] == 'A：'):
                            # 去掉Q和A的前缀
                            value['content'] = value['content'][2:]
                            value['metadata']['corpus'] = "问：" + value['content'] + "|答：" + \
                                                             value['metadata']['corpus'][2:]
                        else:
                            value['metadata']['corpus'] = "问：" + value['content'] + "|答：" + \
                                                             value['metadata']['corpus']
                    #return ret_val
        except Exception as e:
            logger.error(log_prefix + f'尝试知识问答FAQ失败:{e}')               
    elif wd_type == 'index_base':            
        try:
            embeddings_str = query_embedding(query, emb_model_connection,log_prefix)
            vector_param['query'] = embeddings_str
            base_expr = r'extra:"knowledge_type\"\: \"QA"'
            ret_val = execute_select(base_expr, vector_param,embeddings_str, k, log_prefix,wd_type,'embedding')
            logger.info(log_prefix + "FAQ-指标问答检索结果：" + str(ret_val))      
            #return ret_val      
        except Exception as e:
            logger.error(log_prefix + f'尝试指标问答FAQ失败:{e}')                                                
    else:
        ret_val = []   
    return  ret_val   

#适用于常规问题的向量召回
def rag_embedding_d_trs( query, vector_param,emb_model_connection, emb_filter_expr, k, log_prefix):
    '''
    query 文档检索： query向量化--trs向量检索
    :param query:  输入的问题
    :emb_filter_expr: 额外过滤条件
    :param k: 返回前K 条
    :param log_prefix:
    :return:
    '''
    base_expr = "(type : \"D\"  OR type: \"G\") AND status: 1 " + emb_filter_expr
    # 第一步 query向量化
    embeddings_str = query_embedding(query, emb_model_connection, log_prefix)
    vector_param['query'] = embeddings_str
    if embeddings_str and len(embeddings_str) > 0:
        # 第二步 trs向量库检索
        ret_val = execute_select(base_expr, vector_param, embeddings_str, k, log_prefix,'embedding')
        logger.info(log_prefix + "d-知识段落检索结果：" + str(ret_val))
        return ret_val


def rag_embedding_qa_threshold(ret_val, l2_threshold, log_prefix):

    new_ret_val = []
    faq_answer = ""
    corpus_all = []
    for i,ret in enumerate(ret_val):
        if ret.get('score', 0.001) >= l2_threshold and ret['metadata']['corpus'] not in corpus_all:
            new_ret = dict()
            new_ret['knowledge_base'] = 'kefu_knowledge_kb'
            new_ret['scene'] = 'kefu_knowledge'
            new_ret['content_no'] = ret['content_no']
            new_ret['content'] = ret['content']
            new_ret['metadata'] = ret['metadata']
            new_ret['score'] = ret['score']
            corpus_all.append(ret['metadata']['corpus'])
            new_ret_val.append(new_ret)
    return new_ret_val

#适用于常规问题的文本召回
def rag_text_d_trs( query, vector_param,emb_filter_expr, k, log_prefix):
    '''
    query 文档检索： 
    :param query:  输入的问题
    :emb_filter_expr: 额外过滤条件
    :param k: 返回前K 条
    :param log_prefix:
    :return:
    '''
    base_expr = "(type : \"D\"  OR type: \"G\") AND status: 1 AND content:" + query+ emb_filter_expr
    #embeddings_str = query_embedding(query, log_prefix)
    ret_val = []
    if query:
        # 第二步 trs向量库文本检索
        ret_val = execute_select(base_expr, vector_param,query, k, log_prefix)
        logger.info(log_prefix + "d-知识段落检索结果：" + str(ret_val))
    return ret_val
  


