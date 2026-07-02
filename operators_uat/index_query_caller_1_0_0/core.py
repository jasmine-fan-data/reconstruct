# -*- coding: utf-8 -*-

"""
index_query_caller 核心逻辑
调用指标查询接口获取数据，支持MDI和安鲸两种接口，处理降级重试，结果标准化
"""

import json
import os
import re
from datetime import datetime
from typing import Dict, List, Any, Tuple
from log import logger
from esf_client import ESFClient
from scene_processor import process_query_result
from response import ResMsg, ResponseCode, ResponseMessage, ESFStatusMessage, ESFStatusCode
from date_fallback import (
    apply_fallback_strategy,
    get_scene_date_field,
    MAX_CHANGE_DATE_TIMES
)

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
        dict: 包含标准化后的 query_result 列表的字典，始终包含数据，错误信息在 msg 字段
    """
    logger.info(f"开始批量调用接口，共 {len(api_requests)} 个请求")

    mdi_call_esf_url = mdi_service.get("call_esf_url", "")
    mdi_api_url = mdi_service.get("api_url", "")
    mdi_source_sys_id = mdi_service.get("source_sys_id", "03650004")
    mdi_consumer_id = mdi_service.get("consumer_id", "0365")
    mdi_token = mdi_service.get("token", "")
    mdi_rule_name = mdi_service.get("rule_name", "get_mdi_index")

    ggxx_call_esf_url = ggxx_service.get("call_esf_url", "")
    ggxx_api_url = ggxx_service.get("api_url", "")
    ggxx_source_sys_id = ggxx_service.get("source_sys_id", "04250001")
    ggxx_consumer_id = ggxx_service.get("consumer_id", "10890001")
    ggxx_token_str = ggxx_service.get("token", "")
    ggxx_rule_name_str = ggxx_service.get("rule_name", "get_index")
    
    try:
        ggxx_token = json.loads(ggxx_token_str)
    except Exception as e:
        ggxx_token = ggxx_token_str
    try:
        ggxx_rule_name = json.loads(ggxx_rule_name_str)
    except Exception as e:
        ggxx_rule_name = ggxx_rule_name_str
    
    # 按 scene 分组
    scene_groups = _group_by_scene(api_requests)
    logger.info(f"请求按场景分组: {list(scene_groups.keys())}")

    processed_results = []

    for scene, requests in scene_groups.items():
        logger.info(f"处理场景: {scene}, 共 {len(requests)} 个请求")

        scene_data_list = []
        for api_request in requests:

            request_type = api_request.get("request_type", "")

            logger.info(f"处理请求类型: {request_type}, 场景: {scene}")

            # 根据场景决定调用哪个接口
            # 只有 ncma 场景调用 ggxx 接口，其他场景均调用 mdi 接口
            if scene == "ncma_index" or scene == "rtbn_index":
                # 初始化ESF客户端
                esf_client: ESFClient = ESFClient(ggxx_call_esf_url)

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
                # 初始化ESF客户端
                esf_client: ESFClient = ESFClient(mdi_call_esf_url)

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

            date_range = _get_date_range_by_kpi(api_request, entities)

            # 对查询结果进行标准化处理
            processed_result = process_query_result(
                receive_msg=receive_msg,
                receive_code=receive_code,
                request_type=request_type,
                scene=scene,
                entities=entities,
                date_range=date_range
            )
            
            # 提取标准化后的 data 并添加到场景列表中
            if processed_result and "data" in processed_result:
                # 如果有错误信息，也保留
                if "msg" in processed_result:
                    scene_data_list.append({
                        "msg": processed_result["msg"]
                    })
                else:
                    scene_data_list.extend(processed_result["data"])

        # 将该场景的所有结果组织成一个条目
        scene_result = {
            "request_type": "ggxx" if scene == "ncma_index" or scene == "rtbn_index" else "mdi",
            "scene": scene,
            "data": json.dumps(scene_data_list, ensure_ascii=False, separators=(',', ':'))
        }
        processed_results.append(scene_result)

    logger.info(f"批量调用完成，返回 {len(processed_results)} 个场景结果")

    return processed_results

def _get_date_range_by_kpi(api_request: dict, entities: dict):
    scene = api_request.get("scene", "ncma_index")
    api_params_str = api_request.get("api_params", "")

    date_range = ""
    try:
        api_params = json.loads(api_params_str)

        if scene == "ncma_index" or scene == "rtbn_index":
            kpi_id = api_params.get("kpi_id", "")
        else:
            kpi_id = api_params.get("mdiId", "")

        index_dict = entities.get("kpi", {})

        if kpi_id in index_dict:
            date_range = index_dict.get(kpi_id, {}).get("date_range", "")

    except Exception as e:
        logger.warning(f"日期范围查询失败，api_parasm: {api_params_str}")
        
    return date_range

def _group_by_scene(api_requests):
    """
    按 scene 对请求进行分组

    Args:
        api_requests: API请求列表

    Returns:
        dict: {scene: [api_request1, api_request2, ...]}
    """
    groups = {}
    for request in api_requests:
        scene = request.get("scene", "")
        if not scene:
            logger.warning(f"请求缺少 scene 参数: {request}")
            continue

        if scene not in groups:
            groups[scene] = []
        groups[scene].append(request)

    return groups

def _call_mdi_with_fallback(esf_client, api_request, emp_id, mdi_api_url, mdi_source_sys_id, mdi_consumer_id, mdi_token, mdi_rule_name, scene = "", 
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
        mdi_api_url: MDI API URL
        mdi_source_sys_id: MDI Source Sys ID
        mdi_consumer_id: MDI Consumer ID
        mdi_token: MDI Token
        mdi_rule_name: MDI Rule Name
        max_retry: 最大重试次数
        enable_fallback: 是否启用降级策略
    
    Returns:
        tuple: (receive_msg, receive_code)
    """
    api_params = api_request.get("api_params", "")

    # 如果 api_params 是字符串，解析为字典
    if isinstance(api_params, str):
        try:
            api_params = json.loads(api_params)
        except json.JSONDecodeError as e:
            err_msg = f"{ESFStatusMessage.PARSE_ERROR}: api_params 解析失败: {e}"
            logger.error(err_msg)
            return err_msg, ESFStatusCode.PARSE_ERROR

    original_date_list = _extract_date_from_where_param(api_params.get("whereParam", ""), scene)
    
    if not original_date_list:
        logger.warning("未能提取到日期信息，直接调用接口")
        # 如果没有日期，直接调用一次
        try:
            return esf_client.call_mdi_api(
                api_params=api_params,
                emp_id=emp_id,
                api_url=mdi_api_url,
                source_sys_id=mdi_source_sys_id,
                consumer_id=mdi_consumer_id,
                token=mdi_token,
                rule_name=mdi_rule_name
            )
        except Exception as e:
            logger.error(f"MDI API调用异常: {e}", exc_info=True)
            return {"error": f"{ResponseMessage.API_CALL_ERROR}: {str(e)}"}, ResponseCode.API_CALL_ERROR

    current_date_list = original_date_list.copy()
    last_receive_msg = {}
    last_receive_code = ResponseCode.API_CALL_ERROR
    state = None
    
    # # 提取指标名称（用于判断是否为不良贷款类）
    # kpi_names = api_request.get("kpi_name", "")

    for retry in range(max_retry):
        # 第一次使用原始日期，后续根据场景降级
        if retry == 0:
            logger.info(f"第 {retry + 1} 次查询（原始日期）: {current_date_list}")
        else:
            if not enable_fallback:
                break
            # 应用降级策略
            current_date_list, state = apply_fallback_strategy(
                scene=scene,
                date_list=current_date_list,
                retry_count=retry,
                state=state,
                # kpi_names=kpi_names
            )
            logger.info(f"第 {retry + 1} 次查询（降级日期）: {current_date_list}, 状态: {state}")

        # 更新whereParam中的日期
        updated_api_params = _update_date_in_where_param(api_params, current_date_list, scene)

        # 调用MDI接口
        try:
            receive_msg, receive_code = esf_client.call_mdi_api(
                api_params=updated_api_params,
                emp_id=emp_id,
                api_url=mdi_api_url,
                source_sys_id=mdi_source_sys_id,
                consumer_id=mdi_consumer_id,
                token=mdi_token,
                rule_name=mdi_rule_name
            )
            last_receive_msg = receive_msg
            last_receive_code = receive_code

            # 成功且有数据，直接返回
            if receive_code == ResponseCode.SUCCESS and receive_msg and receive_msg.get('data'):
                logger.info(f"查询成功，返回 {len(receive_msg.get('data', []))} 条数据")
                return receive_msg, receive_code
            # 查询成功但无数据，记录但继续降级
            if receive_code == ResponseCode.SUCCESS:
                logger.info("查询成功但无数据，尝试降级查询")
            else:
                logger.warning(f"查询失败，返回码: {receive_code}")
        except Exception as e:
            logger.error(f"MDI API调用异常 (retry {retry + 1}): {e}", exc_info=True)
            last_receive_msg = {"error": f"{ResponseMessage.API_CALL_ERROR}: {str(e)}"}
            last_receive_code = ResponseCode.API_CALL_ERROR

    # 所有重试都失败，返回最后一次结果
    logger.warning(f"场景 {scene} 所有降级尝试均失败，返回最后一次结果")
    return last_receive_msg, last_receive_code


def _call_ggxx_with_fallback(esf_client, api_request, emp_id, ggxx_api_url, ggxx_source_sys_id, ggxx_consumer_id, ggxx_token, ggxx_rule_name, scene = "", 
                              max_retry=3, enable_fallback=True):
    """
    带降级策略的安鲸接口调用（目前阶段先不考虑重试与降级策略）
    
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
        tuple: (receive_msg, receive_code)
    """
    logger.info(f"api_request的值是：{api_request}")
    api_params = api_request.get("api_params", "")

    # 如果 api_params 是字符串，解析为字典
    if isinstance(api_params, str):
        try:
            api_params = json.loads(api_params)
        except json.JSONDecodeError as e:
            err_msg = f"{ESFStatusMessage.PARSE_ERROR}: api_params 解析失败: {e}"
            logger.error(err_msg)
            return err_msg, ESFStatusCode.PARSE_ERROR
            
    function_name = api_request.get("function", "get_index")

    # 根据函数名称获取对应的token和rule_anme
    token, rule_name = _get_ggxx_token_and_rule_name(function_name, ggxx_token, ggxx_rule_name)
    
    # 调用安鲸接口
    try:
        receive_msg, receive_code = esf_client.call_ggxx_api(
            api_params=api_params,
            emp_id=emp_id,
            api_url=ggxx_api_url,
            source_sys_id=ggxx_source_sys_id,
            consumer_id=ggxx_consumer_id,
            token=token,
            rule_name=rule_name
        )
    except Exception as e:
        logger.error(str(e))
        receive_msg = f"{ResponseMessage.API_CALL_ERROR}: {str(e)}"
        receive_code = ResponseCode.API_CALL_ERROR

    return receive_msg, receive_code
 
def _get_ggxx_token_and_rule_name(function_name: str, ggxx_token: dict, ggxx_rule_name: dict) -> tuple:
    """
    根据函数名称获取对应的token和rule_name
    
    Args:
        function_name: 函数名称
        ggxx_token: 安鲸Token
        ggxx_rule_name: 安稣Rule Name
    """
    if isinstance(ggxx_token, str):
        token = ggxx_token
    else:
        ggxx_token = {k.lower(): v for k, v in ggxx_token.items()}

        if function_name == "get_index":
            token = ggxx_token.get("token_get_index", "9291e9b4-450c-4973-926b-4d0075dae2af")
        elif function_name == "get_branch":
            token = ggxx_token.get("token_get_branch", "eb3d0cdd-dea4-46d6-8cec-22366b112a8c")
        elif function_name == "get_sum_index":
            token = ggxx_token.get("token_get_sum_index", "75486d25-aa20-4117-a754-ca5c836691a4")
        elif function_name == "get_top_branch":
            token = ggxx_token.get("token_get_top_branch", "56bb5a19-e256-4288-92bc-ae329ece2b47")
        elif function_name == "get_orgsub_index":
            token = ggxx_token.get("token_get_index", "9291e9b4-450c-4973-926b-4d0075dae2af")
        elif function_name == "get_branch_rank":
            token = ggxx_token.get("token_get_branch_rank", "069dfe1c-94ea-4a60-81d3-0c00c430845")
        elif function_name == "get_rate_increase_rank":
            token = ggxx_token.get("token_get_rate_increase_rank", "4931b462-6ac2-4529-8ee8-0c25e18b70e4")
        elif function_name == "get_operation_morning":
            token = ggxx_token.get("token_get_operation_morning_news", "d0b377f9-9c7b-4445-a8e6-c06b58a49666")
        elif function_name == "get_operation_news":
            token = ggxx_token.get("token_get_operation_morning_news", "d0b377f9-9c7b-4445-a8e6-c06b58a49666")
        else:
            token = ggxx_token.get("token_get_index", "9291e9b4-450c-4973-926b-4d0075dae2af")

    if isinstance(ggxx_rule_name, str):
        rule_name = ggxx_rule_name
    else:
        ggxx_rule_name = {k.lower(): v for k, v in ggxx_rule_name.items()}

        if function_name == "get_index":
            rule_name = ggxx_rule_name.get("rule_name_get_index", "NCMAService2025052")
        elif function_name == "get_branch":
            rule_name = ggxx_rule_name.get("rule_name_get_branch", "NCMAService2025053")
        elif function_name == "get_sum_index":
            rule_name = ggxx_rule_name.get("rule_name_get_sum_index", "NCMAService2025055")
        elif function_name == "get_top_branch":
            rule_name = ggxx_rule_name.get("rule_name_get_top_branch", "NCMAService2025057")
        elif function_name == "get_orgsub_index":
            rule_name = ggxx_rule_name.get("rule_name_get_index", "NCMAService2025052")
        elif function_name == "get_branch_rank":
            rule_name = ggxx_rule_name.get("rule_name_get_branch_rank", "NCMAService2025056")
        elif function_name == "get_rate_increase_rank":
            rule_name = ggxx_rule_name.get("rule_name_get_rate_increase_rank", "NCMAService2025058")
        elif function_name == "get_operation_morning":
            rule_name = ggxx_rule_name.get("rule_name_get_operation_morning_news", "NCMAService2026001")
        elif function_name == "get_operation_news":
            rule_name = ggxx_rule_name.get("rule_name_get_operation_morning_news", "NCMAService2026001")
        else:
            rule_name = ggxx_rule_name.get("rule_name_get_index", "NCMAService2025052")

    return token, rule_name

def _extract_date_from_where_param(where_param: str, scene: str = "") -> List[str]:
    """
    从whereParam中提取日期（SQL WHERE子句格式）
    
    示例 whereParam:
    - "idx_dt in ('2024-12-31') and idy_cd in ('C2012')"
    - "index_dt in ('2024-12-31', '2024-11-30') and indus_type in ('C2012')"
    - "DATE_DT IN (date'2024-12-31', date'2024-11-30') AND ORG IN ('总行')"

    Args:
        where_param: SQL WHERE子句格式的查询条件字符串
        scene: 场景标识，用于确定日期字段名

    Returns:
        list: 日期列表（YYYY-MM-DD格式），失败时返回空列表
    """
    import re
    
    if not where_param or not isinstance(where_param, str):
        return []
    
    try:
        # 根据场景获取日期字段名
        date_field = get_scene_date_field(scene)
        
        # 尝试多个可能的日期字段（不区分大小写）
        date_fields = [date_field, "idx_dt", "index_dt", "DATE_DT", "DATA_DT", "statis_dt"]

        logger.info(f"date_fields的值是：{date_fields}")
        for field in date_fields:
            # 匹配模式：field_name in ('date1', 'date2', ...) 或 field_name IN (date'date1', date'date2', ...)
            # 不区分大小写
            pattern = rf"{field}\s+in\s*\((.*?)\)"
            match = re.search(pattern, where_param, re.IGNORECASE)
            
            if match:
                dates_str = match.group(1)
                # 提取所有日期值（支持 'YYYY-MM-DD' 和 date'YYYY-MM-DD' 格式）
                date_pattern = r"(?:date\s*)?'([^']+)'"
                dates = re.findall(date_pattern, dates_str)
                
                if dates:
                    result = []
                    for dt in dates:
                        dt_str = str(dt).strip()
                        # 转换为 YYYY-MM-DD 格式
                        if "-" in dt_str and len(dt_str) == 10:
                            result.append(dt_str)
                        elif ":" in dt_str:
                            dt_obj = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
                            result.append(dt_obj.strftime('%Y-%m-%d %H:%M:%S'))
                        elif len(dt_str) == 8:  # YYYYMMDD
                            try:
                                dt_obj = datetime.strptime(dt_str, "%Y%m%d")
                                result.append(dt_obj.strftime("%Y-%m-%d"))
                            except:
                                result.append(dt_str)
                        else:
                            result.append(dt_str)
                    logger.info(f"result的值：{result}")
                    if result:
                        logger.info(f"从 whereParam 中提取到日期: {result} (字段: {field})")
                        return result
    except Exception as e:
        logger.error(f"提取日期失败: {e}", exc_info=True)

    return []


def _update_date_in_where_param(api_params: Dict[str, Any], new_date_list: List[str], scene: str = "") -> Dict[str, Any]:
    """
    更新whereParam中的日期（SQL WHERE子句格式）
    
    示例：
    - 原始: "idx_dt in ('2024-12-31') and idy_cd in ('C2012')"
    - 更新: "idx_dt in ('2023-12-31') and idy_cd in ('C2012')"

    Args:
        api_params: API参数字典
        new_date_list: 新日期列表
        scene: 场景标识，用于确定日期字段名

    Returns:
        dict: 更新后的API参数，失败时返回原参数
    """
    import re
    
    try:
        updated_params = api_params.copy()
        where_param = api_params.get("whereParam", "")

        if not where_param or not isinstance(where_param, str):
            logger.warning("whereParam 为空或不是字符串，无法更新日期")
            return api_params

        # 根据场景获取日期字段名
        date_field = get_scene_date_field(scene)
        
        # 尝试多个可能的日期字段
        date_fields = [date_field, "idx_dt", "index_dt", "DATE_DT", "DATA_DT", "statis_dt"]
        
        updated = False
        for field in date_fields:
            # 匹配模式：field_name in (...) 或 field_name IN (...)
            pattern = rf"({field}\s+in\s*\()([^)]+)(\))"
            match = re.search(pattern, where_param, re.IGNORECASE)
            
            if match:
                # 构建新的日期值字符串
                if "DATE_DT" in where_param.upper() or "DATA_DT" in where_param.upper():
                    # tj/ty/jg 场景使用 date'YYYY-MM-DD' 格式
                    if len(new_date_list) == 1:
                        new_dates_str = f"date'{new_date_list[0]}'"
                    else:
                        new_dates_str = ", ".join(f"date '{dt}'" for dt in new_date_list)
                else:
                    # cwfx/cwfxkq 场景使用 'YYYY-MM-DD' 格式
                    if len(new_date_list) == 1:
                        new_dates_str = f"'{new_date_list[0]}'"
                    else:
                        new_dates_str = ", ".join(f"'{dt}'" for dt in new_date_list)
                
                # 替换日期部分
                new_where_param = re.sub(
                    pattern,
                    rf"\g<1>{new_dates_str}\g<3>",
                    where_param,
                    count=1,
                    flags=re.IGNORECASE
                )
                
                updated_params["whereParam"] = new_where_param
                logger.info(f"更新 whereParam 日期: {field} -> {new_date_list}")
                logger.debug(f"原始: {where_param}")
                logger.debug(f"更新: {new_where_param}")
                updated = True
                break
        
        if not updated:
            logger.warning(f"未能在 whereParam 中找到日期字段进行更新: {where_param}")
            return api_params

        return updated_params
    except Exception as e:
        logger.error(f"更新日期参数失败: {e}", exc_info=True)
        return api_params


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

