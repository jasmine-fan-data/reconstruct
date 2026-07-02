import json
from loguru import logger
from log import trace_log
from conf.all_params import *
from src.Hybase_retrieve_func import retrieve_index, retrieve_org
from utils import format_currency, flatten_dict_list, TimeParam
from error_tracker import add_error
import random
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from loguru import logger
from numpy.ma import argmin
from conf.all_params import token_get_mdi_index, rule_name_get_mdi_index
from utils import TimeParam, api_send_esf
MAX_CHANGE_DATE_TIMES = 3
import copy





@trace_log
def get_last_year_date(statis_dt_list: list):
    new_date_list = []
    if statis_dt_list:
        for dt in statis_dt_list:
            orig_date = datetime.strptime(dt, "%Y-%m-%d")
            new_date_year = orig_date.year - 1
            new_date = datetime(new_date_year, orig_date.month, 1) + relativedelta(day=31)
            new_date_list.append(new_date.strftime('%Y-%m-%d'))
    return new_date_list

@trace_log
def get_next_year_date(statis_dt_list: list):
    new_date_list = []
    if statis_dt_list:
        for dt in statis_dt_list:
            orig_date = datetime.strptime(dt, "%Y-%m-%d")
            new_date_year = orig_date.year + 1
            new_date = datetime(new_date_year, orig_date.month, 1) + relativedelta(day=31)
            new_date_list.append(new_date.strftime('%Y-%m-%d'))
    return new_date_list

@trace_log
def change_dt_list(statis_dt_list: list, ):
    time_param = TimeParam(current_date=datetime.now().date())
    statis_date_list = [datetime.strptime(d.strip(), "%Y-%m-%d") for d in statis_dt_list]
    avail_date_list = [datetime.strptime(d.strip(), "%Y%m%d") for d in time_param.last_4years_list]
    min_date = min(statis_date_list)
    max_date = max(statis_date_list)
    min_avail_date = min(avail_date_list)
    max_avail_date = max(avail_date_list)
    mid_statis_year = (min_date.year + max_date.year) // 2
    mid_avail_year = (min_avail_date.year + max_avail_date.year) // 2
    if mid_statis_year >= mid_avail_year:
        new_dt_list = get_last_year_date(statis_dt_list)
        state = "get_last"
    else:
        new_dt_list = get_next_year_date(statis_dt_list)
        state = "get_next"
    return new_dt_list, state

@trace_log
def stand_dt_list(statis_dt_list: list):
    time_param = TimeParam(current_date=datetime.now().date())
    new_dt_list = []
    state = None
    statis_date_list = [datetime.strptime(d.strip(), "%Y-%m-%d") for d in statis_dt_list]
    avail_date_list = [datetime.strptime(d.strip(), "%Y%m%d") for d in time_param.last_4years_list]
    avail_dt_list = [d.strftime("%Y-%m-%d") for d in avail_date_list]
    dt_len = len(statis_dt_list)
    avail_dt_len = len(avail_dt_list)
    min_date = min(statis_date_list)
    max_date = max(statis_date_list)
    min_avail_date = min(avail_date_list)
    max_avail_date = max(avail_date_list)
    if dt_len <= avail_dt_len:
        if min_date > max_avail_date or max_date > max_avail_date:
            new_dt_list = avail_dt_list[avail_dt_len - dt_len:]
        elif max_date < min_avail_date or min_date < min_avail_date:
            new_dt_list = avail_dt_list[:dt_len]
        else:
            for statis_date in statis_date_list:
                distances = [abs(statis_date - avail_date) for avail_date in avail_date_list]
                index = argmin(distances)
                new_dt_list.append(avail_dt_list[index])
            if len(new_dt_list) != len(statis_dt_list):
                new_dt_list = []
                for statis_date in statis_date_list:
                    distances = [abs(statis_date.year - avail_date.year) for avail_date in avail_date_list]
                    index = argmin(distances)
                    new_dt_list.append(avail_dt_list[index])
    else:
        new_dt_list = avail_dt_list
    if new_dt_list == statis_dt_list:
        new_dt_list, state = change_dt_list(new_dt_list)
    return new_dt_list, state

@trace_log
def cwfxkq_gen_req_param_of_mdiapi(pt_dt, index_dt_tuple, indus_type_tuple, index_id_tuple, cust_scale_tuple, index_val, order_by, limit,
                send_global_seq_no, emp_id):
    rule_name = rule_name_get_mdi_index
    token = token_get_mdi_index

    where_param_list = [f"pt_dt='{pt_dt}' "]
    if index_dt_tuple:
        where_param_list.append(f"index_dt in {index_dt_tuple} ")
    if indus_type_tuple:
        where_param_list.append(f"indus_type in {indus_type_tuple} ")
    if index_id_tuple:
        where_param_list.append(f"index_id in {index_id_tuple} ")
    if cust_scale_tuple:
        where_param_list.append(f"cust_scale in {cust_scale_tuple} ")
    if index_val:
        if '<' in index_val:
            index_val = index_val.replace('<', '&lt;')
        elif '>' in index_val:
            index_val = index_val.replace('>', '&gt;')
        where_param_list.append(f"index_value_n {index_val}")
    where_param = "and ".join(param for param in where_param_list)

    if order_by:
        order_by = 'COCAZ00010856BA1001D ' + order_by

    function_args_input = {'mdiId': 'COCAZ00010856BA1001D',
                           'selectWD': 'index_name,index_id,indus_type_name,cust_scale_name,index_dt',
                           'selectDL': '000',
                           'whereParam': where_param,
                           'orderBy': order_by,
                           'limit': limit,
                           'serialNo': send_global_seq_no
                           }
    return function_args_input

@trace_log
def get_index_cwfxkq(function_args_std, emp_id):
    time_param = TimeParam(current_date=datetime.now().date())
    # 设置RuleName&token
    index_dt_tuple = ""
    indus_type_tuple = ""
    index_id_tuple = ""
    cust_scale_tuple = ""
    index_dt_list = []
    # pt_dt = datetime.strptime(time_param.last_month, "%Y%m%d").strftime("%Y-%m-%d")
    pt_dt = str(date.today() - timedelta(days=2))
    pt_dt = "2025-07-31"
    current_date = date.today().strftime('%Y%m%d')
    send_global_seq_no = current_date + datetime.now().strftime('%H%M%S%f') + str(random.randint(10, 99))
    index_dts = function_args_std.get('statis_dt', "")
    if index_dts:
        index_dt_list = index_dts.split(',')
        index_dt_list = [datetime.strptime(statis_dt, '%Y%m%d').strftime("%Y-%m-%d") for statis_dt in index_dt_list]
        if len(index_dt_list) == 1:
            index_dt_tuple = f"('{index_dt_list[0]}')"
        else:
            index_dt_tuple = tuple(index_dt_list)

    indus_types = function_args_std.get('hy_id', "")
    if indus_types:
        indus_type_list = indus_types.split(',')
        if len(indus_type_list) == 1:
            indus_type_tuple = f"('{indus_type_list[0]}')"
        else:
            indus_type_tuple = tuple(indus_type_list)

    index_ids = function_args_std.get('kpi_id', "")
    if index_ids:
        index_id_list = index_ids.split(',')
        if len(index_id_list) == 1:
            index_id_tuple = f"('{index_id_list[0]}')"
        else:
            index_id_tuple = tuple(index_id_list)

    cust_scales = function_args_std.get('cust_scale', "")
    if cust_scales:
        cust_scale_list = cust_scales.split(',')
        if len(cust_scale_list) == 1:
            cust_scale_tuple = f"('{cust_scale_list[0]}')"
        else:
            cust_scale_tuple = tuple(cust_scale_list)

    index_val = function_args_std.get("index_value_n", "")
    order_by = function_args_std.get("orderBy", "")
    limit = function_args_std.get("limit", "")

    api_param = cwfxkq_gen_req_param_of_mdiapi(pt_dt, index_dt_tuple, indus_type_tuple, index_id_tuple, cust_scale_tuple,index_val, order_by, limit, send_global_seq_no, emp_id)
    return api_param





@trace_log
def cwfxkq_func_excu(function_to_call, function_args, emp_id, index_dict, index_meter_dict):
    function_response = []
    receive_code = []
    # 参数下发时存在下发列表情况，非一个方法及指标list
    for function, function_args_input in zip(function_to_call, function_args):
        function_response_temp = None
        receive_code_temp = 100
        try:
            if len(function_args_input["kpi_id"]) > 0:
                function_response_temp, receive_code_temp = function(function_args_input, emp_id)
            else:
                function_response_temp = '指标未识别'
                receive_code_temp = '104'

        except Exception as e:
            add_error(e)
            logger.warning(f"{function}调用失败，异常{e}")
        if receive_code_temp == 200:
            excu_result_json = json.loads(function_response_temp)
            # mdi场景解析
            # 输入有空值
            if excu_result_json['code'] == '100':
                receive_code_temp = 108
            # 查询成功但没数据
            elif excu_result_json['code'] == '201':
                # 获取所有可查询的年份
                time_param = TimeParam(current_date=datetime.now().date())
                last_4years = sorted((d.strip()[:4] for d in time_param.last_4years.split(',') if d and len(d.strip()) >= 4))
                # 从kpi_name参数中获取指标名
                kpi_names_list = function_args_input['kpi_name'].split(",")
                # 从statis_dt参数中提取查询年份
                years = []
                statis_dt = function_args_input.get('statis_dt','')
                if statis_dt:
                    years = sorted((d.strip()[:4] for d in statis_dt.split(',') if d and len(d.strip()) >= 4))
                if years == last_4years:
                    # 如果包含全部可查询年份，则不用输出时间范围
                    time_part = ''
                else:
                    time_part = '、'.join([f"{y}年" for y in years]) if years else ''
                msgs = []
                for kpi_name in kpi_names_list:
                    if time_part:
                        msgs.append(f"{kpi_name}{time_part}数据未引入")
                    else:
                        msgs.append(f"{kpi_name}数据未引入")
                excu_result_json['data'] = msgs
                function_response_temp = json.dumps(excu_result_json, ensure_ascii=False)
                receive_code_temp = 109

                # kpi_names_list = function_args_input['kpi_name'].split(",")
                # time_span_list = []
                # for kpi_name in kpi_names_list:
                #     sub_time_span = get_kpi_time_span(kpi_name)
                #     sub_time_span_str = f"{kpi_name}的查询范围为：{sub_time_span}"
                #     time_span_list.append(sub_time_span_str)
                # excu_result_json['data'] = time_span_list
                # function_response_temp = json.dumps(excu_result_json, ensure_ascii=False)
                # receive_code_temp = 109
            # 由于异常而查询失败
            elif excu_result_json['code'] == '300':
                receive_code_temp = 110

            elif excu_result_json['code'] == '200':
                receive_data = excu_result_json['data']
                receive_data = flatten_dict_list(receive_data)

                # 将指标id优化为指标名修改后的data
                receive_data_branch_name = []
                for item in receive_data:
                    if 'meter' in function_args_input:
                        # 创建一个新的字典来存储修改后的键值对
                        index_id = item['index_id']
                        kpi_value = item['COCAZ00010856BA1001D']
                        if index_id in index_dict.values():
                            meter_type = [meter_type for index_cd, meter_type in index_meter_dict.items() if
                                          index_cd == index_id]
                            kpi_value = format_currency(function_args_input["meter"], kpi_value, meter_type[0])
                            item['COCAZ00010856BA1001D'] = kpi_value
                    new_item = {}
                    for key, value in item.items():

                        if key == 'index_name':
                            new_item['指标名'] = value
                        elif key == 'COCAZ00010856BA1001D':
                            new_item['指标值'] = value
                        elif key == 'index_id':
                            print("")
                        elif key == 'indus_type':
                            print("")
                        elif key == 'indus_type_name':
                            new_item['行业名'] = value
                        elif key == 'cust_scale_name':
                            scale_val = value
                            if scale_val is None or str(scale_val).strip().lower() == 'null' or str(scale_val).strip() == '':
                                scale_val = '/'
                            new_item['客群规模'] = scale_val
                        elif key == 'index_dt':
                            new_item['数据日期'] = value
                        elif key == 'RANK':
                            new_item['排名'] = value
                        else:
                            # 如果均不匹配，保持键值对不变
                            new_item[key] = value
                            # 将修改后的字典添加到新列表中
                    if '指标名' in new_item.keys() and '指标值' not in new_item.keys():
                        new_item = {}

                    if '指标值' in new_item.keys() and new_item['指标值'] == 'null':
                        new_item = {}

                    receive_data_branch_name.append(new_item)
                excu_result_json['data'] = receive_data_branch_name
                function_response_temp = json.dumps(excu_result_json, ensure_ascii=False)
            else:
                receive_code_temp = 111
        function_response.append(function_response_temp)
        receive_code.append(receive_code_temp)
    return function_response, receive_code

@trace_log
def index_stand(emp_id, index_list: list, index_dict: dict, chat_label: str, index_meter_dict):
    """
    指标标准化，通过排序获取的指标与id的字典获取指标id
    index_list为指标list，index_dict为指标字典
    """
    index_id_list_temp = []
    index_name_list_temp = []
    index_meter_list_temp = []
    index_id_list_fin = ''
    index_name_list = ''
    index_meter_list_fin = ''
    for index_name in index_list:
        find_it = False
        # 先在保存的字典里找
        for key, value in index_dict.items():
            if key == index_name:
                # 找到了就赋值，更新找到标识
                find_it = True
                index_id_list_temp.append(value)  # 输出: id
                index_name_list_temp.append(key)  # 输出：name
                index_meter_list_temp.append(index_meter_dict[value])
        # 如果没找到，开始召回
        if not find_it:
            index_dict_inner, ret, index_dict_meter_inner = retrieve_index(emp_id, index_name, 5, chat_label)
            # 避免召回为空导致后续报错
            index_dict_inner_new = {}
            index_dict_meter_inner_new = {}
            if ret:
                first_element = ret[0]
                if first_element in index_dict_inner:
                    index_dict_inner_new[first_element] = index_dict_inner[first_element]
                    index_id_list_temp.append(index_dict_inner_new[first_element])
                    index_dict_meter_inner_new[index_dict_inner_new[first_element]] = index_dict_meter_inner[
                        index_dict_inner_new[first_element]]
                    index_meter_list_temp.append(index_dict_meter_inner[index_dict_inner_new[first_element]])
                index_name_list_temp.append(ret[0])
            index_dict = {**index_dict_inner_new, **index_dict}
            index_meter_dict = {**index_dict_meter_inner_new, **index_meter_dict}

    if index_id_list_temp:
        index_id_list_fin = ','.join(index_id_list_temp)
        index_meter_list_fin = ','.join(index_meter_list_temp)
    if index_name_list_temp:
        index_name_list = ','.join(index_name_list_temp)
    return index_id_list_fin, index_dict, index_name_list, index_meter_list_fin, index_meter_dict

@trace_log
def statis_dt_stand(date_string: str) -> str:
    """
    剔除非法日期，如果为空，补充当前日期的上月末

    参数:
    date_string (str): 格式为 'YYYYMMDD' 的日期字符串，多个日期之间用逗号分隔。

    返回:
    str: 合法且修正后的日期字符串，多个日期之间用逗号分隔。
    """

    def is_leap_year(year_in):
        """检查给定的年份是否是闰年"""
        return (year_in % 4 == 0 and year_in % 100 != 0) or (year_in % 400 == 0)

    # 分割日期字符串
    dates = date_string.split(',')
    valid_dates = []

    for date in dates:
        try:
            year = int(date[:4])
            month = int(date[4:6])
            day = int(date[6:])

            # 根据月份确定最大天数
            if month == 2:
                max_day = 29 if is_leap_year(year) else 28
            elif month in [4, 6, 9, 11]:
                max_day = 30
            else:
                max_day = 31

            # 如果日期超出最大天数，修正为最大天数
            if day > max_day:
                day = max_day

            # 创建datetime对象
            dt = datetime(year, month, day)

            # 添加修正后的日期到列表
            valid_dates.append(dt.strftime('%Y%m%d'))
        except ValueError as e:
            add_error(e)
            continue

    result = ','.join(valid_dates)
    if not result:
        today = datetime.now()
        last_month_end = (today.replace(day=1) - timedelta(days=1)).strftime("%Y%m%d")
        result = last_month_end
    return result

@trace_log
def hy_stand(emp_id, hy_name_list: list, chat_label: str, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """
    行业标准化
    """
    hy_id_list_temp = []
    hy_name_list_temp = []
    for hy_name in hy_name_list:
        
        hy, hy_id = retrieve_org(emp_id, hy_name, """extra:(\"\\\"knowledge_type\\\": \\\"HY\\\"\" AND \"\\\"label_1_id\\\": \\\"cwfxkq_index\\\"\")""", vector_store, embedding_service, index_config)
        hy_id = ','.join(hy_id)
        hy_id_list_temp.append(hy_id)
        hy = ','.join(hy)
        hy_name_list_temp.append(hy)
    hy_id_list = ','.join([item for item in hy_id_list_temp if item])
    hy_name_list = ','.join([item_name for item_name in hy_name_list_temp if item_name])
    return hy_id_list, hy_name_list

@trace_log
def cust_scale_stand(emp_id, cust_scale_name_list: list, chat_label: str, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """
    客群规模标准化
    """
    cust_scale_list_temp = []
    cust_scale_name_list_temp = []
    for cust_scale_name in cust_scale_name_list:
        scale, cust_scale = retrieve_org(emp_id, cust_scale_name, """extra:(\"\\\"knowledge_type\\\": \\\"KQ\\\"\" AND \"\\\"label_1_id\\\": \\\"cwfxkq_index\\\"\")""", vector_store, embedding_service, index_config)
        cust_scale = ','.join(cust_scale)
        cust_scale_list_temp.append(cust_scale)
        scale = ','.join(scale)
        cust_scale_name_list_temp.append(scale)
    cust_scale_list = ','.join([item for item in cust_scale_list_temp if item])
    cust_scale_name_list = ','.join([item_name for item_name in cust_scale_name_list_temp if item_name])
    return cust_scale_list, cust_scale_name_list

@trace_log
def param_std_string(emp_id, function_args, index_dict, chat_label, index_meter_dict, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """
    对参数完成标准化
    """
    index_dict_new = None
    index_meter_dict_new = None
    function_args_new = function_args.copy()
    function_args_all = {}  # 用于存储完整的id和name映射
    # 对statis_dt做标准化
    if "statis_dt" in function_args_new:
        statis_dt_list = statis_dt_stand(function_args_new["statis_dt"])
        function_args_new["statis_dt"] = statis_dt_list
    # 对指标做标准化
    if "kpi_name" in function_args_new:
        try:
            if isinstance(function_args_new["kpi_name"], str):
                function_args_all["kpi_name"] = function_args_new["kpi_name"]
                function_args_new["kpi_name"] = function_args_new["kpi_name"]


            elif isinstance(function_args_new["kpi_name"], list):
                function_args_all["kpi_name"] = ",".join(function_args_new["kpi_name"])
                function_args_new["kpi_name"] = ",".join(function_args_new["kpi_name"])


            function_args_all["kpi_id"] = ",".join([index_dict[item] for item in function_args_all["kpi_name"].split(",")])
            function_args_all["meter_type"] = ",".join([index_meter_dict[item] for item in function_args_all["kpi_id"].split(",")])
            function_args_new["kpi_id"] = ",".join([index_dict[item] for item in function_args_new["kpi_name"].split(",")])
            function_args_new["meter_type"] = ",".join([index_meter_dict[item] for item in function_args_new["kpi_id"].split(",")])
        except Exception as e:
            logger.exception(f"kpi_name入参结构问题")
            add_error(e)
            raise ValueError("kpi_name入参结构问题")
    # 对hy_name做标准化
    if "hy_name" in function_args_new:
        hy_id_list, hy_name_list = hy_stand(emp_id, function_args_new["hy_name"], chat_label, vector_store, embedding_service, index_config)
        function_args_new["hy_id"] = hy_id_list
        function_args_new["hy_name"] = hy_name_list
        function_args_all["hy_id"] = hy_id_list
        function_args_all["hy_name"] = hy_name_list
    # 对cust_scale_name做标准化
    if "cust_scale_name" in function_args_new:
        cust_scale_list, cust_scale_name_list = cust_scale_stand(emp_id, function_args_new["cust_scale_name"], chat_label, vector_store, embedding_service, index_config)
        function_args_new["cust_scale"] = cust_scale_list
        function_args_new["cust_scale_name"] = cust_scale_name_list
        function_args_all["cust_scale"] = cust_scale_list
        function_args_all["cust_scale_name"] = cust_scale_name_list
    return function_args_new, index_dict_new, index_meter_dict_new, function_args_all


@trace_log
def cwfxkq_param_std(emp_id, function_args_list: list, index_dict, chat_label, index_meter_dict, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """列表内都更新参数"""
    function_args_list_new = []
    function_args_list_new_all = []
    index_meter_dict_new = None
    index_dict_new = None
    for item in function_args_list:
        item_new, index_dict_new, index_meter_dict_new, item_all = param_std_string(emp_id, item, index_dict, chat_label,
                                                                          index_meter_dict, vector_store, embedding_service, index_config)
        function_args_list_new.append(item_new)
        function_args_list_new_all.append(item_all)
    return function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all



available_funcs_cwfxkq = {
    "get_index_cwfxkq": get_index_cwfxkq
}


@trace_log
def cwfxkq_param_std_stage_2(function_to_call, function_args, emp_id, index_dict, index_meter_dict):
    function_response = []
    receive_code = []
    result = []
    # 参数下发时存在下发列表情况，非一个方法及指标list
    for function, function_args_input in zip(function_to_call, function_args):
        function_response_temp = None
        receive_code_temp = 100
        function_std_param = function(function_args_input, emp_id)
        result.append(function_std_param)
    return result

@trace_log
def cwfxkq_normalize(query_excutable_item:dict):

    # 参数赋值
    emp_id = query_excutable_item.get("emp_id")
    function_name = query_excutable_item.get("function")  # 获取function字段用于路由
    function_args = query_excutable_item.get("function_args")
    query_index_dict = query_excutable_item.get("query_index_dict")
    chat_label = query_excutable_item.get("chat_label")
    query_index_meter_dict = query_excutable_item.get("query_index_meter_dict")
    vector_store = query_excutable_item.get("vector_store", {})
    embedding_service = query_excutable_item.get("embedding_service", {})
    index_config = query_excutable_item.get("index_config", [])

    # 一阶段：原有参数标准化初始化函数执行
    function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all = cwfxkq_param_std(
        emp_id, function_args, query_index_dict, chat_label, query_index_meter_dict, vector_store, embedding_service, index_config)
    stage_1_result = {
        "function_args_list_new": function_args_list_new,
        "index_dict_new": index_dict_new,
        "index_meter_dict_new": index_meter_dict_new,
        "function_args_list_new_all": function_args_list_new_all,
        "emp_id": emp_id
    }

    # 二阶段：参数标准化函数调用准备，使用function_name路由，从stage_1_result中获取数据
    logger.info(f"cwfxkq scene参数标准化一阶段出参为 {stage_1_result}")
    stage_2_result = cwfxkq_param_std_stage_2(
        [available_funcs_cwfxkq.get(function_name)],
        stage_1_result["function_args_list_new"],
        stage_1_result["emp_id"],
        stage_1_result["index_dict_new"],
        stage_1_result["index_meter_dict_new"]
    )
    logger.info(f"cwfxkq scene参数标准化二阶段出参为 {stage_2_result}")
    return {
        "input": query_excutable_item,
        "stage_1_result": stage_1_result,
        "stage_2_result": stage_2_result
    }


def batch_cwfxkq_normalize(query_excutable_items):
    # 对于多个函数，进行循环标准化
    normalize_scene_result = [cwfxkq_normalize(query_excutable_item) for query_excutable_item in query_excutable_items]
    return normalize_scene_result


if __name__ == "__main__":
    test_item = {
        "emp_id" : "12050308",
        "function_args" : [{'kpi_name': ['净利润行业均值（上市公司）', '净利润客群均值（行内客户）'], 'hy_name': ['应用软件开发行业'], 'cust_scale_name': [], 'statis_dt': '20241231', 'index_value_n': '', 'orderBy': '','limit': '', 'meter': '无'}],
        "query_index_dict" : {'净利润行业均值（上市公司）': 'd0205518', '净利润行业均值（行内客户）': 'gd0205518', '净利润客群均值（行内客户）': 'hd0205518', '营业收入行业均值（上市公司）': 'd0200218', '扣非净利润行业均值（上市公司）': 'e0700218', '营业利润行业均值（上市公司）': 'd0204318', '扣非净利润行业均值（行内客户）': 'ge0700218', '利润总额行业均值（上市公司）': 'd0205018', '扣非净利润客群均值（行内客户）': 'he0700218', '利润总额客群均值（行内客户）': 'hd0205018', '营业利润客群均值（行内客户）': 'hd0204318', '净利润增长率（%）客群均值（行内客户）': 'he0500718'},
        "chat_label" : "cwfxkq_index",
        "query_index_meter_dict":{'d0205518': '元', 'gd0205518': '元', 'hd0205518': '元','d0200218': '元', 'e0700218': '无', 'd0204318': '元', 'ge0700218': '元', 'd0205018': '元', 'he0700218': '元', 'hd0205018': '元', 'hd0204318': '元', 'he0500718': '百分比'}
    }
    final_result = batch_cwfxkq_normalize([test_item])
    print(final_result)
    # function_args_list_new, index_dict_new, index_meter_dict_new = cwfxkq_param_std(emp_id, function_args, query_index_dict, chat_label, query_index_meter_dict)
    # print(function_args_list_new)
    # print("\n")
    # print(index_dict_new)
    # print("\n")
    # print(index_meter_dict_new)
    # function_of_task = available_funcs_cwfxkq.get("get_index_cwfxkq")
    # result = cwfxkq_param_std_stage_2([available_funcs_cwfxkq.get("get_index_cwfxkq")], function_args_list_new, emp_id, index_dict_new, index_meter_dict_new)
    # print(result)


# src.cwfxkq_index.cwfxkq_normalizer