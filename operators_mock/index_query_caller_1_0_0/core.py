# -*- coding: utf-8 -*-

"""
index_query_caller 核心逻辑
调用指标查询接口获取数据，支持MDI和安鲸两种接口，处理降级重试，结果标准化
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Any, Tuple
from .log import logger
from .esf_client import ESFClient
from .scene_processor import process_query_result
from .mock_data import get_mock_response

# 是否使用 mock 模式（从环境变量读取，默认为 True 方便测试）
USE_MOCK = os.getenv("USE_MOCK", "true").lower() == "true"


def call_index_queries(api_requests, entities, emp_id, mdi_service, ggxx_service,
                       call_esf_url, max_retry=3, enable_fallback=True):
    """
    批量调用指标查询接口，并对结果进行标准化处理

    Args:
        api_requests: API请求列表
        entities: 实体参数字典（用于结果反查）
        emp_id: 员工ID
        mdi_service: MDI服务配置
        ggxx_service: 安鲸服务配置
        call_esf_url: ESF边车地址
        max_retry: 最大重试次数
        enable_fallback: 是否启用降级策略

    Returns:
        dict: 包含标准化后的 query_result 列表的字典
    """
    logger.info(f"开始批量调用接口，共 {len(api_requests)} 个请求")

    if USE_MOCK:
        logger.warning("⚠️  当前运行在 MOCK 模式，使用模拟数据")

    # 初始化ESF客户端
    esf_client = ESFClient(call_esf_url) if not USE_MOCK else None

    processed_results = []

    for api_request in api_requests:
        request_type = api_request.get("request_type", "")
        scene = api_request.get("scene", "")

        logger.info(f"处理请求类型: {request_type}, 场景: {scene}")

        # Mock 模式：直接返回 mock 数据
        if USE_MOCK:
            logger.info(f"使用 MOCK 数据，场景: {scene}")
            receive_msg, receive_code = get_mock_response(scene, request_type)
        # 真实调用模式
        else:
            # 根据接口类型选择调用方法
            if request_type == "mdi":
                receive_msg, receive_code = _call_mdi_with_fallback(
                    esf_client=esf_client,
                    api_request=api_request,
                    emp_id=emp_id,
                    mdi_service=mdi_service,
                    max_retry=max_retry,
                    enable_fallback=enable_fallback
                )
            elif request_type == "ggxx":
                receive_msg, receive_code = _call_ggxx_with_fallback(
                    esf_client=esf_client,
                    api_request=api_request,
                    emp_id=emp_id,
                    ggxx_service=ggxx_service,
                    max_retry=max_retry,
                    enable_fallback=enable_fallback
                )
            else:
                # 未知接口类型
                receive_msg = {"error": f"未知的接口类型: {request_type}"}
                receive_code = 500

        # 对查询结果进行标准化处理
        processed_result = process_query_result(
            receive_msg=receive_msg,
            receive_code=receive_code,
            request_type=request_type,
            scene=scene,
            entities=entities
        )

        # 将整个 data 数组转义为单行 JSON 字符串
        if processed_result and "data" in processed_result:
            # 将 data 列表转换为单行 JSON 字符串
            json_str = json.dumps(processed_result["data"], ensure_ascii=False, separators=(',', ':'))
            processed_result["data"] = json_str

        processed_results.append(processed_result)

    logger.info(f"批量调用完成，返回 {len(processed_results)} 个标准化结果")
    return {"query_result": processed_results}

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
        tuple: (receive_msg, receive_code)
    """
    api_params = api_request.get("api_params", {})
    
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
        receive_msg, receive_code = esf_client.call_mdi_api(
            api_params=updated_api_params,
            emp_id=emp_id,
            mdi_service=mdi_service
        )
        
        # 判断返回结果（如果成功或不需要降级，直接返回）
        if receive_code == 200:
            # 检查是否有数据
            if receive_msg and 'data' in receive_msg and receive_msg['data']:
                return receive_msg, receive_code
            # 无数据，继续降级
            logger.info("查询成功但无数据，尝试降级查询")
        else:
            # 查询失败
            logger.warning(f"查询失败，返回码: {receive_code}")
    
    # 所有重试都失败，返回最后一次结果
    return receive_msg, receive_code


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
        tuple: (receive_msg, receive_code)
    """
    api_params = api_request.get("api_params", {})
    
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
        receive_msg, receive_code = esf_client.call_ggxx_api(
            api_params=updated_api_params,
            emp_id=emp_id,
            ggxx_service=ggxx_service
        )
        
        # 判断返回结果（如果成功或不需要降级，直接返回）
        if receive_code == 200:
            # 检查是否有数据
            if receive_msg and 'data' in receive_msg and receive_msg['data']:
                return receive_msg, receive_code
            # 无数据，继续降级
            logger.info("查询成功但无数据，尝试降级查询")
        else:
            # 查询失败
            logger.warning(f"查询失败，返回码: {receive_code}")
    
    # 所有重试都失败，返回最后一次结果
    return receive_msg, receive_code
 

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

