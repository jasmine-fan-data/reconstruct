# -*- coding: utf-8 -*-

"""
index_query_caller 核心逻辑
调用指标查询接口获取数据，支持MDI和安鲸两种接口，处理降级重试，结果标准化
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Any, Tuple
from log import logger
from esf_client import ESFClient
from scene_processor import process_query_result
from mock_data import get_mock_response

# 是否使用 mock 模式（从环境变量读取，默认为 True 方便测试）
USE_MOCK = os.getenv("USE_MOCK", "true").lower() == "true"


class IndexQueryError(Exception):
    """指标查询业务异常"""
    pass


def call_index_queries(api_requests, entities, emp_id, mdi_service, ggxx_service,
                       call_esf_url, max_retry=3, enable_fallback=True):
    """
    批量调用指标查询接口，并对结果进行标准化处理
    
    逐个处理 api_requests 中的查询请求，查询完成后按 scene 分组并序列化结果。
    
    Args:
        api_requests: API请求列表，每个请求包含 scene、request_type、api_params 等字段
        entities: 实体参数字典（用于结果反查）
        emp_id: 员工ID
        mdi_service: MDI服务配置
        ggxx_service: 安鲸服务配置
        call_esf_url: ESF边车地址
        max_retry: 最大重试次数
        enable_fallback: 是否启用降级策略
    
    Returns:
        list: 按场景分组并序列化后的查询结果列表
              格式: [{"request_type": "mdi/ggxx", "scene": "xxx", "data": "[...]"}]
    
    Raises:
        IndexQueryError: 当关键步骤失败且无法恢复时抛出
    """
    try:
        logger.info(f"开始批量调用接口，共 {len(api_requests)} 个请求")
    except Exception as e:
        logger.error(f"日志记录异常: {e}", exc_info=True)

    if USE_MOCK:
        logger.warning("⚠️  当前运行在 MOCK 模式，使用模拟数据")

    # ========== 解析服务配置 ==========
    try:
        # 如果已经是字典，则直接使用；否则解析 JSON
        if isinstance(mdi_service, str):
            mdi_service = json.loads(mdi_service)
        if isinstance(ggxx_service, str):
            ggxx_service = json.loads(ggxx_service)
    except json.JSONDecodeError as e:
        logger.error(f"服务配置解析失败: {e}", exc_info=True)
        raise IndexQueryError(f"服务配置JSON解析失败: {str(e)}")
    except Exception as e:
        logger.error(f"服务配置处理异常: {e}", exc_info=True)
        raise IndexQueryError(f"服务配置处理异常: {str(e)}")

    # ========== 提取服务配置参数 ==========
    try:
        mdi_api_url = mdi_service.get("api_url", "")
        mdi_source_sys_id = mdi_service.get("source_sys_id", "03650004")
        mdi_consumer_id = mdi_service.get("consumer_id", "0365")
        mdi_token = mdi_service.get("token", "")
        mdi_rule_name = mdi_service.get("rule_name", "get_mdi_index")

        ggxx_api_url = ggxx_service.get("api_url", "")
        ggxx_source_sys_id = ggxx_service.get("source_sys_id", "0425")
        ggxx_consumer_id = ggxx_service.get("consumer_id", "0365")
        ggxx_token_str = ggxx_service.get("token", "")
        ggxx_rule_name_str = ggxx_service.get("rule_name", "get_index")

        # 解析 ggxx 的 token 和 rule_name（如果是字符串）
        if isinstance(ggxx_token_str, str):
            ggxx_token = json.loads(ggxx_token_str)
        else:
            ggxx_token = ggxx_token_str
            
        if isinstance(ggxx_rule_name_str, str):
            ggxx_rule_name = json.loads(ggxx_rule_name_str)
        else:
            ggxx_rule_name = ggxx_rule_name_str
            
    except json.JSONDecodeError as e:
        logger.error(f"GGXX配置解析失败: {e}", exc_info=True)
        raise IndexQueryError(f"GGXX配置JSON解析失败: {str(e)}")
    except Exception as e:
        logger.error(f"服务配置参数提取异常: {e}", exc_info=True)
        raise IndexQueryError(f"服务配置参数提取异常: {str(e)}")

    # ========== 初始化ESF客户端 ==========
    try:
        esf_client: ESFClient = ESFClient(call_esf_url) if not USE_MOCK else None
    except Exception as e:
        logger.error(f"ESF客户端初始化失败: {e}", exc_info=True)
        raise IndexQueryError(f"ESF客户端初始化失败: {str(e)}")

    # ========== 逐个处理请求 ==========
    all_query_results = []  # 存储所有查询结果
    error_messages = []  # 收集所有错误消息

    for api_request in api_requests:
        try:
            scene = api_request.get("scene", "")
            request_type = api_request.get("request_type", "")
            api_params = api_request.get("api_params")

            if not scene:
                logger.warning(f"请求缺少 scene 参数: {api_request}")
                error_messages.append(f"请求缺少 scene 参数")
                continue

            # 解析 api_params（如果是字符串）
            if isinstance(api_params, str):
                try:
                    api_params = json.loads(api_params)
                except json.JSONDecodeError as e:
                    logger.error(f"api_params 解析失败: {e}")
                    all_query_results.append({
                        "error": f"api_params JSON解析失败: {str(e)}",
                        "request_type": request_type,
                        "scene": scene
                    })
                    error_messages.append(f"场景 {scene} api_params 解析失败")
                    continue

            logger.info(f"处理请求 - 场景: {scene}, 类型: {request_type}")

            # Mock 模式：直接返回 mock 数据
            if USE_MOCK:
                try:
                    logger.info(f"使用 MOCK 数据，场景: {scene}")
                    receive_msg, receive_code = get_mock_response(scene, request_type)
                except Exception as e:
                    logger.error(f"获取MOCK数据失败: {e}", exc_info=True)
                    all_query_results.append({
                        "error": f"获取MOCK数据失败: {str(e)}",
                        "request_type": request_type,
                        "scene": scene
                    })
                    error_messages.append(f"场景 {scene} MOCK数据获取失败")
                    continue
            # 真实调用模式
            else:
                try:
                    # 根据场景决定调用哪个接口
                    # 只有 ncma 场景调用 ggxx 接口，其他场景均调用 mdi 接口
                    if scene == "ncma":
                        receive_msg, receive_code = _call_ggxx_with_fallback(
                            esf_client=esf_client,
                            api_request=api_request,
                            emp_id=emp_id,
                            ggxx_api_url=ggxx_api_url,
                            ggxx_source_sys_id=ggxx_source_sys_id,
                            ggxx_consumer_id=ggxx_consumer_id,
                            ggxx_token=ggxx_token,
                            ggxx_rule_name=ggxx_rule_name,
                            max_retry=max_retry,
                            enable_fallback=enable_fallback
                        )
                    else:
                        receive_msg, receive_code = _call_mdi_with_fallback(
                            esf_client=esf_client,
                            api_request=api_request,
                            emp_id=emp_id,
                            mdi_api_url=mdi_api_url,
                            mdi_source_sys_id=mdi_source_sys_id,
                            mdi_consumer_id=mdi_consumer_id,
                            mdi_token=mdi_token,
                            mdi_rule_name=mdi_rule_name,
                            max_retry=max_retry,
                            enable_fallback=enable_fallback
                        )
                except Exception as e:
                    logger.error(f"API调用异常: {e}", exc_info=True)
                    all_query_results.append({
                        "error": f"API调用异常: {str(e)}",
                        "request_type": request_type,
                        "scene": scene
                    })
                    error_messages.append(f"场景 {scene} API调用失败")
                    continue

            # 对查询结果进行标准化处理
            try:
                processed_result = process_query_result(
                    receive_msg=receive_msg,
                    receive_code=receive_code,
                    request_type=request_type,
                    scene=scene,
                    entities=entities
                )
            except Exception as e:
                logger.error(f"场景 {scene} 结果处理异常: {e}", exc_info=True)
                processed_result = {
                    "request_type": request_type,
                    "scene": scene,
                    "data": [],
                    "msg": f"结果处理异常: {str(e)}"
                }
                error_messages.append(f"场景 {scene} 结果处理失败")

            # 提取标准化后的 data 并添加到结果列表中
            if processed_result and "data" in processed_result:
                # 如果有错误信息，记录错误
                if "msg" in processed_result:
                    error_messages.append(f"场景 {scene}: {processed_result['msg']}")
                
                # 处理数据项（如果有的话）
                if processed_result["data"]:
                    for data_item in processed_result["data"]:
                        data_item["scene"] = scene
                        data_item["request_type"] = request_type
                        all_query_results.append(data_item)
                elif "msg" in processed_result:
                    # 如果没有数据且有错误，添加一个错误占位项
                    all_query_results.append({
                        "error": processed_result["msg"],
                        "request_type": request_type,
                        "scene": scene
                    })
            
        except Exception as e:
            # 单个请求处理异常（兜底保护）
            logger.error(f"处理单个请求异常: {e}", exc_info=True)
            scene = api_request.get("scene", "unknown")
            all_query_results.append({
                "error": f"处理请求异常: {str(e)}",
                "request_type": api_request.get("request_type", "unknown"),
                "scene": scene
            })
            error_messages.append(f"场景 {scene} 请求处理异常")

    # ========== 按场景分组并序列化结果 ==========
    try:
        processed_results = _group_and_serialize_results(all_query_results)
        logger.info(f"批量调用完成，返回 {len(processed_results)} 个场景结果")
    except Exception as e:
        logger.error(f"结果分组序列化失败: {e}", exc_info=True)
        raise IndexQueryError(f"结果分组序列化失败: {str(e)}")

    # 返回处理结果和错误信息（如果有）
    # 即使有部分错误，也返回所有结果，由调用方决定如何处理
    return {
        "query_result": processed_results,
        "error_messages": error_messages  # 返回错误列表，便于调用方判断
    }


def _group_and_serialize_results(query_results):
    """
    按 scene 对查询结果进行分组，并序列化成最终格式
    保证不抛出异常，即使输入有问题也返回有效的分组结果。

    Args:
        query_results: 查询结果列表，每个结果包含 scene 字段

    Returns:
        list: 按场景分组并序列化后的结果列表
              格式: [{"request_type": "mdi/ggxx", "scene": "xxx", "data": "[...]"}, ...]
    """
    scene_groups = {}
    
    try:
        if not query_results:
            return []
            
        # 按 scene 分组
        for result in query_results:
            try:
                scene = result.get("scene", "unknown") if isinstance(result, dict) else "unknown"
                
                if scene not in scene_groups:
                    scene_groups[scene] = []
                scene_groups[scene].append(result)
                
            except Exception as e:
                logger.error(f"分组单个结果异常: {e}", exc_info=True)
                continue
        
        # 序列化每个场景的结果
        processed_results = []
        for scene, scene_data_list in scene_groups.items():
            try:
                # 从 scene_data_list 中移除 scene 和 request_type 字段，避免冗余
                cleaned_data_list = []
                for item in scene_data_list:
                    cleaned_item = {k: v for k, v in item.items() if k not in ["scene", "request_type"]}
                    cleaned_data_list.append(cleaned_item)
                
                scene_result = {
                    "request_type": "ggxx" if scene == "ncma" else "mdi",
                    "scene": scene,
                    "data": json.dumps(cleaned_data_list, ensure_ascii=False, separators=(',', ':'))
                }
                processed_results.append(scene_result)
                
            except Exception as e:
                logger.error(f"场景 {scene} 结果序列化异常: {e}", exc_info=True)
                # 即使序列化失败，也要保留一个占位结果
                processed_results.append({
                    "request_type": "unknown",
                    "scene": scene,
                    "data": json.dumps([{"error": f"场景结果序列化失败: {str(e)}"}], ensure_ascii=False)
                })
                
    except Exception as e:
        logger.error(f"结果分组异常: {e}", exc_info=True)
        
    return processed_results

def _call_mdi_with_fallback(esf_client, api_request, emp_id, mdi_api_url, mdi_source_sys_id, mdi_consumer_id, mdi_token, mdi_rule_name, 
                             max_retry=3, enable_fallback=True):
    """
    带降级策略的MDI接口调用
    该函数保证不向外抛出异常，所有错误都会被捕获并返回错误响应。
    
    降级策略：
    1. 第1次：使用原始日期查询
    2. 第2次：日期回退1年
    3. 第3次：日期回退2年
    
    Args:
        esf_client: ESF客户端
        api_request: API请求对象
        emp_id: 员工ID
        mdi_api_url: MDI API URL
        mdi_source_sys_id: MDI Source Sys ID
        mdi_consumer_id: MDI Consumer ID
        mdi_token: MDI Token
        mdi_rule_name: MDI Rule Name
        max_retry: 最大重试次数
        enable_fallback: 是否启用降级策略
    
    Returns:
        tuple: (receive_msg, receive_code) - 失败时返回错误信息和错误码
    """
    try:
        api_params = api_request.get("api_params", {})
        
        # 提取原始日期
        try:
            original_date = _extract_date_from_where_param(api_params.get("whereParam", ""))
        except Exception as e:
            logger.error(f"提取日期失败: {e}", exc_info=True)
            return {"error": f"提取日期失败: {str(e)}"}, 500
        
        # 用于记录最后一次的返回结果
        last_receive_msg = {}
        last_receive_code = 500
        
        for retry in range(max_retry):
            try:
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
                try:
                    updated_api_params = _update_date_in_where_param(api_params, query_date)
                except Exception as e:
                    logger.error(f"更新日期参数失败: {e}", exc_info=True)
                    continue
                
                # 调用MDI接口
                try:
                    receive_msg, receive_code = esf_client.call_mdi_api(
                        api_params=updated_api_params,
                        emp_id=emp_id,
                        mdi_api_url=mdi_api_url,
                        mdi_source_sys_id=mdi_source_sys_id,
                        mdi_consumer_id=mdi_consumer_id,
                        mdi_token=mdi_token,
                        mdi_rule_name=mdi_rule_name
                    )
                    
                    # 记录最后一次结果
                    last_receive_msg = receive_msg
                    last_receive_code = receive_code
                    
                except Exception as e:
                    logger.error(f"MDI API调用异常: {e}", exc_info=True)
                    last_receive_msg = {"error": f"MDI API调用异常: {str(e)}"}
                    last_receive_code = 500
                    continue
                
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
                    
            except Exception as e:
                logger.error(f"MDI降级查询异常 (retry {retry + 1}): {e}", exc_info=True)
                last_receive_msg = {"error": f"MDI降级查询异常: {str(e)}"}
                last_receive_code = 500
        
        # 所有重试都失败，返回最后一次结果
        return last_receive_msg, last_receive_code
        
    except Exception as e:
        # 兜底异常捕获
        logger.error(f"MDI调用函数异常: {e}", exc_info=True)
        return {"error": f"MDI调用函数异常: {str(e)}"}, 500


def _call_ggxx_with_fallback(esf_client, api_request, emp_id, ggxx_api_url, ggxx_source_sys_id, ggxx_consumer_id, ggxx_token, ggxx_rule_name,
                              max_retry=3, enable_fallback=True):
    """
    带降级策略的安鲸接口调用（目前阶段先不考虑重试与降级策略）
    该函数保证不向外抛出异常，所有错误都会被捕获并返回错误响应。
    
    Args:
        esf_client: ESF客户端
        api_request: API请求对象
        emp_id: 员工ID
        ggxx_api_url: 安鲸API URL
        ggxx_source_sys_id: 安稣源Sys ID
        ggxx_consumer_id: 安鲸Consumer ID
        ggxx_token: 安鲸Token字典
        ggxx_rule_name: 安稣Rule Name字典
        max_retry: 最大重试次数
        enable_fallback: 是否启用降级策略
    
    Returns:
        tuple: (receive_msg, receive_code) - 失败时返回错误信息和错误码
    """
    try:
        api_params = api_request.get("api_params", {})
        function_name = api_request.get("function", "get_index")

        # 根据函数名称获取对应的token和rule_name
        try:
            token, rule_name = _get_ggxx_token_and_rule_name(function_name, ggxx_token, ggxx_rule_name)
        except Exception as e:
            logger.error(f"获取GGXX token和rule_name失败: {e}", exc_info=True)
            return {"error": f"获取GGXX配置失败: {str(e)}"}, 500

        # 调用安鲸接口
        try:
            receive_msg, receive_code = esf_client.call_ggxx_api(
                api_params=api_params,
                emp_id=emp_id,
                ggxx_api_url=ggxx_api_url,
                ggxx_source_sys_id=ggxx_source_sys_id,
                ggxx_consumer_id=ggxx_consumer_id,
                ggxx_token=token,
                ggxx_rule_name=rule_name
            )
            return receive_msg, receive_code
        except Exception as e:
            logger.error(f"GGXX API调用异常: {e}", exc_info=True)
            return {"error": f"GGXX API调用异常: {str(e)}"}, 500
            
    except Exception as e:
        # 兜底异常捕获
        logger.error(f"GGXX调用函数异常: {e}", exc_info=True)
        return {"error": f"GGXX调用函数异常: {str(e)}"}, 500
 
def _get_ggxx_token_and_rule_name(function_name: str, ggxx_token: dict, ggxx_rule_name: dict) -> tuple:
    """
    根据函数名称获取对应的token和rule_name
    保证不抛出异常，如果获取失败则返回默认值。
    
    Args:
        function_name: 函数名称
        ggxx_token: 安鲸Token字典
        ggxx_rule_name: 安鲸Rule Name字典
        
    Returns:
        tuple: (token, rule_name)
    """
    try:
        # 确保输入是字典类型
        if not isinstance(ggxx_token, dict):
            logger.error(f"ggxx_token 不是字典类型: {type(ggxx_token)}")
            ggxx_token = {}
        if not isinstance(ggxx_rule_name, dict):
            logger.error(f"ggxx_rule_name 不是字典类型: {type(ggxx_rule_name)}")
            ggxx_rule_name = {}
        
        if function_name == "get_index":
            token = ggxx_token.get("token_get_index", "1AD6F4C5-3768-11EF-9AC5-00505690E45A")
            rule_name = ggxx_rule_name.get("rule_name_get_index", "MService2406190001")
        elif function_name == "get_branch":
            token = ggxx_token.get("token_get_branch", "85F44727-976D-11EF-9AC5-00505690E45A")
            rule_name = ggxx_rule_name.get("rule_name_get_branch", "MService2406270001")
        elif function_name == "get_sum_index":
            token = ggxx_token.get("token_get_sum_index", "03D850CD-54A6-11EF-9AC5-00505690E45A")
            rule_name = ggxx_rule_name.get("rule_name_get_sum_index", "MService2406270002")
        elif function_name == "get_top_branch":
            token = ggxx_token.get("token_get_top_branch", "1EA6BC1C-54A6-11EF-9AC5-00505690E45A")
            rule_name = ggxx_rule_name.get("rule_name_get_top_branch", "MService2410310003")
        elif function_name == "get_orgsub_index":
            token = ggxx_token.get("token_get_index", "1AD6F4C5-3768-11EF-9AC5-00505690E45A")
            rule_name = ggxx_rule_name.get("rule_name_get_index", "MService2406190001")
        elif function_name == "get_branch_rank":
            token = ggxx_token.get("token_get_branch_rank", "0935AB8E-976E-11EF-9AC5-00505690E45A")
            rule_name = ggxx_rule_name.get("rule_name_get_branch_rank", "MService2410310002")
        elif function_name == "get_rate_increase_rank":
            token = ggxx_token.get("token_get_rate_increase_rank", "4B216CC6-CBD2-11EF-9AC5-00505690E45A")
            rule_name = ggxx_rule_name.get("rule_name_get_rate_increase_rank", "MService2412270001")
        else:
            # 未知函数名称，使用默认值
            logger.warning(f"未知函数名称: {function_name}，使用默认配置")
            token = ggxx_token.get("token_get_index", "1AD6F4C5-3768-11EF-9AC5-00505690E45A")
            rule_name = ggxx_rule_name.get("rule_name_get_index", "MService2406190001")

        return token, rule_name
        
    except Exception as e:
        logger.error(f"获取GGXX token和rule_name异常: {e}", exc_info=True)
        # 返回默认值
        return "1AD6F4C5-3768-11EF-9AC5-00505690E45A", "MService2406190001"

def _extract_date_from_where_param(where_param: str) -> str:
    """
    从whereParam中提取日期
    保证不抛出异常，如果提取失败则返回空字符串。
    
    Args:
        where_param: JSON格式的查询条件字符串或字典
    
    Returns:
        str: 日期字符串（YYYY-MM-DD格式），失败时返回空字符串
    """
    try:
        # 如果已经是字典，直接使用
        if isinstance(where_param, dict):
            conditions = where_param
        # 如果是字符串，尝试解析JSON
        elif isinstance(where_param, str) and where_param:
            conditions = json.loads(where_param)
        else:
            return ""
            
        idx_dt_list = conditions.get("idx_dt", [])
        if idx_dt_list and len(idx_dt_list) > 0:
            return str(idx_dt_list[0])
    except Exception as e:
        logger.error(f"提取日期失败: {e}", exc_info=True)
    
    return ""


def _update_date_in_where_param(api_params: Dict[str, Any], new_date: str) -> Dict[str, Any]:
    """
    更新whereParam中的日期
    保证不抛出异常，如果更新失败则返回原参数。
    
    Args:
        api_params: API参数字典
        new_date: 新日期字符串
    
    Returns:
        dict: 更新后的API参数，失败时返回原参数
    """
    try:
        updated_params = api_params.copy()
        where_param = api_params.get("whereParam", "")
        
        # 如果已经是字典，直接使用
        if isinstance(where_param, dict):
            conditions = where_param
        # 如果是字符串，尝试解析JSON
        elif isinstance(where_param, str) and where_param:
            conditions = json.loads(where_param)
        else:
            conditions = {}
            
        conditions["idx_dt"] = [new_date]
        
        # 序列化回字符串或保持字典格式（根据原格式）
        if isinstance(where_param, str):
            updated_params["whereParam"] = json.dumps(conditions, ensure_ascii=False)
        else:
            updated_params["whereParam"] = conditions
            
        return updated_params
        
    except Exception as e:
        logger.error(f"更新日期参数失败: {e}", exc_info=True)
        return api_params


def _date_rollback(date_str: str, years: int = 1) -> str:
    """
    日期回退
    保证不抛出异常，如果回退失败则返回原日期。
    
    Args:
        date_str: 原始日期（YYYY-MM-DD 或 YYYYMMDD）
        years: 回退年数
    
    Returns:
        str: 回退后的日期（与输入格式一致），失败时返回原日期
    """
    if not date_str:
        return date_str
    
    try:
        # 判断日期格式
        if "-" in str(date_str):
            date_obj = datetime.strptime(str(date_str), "%Y-%m-%d")
            format_str = "%Y-%m-%d"
        else:
            date_obj = datetime.strptime(str(date_str), "%Y%m%d")
            format_str = "%Y%m%d"
        
        # 回退年份
        rollback_date = date_obj.replace(year=date_obj.year - years)
        return rollback_date.strftime(format_str)
    
    except Exception as e:
        logger.error(f"日期回退失败: {str(e)}", exc_info=True)
        return date_str

