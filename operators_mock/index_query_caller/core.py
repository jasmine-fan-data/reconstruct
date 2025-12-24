# -*- coding: utf-8 -*-

"""
index_query_caller 核心逻辑
调用指标查询接口获取数据，支持MDI和安鲸两种接口，处理降级重试
"""

import json
from datetime import datetime
from typing import Dict, List, Any, Tuple
from .log import logger
from .esf_client import ESFClient
from .response import ESFStatusCode


def call_index_queries(api_requests, emp_id, mdi_service, ggxx_service, 
                       call_esf_url, max_retry=3, enable_fallback=True):
    """
    批量调用指标查询接口
    
    Args:
        api_requests: API请求列表
        emp_id: 员工ID
        mdi_service: MDI服务配置
        ggxx_service: 安鲸服务配置
        call_esf_url: ESF边车地址
        max_retry: 最大重试次数
        enable_fallback: 是否启用降级策略
    
    Returns:
        dict: 包含 raw_data 列表的字典
    """
    logger.info(f"开始批量调用接口，共 {len(api_requests)} 个请求")
    
    # 初始化ESF客户端
    esf_client = ESFClient(call_esf_url)
    
    raw_data = []
    
    for api_request in api_requests:
        request_type = api_request.get("request_type", "")
        
        logger.info(f"处理请求类型: {request_type}, 场景: {api_request.get('scene', '')}")
        
        # 根据接口类型选择调用方法
        if request_type == "mdi":
            result = _call_mdi_with_fallback(
                esf_client=esf_client,
                api_request=api_request,
                emp_id=emp_id,
                mdi_service=mdi_service,
                max_retry=max_retry,
                enable_fallback=enable_fallback
            )
        elif request_type == "ggxx":
            result = _call_ggxx_with_fallback(
                esf_client=esf_client,
                api_request=api_request,
                emp_id=emp_id,
                ggxx_service=ggxx_service,
                max_retry=max_retry,
                enable_fallback=enable_fallback
            )
        else:
            # 未知接口类型
            result = {
                "msg": f"未知的接口类型: {request_type}",
                "code": ESFStatusCode.ESF_FAIL,
                "data": [],
                "function_info": api_request.get("function_info", {}),
                "scene": api_request.get("scene", ""),
                "request_type": request_type
            }
        
        raw_data.append(result)
    
    logger.info(f"批量调用完成，返回 {len(raw_data)} 个结果")
    return {"raw_data": raw_data}


def _call_mdi_with_fallback(esf_client, api_request, emp_id, mdi_service, 
                             max_retry=3, enable_fallback=True):
    """
    带降级策略的MDI接口调用
    
    降级策略：
    1. 第1次：使用原始日期查询
    2. 第2次：日期回退1年
    3. 第3次：日期回退2年
    
    Args:
        esf_client: ESF客户端
        api_request: API请求对象
        emp_id: 员工ID
        mdi_service: MDI服务配置
        max_retry: 最大重试次数
        enable_fallback: 是否启用降级策略
    
    Returns:
        dict: 查询结果
    """
    api_params = api_request.get("api_params", {})
    function_info = api_request.get("function_info", {})
    scene = api_request.get("scene", "")
    
    # 提取原始日期
    original_date = _extract_date_from_where_param(api_params.get("whereParam", ""))
    
    for retry in range(max_retry):
        # 计算本次查询日期
        if retry == 0:
            query_date = original_date
            logger.info(f"第 {retry + 1} 次查询（原始日期）: {query_date}")
        else:
            if not enable_fallback:
                logger.info("降级策略未启用，停止重试")
                break
            query_date = _date_rollback(original_date, years=retry)
            logger.info(f"第 {retry + 1} 次查询（降级日期）: {query_date}")
        
        # 更新whereParam中的日期
        updated_api_params = _update_date_in_where_param(api_params, query_date)
        
        # 调用MDI接口
        response_data, status_code = esf_client.call_mdi_api(
            api_params=updated_api_params,
            emp_id=emp_id,
            mdi_service=mdi_service
        )
        
        # 判断返回结果
        if status_code == ESFStatusCode.SUCCESS:
            # 查询成功
            logger.info(f"MDI查询成功，返回 {len(response_data.get('data', []))} 条数据")
            return {
                "msg": response_data.get("msg", "success"),
                "code": status_code,
                "data": response_data.get("data", []),
                "function_info": function_info,
                "scene": scene,
                "request_type": "mdi"
            }
        elif status_code == ESFStatusCode.NO_PERMISSION:
            # 无权限，不重试
            logger.warning("无权限访问该数据")
            return {
                "msg": response_data.get("msg", "无权限"),
                "code": status_code,
                "data": [],
                "function_info": function_info,
                "scene": scene,
                "request_type": "mdi"
            }
        elif status_code in [ESFStatusCode.DATA_MISSING, ESFStatusCode.EMPTY_RESPONSE]:
            # 数据缺失，尝试降级
            if enable_fallback and retry < max_retry - 1:
                logger.info(f"数据缺失，尝试降级重试 (第{retry + 1}次)")
                continue
            else:
                # 达到重试上限或未启用降级
                logger.warning(f"数据缺失且已达重试上限")
                return {
                    "msg": response_data.get("msg", "未查询到数据"),
                    "code": status_code,
                    "data": [],
                    "function_info": function_info,
                    "scene": scene,
                    "request_type": "mdi"
                }
        else:
            # 其他错误
            logger.error(f"MDI查询异常，状态码: {status_code}")
            return {
                "msg": response_data.get("msg", "查询失败") if response_data else "查询失败",
                "code": status_code,
                "data": [],
                "function_info": function_info,
                "scene": scene,
                "request_type": "mdi"
            }
    
    # 理论上不会到这里
    return {
        "msg": "查询失败",
        "code": ESFStatusCode.ESF_FAIL,
        "data": [],
        "function_info": function_info,
        "scene": scene,
        "request_type": "mdi"
    }


def _call_ggxx_with_fallback(esf_client, api_request, emp_id, ggxx_service,
                              max_retry=3, enable_fallback=True):
    """
    带降级策略的安鲸接口调用
    
    Args:
        esf_client: ESF客户端
        api_request: API请求对象
        emp_id: 员工ID
        ggxx_service: 安鲸服务配置
        max_retry: 最大重试次数
        enable_fallback: 是否启用降级策略
    
    Returns:
        dict: 查询结果
    """
    api_params = api_request.get("api_params", {})
    function_info = api_request.get("function_info", {})
    scene = api_request.get("scene", "")
    
    # 提取原始日期
    query_conditions = api_params.get("queryConditions", {})
    original_date = query_conditions.get("idx_dt", "")
    
    for retry in range(max_retry):
        # 计算本次查询日期
        if retry == 0:
            query_date = original_date
            logger.info(f"第 {retry + 1} 次查询（原始日期）: {query_date}")
        else:
            if not enable_fallback:
                logger.info("降级策略未启用，停止重试")
                break
            query_date = _date_rollback(original_date, years=retry)
            logger.info(f"第 {retry + 1} 次查询（降级日期）: {query_date}")
        
        # 更新查询条件中的日期
        updated_api_params = api_params.copy()
        updated_conditions = query_conditions.copy()
        updated_conditions["idx_dt"] = query_date
        updated_api_params["queryConditions"] = updated_conditions
        
        # 调用安鲸接口
        response_data, status_code = esf_client.call_ggxx_api(
            api_params=updated_api_params,
            emp_id=emp_id,
            ggxx_service=ggxx_service
        )
        
        # 判断返回结果
        if status_code == ESFStatusCode.SUCCESS:
            # 查询成功
            logger.info(f"安鲸查询成功，返回 {len(response_data.get('data', []))} 条数据")
            return {
                "msg": response_data.get("msg", "success"),
                "code": status_code,
                "data": response_data.get("data", []),
                "function_info": function_info,
                "scene": scene,
                "request_type": "ggxx"
            }
        elif status_code in [ESFStatusCode.DATA_MISSING, ESFStatusCode.EMPTY_RESPONSE]:
            # 数据缺失，尝试降级
            if enable_fallback and retry < max_retry - 1:
                logger.info(f"数据缺失，尝试降级重试 (第{retry + 1}次)")
                continue
            else:
                # 达到重试上限或未启用降级
                logger.warning(f"数据缺失且已达重试上限")
                return {
                    "msg": response_data.get("msg", "未查询到数据"),
                    "code": status_code,
                    "data": [],
                    "function_info": function_info,
                    "scene": scene,
                    "request_type": "ggxx"
                }
        else:
            # 其他错误
            logger.error(f"安鲸查询异常，状态码: {status_code}")
            return {
                "msg": response_data.get("msg", "查询失败") if response_data else "查询失败",
                "code": status_code,
                "data": [],
                "function_info": function_info,
                "scene": scene,
                "request_type": "ggxx"
            }
    
    # 理论上不会到这里
    return {
        "msg": "查询失败",
        "code": ESFStatusCode.ANJING_FAIL,
        "data": [],
        "function_info": function_info,
        "scene": scene,
        "request_type": "ggxx"
    }


def _extract_date_from_where_param(where_param: str) -> str:
    """
    从whereParam中提取日期
    
    Args:
        where_param: JSON格式的查询条件字符串
    
    Returns:
        str: 日期字符串（YYYY-MM-DD格式）
    """
    try:
        conditions = json.loads(where_param) if where_param else {}
        idx_dt_list = conditions.get("idx_dt", [])
        if idx_dt_list and len(idx_dt_list) > 0:
            return idx_dt_list[0]
    except:
        pass
    
    return ""


def _update_date_in_where_param(api_params: Dict[str, Any], new_date: str) -> Dict[str, Any]:
    """
    更新whereParam中的日期
    
    Args:
        api_params: API参数
        new_date: 新日期
    
    Returns:
        dict: 更新后的API参数
    """
    updated_params = api_params.copy()
    where_param = api_params.get("whereParam", "")
    
    try:
        conditions = json.loads(where_param) if where_param else {}
        conditions["idx_dt"] = [new_date]
        updated_params["whereParam"] = json.dumps(conditions, ensure_ascii=False)
    except:
        pass
    
    return updated_params


def _date_rollback(date_str: str, years: int = 1) -> str:
    """
    日期回退
    
    Args:
        date_str: 原始日期（YYYY-MM-DD 或 YYYYMMDD）
        years: 回退年数
    
    Returns:
        str: 回退后的日期（与输入格式一致）
    """
    if not date_str:
        return date_str
    
    try:
        # 判断日期格式
        if "-" in date_str:
            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
            format_str = "%Y-%m-%d"
        else:
            date_obj = datetime.strptime(date_str, "%Y%m%d")
            format_str = "%Y%m%d"
        
        # 回退年份
        rollback_date = date_obj.replace(year=date_obj.year - years)
        return rollback_date.strftime(format_str)
    
    except Exception as e:
        logger.error(f"日期回退失败: {str(e)}")
        return date_str

