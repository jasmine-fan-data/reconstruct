import json
import random
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
from log import logger, trace_log

from conf.all_params import token_get_mdi_index, rule_name_get_mdi_index
from src.Hybase_retrieve_func import retrieve_index, retrieve_org
from utils import TimeParam
from error_tracker import add_error
import copy



def get_new_month_date(statis_dt_list: list, label):
    change_month = 1 if label == "next" else -1
    new_date_list = []
    if statis_dt_list:
        for dt in statis_dt_list:
            orig_date = datetime.strptime(dt, "%Y-%m-%d")
            new_month = orig_date.month + change_month
            if new_month <= 0:
                new_date = datetime(orig_date.year - 1, 12 + new_month, 1) + relativedelta(day=31)
            elif new_month > 12:
                new_date = datetime(orig_date.year + 1, new_month - 12, 1) + relativedelta(day=31)
            else:
                new_date = datetime(orig_date.year, new_month, 1) + relativedelta(day=31)
            new_date_list.append(new_date.strftime('%Y-%m-%d'))
    return new_date_list


def get_new_quarter_date(statis_dt_list: list, label):
    change_quarter = 1 if label == "next" else -1
    new_date_list = []
    if statis_dt_list:
        for dt in statis_dt_list:
            orig_date = datetime.strptime(dt, "%Y-%m-%d")
            now_quarter = orig_date.month // 3 if orig_date.month % 3 == 0 else orig_date.month // 3 + 1
            new_quarter = now_quarter + change_quarter
            new_quarter_month = new_quarter * 3
            if new_quarter_month <= 0:
                last_quarter_date = datetime(orig_date.year - 1, 12 + new_quarter_month, 1) + relativedelta(day=31)
            else:
                last_quarter_date = datetime(orig_date.year, new_quarter_month, 1) + relativedelta(day=31)
            new_date_list.append(last_quarter_date.strftime('%Y-%m-%d'))
    return new_date_list


def stand_date(statis_dt_list: list):
    time_param = TimeParam(current_date=datetime.now().date())
    statis_date_list = [datetime.strptime(d.strip(), "%Y-%m-%d") for d in statis_dt_list]
    mid_avail_date = datetime(datetime.now().date().year - 1, 6, 1) + relativedelta(days=31)
    min_date = min(statis_date_list)
    max_date = max(statis_date_list)
    median_days = (max_date - min_date).days // 2
    mid_date = min_date + timedelta(median_days)
    if mid_date < mid_avail_date:
        label = "next"
    else:
        label = "last"
    if all(d < time_param.last_2year_date for d in statis_date_list):
        change_days = time_param.last_2year_date - max_date
        statis_date_list = [d + change_days for d in statis_date_list]
    elif all(d > time_param.last_4month_date for d in statis_date_list):
        change_days = min_date - time_param.last_4month_date
        statis_date_list = [d - change_days for d in statis_date_list]
    elif any(time_param.last_2year_date <= d <= time_param.last_4month_date for d in statis_date_list):
        pass
    else:
        last_differ_years = min_date.year - time_param.last_year_y
        next_differ_years = max_date.year - time_param.last_2year_y
        if abs(last_differ_years) > abs(next_differ_years):
            statis_date_list = [datetime(d.year - next_differ_years, d.month, 1) + relativedelta(day=31) for d in statis_date_list]
            label = "last"
        else:
            statis_date_list = [datetime(d.year - last_differ_years, d.month, 1) + relativedelta(day=31) for d in statis_date_list]
            label = "next"
    statis_date_list = [datetime(d.year, d.month, 1) + relativedelta(day=31) for d in statis_date_list]
    statis_dt_list = [d.strftime("%Y-%m-%d") for d in statis_date_list]
    return statis_dt_list, label


def jg_gen_req_param_of_mdiapi(mdi_id_list, date_dt_list, branch_id_list, order_by, limit, send_global_seq_no, emp_id, mdi_name_list):
    where_param_list = []
    select_wd = "DATA_DT, ORG_NM"
    mdi_id_str = ",".join(mdi_id_list)

    if date_dt_list:
        if len(date_dt_list) == 1:
            date_dt_str = f"(date'{date_dt_list[0]}')"
        else:
            date_dt = ",".join(f"date '{i}'" for i in date_dt_list)
            date_dt_str = f"({date_dt})"
        where_param_list.append(f"DATA_DT IN {date_dt_str} ")

    if branch_id_list:
        if len(branch_id_list) == 1:
            branch_id_str = f"('{branch_id_list[0]}')"
        else:
            branch_id_str_list = [f"'{i}'" for i in branch_id_list]
            branch_id_str = f"({','.join(branch_id_str_list)})"
        where_param_list.append(f"ORG_NM IN {branch_id_str} ")
    else:
        where_param_list.append(f"ORG_NM IN ('浦发境内')")

    where_param = "AND ".join(param for param in where_param_list)

    if order_by:
        order_by = mdi_id_str + ' ' + order_by
    else:
        order_by = ''

    select_dl = '000,' * len(mdi_id_list)

    function_args_input = {
        'mdiId': mdi_id_str,
        'selectWD': select_wd,
        'selectDL': select_dl,
        'whereParam': where_param,
        'orderBy': order_by,
        'limit': limit,
        'serialNo': send_global_seq_no
    }
    return function_args_input


def get_index_jg(function_args_std, emp_id):
    branch_name_list = []
    branch_id_list = []
    mdi_id_list = []
    mdi_name_list = []
    statis_dt_list = []
    current_date = date.today().strftime('%Y%m%d')
    send_global_seq_no = current_date + datetime.now().strftime('%H%M%S%f') + str(random.randint(10, 99))

    statis_dts = function_args_std.get('statis_dt', "")
    if statis_dts:
        statis_dt_list = statis_dts.split(',')
        statis_dt_list = [datetime.strptime(statis_dt, '%Y%m%d').strftime("%Y-%m-%d") for statis_dt in statis_dt_list]

    # branch_names = function_args_std.get('branch_name', "")
    # if branch_names:
    #     branch_name_list = branch_names.split(',')

    branch_ids = function_args_std.get('branch_id', "")
    if branch_ids:
        branch_id_list = branch_ids.split(',')

    mdi_ids = function_args_std.get("kpi_id", "")
    if mdi_ids:
        mdi_id_list = mdi_ids.split(",")

    mdi_names = function_args_std.get("kpi_name", "")
    if mdi_names:
        mdi_name_list = mdi_names.split(",")

    order_by = function_args_std.get("orderBy", "")
    limit = function_args_std.get("limit", "")

    api_param = jg_gen_req_param_of_mdiapi(mdi_id_list, statis_dt_list, branch_id_list, order_by, limit, send_global_seq_no, emp_id, mdi_name_list)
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
                index_meter_list_temp.append(index_meter_dict.get(value, ''))
        if not find_it:
            index_dict_inner, ret, index_dict_meter_inner = retrieve_index(emp_id, index_name, 5, chat_label)
            index_dict_inner_new = {}
            index_dict_meter_inner_new = {}
            if ret:
                first_element = ret[0]
                if first_element in index_dict_inner:
                    index_dict_inner_new[first_element] = index_dict_inner[first_element]
                    index_id_list_temp.append(index_dict_inner_new[first_element])
                    index_dict_meter_inner_new[index_dict_inner_new[first_element]] = index_dict_meter_inner.get(index_dict_inner_new[first_element], '')
                    index_meter_list_temp.append(index_dict_meter_inner.get(index_dict_inner_new[first_element], ''))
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
def branch_stand(emp_id, branch_name_list: list, chat_label: str, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    branch_id_list_temp = []
    branch_name_list_temp = []
    
    for branch_name in branch_name_list:
        branch, branch_id = retrieve_org(emp_id, branch_name, """extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"label_1_id\\\": \\\"jg_index\\\"\")""", vector_store, embedding_service, index_config)
        branch_id = ','.join(branch_id)
        branch_id_list_temp.append(branch_id)
        branch = ','.join(branch)
        branch_name_list_temp.append(branch)
    branch_id_list_fin = ','.join([item for item in branch_id_list_temp if item])
    branch_name_list_fin = ','.join([item_name for item_name in branch_name_list_temp if item_name])
    return branch_id_list_fin, branch_name_list_fin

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

    if "branch_name" in function_args_new and function_args_new["branch_name"]:
        branch_id_list, branch_name_list = branch_stand(emp_id, function_args_new["branch_name"], chat_label, vector_store, embedding_service, index_config)
        function_args_new["branch_id"] = branch_id_list
        function_args_new["branch_name"] = branch_name_list
        function_args_all["branch_id"] = branch_id_list
        function_args_all["branch_name"] = branch_name_list
    return function_args_new, index_dict_new, index_meter_dict_new, function_args_all


@trace_log
def jg_param_std(emp_id, function_args_list: list, index_dict, chat_label, index_meter_dict, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    function_args_list_new = []
    function_args_list_new_all = []
    index_meter_dict_new = None
    index_dict_new = None
    for item in function_args_list:
        item_new, index_dict_new, index_meter_dict_new, item_all = param_std_string(emp_id, item, index_dict, chat_label, index_meter_dict, vector_store, embedding_service, index_config)
        function_args_list_new.append(item_new)
        function_args_list_new_all.append(item_all)
    return function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all


available_funcs_jg = {
    "get_index_jg": get_index_jg
}


@trace_log
def jg_param_std_stage_2(function_to_call, function_args, emp_id, index_dict, index_meter_dict):
    result = []
    for function, function_args_input in zip(function_to_call, function_args):
        function_std_param = function(function_args_input, emp_id)
        result.append(function_std_param)
    return result


def jg_normalize(query_excutable_item: dict):
    emp_id = query_excutable_item.get("emp_id")
    function_name = query_excutable_item.get("function")
    function_args = query_excutable_item.get("function_args")
    query_index_dict = query_excutable_item.get("query_index_dict")
    chat_label = query_excutable_item.get("chat_label")
    query_index_meter_dict = query_excutable_item.get("query_index_meter_dict", {})
    vector_store = query_excutable_item.get("vector_store", {})
    embedding_service = query_excutable_item.get("embedding_service", {})
    index_config = query_excutable_item.get("index_config", [])

    # 一阶段：原有参数标准化初始化函数执行
    function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all = jg_param_std(
        emp_id, function_args, query_index_dict, chat_label, query_index_meter_dict, vector_store, embedding_service, index_config)
    stage_1_result = {
        "function_args_list_new": function_args_list_new,
        "index_dict_new": index_dict_new,
        "index_meter_dict_new": index_meter_dict_new,
        "function_args_list_new_all": function_args_list_new_all,
        "emp_id": emp_id
    }

    # 二阶段：参数标准化函数调用准备
    logger.info(f"jg scene参数标准化一阶段出参为 {stage_1_result}")
    stage_2_result = jg_param_std_stage_2(
        [available_funcs_jg.get(function_name or "get_index_jg")], function_args_list_new, emp_id, index_dict_new, index_meter_dict_new)
    logger.info(f"jg scene参数标准化二阶段出参为 {stage_2_result}")
    return {
        "input": query_excutable_item,
        "stage_1_result": stage_1_result,
        "stage_2_result": stage_2_result
    }


def batch_jg_normalize(query_excutable_items):
    normalize_scene_result = [jg_normalize(query_excutable_item) for query_excutable_item in query_excutable_items]
    return normalize_scene_result


if __name__ == "__main__":
    test_item = {
        "emp_id": "12050308",
        "function_args": [{'kpi_name': ['资本充足率'], 'branch_name': ['浦发境内'], 'statis_dt': '20241231', 'orderBy': '', 'limit': ''}],
        "query_index_dict": {'资本充足率': 'jg001', '核心一级资本充足率': 'jg002'},
        "chat_label": "jg_index",
        "query_index_meter_dict": {'jg001': '%', 'jg002': '%'}
    }
    final_result = batch_jg_normalize([test_item])
    print(final_result)
