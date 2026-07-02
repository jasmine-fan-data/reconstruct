import json
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
from log import logger, trace_log
from numpy.ma import argmin

from conf.all_params import token_get_mdi_index, rule_name_get_mdi_index
from src.Hybase_retrieve_func import retrieve_index, retrieve_org
from utils import TimeParam
from error_tracker import add_error
import copy




def get_last_year_date(statis_dt_list: list):
    new_date_list = []
    if statis_dt_list:
        for dt in statis_dt_list:
            orig_date = datetime.strptime(dt, "%Y-%m-%d")
            new_date_year = orig_date.year - 1
            new_date = datetime(new_date_year, orig_date.month, 1) + relativedelta(day=31)
            new_date_list.append(new_date.strftime('%Y-%m-%d'))
    return new_date_list


def get_next_year_date(statis_dt_list: list):
    new_date_list = []
    if statis_dt_list:
        for dt in statis_dt_list:
            orig_date = datetime.strptime(dt, "%Y-%m-%d")
            new_date_year = orig_date.year + 1
            new_date = datetime(new_date_year, orig_date.month, 1) + relativedelta(day=31)
            new_date_list.append(new_date.strftime('%Y-%m-%d'))
    return new_date_list


def change_dt_list(statis_dt_list: list):
    time_param = TimeParam(current_date=datetime.now().date())
    statis_date_list = [datetime.strptime(d.strip(), "%Y-%m-%d") for d in statis_dt_list]
    avail_date_list = [datetime.strptime(d.strip(), "%Y%m%d") for d in time_param.last_6years_list]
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


def stand_dt_list(statis_dt_list: list):
    time_param = TimeParam(current_date=datetime.now().date())
    new_dt_list = []
    state = None
    statis_date_list = [datetime.strptime(d.strip(), "%Y-%m-%d") for d in statis_dt_list]
    avail_date_list = [datetime.strptime(d.strip(), "%Y%m%d") for d in time_param.last_6years_list]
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


def cwfx_gen_req_param_of_mdiapi(pt_dt, statis_dt_tuple, idy_cd_tuple, idx_cd_tuple, idx_val, order_by, limit, send_global_seq_no, emp_id):
    where_param_list = [f"pt_dt = '{pt_dt}' "]
    if statis_dt_tuple:
        where_param_list.append(f"idx_dt in {statis_dt_tuple} ")
    if idy_cd_tuple:
        where_param_list.append(f"idy_cd in {idy_cd_tuple} ")
    if idx_cd_tuple:
        where_param_list.append(f"idx_cd in {idx_cd_tuple} ")
    if idx_val:
        if '<' in idx_val:
            idx_val = idx_val.replace('<', '&lt;')
        elif '>' in idx_val:
            idx_val = idx_val.replace('>', '&gt;')
        where_param_list.append(f"idx_val {idx_val} ")
    where_param = "and ".join(param for param in where_param_list)

    if order_by:
        order_by = 'COCAZ00010013BA1001M ' + order_by

    function_args_input = {
        'mdiId': 'COCAZ00010013BA1001M',
        'selectWD': 'idx_name,idx_cd,idy_name,idx_dt',
        'selectDL': '000',
        'whereParam': where_param,
        'orderBy': order_by if order_by else '',
        'limit': limit,
        'serialNo': send_global_seq_no
    }
    return function_args_input


def get_index_cwfx(function_args_std, emp_id):
    import random
    idy_cd_tuple = ""
    idx_cd_tuple = ""
    statis_dt_tuple = ""
    statis_dt_list = []
    pt_dt = str(date.today() - timedelta(days=2))
    # 到PROD需要注掉下一行
    pt_dt = "2025-07-30"
    current_date = date.today().strftime('%Y%m%d')
    send_global_seq_no = current_date + datetime.now().strftime('%H%M%S%f') + str(random.randint(10, 99))

    statis_dts = function_args_std.get('statis_dt', "")
    if statis_dts:
        statis_dt_list = function_args_std['statis_dt'].split(',')
        statis_dt_list = [datetime.strptime(statis_dt, '%Y%m%d').strftime("%Y-%m-%d") for statis_dt in statis_dt_list]
        if len(statis_dt_list) == 1:
            statis_dt_tuple = f"('{statis_dt_list[0]}')"
        else:
            statis_dt_tuple = tuple(statis_dt_list)

    idy_cds = function_args_std.get("hy_id", "")
    if idy_cds:
        idy_cd_list = function_args_std['hy_id'].split(',')
        if len(idy_cd_list) == 1:
            idy_cd_tuple = f"('{idy_cd_list[0]}')"
        else:
            idy_cd_tuple = tuple(idy_cd_list)

    idx_cds = function_args_std.get('kpi_id', "")
    if idx_cds:
        idx_cd_list = idx_cds.split(',')
        if len(idx_cd_list) == 1:
            idx_cd_tuple = f"('{idx_cd_list[0]}')"
        else:
            idx_cd_tuple = tuple(idx_cd_list)

    idx_val = function_args_std.get("idx_val", "")
    order_by = function_args_std.get("orderBy", "")
    limit = function_args_std.get("limit", "")

    api_param = cwfx_gen_req_param_of_mdiapi(pt_dt, statis_dt_tuple, idy_cd_tuple, idx_cd_tuple, idx_val, order_by, limit, send_global_seq_no, emp_id)
    return api_param


def index_stand(emp_id, index_list: list, index_dict: dict, chat_label: str, index_meter_dict):
    index_id_list_temp = []
    index_name_list_temp = []
    index_meter_list_temp = []
    index_id_list_fin = ''
    index_name_list = ''
    index_meter_list_fin = ''
    for index_name in index_list:
        find_it = False
        for key, value in index_dict.items():
            if key == index_name:
                find_it = True
                index_id_list_temp.append(value)
                index_name_list_temp.append(key)
                index_meter_list_temp.append(index_meter_dict[value])
        if not find_it:
            index_dict_inner, ret, index_dict_meter_inner = retrieve_index(emp_id, index_name, 5, chat_label)
            index_dict_inner_new = {}
            index_dict_meter_inner_new = {}
            if ret:
                first_element = ret[0]
                if first_element in index_dict_inner:
                    index_dict_inner_new[first_element] = index_dict_inner[first_element]
                    index_id_list_temp.append(index_dict_inner_new[first_element])
                    index_dict_meter_inner_new[index_dict_inner_new[first_element]] = index_dict_meter_inner[index_dict_inner_new[first_element]]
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


def statis_dt_stand(date_string: str) -> str:
    def is_leap_year(year_in):
        return (year_in % 4 == 0 and year_in % 100 != 0) or (year_in % 400 == 0)

    dates = date_string.split(',')
    valid_dates = []
    for date_item in dates:
        try:
            year = int(date_item[:4])
            month = int(date_item[4:6])
            day = int(date_item[6:])
            if month == 2:
                max_day = 29 if is_leap_year(year) else 28
            elif month in [4, 6, 9, 11]:
                max_day = 30
            else:
                max_day = 31
            if day > max_day:
                day = max_day
            dt = datetime(year, month, day)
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
    hy_id_list_temp = []
    hy_name_list_temp = []
    for hy_name in hy_name_list:
        hy, hy_id = retrieve_org(emp_id, hy_name, """extra:(\"\\\"knowledge_type\\\": \\\"HY\\\"\" AND \"\\\"label_1_id\\\": \\\"cwfx_index\\\"\")""", vector_store, embedding_service, index_config)
        hy_id = ','.join(hy_id)
        hy_id_list_temp.append(hy_id)
        hy = ','.join(hy)
        hy_name_list_temp.append(hy)
    hy_id_list = ','.join([item for item in hy_id_list_temp if item])
    hy_name_list = ','.join([item_name for item_name in hy_name_list_temp if item_name])
    return hy_id_list, hy_name_list

@trace_log
def param_std_string(emp_id, function_args, index_dict, chat_label, index_meter_dict, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    index_dict_new = None
    index_meter_dict_new = None
    function_args_new = function_args.copy()
    function_args_all = {}
    if "statis_dt" in function_args_new:
        statis_dt_list = statis_dt_stand(function_args_new["statis_dt"])
        function_args_new["statis_dt"] = statis_dt_list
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
    if "hy_name" in function_args_new:
        hy_id_list, hy_name_list = hy_stand(emp_id, function_args_new["hy_name"], chat_label, vector_store, embedding_service, index_config)
        function_args_new["hy_id"] = hy_id_list
        function_args_new["hy_name"] = hy_name_list
        function_args_all["hy_id"] = hy_id_list
        function_args_all["hy_name"] = hy_name_list
    return function_args_new, index_dict_new, index_meter_dict_new, function_args_all


@trace_log
def cwfx_param_std(emp_id, function_args_list: list, index_dict, chat_label, index_meter_dict, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    function_args_list_new = []
    function_args_list_new_all = []
    index_meter_dict_new = None
    index_dict_new = None
    for item in function_args_list:
        item_new, index_dict_new, index_meter_dict_new, item_all = param_std_string(emp_id, item, index_dict, chat_label, index_meter_dict, vector_store, embedding_service, index_config)
        function_args_list_new.append(item_new)
        function_args_list_new_all.append(item_all)
    return function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all


available_funcs_cwfx = {
    "get_index_cwfx": get_index_cwfx
}


@trace_log
def cwfx_param_std_stage_2(function_to_call, function_args, emp_id, index_dict, index_meter_dict):
    result = []
    for function, function_args_input in zip(function_to_call, function_args):
        function_std_param = function(function_args_input, emp_id)
        result.append(function_std_param)
    return result

@trace_log
def cwfx_normalize(query_excutable_item: dict):
    emp_id = query_excutable_item.get("emp_id")
    function_name = query_excutable_item.get("function")
    function_args = query_excutable_item.get("function_args")
    query_index_dict = query_excutable_item.get("query_index_dict")
    chat_label = query_excutable_item.get("chat_label")
    query_index_meter_dict = query_excutable_item.get("query_index_meter_dict")
    vector_store = query_excutable_item.get("vector_store", {})
    embedding_service = query_excutable_item.get("embedding_service", {})
    index_config = query_excutable_item.get("index_config", [])

    # 一阶段：原有参数标准化初始化函数执行
    function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all = cwfx_param_std(
        emp_id, function_args, query_index_dict, chat_label, query_index_meter_dict, vector_store, embedding_service, index_config)
    stage_1_result = {
        "function_args_list_new": function_args_list_new,
        "index_dict_new": index_dict_new,
        "index_meter_dict_new": index_meter_dict_new,
        "function_args_list_new_all": function_args_list_new_all,
        "emp_id": emp_id
    }

    # 二阶段：参数标准化函数调用准备，使用function_name路由
    logger.info(f"cwfx scene参数标准化一阶段出参为 {stage_1_result}")
    stage_2_result = cwfx_param_std_stage_2(
        [available_funcs_cwfx.get(function_name)], function_args_list_new, emp_id, index_dict_new, index_meter_dict_new)
    logger.info(f"cwfx scene参数标准化二阶段出参为 {stage_2_result}")
    return {
        "input": query_excutable_item,
        "stage_1_result": stage_1_result,
        "stage_2_result": stage_2_result
    }

@trace_log
def batch_cwfx_normalize(query_excutable_items):
    normalize_scene_result = [cwfx_normalize(query_excutable_item) for query_excutable_item in query_excutable_items]
    return normalize_scene_result


if __name__ == "__main__":
    test_item = {
        "emp_id": "12050308",
        "function_args": [{'kpi_name': ['净利润行业均值'], 'hy_name': ['应用软件开发行业'], 'statis_dt': '20241231', 'idx_val': '', 'orderBy': '', 'limit': '', 'meter': '无'}],
        "query_index_dict": {'净利润行业均值': 'd0205518', '营业收入行业均值': 'd0200218'},
        "chat_label": "cwfx_index",
        "query_index_meter_dict": {'d0205518': '元', 'd0200218': '元'}
    }
    final_result = batch_cwfx_normalize([test_item])
    print(final_result)
