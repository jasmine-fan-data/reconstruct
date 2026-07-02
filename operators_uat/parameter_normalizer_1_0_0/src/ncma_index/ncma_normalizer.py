import json
from datetime import datetime, timedelta

from loguru import logger
from log import trace_log
from error_tracker import add_error

from conf.all_params import *
from src.Hybase_retrieve_func import retrieve_index,retrieve_up_org_with_id,retrieve_level_with_id,retrieve_down_org_with_name,retrieve_org
from utils import format_currency, flatten_dict_list
from conf.all_params import GGXX_RULE_NAME, GGXX_TOKEN_INFO
from utils import api_send_ggxx
import copy



# 单指标排序查询:get_top_branch 根据日期、指标、返回个数，获取符合要求的行
def get_top_branch(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_TOP_BRANCH"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_TOP_BRANCH"]
    if len(function_args["kpi_id"]) > 0:
        function_args_input = {'statis_dt': function_args["statis_dt"],
                               'desc_no': function_args["desc_no"],
                               'kpi_id': function_args["kpi_id"],
                               'emp_id': emp_id,
                               'lev2_org_id': function_args["lev2_org_id"],
                               'org_lev_cd': function_args["org_lev_cd"]
                               }
        return function_args_input
    else:
        receive_msg = ''
        receive_code = 104
        logger.warning(f"{emp_id}-get_top_branch指标提取为空")
        return {}


# 多机构多日期的多指标查询:get_index 根据日期、指标、机构，获取符合要求指标值
def get_index(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_INDEX"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_INDEX"]
    print(function_args)
    function_args_input = {'org_id': function_args["org_id"],
                           'statis_dt': function_args["statis_dt"],
                           'kpi_id': function_args["kpi_id"],
                           'emp_id': emp_id
                           }
    return function_args_input


# 单指标多机构聚合查询,根据日期，指标及多机构查询指标总值
def get_sum_index(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_SUM_INDEX"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_SUM_INDEX"]
    function_args_input = {'statis_dt': function_args["statis_dt"],
                           'org_id': function_args["org_id"],
                           'kpi_id': function_args["kpi_id"],
                           'emp_id': emp_id
                           }
    return function_args_input

# 单指标多机构聚合查询，根据多日期、多条件查询机构情况
def get_branch(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_BRANCH"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_BRANCH"]
    function_args_input = {'statis_dt': function_args["statis_dt"],
                           'kpi_id': function_args["kpi_id"],
                           'range_value': function_args["condition"],
                           'emp_id': emp_id,
                           'org_lev_cd': function_args["org_lev_cd"]
                           }
    return function_args_input


def get_orgsub_index(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_INDEX"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_INDEX"]
    function_args_input = {'statis_dt': function_args["statis_dt"],
                           'org_id': function_args["org_id"],
                           'kpi_id': function_args["kpi_id"],
                           'emp_id': emp_id
                           }
    return function_args_input


# 机构排序查询:get_branch_rank 根据日期、指标、返回全量机构排名，获取分行的实际排名
def get_branch_rank(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_BRANCH_RANK"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_BRANCH_RANK"]
    if len(function_args["kpi_id"]) > 0:
        function_args_input = {'statis_dt': function_args["statis_dt"],
                               'kpi_id': function_args["kpi_id"],
                               'emp_id': emp_id,
                               'org_lev_cd': function_args["org_lev_cd"],
                               'lev2_org_id': function_args["lev2_org_id"],
                               'lev3_org_id': function_args["lev3_org_id"]
                               }
        return function_args_input
    else:
        logger.warning(f"{emp_id}-get_top_branch指标提取为空")
        return None


# 指标增长率排名查询:get_rate_increase_rank 根据指标增长率、返回个数，获取分行/支行/机构的排名
def get_rate_increase_rank(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_RATE_INCREASE_RANK"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_RATE_INCREASE_RANK"]
    if len(function_args["kpi_id"]) > 0:
        function_args_input = {'emp_id': emp_id,
                               'statis_dt': function_args["statis_dt"],
                               'kpi_id': function_args["kpi_id"],
                               'lev2_org_id': function_args["lev2_org_id"],
                               'org_lev_cd': function_args["org_lev_cd"],
                               'desc_no': function_args["desc_no"],
                               }
        return function_args_input

    else:
        receive_msg = ''
        receive_code = 104
        logger.warning(f"{emp_id}- get_rate_increase_rank指标提取为空")
        return None








def ncma_param_std_stage_2(function_to_call, function_args, emp_id, index_dict, index_meter_dict):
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
def org_stand(emp_id, branch_name_list: list, chat_label: str, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """
    机构标准化
    branch_name_list为机构list
    """
    org_id_list_temp = []
    branch_name_temp = []
    for org_name in branch_name_list:
        filter_expr = """extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"label_1_id\\\": \\\"ncma_index\\\"\")"""
        org, org_id = retrieve_org(emp_id, org_name, filter_expr, vector_store, embedding_service, index_config)
        org_id = ','.join(org_id)
        org_id_list_temp.append(org_id)
        org = ','.join(org)
        branch_name_temp.append(org)
    org_id_list = ','.join([item for item in org_id_list_temp if item])
    branch_name_list = ','.join([item_name for item_name in branch_name_temp if item_name])
    return org_id_list, branch_name_list

@trace_log
def hy_stand(emp_id, hy_name_list: list, chat_label: str, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    hy_id_list_temp = []
    hy_name_list_temp = []
    for hy_name in hy_name_list:
        filter_expr = """extra:(\"\\\"knowledge_type\\\": \\\"HY\\\"\" AND \"\\\"label_1_id\\\": \\\"ncma_index\\\"\")"""
        hy, hy_id = retrieve_org(emp_id, hy_name, filter_expr, vector_store, embedding_service, index_config)
        hy_id = ','.join(hy_id)
        hy_id_list_temp.append(hy_id)
        hy = ','.join(hy)
        hy_name_list_temp.append(hy)
    hy_id_list = ','.join([item for item in hy_id_list_temp if item])
    hy_name_list = ','.join([item_name for item_name in hy_name_list_temp if item_name])
    return hy_id_list, hy_name_list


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
def condition_stand(condition_list: str) -> str:
    """
    条件标准化，更新大于小于号
    """
    # 替换大于号
    condition_list_new = condition_list.replace(">", "gt;")
    # 替换小于号
    condition_list_new = condition_list_new.replace("<", "lt;")

    return condition_list_new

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
        except ValueError:
            continue

    result = ','.join(valid_dates)
    if not result:
        today = datetime.now()
        last_month_end = (today.replace(day=1) - timedelta(days=1)).strftime("%Y%m%d")
        result = last_month_end
    return result

@trace_log
def desc_no_stand(desc_no_list: str) -> str:
    try:
        # 尝试将输入值转换为整数
        converted_value = int(desc_no_list)
    except ValueError:
        # 如果转换过程中抛出ValueError异常，
        # 则捕获并返回默认值'3'
        converted_value = 3
    # 返回转换后的整数值或默认值的字符串形式
    return str(converted_value)

@trace_log
def orgsub_stand(emp_id, branch_name_list: list, chat_label: str, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """
    机构标准化，通过es库获取本机构id及名称
    判断是否包含本机构
    通过本指标名称获取下辖机构id
    branch_name_list为机构list
    """
    org_id_list_temp = []
    branch_name_list_temp = []
    for orgsub_name_list in branch_name_list:
        for key, value in orgsub_name_list.items():
            # 查询本机机构
            org_filter = f"""extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"label_1_id\\\": \\\"ncma_index\\\"\")"""
            # org, org_id = retrieve_org(emp_id, key, r'extra:"knowledge_type\"\: \"ORG"', vector_store, embedding_service, index_config)
            org, org_id = retrieve_org(emp_id, key, org_filter, vector_store, embedding_service, index_config)
            org_ori_list = org
            org = ','.join(org)
            org_id = ','.join(org_id)
            # 是否包含本机构
            if value == '0':
                org_id_list_temp.append(org_id)
                branch_name_list_temp.append(org)
            # 查询下辖机构
            # es_orgsub_id, es_orgsub = get_para_id(query=org, index_name=f"index_qa_org_{chat_label}",
            #                                       index_type='org_info', output1_index='id', output2_index='name')
            es_orgsub_id = []
            es_orgsub = []
            for org_item in org_ori_list:
                es_orgsub_id_single, es_orgsub_single = retrieve_down_org_with_name(emp_id,vector_store, index_config, org_item)
                es_orgsub_id += es_orgsub_id_single
                es_orgsub += es_orgsub_single
            es_orgsub_id = ','.join(es_orgsub_id)
            org_id_list_temp.append(es_orgsub_id)
            es_orgsub = ','.join(es_orgsub)
            branch_name_list_temp.append(es_orgsub)
    org_id_list = ','.join([item for item in org_id_list_temp if item])
    org_name_list = ','.join([item_name for item_name in branch_name_list_temp if item_name])
    return org_id_list, org_name_list

@trace_log
def org_lev_stand(branch_id_list: list, chat_label: str,emp_id,vector_store, index_config):
    """
       根据机构id查询机构等级
       branch_id_list为机构list
       """
    org_id_list_temp = []
    org_lev_temp = []
    for org_id in branch_id_list:
        org_id, org_lev =  retrieve_level_with_id(emp_id,vector_store, index_config, org_id)
        # 若机构层级为空则默认为2,赋值下级机构层级
        if org_lev == ['1']:
            org_lev = ['2']
        elif org_lev == ['2']:
            org_lev = ['3']
        elif org_lev == ['3']:
            org_lev = ['4']
        else:
            org_lev = ['2']

        org_id = ','.join(org_id)
        org_id_list_temp.append(org_id)
        org_lev = ','.join(org_lev)
        org_lev_temp.append(org_lev)
    org_id_list = ','.join([item for item in org_id_list_temp if item])
    org_lev_list = ','.join([item_lev for item_lev in org_lev_temp if item_lev])
    return org_id_list, org_lev_list

@trace_log
def org_info_stand(org_id_list: list, chat_label: str,emp_id,vector_store, index_config):
    """
       根据机构id查询机构上级
       branch_id_list为机构list
       """
    org_id_list_temp = []
    org_info_temp = []
    for org_id in org_id_list:
        org_id, org_info = retrieve_up_org_with_id(emp_id, vector_store, index_config, org_id)
        org_id = ','.join(org_id)
        org_id_list_temp.append(org_id)
        org_info = ','.join(org_info)
        org_info_temp.append(org_info)
    org_id_list = ','.join([item for item in org_id_list_temp if item])
    org_info_list = ','.join([item_info for item_info in org_info_temp if item_info])
    return org_id_list, org_info_list


@trace_log
def param_std_string(emp_id, function_args, index_dict, chat_label, index_meter_dict, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """
    对参数完成标准化
    """
    index_dict_new = None
    index_meter_dict_new = None
    function_args_new = function_args.copy()
    function_args_all = {}  # 用于entities_mapping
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

            logger.info(f"function_args_all['kpi_name']的值是：{function_args_all['kpi_name']}")
            logger.info(f"function_args_new['kpi_name']的值是：{function_args_new['kpi_name']}")

            function_args_all["kpi_id"] = ",".join(
                [index_dict[item] for item in function_args_all["kpi_name"].split(",")])

            logger.info(f"function_args_all['kpi_id']的值是：{function_args_all['kpi_id']}")

            function_args_all["meter_type"] = ",".join(
                [index_meter_dict[item] for item in function_args_all["kpi_id"].split(",")])

            logger.info(f"function_args_all['meter_type']的值是：{function_args_all['meter_type']}")

            function_args_new["kpi_id"] = ",".join(
                [index_dict[item] for item in function_args_new["kpi_name"].split(",")])

            logger.info(f"function_args_new['kpi_id']的值是：{function_args_new['kpi_id'] }")

            function_args_new["meter_type"] = ",".join(
                [index_meter_dict[item] for item in function_args_new["kpi_id"].split(",")])

            logger.info(f"function_args_new['meter_type']的值是：{function_args_new['meter_type']}")

        except Exception as e:
            logger.exception(f"kpi_name入参结构问题")
            add_error(e)
            raise ValueError("kpi_name入参结构问题")
            
    # org_name做标准化
    if "org_name" in function_args_new:
        org_id_list, org_name_list = org_stand(emp_id, function_args_new["org_name"], chat_label, vector_store, embedding_service, index_config)
        if not org_id_list:
            org_id_list = '00000001'
            org_name_list = '浦发银行'
        function_args_new["org_id"] = org_id_list
        function_args_new["org_name"] = org_name_list
        function_args_all["org_id"] = org_id_list
        function_args_all["org_name"] = org_name_list
    # 对条件做标准化
    if "condition" in function_args_new:
        condition_new = condition_stand(function_args_new["condition"])
        function_args_new["condition"] = condition_new
    # 对排序标准化
    if "desc_no" in function_args_new:
        desc_no_list = desc_no_stand(function_args_new["desc_no"])
        function_args_new["desc_no"] = desc_no_list
    # 对本机构下辖进行标准化
    if "orgsub" in function_args_new:
        org_id_list, org_name_list = orgsub_stand(emp_id, function_args_new["orgsub"], chat_label, vector_store, embedding_service, index_config)
        function_args_new["org_id"] = org_id_list
        function_args_new["org_name"] = org_name_list
        function_args_all["org_id"] = org_id_list
        function_args_all["org_name"] = org_name_list
    if "lev3_org_name" in function_args_new:
        lev3_id_list, lev3_org_name_list = org_stand(emp_id, function_args_new["lev3_org_name"], chat_label, vector_store, embedding_service, index_config)
        function_args_new["lev3_org_name"] = lev3_org_name_list
        function_args_new["lev3_org_id"] = lev3_id_list
        lev3_id_list, lev2_org_name_list = org_info_stand(lev3_id_list.split(','), chat_label,emp_id,vector_store, index_config)
        function_args_new["lev2_org_name"] = lev2_org_name_list.split(',')

    if "lev2_org_name" in function_args_new:
        lev2_id_list, lev2_org_name_list = org_stand(emp_id, function_args_new["lev2_org_name"], chat_label, vector_store, embedding_service, index_config)
        lev2_id_list_temp, org_lev_list = org_lev_stand(lev2_id_list.split(','), chat_label, emp_id,vector_store, index_config)
        function_args_new["lev2_org_name"] = lev2_org_name_list
        function_args_new["lev2_org_id"] = lev2_id_list
        function_args_new["org_lev_cd"] = org_lev_list
    return function_args_new, index_dict_new, index_meter_dict_new, function_args_all


def ncma_param_std(emp_id, function_args_list: list, index_dict, chat_label, index_meter_dict, vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """列表内都更新参数"""
    function_args_list_new = []
    function_args_list_new_all = []
    index_dict_new = None
    index_meter_dict_new = None
    for item in function_args_list:
        item_new, index_dict_new, index_meter_dict_new, item_all = param_std_string(emp_id, item, index_dict, chat_label,
                                                                          index_meter_dict, vector_store, embedding_service, index_config)
        function_args_list_new.append(item_new)
        function_args_list_new_all.append(item_all)
    return function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all


def param_std(function_args_list: list, index_dict, chat_label, index_meter_dict):
    """列表内都更新参数"""
    function_args_list_new = []
    index_dict_new = None
    index_meter_dict_new = None
    for item in function_args_list:
        item_new, index_dict_new, index_meter_dict_new = param_std_string(item, index_dict, chat_label,
                                                                          index_meter_dict)
        function_args_list_new.append(item_new)
    return function_args_list_new, index_dict_new, index_meter_dict_new




available_funcs_ncma = {
    "get_index": get_index,
    "get_branch": get_branch,
    "get_sum_index": get_sum_index,
    "get_top_branch": get_top_branch,
    "get_orgsub_index": get_orgsub_index,
    "get_branch_rank": get_branch_rank,
    "get_rate_increase_rank": get_rate_increase_rank
}


@trace_log
def ncma_normalize(query_excutable_item: dict):
    """ncma场景单条数据标准化"""
    emp_id = query_excutable_item.get("emp_id")
    function_name = query_excutable_item.get("function")
    function_args = query_excutable_item.get("function_args")
    query_index_dict = query_excutable_item.get("query_index_dict")
    chat_label = query_excutable_item.get("chat_label")
    query_index_meter_dict = query_excutable_item.get("query_index_meter_dict", {})
    vector_store = query_excutable_item.get("vector_store", {})
    embedding_service = query_excutable_item.get("embedding_service", {})
    index_config = query_excutable_item.get("index_config", [])

    # 一阶段：参数标准化
    function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all = ncma_param_std(
        emp_id, function_args, query_index_dict, chat_label, query_index_meter_dict,
        vector_store, embedding_service, index_config)

    stage_1_result = {
        "function_args_list_new": function_args_list_new,
        "index_dict_new": index_dict_new,
        "index_meter_dict_new": index_meter_dict_new,
        "function_args_list_new_all": function_args_list_new_all,
        "emp_id": emp_id
    }

    # 二阶段：使用function_name路由到7个函数之一
    logger.info(f"ncma scene参数标准化一阶段出参为 {stage_1_result}")
    stage_2_result = ncma_param_std_stage_2(
        [available_funcs_ncma.get(function_name)],
        function_args_list_new, emp_id, index_dict_new, index_meter_dict_new)
    logger.info(f"ncma scene参数标准化二阶段出参为 {stage_2_result}")

    return {
        "input": query_excutable_item,
        "stage_1_result": stage_1_result,
        "stage_2_result": stage_2_result
    }


def batch_ncma_normalize(query_excutable_items):
    """ncma场景批量标准化"""
    return [ncma_normalize(item) for item in query_excutable_items]


# ncma_normalize(scene_):


if __name__ == "__main__":
    emp_id = "12050308"
    function_args = [{'org_name': ['浦发银行'], 'statis_dt': '20221231', 'kpi_name': ['存款_余额'], 'meter': '无'}]
    query_index_dict = {
        '全行同业各行个人存款余额': 'RTDEP00010055BA1001M', 
        '浦创贷_余额': 'KJ_PCD_01', 
        '浦投贷_余额': 'KJ_PTD_01', 
        '全行同业各行单位存款余额（亿元）':'CODEP00010064BA1001M',
        '浦银理财新产品销售规模_零售余额': 'KPI050201_01',
        '浦银理财新产品销售规模_公司余额': 'KPI050202_01',
        '浦证通_余额': 'GYL_PZT_01', 
        '浦链通_余额': 'GYL_PLT_01', 
        '浦订通_余额': 'GYL_PDT_01', 
        '浦研贷_余额': 'KJ_PYD_01', 
        '浦销通_余额': 'GYL_PXT_01', 
        '存款_余额': 'IRPT11105_01', 
        '零售存款_余额': 'IRPT11117_01', 
        '公司存款_余额': 'IRPT11116_01', 
        '人民币零售结算存款_余额': 'IRPT111050102_01', 
        '同业存款_余额': 'IRPT1110601_01'
        }
    chat_label = "ncma_index"
    query_index_meter_dict = {
        'RTDEP00010055BA1001M': '亿元', 
        'KJ_PCD_01': '元', 'KJ_PTD_01': '元', 
        'CODEP00010064BA1001M': '亿元', 
        'KPI050201_01': '元', 
        'KPI050202_01': '元', 
        'GYL_PZT_01': '元', 
        'GYL_PLT_01': '元', 
        'GYL_PDT_01': '元', 
        'KJ_PYD_01': '元', 
        'GYL_PXT_01': '元', 
        'IRPT11105_01': '元', 
        'IRPT11117_01': '元', 
        'IRPT11116_01': '元', 
        'IRPT111050102_01': '元', 
        'IRPT1110601_01': '元'
        }
    function_args_list_new, index_dict_new, index_meter_dict_new = ncma_param_std(emp_id, function_args, query_index_dict, chat_label, query_index_meter_dict)
    print(function_args_list_new)
    print("\n")
    print(index_dict_new)
    print("\n")
    print(index_meter_dict_new)
    function_of_task = available_funcs_ncma.get("get_index")
    result = ncma_param_std_stage_2([available_funcs_ncma.get("get_index")], function_args_list_new, emp_id, index_dict_new, index_meter_dict_new)
    print(result)


    