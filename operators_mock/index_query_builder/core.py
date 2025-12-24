# -*- coding: utf-8 -*-

"""
index_query_builder 核心逻辑
根据标准化后的函数参数，构建指标查询接口所需的请求参数
"""

import json
from typing import Dict, List, Any
from .log import logger


def build_index_query(normalized_params: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    构建指标查询参数
    
    遍历 normalized_params，根据每个函数对象的 scene 字段判断接口类型：
    - scene = "ncma" → 构建安鲸接口参数 (request_type = "ggxx")
    - 其他 scene → 构建MDI接口参数 (request_type = "mdi")
    
    Args:
        normalized_params: 标准化后的参数列表
    
    Returns:
        dict: 包含 api_requests 列表的字典
    """
    logger.info(f"开始构建指标查询参数，共 {len(normalized_params)} 个函数")
    
    api_requests = []
    
    for param in normalized_params:
        scene = param.get("scene", "")
        arguments = param.get("arguments", {})
        function_name = param.get("function", "")
        
        logger.info(f"处理函数: {function_name}, 场景: {scene}")
        
        # 根据场景选择接口类型
        if scene == "ncma":
            # 构建安鲸接口参数
            api_request = {
                "request_type": "ggxx",
                "api_params": _build_ggxx_params(arguments),
                "function_info": param
            }
        else:
            # 构建MDI接口参数
            api_request = {
                "request_type": "mdi",
                "api_params": _build_mdi_params(arguments, scene),
                "function_info": param
            }
        
        api_requests.append(api_request)
    
    logger.info(f"构建完成，生成 {len(api_requests)} 个API请求")
    return {"api_requests": api_requests}


def _build_mdi_params(arguments: Dict[str, Any], scene: str) -> Dict[str, Any]:
    """
    构建MDI接口参数
    
    Args:
        arguments: 函数参数
        scene: 场景标识
    
    Returns:
        dict: MDI接口参数
    """
    logger.debug(f"构建MDI参数，场景: {scene}")
    
    # 提取指标ID，用于确定mdiId（去掉后缀）
    kpi_id = arguments.get("kpi_id", "")
    if "_" in kpi_id:
        # 如果包含下划线，提取基础ID（去掉最后一段）
        mdi_id = "_".join(kpi_id.split("_")[:-1])
    else:
        mdi_id = kpi_id
    
    # 构建selectWD（查询维度）- 根据场景定制
    select_wd = _get_select_wd_by_scene(scene)
    
    # 构建selectDL（数据来源）
    select_dl = "000"
    
    # 构建whereParam（查询条件）- 使用JSON格式
    where_conditions = {}
    
    # 指标ID条件
    if arguments.get("kpi_id"):
        where_conditions["idx_cd"] = [arguments.get("kpi_id")]
    
    # 日期条件
    if arguments.get("statis_dt"):
        formatted_date = _format_date(arguments.get("statis_dt"))
        where_conditions["idx_dt"] = [formatted_date]
    
    # 根据场景添加特定维度条件
    if scene == "cwfx":
        # 财务分析场景
        if arguments.get("hy_id"):
            where_conditions["idy_cd"] = [arguments.get("hy_id")]
        if arguments.get("cust_scale_id"):
            where_conditions["cust_scale_name"] = [arguments.get("cust_scale_name", "")]
    elif scene == "cwfxkq":
        # 财务客群场景
        if arguments.get("kq_id"):
            where_conditions["kq_cd"] = [arguments.get("kq_id")]
    elif scene == "tj_ty":
        # 同业场景
        if arguments.get("bank_id"):
            bank_ids = arguments.get("bank_id").split(",") if "," in arguments.get("bank_id", "") else [arguments.get("bank_id")]
            where_conditions["bank_cd"] = [b.strip() for b in bank_ids]
    elif scene == "jg":
        # 监管场景
        if arguments.get("report_type"):
            where_conditions["report_type"] = [arguments.get("report_type")]
    
    # 转换为JSON字符串
    where_param = json.dumps(where_conditions, ensure_ascii=False)
    
    # 构建orderBy（排序）
    order_by = arguments.get("orderBy", "")
    
    # 构建limit（数量限制）
    limit = arguments.get("limit", "")
    
    return {
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": select_dl,
        "whereParam": where_param,
        "orderBy": order_by,
        "limit": limit
    }


def _build_ggxx_params(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    构建安鲸（公共信息）接口参数
    
    Args:
        arguments: 函数参数
    
    Returns:
        dict: 安鲸接口参数
    """
    logger.debug("构建安鲸接口参数")
    
    # 指标ID
    index_id = arguments.get("kpi_id", "")
    
    # 查询字段
    select_fields = "idx_name,idx_cd,branch_name,branch_cd,idx_dt"
    
    # 查询条件
    query_conditions = {}
    
    if arguments.get("kpi_id"):
        query_conditions["idx_cd"] = arguments.get("kpi_id")
    
    if arguments.get("statis_dt"):
        formatted_date = _format_date(arguments.get("statis_dt"))
        query_conditions["idx_dt"] = formatted_date
    
    if arguments.get("branch_id"):
        query_conditions["branch_cd"] = arguments.get("branch_id")
    
    # 排序条件
    order_by = arguments.get("orderBy", "")
    
    # 数量限制
    limit = int(arguments.get("limit", 100))
    
    return {
        "indexId": index_id,
        "selectFields": select_fields,
        "queryConditions": query_conditions,
        "orderBy": order_by,
        "limit": limit
    }


def _get_select_wd_by_scene(scene: str) -> str:
    """
    根据场景获取查询维度字段
    
    Args:
        scene: 场景标识
    
    Returns:
        str: 维度字段，逗号分隔
    """
    scene_select_wd = {
        "cwfx": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
        "cwfxkq": "idx_name,idx_cd,kq_name,kq_cd,idx_dt",
        "tj_ty": "idx_name,idx_cd,bank_name,bank_cd,idx_dt",
        "ncma": "idx_name,idx_cd,branch_name,branch_cd,idx_dt",
        "jg": "idx_name,idx_cd,report_type,idx_dt"
    }
    
    return scene_select_wd.get(scene, "idx_name,idx_cd,idx_dt")


def _format_date(date_str: str) -> str:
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

