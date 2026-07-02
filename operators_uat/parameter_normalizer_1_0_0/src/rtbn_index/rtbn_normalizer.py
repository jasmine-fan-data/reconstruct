import json
from datetime import datetime, timedelta

from loguru import logger
from log import trace_log
from error_tracker import add_error

from conf.all_params import *
from src.Hybase_retrieve_func import retrieve_index, retrieve_up_org_with_id, retrieve_level_with_id, \
    retrieve_down_org_with_name, retrieve_org
from utils import format_currency, flatten_dict_list
from conf.all_params import GGXX_RULE_NAME, GGXX_TOKEN_INFO
from utils import api_send_ggxx
import copy


# 经营晨报查询：输入指标维度、指标、机构id、日期、接口类型、用户id。根据方法get_operation_morning返回：日期、指标、机构id、指标值、指标值比上日、指标值比上月、指标值比上年
# 指标维度：仅支持kpi_value-指标值,kpi_diff_d-指标值比上日,kpi_diff_m-指标值比上月,kpi_diff_y-指标值比上年 这四个的自由组合，其他输入为非法
def get_operation_morning(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_OPERATION_MORNING_NEWS"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_OPERATION_MORNING_NEWS"]

    statis_dt = time_10min(function_args["statis_dt"], 0, 'morning')

    if not statis_dt:
        statis_dt = function_args["statis_dt"]

    if len(function_args["kpi_id"]) > 0:
        function_args_input = {'kpi_dimension': "kpi_value,kpi_diff_d,kpi_diff_m,kpi_diff_y",
                               'kpi_id': function_args["kpi_id"],
                               'org_id': function_args["org_id"],
                               'statis_dt': statis_dt,
                               'type': "morning",
                               'user_id': emp_id
                               }

        return function_args_input
    else:
        logger.warning(f"{emp_id}-get_operation_morning指标提取为空")
        return {}


# 时讯指标查询：输入指标维度、指标、机构id、日期、接口类型、用户id。根据方法get_operation_news返回：日期、指标、机构id、指标值、指标值比上日、指标值比上月、指标值比上年
# 指标维度：仅支持kpi_value-指标值,kpi_diff_d-指标值比上日,kpi_diff_m-指标值比上月,kpi_diff_y-指标值比上年 这四个的自由组合，其他输入为非法
def get_operation_news(function_args, emp_id):
    # 设置RuleName&token
    rule_name = GGXX_RULE_NAME["RULE_NAME_GET_OPERATION_MORNING_NEWS"]
    token = GGXX_TOKEN_INFO["TOKEN_GET_OPERATION_MORNING_NEWS"]
    if len(function_args["kpi_id"]) > 0:
        # 对时间进行特殊处理
        # （1）如用户提问没有具体时间，即返回当前时点整10分的最新数据（10分钟已更新，如当前的10分钟未查到，则往前推10分钟）；
        # （2）如用户提问问具体某一日数据，则返回后一天0点数据，如2025年12月15日指标数据，则返回2025年12月15日0点数据。
        logger.info(f'调用每取时间10分的上一个的整数statis_dt:{function_args["statis_dt"]}')
        statis_dt = time_10min(function_args["statis_dt"], 0,"news", )
        logger.info(f'时间处理完毕后的statis_dt:{statis_dt}')
        function_args_input = {'kpi_dimension': "kpi_value,kpi_diff_d,kpi_diff_m,kpi_diff_y",
                               'kpi_id': function_args["kpi_id"],
                               'org_id': function_args["org_id"],
                               'statis_dt': statis_dt,
                               'type': "news",
                               'user_id': emp_id
                               }

        return function_args_input
    else:
        logger.warning(f"{emp_id}-get_operation_news指标提取为空")
        return {}


def time_10min(Year_Month_Day: str, Back_10Min: int, Get_Type: str):
    """
    1、经营晨报此函数的功能：经营晨报如果时间是当天，需要把时间改为前一天。例如如果当天是“20260304 00：00：00”则把时间改为“20260303 00：00：00”

    2、经营时讯此函数的功能：
    对时间进行特殊处理
   （1）如用户提问没有具体时间，即返回当前时点整10分的最新数据（10分钟已更新，如当前的10分钟未查到，则往前推10分钟）；
   （2）如用户提问问具体某一日数据，则返回后一天0点数据，如2025年12月15日指标数据，则返回2025年12月15日0点数据。
    参数：
        Year_Month_Day：日期字符串,格式要求为"YYYY-MM-DD"
        Back_10Min:向前提前的分钟数。参数值为0-不提前，10-提前10分钟，20-提前20分钟
    返回：
        str：符合要求的时间字符串，格式要求是"YYYY-MM-DD"
    """
    logger.info(f'调用每取时间10分的上一个的整数Year_Month_Day:{Year_Month_Day}+{type(Year_Month_Day)}')
    # 参数校验：确保非空/非NULL
    if not Year_Month_Day or Year_Month_Day.strip() == "":
        logger.info(f'日期Year_Month_Day传入为空:{Year_Month_Day}')
        return
    # 解析传入的日期字符串（确保格式正确）
    try:
        input_date = datetime.strptime(Year_Month_Day.strip(), '%Y-%m-%d %H:%M:%S').date()

    except ValueError:
        logger.info(f'日期Year_Month_Day传入格式错误，需要为“YYYY-MM-DD HH:MM:SS”,现在输入的格式为{Year_Month_Day}')
        return
    # 获取服务器当前日期（本地系统日期）

    server_date = datetime.now().date()

    # 规则判断与处理
    if input_date != server_date:
        # 规则1：日期不同，返回传入日期后一天的00：00：00（如用户提问问具体某一日数据，则返回后一天0点数据，如2025年12月15日指标数据，则返回2025年12月15日0点数据。）
        # next_day = input_date + timedelta(days=1)
        # logger.info(f'next_day的值为{next_day}')
        return f"{input_date.strftime('%Y-%m-%d')} 00:00:00"
    else:
        if Get_Type == 'morning':
            # 经营晨报如果时间是当天，需要把时间改为前一天。例如如果当天是“20260304 00：00：00”则把时间改为“20260303 00：00：00”
            now = datetime.now()
            # 计算分钟数除以10的商，得到整10分钟的基数（例如17分--1；7分--0），后续根据函数传入的偏移量Back_10Min调节。
            target_time = (now - timedelta(days=1)).date()
            logger.info(f'target_time的值为{target_time}')
            return target_time.strftime('%Y-%m-%d %H:%M:%S')
        else:
            # 规则2：日期相同，计算当前时间的整10分钟（不足提取前一个）
            now = datetime.now()
            # 计算分钟数除以10的商，得到整10分钟的基数（例如17分--1；7分--0），后续根据函数传入的偏移量Back_10Min调节。
            ten_minute_base = (now.minute // 10) * 10 - Back_10Min
            # 构造目标时间（小时不变，分钟为整10分，秒，微妙置为0）
            target_time = now.replace(minute=ten_minute_base, second=0, microsecond=0)

            logger.info(f'target_time的值为{target_time}')
            return target_time.strftime('%Y-%m-%d %H:%M:%S')


def rtbn_param_std_stage_2(function_to_call, function_args, emp_id, index_dict, index_meter_dict):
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
def org_stand(emp_id, branch_name_list: list, chat_label: str, vector_store: dict = None,
              embedding_service: dict = None, index_config: list = None):
    """
    机构标准化
    branch_name_list为机构list
    """
    org_id_list_temp = []
    branch_name_temp = []
    for org_name in branch_name_list:
        filter_expr = """extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"label_1_id\\\": \\\"rtbn_index\\\"\")"""
        org, org_id = retrieve_org(emp_id, org_name, filter_expr, vector_store, embedding_service, index_config)
        org_id = ','.join(org_id)
        org_id_list_temp.append(org_id)
        org = ','.join(org)
        branch_name_temp.append(org)
    org_id_list = ','.join([item for item in org_id_list_temp if item])
    branch_name_list = ','.join([item_name for item_name in branch_name_temp if item_name])
    return org_id_list, branch_name_list


@trace_log
def hy_stand(emp_id, hy_name_list: list, chat_label: str, vector_store: dict = None, embedding_service: dict = None,
             index_config: list = None):
    hy_id_list_temp = []
    hy_name_list_temp = []
    for hy_name in hy_name_list:
        filter_expr = """extra:(\"\\\"knowledge_type\\\": \\\"HY\\\"\" AND \"\\\"label_1_id\\\": \\\"rtbn_index\\\"\")"""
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
            valid_dates.append(dt.strftime('%Y-%m-%d %H:%M:%S'))
        except ValueError:
            continue

    result = ','.join(valid_dates)
    if not result:
        today = datetime.now()
        last_month_end = (today.replace(day=1) - timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')
        result = last_month_end
    return result


def kpi_dimension_stand(emp_id, kpi_dimension_list: list, chat_label: str):
    """
    指标维度标准化:仅支持kpi_value-指标值,kpi_diff_d-指标值比上日,kpi_diff_m-指标值比上月,kpi_diff_y-指标值比上年 这四个的自由组合，其他输入为非法
    kpi_dimension_list为指标维度list
    """
    kpi_dimension_id_list_temp = []
    kpi_dimension_name_temp = []
    for kpi_dimension_name in kpi_dimension_list:

        if kpi_dimension_name == '指标值':
            kpi_dimension_id = ''.join('kpi_value')
            kpi_dimension_id_list_temp.append(kpi_dimension_id)
            kpi_dimension_name = ''.join(kpi_dimension_name)
            kpi_dimension_name_temp.append(kpi_dimension_name)
        elif kpi_dimension_name == '指标值比上日':
            kpi_dimension_id = ''.join('kpi_diff_d')
            kpi_dimension_id_list_temp.append(kpi_dimension_id)
            kpi_dimension_name = ''.join(kpi_dimension_name)
            kpi_dimension_name_temp.append(kpi_dimension_name)
        elif kpi_dimension_name == '指标值比上月':
            kpi_dimension_id = ''.join('kpi_diff_m')
            kpi_dimension_id_list_temp.append(kpi_dimension_id)
            kpi_dimension_name = ''.join(kpi_dimension_name)
            kpi_dimension_name_temp.append(kpi_dimension_name)
        elif kpi_dimension_name == '指标值比上年':
            kpi_dimension_id = ''.join('kpi_diff_y')
            kpi_dimension_id_list_temp.append(kpi_dimension_id)
            kpi_dimension_name = ''.join(kpi_dimension_name)
            kpi_dimension_name_temp.append(kpi_dimension_name)

    kpi_dimension_id_list = ','.join([item for item in kpi_dimension_id_list_temp if item])
    kpi_dimension_name = ','.join([item_name for item_name in kpi_dimension_name_temp if item_name])
    return kpi_dimension_id_list, kpi_dimension_name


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
def orgsub_stand(emp_id, branch_name_list: list, chat_label: str, vector_store: dict = None,
                 embedding_service: dict = None, index_config: list = None):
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
            org_filter = f"""extra:(\"\\\"knowledge_type\\\": \\\"ORG\\\"\" AND \"\\\"label_1_id\\\": \\\"rtbn_index\\\"\")"""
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
                es_orgsub_id_single, es_orgsub_single = retrieve_down_org_with_name(emp_id, vector_store, index_config,
                                                                                    org_item)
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
def org_lev_stand(branch_id_list: list, chat_label: str, emp_id, vector_store, index_config):
    """
       根据机构id查询机构等级
       branch_id_list为机构list
       """
    org_id_list_temp = []
    org_lev_temp = []
    for org_id in branch_id_list:
        org_id, org_lev = retrieve_level_with_id(emp_id, vector_store, index_config, org_id)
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
def org_info_stand(org_id_list: list, chat_label: str, emp_id, vector_store, index_config):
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
def param_std_string(emp_id, function_args, index_dict, chat_label, index_meter_dict, vector_store: dict = None,
                     embedding_service: dict = None, index_config: list = None):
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

        logger.info(f"index_dict的值是：{index_dict}")
        logger.info(f"index_meter_dict的值是：{index_meter_dict}")
        logger.info(f"function_args_new的值是：{function_args_new}")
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
        org_id_list, org_name_list = org_stand(emp_id, function_args_new["org_name"], chat_label, vector_store,
                                               embedding_service, index_config)
        if not org_id_list:
            org_id_list = '9900'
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
        org_id_list, org_name_list = orgsub_stand(emp_id, function_args_new["orgsub"], chat_label, vector_store,
                                                  embedding_service, index_config)
        function_args_new["org_id"] = org_id_list
        function_args_new["org_name"] = org_name_list
        function_args_all["org_id"] = org_id_list
        function_args_all["org_name"] = org_name_list
    if "lev3_org_name" in function_args_new:
        lev3_id_list, lev3_org_name_list = org_stand(emp_id, function_args_new["lev3_org_name"], chat_label,
                                                     vector_store, embedding_service, index_config)
        function_args_new["lev3_org_name"] = lev3_org_name_list
        function_args_new["lev3_org_id"] = lev3_id_list
        lev3_id_list, lev2_org_name_list = org_info_stand(lev3_id_list.split(','), chat_label, emp_id, vector_store,
                                                          index_config)
        function_args_new["lev2_org_name"] = lev2_org_name_list.split(',')

    if "lev2_org_name" in function_args_new:
        lev2_id_list, lev2_org_name_list = org_stand(emp_id, function_args_new["lev2_org_name"], chat_label,
                                                     vector_store, embedding_service, index_config)
        lev2_id_list_temp, org_lev_list = org_lev_stand(lev2_id_list.split(','), chat_label, emp_id, vector_store,
                                                        index_config)
        function_args_new["lev2_org_name"] = lev2_org_name_list
        function_args_new["lev2_org_id"] = lev2_id_list
        function_args_new["org_lev_cd"] = org_lev_list
    if "kpi_dimension" in function_args_new:
        kpi_dimension_id_list, kpi_dimension_name_list = kpi_dimension_stand(emp_id, function_args_new["kpi_dimension"],
                                                                             chat_label)
        function_args_new["kpi_dimension_id"] = kpi_dimension_id_list
        function_args_new["kpi_dimension_name"] = kpi_dimension_name_list
    return function_args_new, index_dict_new, index_meter_dict_new, function_args_all


def rtbn_param_std(emp_id, function_args_list: list, index_dict, chat_label, index_meter_dict,
                   vector_store: dict = None, embedding_service: dict = None, index_config: list = None):
    """列表内都更新参数"""
    function_args_list_new = []
    function_args_list_new_all = []
    index_dict_new = None
    index_meter_dict_new = None
    for item in function_args_list:
        item_new, index_dict_new, index_meter_dict_new, item_all = param_std_string(emp_id, item, index_dict,
                                                                                    chat_label,
                                                                                    index_meter_dict, vector_store,
                                                                                    embedding_service, index_config)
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


available_funcs_rtbn = {
    "get_operation_morning": get_operation_morning,
    "get_operation_news": get_operation_news
}


@trace_log
def rtbn_normalize(query_excutable_item: dict):
    """rtbn场景单条数据标准化"""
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
    function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all = rtbn_param_std(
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
    logger.info(f"rtbn scene参数标准化一阶段出参为 {stage_1_result}")
    stage_2_result = rtbn_param_std_stage_2(
        [available_funcs_rtbn.get(function_name)],
        function_args_list_new, emp_id, index_dict_new, index_meter_dict_new)
    logger.info(f"rtbn scene参数标准化二阶段出参为 {stage_2_result}")

    return {
        "input": query_excutable_item,
        "stage_1_result": stage_1_result,
        "stage_2_result": stage_2_result
    }


def batch_rtbn_normalize(query_excutable_items):
    """rtbn场景批量标准化"""
    return [rtbn_normalize(item) for item in query_excutable_items]


if __name__ == "__main__":
    print("\n")
