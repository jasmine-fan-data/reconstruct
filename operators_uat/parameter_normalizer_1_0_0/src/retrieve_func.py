# import datetime
# import json
# import random
# import sqlite3
# import uuid
# import jieba
# import requests
# from bs4 import BeautifulSoup
# from loguru import logger
#
# from conf.all_params import token_milvus, url_milvus, scene_milvus, knowledge_base_milvus, url_rank, rerank_threshold, \
#     retrieve_score, confirmation_retrieve_score, dict_path, API_PARAM_RERANK,call_esf_url
# from utils import log_execution_time
#
# __all__ = [
#     'retrieve_milvus',
#     'bge_rerank',
#     'retrieve_index',
#     'retrieve_index_all',
#     'retrieve_faq',
#     'retrieve_org',
#     'get_para_id',
#     'get_kpi_time_span',
#     'query_std'
# ]
#
# def retrieve_milvus(emp_id, query, retrieve_num, filter_expr):
#     # 组建body
#     request_str = {
#         "scene": scene_milvus,
#         "question": query,
#         "metric_type": "L2",
#         "knowledge_base": knowledge_base_milvus,
#         "channel": "web",
#         "filter": filter_expr,
#         "n": retrieve_num
#     }
#     pairs_list = json.dumps(request_str)
#     current_date = datetime.date.today().strftime('%Y%m%d')
#     current_time = datetime.datetime.now().time().strftime('%H%M%S')
#     send_global_seq_no = current_date + datetime.datetime.now().strftime('%H%M%S%f') + str(random.randint(10, 99))
#     sys_code = '03650004'
#     sys2_code = '05600004'
#     esf_api = 'http://esb.spdbbiz.com:7701/services/S120021484'
#     api_name = 'knowledge-retrieval-index-qa'
#     # 接口入参拼接
#     rerank_xml = API_PARAM_RERANK.format(esf_api=esf_api,
#                                      current_date=current_date,
#                                      current_time=current_time,
#                                      sys_code=sys_code,
#                                      sys2_code=sys2_code,
#                                      send_global_seq_no=send_global_seq_no,
#                                      pairs_list=pairs_list,
#                                      api_name=api_name
#                                      )
#     # 设置请求头
#     headers = {'Content-Type': 'application/json;charset=utf-8'}
#     params = {
#         "requestId": uuid.uuid4().hex,
#         "sessionId": current_date,
#         "question": "向量检索",
#         "empId": str(emp_id),
#         "sysType": "DOCUMENT-RETRIEVAL",
#         "objectMap": {
#             "serviceAdr": "S120021484",
#             "serviceAction": "AIIfcCptyGtwStmSvc",
#             "globalSeqNo": send_global_seq_no,
#             "tranDate": current_date,
#             "tranTime": current_time,
#             "requestXml": rerank_xml.encode('utf-8').decode('unicode_escape')
#         }
#     }
#
#     # 发送get请求
#     logger.info(f"发送向量库 esf接口：{call_esf_url} \t {params}")
#     try:
#         response = requests.post(call_esf_url, data=json.dumps(params), headers=headers)
#     except Exception as e:
#         logger.info(f'向量库查询出错:{e}')
#         return []
#     else:
#         logger.info(f"esf api接口收到的向量库信息：{response.text}")
#         if not response.json()['success']:
#             return []
#         soup = BeautifulSoup(response.json()['data'], features="xml")
#         # 提取<body>标签的内容，若连接地址不对，body内直接反馈报错
#         body_content = soup.find('body')
#         result_list = []
#         receive_code = 100
#         if body_content:
#             # 链接失败
#             receive_code = 101
#             # result_list = body_content.text
#             logger.info(f"状态码101，接口失败")
#         else:
#             # ReturnCode是esf接口返回，000000000000代表返回正常
#             if soup.find('ReturnCode').text == '000000000000':
#                 receive_msg = soup.find('UnvslKV').text
#                 if receive_msg:
#                     receive_msg_json = json.loads(receive_msg)
#                     result_list = receive_msg_json.get("data", {}).get("source_documents", [])
#                     logger.info(f"result_list：{result_list}")
#                 else:
#                     # 接口返回为空
#                     receive_code = 103
#                     # result_list = '向量库接口结果返回为空'
#                     logger.info(f"状态码103，向量库接口结果返回为空")
#             else:
#                 # esf返回失败
#                 receive_code = 102
#                 # result_list = '向量库接口ESF结果获取失败'
#                 logger.info(f"状态码102，ESF结果获取失败")
#         return result_list
#
#
# # 重排ESF 请求
# def bge_rerank(emp_id, query, emb_ret, retrieve_num):
#     hybrid = set(emb_ret)
#     pairs = [(query, ret) for ret in hybrid]
#     if pairs:
#         # 接口传输必备参数
#         current_date = datetime.date.today().strftime('%Y%m%d')
#         current_time = datetime.datetime.now().time().strftime('%H%M%S')
#         send_global_seq_no = current_date + datetime.datetime.now().strftime('%H%M%S%f') + str(random.randint(10, 99))
#         sys_code = '03650004'
#         sys2_code = '05600004'
#         esf_api = 'http://esb.spdbbiz.com:7701/services/S120021484'
#         pairs_list = json.dumps({"pairs": pairs, "threshold": rerank_threshold})
#         api_name = 'bge-rerank-index'
#         # 接口入参拼接
#         rerank_xml = API_PARAM_RERANK.format(esf_api=esf_api,
#                                          current_date=current_date,
#                                          current_time=current_time,
#                                          sys_code=sys_code,
#                                          sys2_code=sys2_code,
#                                          send_global_seq_no=send_global_seq_no,
#                                          pairs_list=pairs_list,
#                                          api_name=api_name
#                                          )
#         # 设置请求头
#         headers = {'Content-Type': 'application/json;charset=utf-8'}
#         params = {
#             "requestId": uuid.uuid4().hex,
#             "sessionId": current_date,
#             "question": "重排序",
#             "empId": str(emp_id),
#             "sysType": "DOCUMENT-RETRIEVAL",
#             "objectMap": {
#                 "serviceAdr": "S120021484",
#                 "serviceAction": "AIIfcCptyGtwStmSvc",
#                 "globalSeqNo": send_global_seq_no,
#                 "tranDate": current_date,
#                 "tranTime": current_time,
#                 "requestXml": rerank_xml.encode('utf-8').decode('unicode_escape')
#             }
#         }
#
#         # 发送get请求
#         logger.info(f"发送rerank esf接口：{call_esf_url} \t {params}")
#         try:
#             response = requests.post(call_esf_url, data=json.dumps(params), headers=headers)
#         except Exception as e:
#             logger.info(f'向量库查询出错:{e}')
#             return []
#         else:
#             logger.info(f"esf api接口收到的rerank信息：{response.text}")
#             if not response.json()['success']:
#                 return []
#             soup = BeautifulSoup(response.json()['data'], features="xml")
#             # 提取<body>标签的内容，若连接地址不对，body内直接反馈报错
#             body_content = soup.find('body')
#             result_list = []
#             receive_code = 100
#             if body_content:
#                 # 链接失败
#                 receive_code = 101
#                 # result_list = body_content.text
#                 logger.info(f"状态码101，接口失败")
#             else:
#                 # ReturnCode是esf接口返回，000000000000代表返回正常
#                 if soup.find('ReturnCode').text == '000000000000':
#                     receive_msg = soup.find('UnvslKV').text
#                     if receive_msg:
#                         receive_msg_json = json.loads(receive_msg)
#                         result_list = [ret[0] for ret in receive_msg_json['result'][:retrieve_num]]
#                         logger.info(f"result_list：{result_list}")
#                     else:
#                         # 接口返回为空
#                         receive_code = 103
#                         # result_list = 'rerank接口结果返回为空'
#                         logger.info(f"状态码103，rerank接口结果返回为空")
#                 else:
#                     # esf返回失败
#                     receive_code = 102
#                     # result_list = 'rerank接口ESF结果获取失败'
#                     logger.info(f"状态码102，ESF结果获取失败")
#             return result_list
#     else:
#         return []
#
#
# def retrieve_index_all_esf(emp_id, query, retrieve_num):
#     # 向量召回结果
#     filter_expr = f"metadata['knowledge_type']=='INDEX'"
#     res = retrieve_milvus(emp_id, query, retrieve_num, filter_expr)
#     new_res = [d for d in res if d.get('distance', 10) <= retrieve_score]
#     emb_ret_name = [item.get("metadata", {}).get("knowledge_content", '') for item in new_res]
#     ret = bge_rerank(emp_id, query, emb_ret_name, retrieve_num=retrieve_num)
#     fin_res = [d.get('metadata') for d in new_res if d.get('metadata').get('knowledge_content', '') in ret]
#     return fin_res, ret
#
# # 召回组合函数
# @log_execution_time
# def retrieve_index(emp_id, query, retrieve_num, chat_label):
#     # 向量召回结果
#     filter_expr = f"metadata['knowledge_type']=='INDEX' and metadata['label_1_id'] == '{chat_label}'"
#     res = retrieve_milvus(emp_id, query, retrieve_num, filter_expr)
#     emb_ret_name = [item.get("metadata", {}).get("knowledge_content", '') for item in res if
#                     item.get("distance", 10) < retrieve_score]
#     emb_ret_id = [item.get("metadata", {}).get("knowledge_id", '') for item in res if
#                   item.get("distance", 10) < retrieve_score]
#     emb_ret_meter = [item.get("metadata", {}).get("backup_field1", '') for item in res if
#                      item.get("distance", 10) < retrieve_score]
#     emb_ret_com = {ret_name: ret_id for ret_name, ret_id in zip(emb_ret_name, emb_ret_id)}
#     emb_ret_meter_com = {ret_id: ret_meter for ret_id, ret_meter in zip(emb_ret_id, emb_ret_meter)}
#     ret = bge_rerank(emp_id, query, emb_ret_name, retrieve_num=retrieve_num)
#     return emb_ret_com, ret, emb_ret_meter_com
#
#
# @log_execution_time
# def retrieve_index_all(emp_id, query, retrieve_num, confirm_status: bool = False):
#     # 向量召回结果
#     filter_expr = f"metadata['knowledge_type']=='INDEX'"
#     res = retrieve_milvus(emp_id, query, retrieve_num, filter_expr)
#     new_res = [d for d in res if d.get('distance', 10) <= retrieve_score]
#
#     # 判断是否需要做后续的指标追问确认，如果当前会话已处于追问状态，则无须继续追问
#     if confirm_status:
#         need_confirm = False
#     else:
#         min_distance = min([d.get('distance', 10) for d in res], default=10)
#         need_confirm = min_distance > confirmation_retrieve_score
#
#     emb_ret_name = [item.get("metadata", {}).get("knowledge_content", '') for item in new_res]
#     ret = bge_rerank(emp_id, query, emb_ret_name, retrieve_num=retrieve_num)
#     fin_res = [d.get('metadata') for d in new_res if d.get('metadata').get('knowledge_content', '') in ret]
#
#     # 如果需要追问，获取推荐指标
#     confirm_index = ret[0] if need_confirm and ret else None
#     # 返回向量召回结果和推荐指标
#     return fin_res, confirm_index
#
#
# @log_execution_time
# def retrieve_faq(emp_id, query, score, chat_label):
#     # 向量召回结果
#     filter_expr = f"metadata['knowledge_type']=='QA' and (metadata['label_1_id'] == 'ALL' or metadata['label_1_id'] == '{chat_label}')"
#     try:
#         res_list = retrieve_milvus(emp_id, query, 1, filter_expr)
#         if len(res_list) <= 0:
#             return None
#         res = res_list[0]
#         ans = res.get("metadata", {}).get("knowledge_sup", '') if res.get("distance") < score else None
#     except Exception as e:
#         logger.info(f'向量召回结果出错:{e}')
#         ans = None
#     return ans
#
#
# @log_execution_time
# def retrieve_org(emp_id, org_name: str, chat_label: str, score: float, knowledge_type: str = 'ORG'):
#     filter_expr = f"metadata['knowledge_type']=='{knowledge_type}' and metadata['label_1_id'] == '{chat_label}'"
#     res = retrieve_milvus(emp_id, org_name, 1, filter_expr)
#     org_list = []
#     org_id_list = []
#     for item in res:
#         if item.get("distance") < score:
#             org_list.append(item.get("metadata", {}).get("knowledge_content", ''))
#             org_id_list.append(item.get("metadata", {}).get("knowledge_id", ''))
#         else:
#             continue
#     return org_list, org_id_list
#
#
# @log_execution_time
# def get_para_id(query, index_name, index_type, output1_index, output2_index):
#     sql = f"select {output1_index},{output2_index} from {index_name} where {index_type}='{query}'"
#     rows = []
#     # 连接到SQLite数据库
#     conn = sqlite3.connect('data/index_qa_database.db')
#     # 创建一个游标对象
#     cursor = conn.cursor()
#     try:
#         cursor.execute(sql)
#         # 获取查询结果
#         rows = cursor.fetchall()
#     except Exception as e:
#         logger.info(f"查询mysql数据库Error: {e}")
#     finally:
#         # 关闭数据库连接
#         cursor.close()
#         conn.close()
#     output1 = [output1 for output1, output2 in rows]
#     output2 = [output2 for output1, output2 in rows]
#     return output1, output2
#
# def get_para_list(query, index_name, index_type, output1_index, output2_index):
#     sql = f"select {output1_index},{output2_index} from {index_name} where {index_type} in {query}"
#     rows = None
#     # 连接到SQLite数据库
#     conn = sqlite3.connect('data/index_qa_database.db')
#     # 创建一个游标对象
#     cursor = conn.cursor()
#     try:
#         cursor.execute(sql)
#         # 获取查询结果
#         rows = cursor.fetchall()
#     except Exception as e:
#         logger.info(f"查询mysql数据库Error: {e}")
#     finally:
#         # 关闭数据库连接
#         cursor.close()
#         conn.close()
#     output1 = [output1 for output1, output2 in rows]
#     output2 = [output2 for output1, output2 in rows]
#     return output1, output2
#
# def get_kpi_time_span(kpi_name):
#     res = ""
#     try:
#         time_span, name = get_para_id(query=kpi_name,
#                                       index_name='index_qa_knowledge',
#                                       index_type='knowledge_content',
#                                       output1_index='backup_field4',
#                                       output2_index='knowledge_content')
#         res = time_span[0]
#     except Exception as e:
#         logger.warning(f"获取指标时间片段出错：{e}")
#
#     return res
#
#
# @log_execution_time
# def query_std(user_question: str, chat_label: str):
#     """
#     使用默认词库进行标准化
#     """
#
#     def replace_synonyms_with_name(synonym, chat_label_n):
#         # 精准匹配
#         res_id, res_name = get_para_id(synonym,
#                                        index_name=f"index_qa_index_alter_{chat_label_n}",
#                                        index_type='name_alter',
#                                        output1_index='id',
#                                        output2_index='name')
#         if res_name:
#             return f'{synonym}（{res_name[0]}）'
#         else:
#             return synonym  # 如果没有找到匹配项，返回原始同义词
#
#     # 选择词库
#     dict_path_use = dict_path.get(chat_label)
#     # 加载本地词典
#     jieba.load_userdict(dict_path_use)
#     words_list = list(jieba.cut(user_question))
#     # 替换
#     words_list_replace = [replace_synonyms_with_name(word, chat_label) for word in words_list]
#     new_query = ''.join(words_list_replace)
#     if '客群均值' in new_query:
#         new_query = new_query.replace('客群均值', '客群均值和行业均值')
#     elif '行业均值' in new_query:
#         new_query = new_query.replace('行业均值', '行业均值和客群均值')
#     return new_query