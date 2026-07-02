# import json
# from datetime import datetime, timedelta
# from urllib.parse import quote
#
# import requests
# from dateutil.relativedelta import relativedelta
# from loguru import logger
#
# from conf.all_params import auth_url, headers_bi, token_time_bi, branch_mapping, bi_mapping, uid_bi
# from src.mysql_conn import get_user_department
# from src.retrieve_func import get_para_list
#
#
# def is_end_of_month(input_date_str: str) -> str:
#     """
#     处理输入日期，根据给定的规则返回相应的日期。
#     """
#     input_date_str_list = input_date_str.split(',')
#     output_date_str_list = []
#
#     def get_last_day_of_month(date_input):
#         """获取指定日期所在月份的最后一天"""
#         next_month = date_input.replace(day=28) + timedelta(days=4)  # this will never fail
#         return next_month - timedelta(days=next_month.day)
#
#     for input_date_str in input_date_str_list:
#         try:
#             input_date = datetime.strptime(input_date_str, "%Y%m%d").date()
#         except ValueError:
#             # 如果输入格式错误，返回当前系统日期的上月末
#             current_date = datetime.now().date()
#             input_date = get_last_day_of_month(current_date.replace(day=1) - timedelta(days=1))
#         else:
#             current_date = datetime.now().date()
#
#             # 判断输入日期是否大于当前日期
#             if input_date > current_date:
#                 input_date = get_last_day_of_month(current_date.replace(day=1) - timedelta(days=1))
#
#             # 判断输入日期是否为月末日期
#             elif input_date != get_last_day_of_month(input_date):
#                 input_date = get_last_day_of_month(input_date)
#
#             # 检查月末日期是否大于当前日期
#             if input_date > current_date:
#                 input_date = get_last_day_of_month(current_date.replace(day=1) - timedelta(days=1))
#
#         result_date_str = input_date.strftime("%Y%m%d")
#         output_date_str_list.append(result_date_str)
#         if output_date_str_list:
#             output_date_str_list = list(set(output_date_str_list))
#     return ','.join(output_date_str_list)
#
#
# def get_user_uid(conn, emp_id):
#     user_department = get_user_department(conn, emp_id)
#     user_department = user_department[0] if user_department else None
#     for k, v in branch_mapping.items():
#         if user_department in v:
#             return bi_mapping[k]
#     return uid_bi
#
#
# def get_auth_data(uid, work_id):
#     auth_data_body = {
#         "uid": uid,
#         "project_id": work_id
#     }
#     response = requests.post(auth_url, headers=headers_bi, data=auth_data_body)
#     if response.status_code == 200:
#         auth_data_json = response.json().get('data')
#         auth_data_str = json.dumps(auth_data_json, ensure_ascii=False, separators=(',', ':'), indent=None)
#         auth_data = quote(auth_data_str)
#         logger.info(f'uid:{uid}--work_id:{work_id}接口请求成功，auth_data返回{auth_data}')
#         return auth_data
#     else:
#         logger.warning(f'uid:{uid}--work_id:{work_id}接口请求失败，返回码：{response.status_code}，auth_data返回None')
#         return None
#
#
# def auth_check(uid, work_id, conn):
#     new_result = None
#     # 获取当前时间
#     current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
#     # 计算三个月前的时间
#     three_months_ago = datetime.now() - timedelta(days=token_time_bi)
#     three_months_ago = three_months_ago.strftime('%Y-%m-%d %H:%M:%S')
#     try:
#         with conn.cursor() as cursor:
#             # 删除3个月前的历史token
#             delete_history = """
#                         DELETE FROM `index_qa_bi_token_info`
#                         WHERE `uid` = %s AND `work_id` = %s AND `create_time` < %s
#                         """
#             del_res = cursor.execute(delete_history, (uid, work_id, three_months_ago))
#             conn.commit()
#             logger.info(f'uid:{uid}--work_id:{work_id}历史记录删除{del_res}条')
#
#             # 执行查询操作
#             select_query = """
#                         SELECT `token` FROM `index_qa_bi_token_info`
#                         WHERE `uid` = %s AND `work_id` = %s AND `create_time` >= %s AND `create_time` <= %s
#                         """
#             cursor.execute(select_query, (uid, work_id, three_months_ago, current_time))
#             results = cursor.fetchall()
#             conn.commit()
#
#             delete_query = """
#                 DELETE FROM `index_qa_bi_token_info`
#                 WHERE `uid` = %s AND `work_id` = %s AND `create_time` >= %s AND `create_time` <= %s
#                 """
#             if len(results) == 1:
#                 sel_res = results[0][0]
#                 if sel_res:
#                     # 如果只有一条记录且不为空，直接返回
#                     return sel_res
#                 else:
#                     # 如果null删除历史
#                     del_null_res = cursor.execute(delete_query, (uid, work_id, three_months_ago, current_time))
#                     conn.commit()
#                     logger.info(f'uid:{uid}--work_id:{work_id}NULL记录删除执行成功，删除{del_null_res}条')
#
#             elif len(results) > 1:
#                 # 如果有多条记录，删除这些记录
#                 del_mul_res = cursor.execute(delete_query, (uid, work_id, three_months_ago, current_time))
#                 conn.commit()
#                 logger.info(f'uid:{uid}--work_id:{work_id}多余记录删除执行成功，删除{del_mul_res}条')
#
#             # 如果没有记录或删除后重新插入一条记录
#             token = get_auth_data(uid, work_id)
#             insert_query = """
#                         INSERT INTO `index_qa_bi_token_info` (`create_time`, `uid`, `work_id`, `token`)
#                         VALUES (%s, %s, %s, %s)
#                         """
#             cursor.execute(insert_query, (current_time, uid, work_id, token))
#             conn.commit()
#             logger.info(f'uid:{uid}--work_id:{work_id}新token插入成功')
#
#             # 返回新插入的记录
#             cursor.execute(select_query, (uid, work_id, three_months_ago, current_time))
#             new_result_list = cursor.fetchone()
#             new_result = new_result_list[0]
#             logger.info(f'uid:{uid}--work_id:{work_id}token查询成功{new_result}')
#             conn.commit()
#
#     except Exception as e:
#         logger.warning(f"bi token get Error: {e}")
#
#     return new_result
#
#
# def get_dt_sixmonth(statis_dt):
#     end_statis_date = datetime.strptime(statis_dt, '%Y%m%d')
#     six_months_ago = end_statis_date - relativedelta(months=5)
#     statis_dt_sixmonth = six_months_ago.strftime('%Y%m%d')
#     return statis_dt_sixmonth
#
#
# def get_bi_element_name(element_name: str, item, chat_label):
#     # 创建数字到中文数字的映射表
#     num_to_chinese = {
#         '0': '零',
#         '1': '一',
#         '2': '二',
#         '3': '三',
#         '4': '四',
#         '5': '五',
#         '6': '六',
#         '7': '七',
#         '8': '八',
#         '9': '九',
#     }
#     min_element_value = ""
#     min_element_key_chinese = ""
#     min_element_next_key_chinese = ""
#     if element_name in item:
#         element_name_list = item[element_name].split(',')
#         if len(element_name_list) == 1:
#             element_names = f'("{element_name_list[0]}")'
#         else:
#             element_names = f"{tuple(element_name_list)}"
#         element_name_list, org_level = get_para_list(element_names, f'index_qa_org_{chat_label}', 'name',
#                                                      'name', 'org_lev')
#         element_name_level = {
#             level: ', '.join(
#                 [name for name, level_ in zip(element_name_list, org_level) if level_ == level])
#             for level in set(org_level)}
#         # 获取最小key和值
#         if element_name_level:
#             min_element_key = min(element_name_level.keys(), key=int)
#             min_element_value = element_name_level[min_element_key]
#             bank_mapping = {'浦发银行': '上海浦东发展银行'}
#             for short_name, full_name in bank_mapping.items():
#                 min_element_value = min_element_value.replace(short_name, full_name)
#             min_element_key_chinese = ''.join([num_to_chinese[char] for char in min_element_key])
#             min_element_next_key_chinese = ''.join([num_to_chinese[str(int(char2) + 1)] for char2 in min_element_key])
#     return min_element_key_chinese, min_element_value, min_element_next_key_chinese
#
#
# def get_bi_url(bi_query, uid, work_id, host_bi, conn):
#     auth_data = auth_check(uid, work_id, conn)
#     # 本地测试
#     show_txt = '下钻分析\n'
#     fin_url = f"{host_bi}/#/discover?key={bi_query}&authData={auth_data}"
#     fin_url_text = f"<a href=\"{fin_url}\"target=\"_blank\">{show_txt}</a>"
#     return {"text": fin_url_text}
#
# # fin_ans = get_bi_url(query, auth_data_res,host_bi_1)
