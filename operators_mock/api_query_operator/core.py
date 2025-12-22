# -*- coding: utf-8 -*-

"""
api_query_operator 核心逻辑
"""

import json
from datetime import datetime
from dateutil.relativedelta import relativedelta
from log import logger
from esf_client import ESFClient
from response import ESFStatusCode, ESFStatusMessage


def build_mdi_params(function_args, scene):
    """
    构建MDI接口参数
    
    Args:
        function_args: 函数参数（标准化后）
        scene: 场景标识
    
    Returns:
        dict: MDI接口参数
    """
    logger.info(f"构建MDI参数，场景: {scene}")
    
    # 根据不同场景构建参数
    if scene == "cwfx":
        return _build_cwfx_params(function_args)
    elif scene == "cwfxkq":
        return _build_cwfxkq_params(function_args)
    elif scene == "tj_ty":
        return _build_tj_ty_params(function_args)
    elif scene == "ncma":
        return _build_ncma_params(function_args)
    elif scene == "jg":
        return _build_jg_params(function_args)
    else:
        logger.warning(f"未知场景: {scene}, 使用默认参数构建")
        return _build_default_params(function_args)


def _build_cwfx_params(function_args):
    """
    构建财务分析场景参数
    
    参数示例：
    {
        "kpi_id": "COCAZ00010013BA1001M_001,COCAZ00010013BA1001M_002",
        "statis_dt": "20231231",
        "hy_id": "HY001",
        "idx_val": ">100",
        "orderBy": "DESC",
        "limit": "10",
        "meter": "万元"
    }
    """
    # 提取指标ID，用于确定mdiId
    kpi_ids = function_args.get("kpi_id", "").split(",")
    mdi_id = "COCAZ00010013BA1001M"  # 财务分析场景固定的mdiId
    
    # 构建selectWD（查询维度）
    select_wd = "idx_name,idx_cd,idy_name,idy_cd,idx_dt"
    
    # 构建selectDL（查询度量）
    select_dl = mdi_id
    
    # 构建whereParam（查询条件）
    where_conditions = []
    
    # 指标ID条件
    if function_args.get("kpi_id"):
        idx_cd_list = function_args.get("kpi_id").split(",")
        idx_cd_str = ",".join([f"'{cd.strip()}'" for cd in idx_cd_list])
        where_conditions.append(f"idx_cd IN ({idx_cd_str})")
    
    # 日期条件
    if function_args.get("statis_dt"):
        statis_dt_list = function_args.get("statis_dt").split(",")
        if len(statis_dt_list) == 1:
            where_conditions.append(f"idx_dt='{_format_date(statis_dt_list[0])}'")
        else:
            dt_str = ",".join([f"'{_format_date(dt.strip())}'" for dt in statis_dt_list])
            where_conditions.append(f"idx_dt IN ({dt_str})")
    
    # 行业ID条件
    if function_args.get("hy_id"):
        hy_id_list = function_args.get("hy_id").split(",")
        if len(hy_id_list) == 1:
            where_conditions.append(f"idy_cd='{hy_id_list[0]}'")
        else:
            hy_str = ",".join([f"'{hy.strip()}'" for hy in hy_id_list])
            where_conditions.append(f"idy_cd IN ({hy_str})")
    
    # 指标值条件
    if function_args.get("idx_val"):
        idx_val = function_args.get("idx_val")
        # 解析指标值条件：'>100', '<1000', '[100,1000]'
        if idx_val.startswith(">"):
            where_conditions.append(f"{mdi_id}>{idx_val[1:]}")
        elif idx_val.startswith("<"):
            where_conditions.append(f"{mdi_id}<{idx_val[1:]}")
        elif idx_val.startswith("[") and idx_val.endswith("]"):
            # 区间条件
            range_vals = idx_val[1:-1].split(",")
            if len(range_vals) == 2:
                where_conditions.append(f"{mdi_id}>={range_vals[0].strip()} AND {mdi_id}<={range_vals[1].strip()}")
    
    where_param = " AND ".join(where_conditions) if where_conditions else ""
    
    # 构建orderBy（排序）
    order_by = ""
    if function_args.get("orderBy"):
        order_by = f"{mdi_id} {function_args.get('orderBy')}"
    
    # 构建limit（数量限制）
    limit = function_args.get("limit", "")
    
    return {
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": select_dl,
        "whereParam": where_param,
        "orderBy": order_by,
        "limit": limit
    }


def _build_cwfxkq_params(function_args):
    """构建财务客群场景参数"""
    mdi_id = "CWFXKQ_INDEX"
    
    select_wd = "idx_name,idx_cd,kq_name,kq_cd,idx_dt"
    select_dl = mdi_id
    
    where_conditions = []
    
    if function_args.get("kpi_id"):
        where_conditions.append(f"idx_cd='{function_args.get('kpi_id')}'")
    
    if function_args.get("statis_dt"):
        where_conditions.append(f"idx_dt='{_format_date(function_args.get('statis_dt'))}'")
    
    if function_args.get("kq_id"):
        where_conditions.append(f"kq_cd='{function_args.get('kq_id')}'")
    
    where_param = " AND ".join(where_conditions) if where_conditions else ""
    
    return {
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": select_dl,
        "whereParam": where_param,
        "orderBy": "",
        "limit": ""
    }


def _build_tj_ty_params(function_args):
    """构建同业场景参数"""
    mdi_id = "TJ_TY_INDEX"
    
    select_wd = "idx_name,idx_cd,bank_name,bank_cd,idx_dt"
    select_dl = mdi_id
    
    where_conditions = []
    
    if function_args.get("kpi_id"):
        where_conditions.append(f"idx_cd='{function_args.get('kpi_id')}'")
    
    if function_args.get("statis_dt"):
        where_conditions.append(f"idx_dt='{_format_date(function_args.get('statis_dt'))}'")
    
    if function_args.get("bank_id"):
        bank_id_list = function_args.get("bank_id").split(",")
        if len(bank_id_list) == 1:
            where_conditions.append(f"bank_cd='{bank_id_list[0]}'")
        else:
            bank_str = ",".join([f"'{b.strip()}'" for b in bank_id_list])
            where_conditions.append(f"bank_cd IN ({bank_str})")
    
    where_param = " AND ".join(where_conditions) if where_conditions else ""
    
    return {
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": select_dl,
        "whereParam": where_param,
        "orderBy": "",
        "limit": ""
    }


def _build_ncma_params(function_args):
    """构建管会场景参数"""
    mdi_id = "NCMA_INDEX"
    
    select_wd = "idx_name,idx_cd,branch_name,branch_cd,idx_dt"
    select_dl = mdi_id
    
    where_conditions = []
    
    if function_args.get("kpi_id"):
        where_conditions.append(f"idx_cd='{function_args.get('kpi_id')}'")
    
    if function_args.get("statis_dt"):
        where_conditions.append(f"idx_dt='{_format_date(function_args.get('statis_dt'))}'")
    
    if function_args.get("branch_id"):
        where_conditions.append(f"branch_cd='{function_args.get('branch_id')}'")
    
    where_param = " AND ".join(where_conditions) if where_conditions else ""
    
    return {
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": select_dl,
        "whereParam": where_param,
        "orderBy": "",
        "limit": ""
    }


def _build_jg_params(function_args):
    """构建监管场景参数"""
    mdi_id = "JG_INDEX"
    
    select_wd = "idx_name,idx_cd,report_type,idx_dt"
    select_dl = mdi_id
    
    where_conditions = []
    
    if function_args.get("kpi_id"):
        where_conditions.append(f"idx_cd='{function_args.get('kpi_id')}'")
    
    if function_args.get("statis_dt"):
        where_conditions.append(f"idx_dt='{_format_date(function_args.get('statis_dt'))}'")
    
    if function_args.get("report_type"):
        where_conditions.append(f"report_type='{function_args.get('report_type')}'")
    
    where_param = " AND ".join(where_conditions) if where_conditions else ""
    
    return {
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": select_dl,
        "whereParam": where_param,
        "orderBy": "",
        "limit": ""
    }


def _build_default_params(function_args):
    """构建默认参数"""
    return {
        "mdiId": "DEFAULT_MDI",
        "selectWD": "",
        "selectDL": "",
        "whereParam": "",
        "orderBy": "",
        "limit": ""
    }


def _format_date(date_str):
    """
    格式化日期：YYYYMMDD -> YYYY-MM-DD
    
    Args:
        date_str: 日期字符串
    
    Returns:
        str: 格式化后的日期
    """
    if not date_str:
        return ""
    
    # 去除空格
    date_str = date_str.strip()
    
    # 如果已经是 YYYY-MM-DD 格式，直接返回
    if "-" in date_str:
        return date_str
    
    # 如果是 YYYYMMDD 格式，转换为 YYYY-MM-DD
    if len(date_str) == 8 and date_str.isdigit():
        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
    
    return date_str


def query_with_fallback(normalized_params, scene, emp_id, esf_config, max_retry=3):
    """
    带降级策略的查询
    
    Args:
        normalized_params: 标准化后的参数列表
        scene: 场景标识
        emp_id: 员工ID
        esf_config: ESF配置
        max_retry: 最大重试次数
    
    Returns:
        list: 查询结果列表
    """
    results = []
    
    # 初始化ESF客户端
    esf_client = ESFClient(esf_config)
    
    for param_item in normalized_params:
        function_name = param_item.get("function", "")
        function_args = param_item.get("arguments", {})
        
        logger.info(f"查询函数: {function_name}")
        
        # 构建MDI参数
        mdi_params = build_mdi_params(function_args, scene)
        
        # 带降级的查询
        result = _query_with_date_fallback(
            esf_client=esf_client,
            mdi_params=mdi_params,
            function_args=function_args,
            scene=scene,
            emp_id=emp_id,
            max_retry=max_retry
        )
        
        results.append(result)
    
    return results


def _query_with_date_fallback(esf_client, mdi_params, function_args, scene, emp_id, max_retry):
    """
    带日期降级的查询
    
    降级策略：
    1. 第1次：使用原始日期查询
    2. 第2次：如果无数据，尝试上一年同期
    3. 第3次：如果仍无数据，尝试下一年同期
    
    Args:
        esf_client: ESF客户端
        mdi_params: MDI参数
        function_args: 函数参数
        scene: 场景
        emp_id: 员工ID
        max_retry: 最大重试次数
    
    Returns:
        dict: 查询结果
    """
    original_date = function_args.get("statis_dt", "")
    
    for attempt in range(max_retry):
        logger.info(f"第 {attempt + 1} 次查询，日期: {original_date}")
        
        # 调用ESF接口
        response_data, status_code = esf_client.call_mdi_api(
            mdi_params=mdi_params,
            emp_id=emp_id
        )
        
        # 判断查询结果
        if status_code == ESFStatusCode.SUCCESS and response_data.get("data"):
            # 查询成功且有数据
            logger.info(f"查询成功，返回 {len(response_data.get('data', []))} 条数据")
            return response_data
        
        elif status_code == ESFStatusCode.NO_PERMISSION:
            # 无权限，直接返回，不重试
            logger.warning("无权限访问该数据")
            return response_data
        
        elif status_code == ESFStatusCode.DATA_MISSING or not response_data.get("data"):
            # 数据缺失，尝试日期降级
            if attempt < max_retry - 1:
                # 调整日期进行重试
                fallback_date = _get_fallback_date(original_date, attempt + 1)
                if fallback_date:
                    logger.info(f"数据缺失，尝试降级日期: {fallback_date}")
                    function_args["statis_dt"] = fallback_date
                    # 重新构建MDI参数
                    mdi_params = build_mdi_params(function_args, scene)
                else:
                    logger.warning("无法生成降级日期，停止重试")
                    return response_data
            else:
                # 达到最大重试次数
                logger.warning(f"已达到最大重试次数 {max_retry}，返回空结果")
                return response_data
        
        else:
            # 其他错误
            logger.error(f"查询异常，状态码: {status_code}")
            return response_data
    
    # 理论上不会到这里
    return {
        "msg": "查询失败",
        "code": "500",
        "data": []
    }


def _get_fallback_date(original_date, attempt):
    """
    获取降级日期
    
    Args:
        original_date: 原始日期（YYYYMMDD）
        attempt: 尝试次数（1=上一年，2=下一年）
    
    Returns:
        str: 降级日期（YYYYMMDD）
    """
    if not original_date:
        return None
    
    try:
        # 解析日期
        if "-" in original_date:
            date_obj = datetime.strptime(original_date, "%Y-%m-%d")
        else:
            date_obj = datetime.strptime(original_date, "%Y%m%d")
        
        # 根据尝试次数调整日期
        if attempt == 1:
            # 上一年同期
            fallback_date_obj = date_obj - relativedelta(years=1)
        elif attempt == 2:
            # 下一年同期
            fallback_date_obj = date_obj + relativedelta(years=1)
        else:
            return None
        
        # 格式化为YYYYMMDD
        return fallback_date_obj.strftime("%Y%m%d")
    
    except Exception as e:
        logger.error(f"日期降级失败: {str(e)}")
        return None


def handle_error_code(status_code):
    """
    处理错误码，返回友好的错误信息
    
    Args:
        status_code: 状态码
    
    Returns:
        str: 错误信息
    """
    error_messages = {
        ESFStatusCode.INIT: "查询初始化",
        ESFStatusCode.CONNECTION_FAIL: "接口连接失败，请稍后重试",
        ESFStatusCode.ESF_FAIL: "ESF服务异常，请稍后重试",
        ESFStatusCode.EMPTY_RESPONSE: "接口返回为空，请检查参数",
        ESFStatusCode.ANJING_FAIL: "安鲸接口调用失败",
        ESFStatusCode.NO_PERMISSION: "当前暂无权限访问该数据",
        ESFStatusCode.PARTIAL_PERMISSION: "部分数据无权限访问",
        ESFStatusCode.DATA_MISSING: "数据未引入，请检查指标和日期是否正确",
        ESFStatusCode.SUCCESS: "查询成功"
    }
    
    return error_messages.get(status_code, "未知错误")

