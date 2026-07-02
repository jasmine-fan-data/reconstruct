# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any

from log import logger

from core import extract_function_params, group_indices_by_scene, custom_scene_registry
from time_utils import calculate_time_context
from response import ResMsg, ResponseCode

# ---------------------------------------------------------------------------
# 模块常量
# ---------------------------------------------------------------------------
_ALLOWED_ROLES = {"system", "user", "assistant"}


def _default_data() -> dict[str, list]:
    """返回默认的空输出数据结构"""
    return {"function_params": []}


def _validate(inputs: dict) -> tuple[dict | None, str | None]:
    """
    校验入口参数，返回 (归一化结果, None) 或 (None, 错误信息)。

    归一化结果包含：
    - query: str, 实际查询文本
    - query_source: str, 查询来源标识
    - messages: list, 消息列表
    - mapped_indices: list, 指标映射结果
    - emp_id: str, 员工ID
    - sense_list: list, 允许查询的口径列表
    - custom_scenes: list, 自定义场景配置
    - llm_service: dict, LLM服务配置
    - expanded_queries: list, 扩展查询列表
    """
    # --- 必填参数提取 ---
    messages = inputs.get("messages") or []
    if not messages:
        return None, "messages 不能为空"

    # 校验 messages 格式
    for i, msg in enumerate(messages):
        if not isinstance(msg, dict):
            return None, f"messages[{i}] 必须是字典类型"
        role = msg.get("role", "")
        if role not in _ALLOWED_ROLES:
            return None, f"messages[{i}].role 必须是 {_ALLOWED_ROLES} 之一，当前为: {role!r}"

    llm_service = inputs.get("llm_service") or {}
    if not llm_service:
        return None, "llm_service 不能为空"
    if not llm_service.get("base_url"):
        return None, "llm_service.base_url 不能为空"
    if not llm_service.get("api_key"):
        return None, "llm_service.api_key 不能为空"
    if not (llm_service.get("model_name") or llm_service.get("model")):
        return None, "llm_service.model_name 不能为空"

    mapped_indices = inputs.get("mapped_indices") or []
    if not mapped_indices:
        return None, ""  # 空字符串表示非错误但需要提前返回的情况

    # --- 可选参数提取 ---
    rewritten_query = inputs.get("rewritten_query", "")
    expanded_queries = inputs.get("expanded_queries") or []
    emp_id = inputs.get("emp_id", "")
    sense_list = inputs.get("sense_list") or []
    custom_scenes = inputs.get("custom_scenes") or []

    # --- 确定实际查询文本 ---
    query = rewritten_query
    query_source = "rewritten_query"
    if not query:
        for msg in reversed(messages):
            if msg.get("role") == "user":
                query = msg.get("content", "")
                break
        query_source = "messages"

    if not query:
        return None, "无法从 rewritten_query 或 messages 中提取有效的查询内容"

    return {
        "query": query,
        "query_source": query_source,
        "messages": messages,
        "mapped_indices": mapped_indices,
        "emp_id": emp_id,
        "sense_list": sense_list,
        "custom_scenes": custom_scenes,
        "llm_service": llm_service,
        "expanded_queries": expanded_queries,
    }, None


# ---------------------------------------------------------------------------
# 算子入口
# ---------------------------------------------------------------------------
def run(inputs: dict) -> dict:
    """
    函数调用算子入口函数

    输入参数：
    - rewritten_query: string, 非必填, 问题重写后的输入
    - expanded_queries: array, 非必填, 问题扩展后的输入
    - messages: array, 必填, 用户的原始输入
    - mapped_indices: array, 必填, 指标映射结果（包含场景信息）
    - emp_id: string, 必填, 员工ID
    - sense_list: array, 非必填, 允许查询的口径列表
    - custom_scenes: array, 非必填, 自定义场景配置列表
    - llm_service: json, 必填, LLM服务连接信息

    输出参数：
    - function_params: array, 提取的函数参数列表
    """
    resp = ResMsg(data=_default_data())

    # --- 参数校验 ---
    params, err = _validate(inputs)
    if err is not None:
        if err == "":
            # mapped_indices 为空，非错误，返回成功但无数据
            logger.warning("mapped_indices 为空，无法提取函数参数")
            resp.update(msg="mapped_indices 为空，无法提取函数参数")
            return resp.data
        logger.error(f"参数校验失败：{err}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"参数校验失败：{err}")
        return resp.data

    query: str = params["query"]
    query_source: str = params["query_source"]
    mapped_indices: list = params["mapped_indices"]
    emp_id: str = params["emp_id"]
    sense_list: list = params["sense_list"]
    custom_scenes: list = params["custom_scenes"]
    llm_service: dict = params["llm_service"]
    expanded_queries: list = params["expanded_queries"]

    try:
        # --- 注册自定义场景 ---
        if custom_scenes:
            registered_count = custom_scene_registry.register_all(custom_scenes)
            logger.info(f"成功注册 {registered_count} 个自定义场景")

        # --- 计算时间上下文 ---
        time_context = calculate_time_context()
        logger.info(f"计算时间上下文: {time_context}")

        # --- 按场景分组并过滤 ---
        scene_groups = group_indices_by_scene(mapped_indices, sense_list)
        if not scene_groups:
            logger.error("无法从 mapped_indices 中检测到有效场景")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="无法从 mapped_indices 中检测到有效场景",
            )
            return resp.data

        # --- 日志 ---
        sense_info = f"sense_list: {sense_list}" if sense_list else "sense_list: 未设置（允许所有口径）"
        logger.info(
            f"function_caller 输入 ===> query: {query} (来源: {query_source}), "
            f"场景数量: {len(scene_groups)}, mapped_indices: {len(mapped_indices)} 条, "
            f"expanded_queries: {len(expanded_queries)} 条, "
            f"emp_id: {emp_id}, {sense_info}"
        )

        # --- 串行处理每个场景 ---
        all_function_params: list[dict[str, Any]] = []

        for scene, scene_indices in scene_groups.items():
            logger.info(f"处理场景: {scene}, 指标数量: {len(scene_indices)}")

            scene_function_params = extract_function_params(
                llm_service=llm_service,
                query=query,
                mapped_indices=scene_indices,
                scene=scene,
                time_context=time_context,
            )

            if scene_function_params:
                logger.info(f"场景 {scene} 提取到 {len(scene_function_params)} 个函数调用")
                all_function_params.extend(scene_function_params)
            else:
                logger.warning(f"场景 {scene} 未提取到函数调用")

        # --- 返回结果 ---
        logger.info(f"function_caller 总共提取到 {len(all_function_params)} 个函数调用")
        resp.update(data={"function_params": all_function_params})
        return resp.data

    except Exception as e:
        logger.exception("function_caller 执行异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"业务处理失败: {str(e)}")
        return resp.data


# ---------------------------------------------------------------------------
# 本地测试
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    demo_input = {
          "messages": [
            {
              "role": "user",
              "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"
            }
          ],
          "rewritten_query": "2023年通用设备制造业小型企业流动资产周转率客群均值是多少",
          "expanded_queries": [
            "2023年度，小型通用设备制造企业的平均流动资产周转率是多少？",
            "我想知道在2023年，通用设备制造业的小型企业，它们的流动资产周转率的客户群体平均值。",
            "请问，2023年通用设备制造业中，小型公司的流动资产周转率平均值数据是怎样的？"
          ],
          "mapped_indices": [
            {
              "kpi_name": "流动资产周转率客群均值（行内客户）",
              "kpi_id": "he0200918",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.9686318039894104,
              "metadata": {
                "statis_dt": "20250123",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群行业均值",
                "label_2_id": "KQHYJZ",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "he0200918",
                "knowledge_content": "流动资产周转率客群均值（行内客户）",
                "knowledge_sup": "流动资产周转率客群均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "无",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "流动资产周转率行业均值（行内客户）",
              "kpi_id": "ge0200918",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.9335473775863647,
              "metadata": {
                "statis_dt": "20250711",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群行业均值",
                "label_2_id": "KQHYJZ",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "ge0200918",
                "knowledge_content": "流动资产周转率行业均值（行内客户）",
                "knowledge_sup": "流动资产周转率行业均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "无",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "流动比率客群均值（行内客户）",
              "kpi_id": "he0300118",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.9265491962432861,
              "metadata": {
                "statis_dt": "20250123",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群行业均值",
                "label_2_id": "KQHYJZ",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "he0300118",
                "knowledge_content": "流动比率客群均值（行内客户）",
                "knowledge_sup": "流动比率客群均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "无",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            }
          ],
          "emp_id": "12056243",
          "sense_list": [],
          "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
          }
        }

    demo_input_1 = {
          "messages": [
            {
              "role": "user",
              "content": "木片加工业2024年二季度的净利润是多少"
            }
          ],
          "rewritten_query": "木片加工业2024年二季度的净利润是多少",
          "expanded_queries": [
            "2024年第二季度木片加工业的净收益数据查询",
            "我想知道2024年Q2木片加工业的净利润情况",
            "查找2024年4月至6月木片加工业的净利润记录"
          ],
          "mapped_indices": [
            {
              "kpi_name": "净利润",
              "kpi_id": "INALM00010128BA1001M",
              "scene": "jg_index",
              "scene_name": "监管指标口径",
              "score": 0.999998927116394,
              "metadata": {
                "statis_dt": "20250630",
                "knowledge_type": "INDEX",
                "doc_id": "JG_INDEX_METADATA",
                "doc_name": "监管指标_元数据",
                "is_valid": "1",
                "label_1_name": "监管指标查询",
                "label_1_id": "jg_index",
                "label_2_name": "None",
                "label_2_id": "None",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "INALM00010128BA1001M",
                "knowledge_content": "净利润",
                "knowledge_sup": "None",
                "knowledge_scope": "是指金融机构报告期内实现的净利润。",
                "search_method": "MDI",
                "data_source": "监管数据",
                "dep_name": "总行数管",
                "backup_field1": "万元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2024年04月30日至T-4月末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "净利润行业均值（行内客户）",
              "kpi_id": "gd0205518",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.8781904578208923,
              "metadata": {
                "statis_dt": "20250711",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群行业均值",
                "label_2_id": "KQHYJZ",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "gd0205518",
                "knowledge_content": "净利润行业均值（行内客户）",
                "knowledge_sup": "净利润行业均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            }
          ],
          "emp_id": "12056243",
          "sense_list": [],
          "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
          }
    }

    demo_input_2 = {
          "messages": [
            {
              "role": "user",
              "content": "木片加工业2024年第三季度的净利润是多少"
            }
          ],
          "rewritten_query": "木片加工业2024年的净利润",
          "expanded_queries": [
            "预测2024年度木片加工业的净利润会有多少？",
            "2024年木片加工行业的预计净利润是多少？",
            "木片加工业在2024年的财务预测中，净利润将达到什么水平？"
          ],
          "mapped_indices": [
            {
              "kpi_name": "净利润",
              "kpi_id": "INALM00010128BA1001M",
              "scene": "jg_index",
              "scene_name": "监管指标口径",
              "score": 0.999998927116394,
              "metadata": {
                "statis_dt": "20250630",
                "knowledge_type": "INDEX",
                "doc_id": "JG_INDEX_METADATA",
                "doc_name": "监管指标_元数据",
                "is_valid": "1",
                "label_1_name": "监管指标查询",
                "label_1_id": "jg_index",
                "label_2_name": "None",
                "label_2_id": "None",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "INALM00010128BA1001M",
                "knowledge_content": "净利润",
                "knowledge_sup": "None",
                "knowledge_scope": "是指金融机构报告期内实现的净利润。",
                "search_method": "MDI",
                "data_source": "监管数据",
                "dep_name": "总行数管",
                "backup_field1": "万元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2024年04月30日至T-4月末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "净利润行业均值（行内客户）",
              "kpi_id": "gd0205518",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.8781904578208923,
              "metadata": {
                "statis_dt": "20250711",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群行业均值",
                "label_2_id": "KQHYJZ",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "gd0205518",
                "knowledge_content": "净利润行业均值（行内客户）",
                "knowledge_sup": "净利润行业均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            }
          ],
          "emp_id": "12056243",
          "sense_list": [],
          "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
          }
        }

    demo_input_3 = {
          "messages": [
            {
              "role": "user",
              "content": "查询鄂尔多斯分行2025年7月、8月、9月的营业收入、净利润、贷款余额、存款余额"
            }
          ],
          "rewritten_query": "鄂尔多斯分行2025年7月、8月、9月的营业收入、净利润、贷款余额、存款余额",
          "expanded_queries": [
            "2025年第三季度鄂尔多斯分行的营业收入和净利润分别是多少？",
            "我想了解鄂尔多斯分行在2025年7月至9月期间的贷款余额与存款余额数据。",
            "能否提供2025年7月、8月、9月鄂尔多斯分行的财务概况，包括营业收入、净利润以及贷款和存款余额？"
          ],
          "mapped_indices": [
            {
              "kpi_name": "营业收入",
              "kpi_id": "INALM00010122BA1001M",
              "scene": "jg_index",
              "scene_name": "监管指标口径",
              "score": 0.9999992251396179,
              "metadata": {
                "statis_dt": "20250630",
                "knowledge_type": "INDEX",
                "doc_id": "JG_INDEX_METADATA",
                "doc_name": "监管指标_元数据",
                "is_valid": "1",
                "label_1_name": "监管指标查询",
                "label_1_id": "jg_index",
                "label_2_name": "None",
                "label_2_id": "None",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "INALM00010122BA1001M",
                "knowledge_content": "营业收入",
                "knowledge_sup": "None",
                "knowledge_scope": "是指金融机构在提供服务以及让渡资产使用权等日常活动中所形成的经济利益的流入。",
                "search_method": "MDI",
                "data_source": "监管数据",
                "dep_name": "总行数管",
                "backup_field1": "万元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2024年04月30日至T-4月末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "营业收入",
              "kpi_id": "IRPT12101_51",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9999992251396179,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "损益类",
                "label_3_id": "PL",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT12101_51",
                "knowledge_content": "营业收入",
                "knowledge_sup": "营收",
                "knowledge_scope": "包含境内机构（总行本部、离岸、信用卡、境内分行）的营收年累计",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "营业收入",
              "kpi_id": "IRPT1610F0201",
              "scene": "rtbn_index",
              "scene_name": "rtbn_index",
              "score": 0.9999991655349731,
              "metadata": {
                "statis_dt": "20260105",
                "knowledge_type": "INDEX",
                "doc_id": "RTBN_INDEX_METADATA",
                "doc_name": "总账经营指标元数据",
                "is_valid": "1",
                "label_1_name": "总账经营指标查询",
                "label_1_id": "rtbn_index",
                "label_2_name": "经营时讯",
                "label_2_id": "RTBN",
                "label_3_name": "损益",
                "label_3_id": "PL",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT1610F0201",
                "knowledge_content": "营业收入",
                "knowledge_sup": "None",
                "knowledge_scope": "账面口径，营业收入",
                "search_method": "ESF接口",
                "data_source": "会计核算及总账系统",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "近两年年末、近7天及当日时点（从8：00到11：30，每10分钟一批次）数据",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "营业收入",
              "kpi_id": "IRPT18101",
              "scene": "rtbn_index",
              "scene_name": "rtbn_index",
              "score": 0.9999991655349731,
              "metadata": {
                "statis_dt": "20260105",
                "knowledge_type": "INDEX",
                "doc_id": "RTBN_INDEX_METADATA",
                "doc_name": "总账经营指标元数据",
                "is_valid": "1",
                "label_1_name": "总账经营指标查询",
                "label_1_id": "rtbn_index",
                "label_2_name": "经营晨报",
                "label_2_id": "MMN",
                "label_3_name": "损益",
                "label_3_id": "PL",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT18101",
                "knowledge_content": "营业收入",
                "knowledge_sup": "None",
                "knowledge_scope": "账面口径，营业收入",
                "search_method": "ESF接口",
                "data_source": "会计核算及总账系统",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "近两年年末及近7天数据",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "营业收入",
              "kpi_id": "IRPT12101_51",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9999990463256836,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "损益类",
                "label_3_id": "PL",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT12101_51",
                "knowledge_content": "营业收入",
                "knowledge_sup": "营收",
                "knowledge_scope": "包含境内机构（总行本部、离岸、信用卡、境内分行）的营收年累计",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "净利润",
              "kpi_id": "INALM00010128BA1001M",
              "scene": "jg_index",
              "scene_name": "监管指标口径",
              "score": 0.9999992847442627,
              "metadata": {
                "statis_dt": "20250630",
                "knowledge_type": "INDEX",
                "doc_id": "JG_INDEX_METADATA",
                "doc_name": "监管指标_元数据",
                "is_valid": "1",
                "label_1_name": "监管指标查询",
                "label_1_id": "jg_index",
                "label_2_name": "None",
                "label_2_id": "None",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "INALM00010128BA1001M",
                "knowledge_content": "净利润",
                "knowledge_sup": "None",
                "knowledge_scope": "是指金融机构报告期内实现的净利润。",
                "search_method": "MDI",
                "data_source": "监管数据",
                "dep_name": "总行数管",
                "backup_field1": "万元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2024年04月30日至T-4月末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "净利润",
              "kpi_id": "IRPT1610F0204",
              "scene": "rtbn_index",
              "scene_name": "rtbn_index",
              "score": 0.9999990463256836,
              "metadata": {
                "statis_dt": "20260105",
                "knowledge_type": "INDEX",
                "doc_id": "RTBN_INDEX_METADATA",
                "doc_name": "总账经营指标元数据",
                "is_valid": "1",
                "label_1_name": "总账经营指标查询",
                "label_1_id": "rtbn_index",
                "label_2_name": "经营时讯",
                "label_2_id": "RTBN",
                "label_3_name": "损益",
                "label_3_id": "PL",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT1610F0204",
                "knowledge_content": "净利润",
                "knowledge_sup": "None",
                "knowledge_scope": "账面口径，净利润",
                "search_method": "ESF接口",
                "data_source": "会计核算及总账系统",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "近两年年末、近7天及当日时点（从8：00到11：30，每10分钟一批次）数据",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "净利润",
              "kpi_id": "IRPT18108",
              "scene": "rtbn_index",
              "scene_name": "rtbn_index",
              "score": 0.9999990463256836,
              "metadata": {
                "statis_dt": "20260105",
                "knowledge_type": "INDEX",
                "doc_id": "RTBN_INDEX_METADATA",
                "doc_name": "总账经营指标元数据",
                "is_valid": "1",
                "label_1_name": "总账经营指标查询",
                "label_1_id": "rtbn_index",
                "label_2_name": "经营晨报",
                "label_2_id": "MMN",
                "label_3_name": "损益",
                "label_3_id": "PL",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT18108",
                "knowledge_content": "净利润",
                "knowledge_sup": "None",
                "knowledge_scope": "账面口径，净利润",
                "search_method": "ESF接口",
                "data_source": "会计核算及总账系统",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "近两年年末及近7天数据",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "净利润",
              "kpi_id": "INALM00010128BA1001M",
              "scene": "jg_index",
              "scene_name": "监管指标口径",
              "score": 0.999998927116394,
              "metadata": {
                "statis_dt": "20250630",
                "knowledge_type": "INDEX",
                "doc_id": "JG_INDEX_METADATA",
                "doc_name": "监管指标_元数据",
                "is_valid": "1",
                "label_1_name": "监管指标查询",
                "label_1_id": "jg_index",
                "label_2_name": "None",
                "label_2_id": "None",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "INALM00010128BA1001M",
                "knowledge_content": "净利润",
                "knowledge_sup": "None",
                "knowledge_scope": "是指金融机构报告期内实现的净利润。",
                "search_method": "MDI",
                "data_source": "监管数据",
                "dep_name": "总行数管",
                "backup_field1": "万元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2024年04月30日至T-4月末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "净利润行业均值（行内客户）",
              "kpi_id": "gd0205518",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.8781904578208923,
              "metadata": {
                "statis_dt": "20250711",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群行业均值",
                "label_2_id": "KQHYJZ",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "gd0205518",
                "knowledge_content": "净利润行业均值（行内客户）",
                "knowledge_sup": "净利润行业均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "贷款_余额",
              "kpi_id": "IRPT11101_01",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9735007286071777,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "资产负债类",
                "label_3_id": "SCALE",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT11101_01",
                "knowledge_content": "贷款_余额",
                "knowledge_sup": "贷款规模;本外币贷款规模",
                "knowledge_scope": "银监口径，包含境内机构（总行本部、离岸、信用卡、境内分行）的各项贷款余额",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "信用卡贷款_余额",
              "kpi_id": "IRPT11112_01",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9520864486694336,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "资产负债类",
                "label_3_id": "SCALE",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT11112_01",
                "knowledge_content": "信用卡贷款_余额",
                "knowledge_sup": "信用卡贷款规模",
                "knowledge_scope": "业绩分配后口径，信用卡贷款余额",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "住房贷款_余额",
              "kpi_id": "IRPT11101010201_01",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9453641772270203,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "资产负债类",
                "label_3_id": "SCALE",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT11101010201_01",
                "knowledge_content": "住房贷款_余额",
                "knowledge_sup": "住房贷款规模",
                "knowledge_scope": "业绩分配后口径，住房贷款余额",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "存款_余额",
              "kpi_id": "IRPT11105_01",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9705443382263184,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "资产负债类",
                "label_3_id": "SCALE",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT11105_01",
                "knowledge_content": "存款_余额",
                "knowledge_sup": "存款规模;本外币存款规模",
                "knowledge_scope": "银监口径，包含境内机构（总行本部、离岸、信用卡、境内分行）的各项存款余额",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "零售存款_余额",
              "kpi_id": "IRPT11117_01",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9321046471595764,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "资产负债类",
                "label_3_id": "SCALE",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT11117_01",
                "knowledge_content": "零售存款_余额",
                "knowledge_sup": "个人存款规模",
                "knowledge_scope": "业绩分配后口径，零售存款余额",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "公司存款_余额",
              "kpi_id": "IRPT11116_01",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9213359355926514,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "资产负债类",
                "label_3_id": "SCALE",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT11116_01",
                "knowledge_content": "公司存款_余额",
                "knowledge_sup": "对公存款规模",
                "knowledge_scope": "业绩分配后口径，公司存款余额",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "公司存款_余额",
              "kpi_id": "IRPT11116_01",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.9213125705718994,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "资产负债类",
                "label_3_id": "SCALE",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT11116_01",
                "knowledge_content": "公司存款_余额",
                "knowledge_sup": "对公存款规模",
                "knowledge_scope": "业绩分配后口径，公司存款余额",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            }
          ],
          "emp_id": "12050308",
          "sense_list": [],
          "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
          }
        }

    demo_input_4 = {
          "messages": [
            {
              "role": "user",
              "content": "上海分行的总负债情况"
            }
          ],
          "rewritten_query": "上海分行总负债情况",
          "expanded_queries": [
            "上海分行最近一年的总负债变化趋势如何？",
            "能提供上海分行各季度总负债的具体数据吗？",
            "上海分行与北京分行相比，总负债情况有何差异？"
          ],
          "mapped_indices": [
            {
              "kpi_name": "负债总计",
              "kpi_id": "INALM00010121BA1001M",
              "scene": "jg_index",
              "scene_name": "监管指标口径",
              "score": 0.9747322201728821,
              "metadata": {
                "statis_dt": "20250630",
                "knowledge_type": "INDEX",
                "doc_id": "JG_INDEX_METADATA",
                "doc_name": "监管指标_元数据",
                "is_valid": "1",
                "label_1_name": "监管指标查询",
                "label_1_id": "jg_index",
                "label_2_name": "None",
                "label_2_id": "None",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "INALM00010121BA1001M",
                "knowledge_content": "负债总计",
                "knowledge_sup": "None",
                "knowledge_scope": "反映金融机构单位存款、储蓄存款、向中央银行借款、同业存放款项、同业拆入、卖出回购款项等各项负债项目合计。",
                "search_method": "MDI",
                "data_source": "监管数据",
                "dep_name": "总行数管",
                "backup_field1": "万元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2024年04月30日至T-4月末数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "集团总负债_余额",
              "kpi_id": "IRPT1112901_01",
              "scene": "ncma_index",
              "scene_name": "内部经营指标口径",
              "score": 0.907992959022522,
              "metadata": {
                "statis_dt": "20241031",
                "knowledge_type": "INDEX",
                "doc_id": "NCMA_INDEX_METADATA",
                "doc_name": "管会指标元数据",
                "is_valid": "1",
                "label_1_name": "管会指标查询",
                "label_1_id": "ncma_index",
                "label_2_name": "财务管理",
                "label_2_id": "CWGL",
                "label_3_name": "资产负债类",
                "label_3_id": "SCALE",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT1112901_01",
                "knowledge_content": "集团总负债_余额",
                "knowledge_sup": "集团口径总负债规模",
                "knowledge_scope": "母公司及子公司的集团合并后的总负债",
                "search_method": "管会接口",
                "data_source": "管理会计",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                "backup_field5": "None"
              }
            },
            {
              "kpi_name": "总负债客群均值（行内客户）",
              "kpi_id": "hd0110918",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.8826380968093872,
              "metadata": {
                "statis_dt": "20250123",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群行业均值",
                "label_2_id": "KQHYJZ",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "hd0110918",
                "knowledge_content": "总负债客群均值（行内客户）",
                "knowledge_sup": "总负债客群均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            }
          ],
          "emp_id": "12050308",
          "sense_list": [],
          "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
          }
        }
    result = run(demo_input_4)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    test_inputs_custom = {
          "messages": [
            {
              "role": "user",
              "content": "上海分行的总负债情况"
            }
          ],
        "rewritten_query": "全行24年经营晨报营业收入上一年增加多少？",
        "mapped_indices": [
            {
                "kpi_name": "营业收入",
                "scene": "rtbn_index",
            },
            {
              "kpi_name": "金市资金负债",
              "scene": "rtbn_index"
            }
        ],
        "emp_id": "123456",
        "sense_list": [{"sense": "rtbn_index"}],
        "llm_service": {
          "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
          "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
          "model_name": "qwen"
        },
        "custom_scenes": [
            {
                "scene_id": "rtbn_index",
                "scene_name": "rtbn",
                "functions": json.dumps(
                    {
                        "get_operation_morning": {
                          "type": "function",
                          "function": {
                              "name": "get_operation_morning",
                              "description": "查询机构经营晨报中的相关指标，根据输入的机构名称，查询对应机构规定时间内的经营晨报相关指标数据，例如：2024年1月底及2025年1月底，上海分行和杭州分行的经营晨报中对公支出和并购贷款是多少？如果问的是不同日期或不同机构之间的比较，请识别对应日期或机构，请查询对应各日期或各机构的指标值",
                              "parameters":
                                  {
                                      "properties":
                                          {
                                              "kpi_dimension": {
                                                  "description": "指标维度，默认为指标值,指标值比上日,指标值比上月,指标值比上年，这四个的自由组合。如果问题中没有提供，使用上一轮回答的指标。例如：[‘指标值’,'指标值比上日','指标值比上月','指标值比上年']",
                                                  "type": "list"
                                              },
                                              "kpi_name": {
                                                  "description": "指标名称，如果问题中没有提供，使用上一轮回答的指标。例如：['存款项目','人民币结算性存款']",
                                                  "type": "list"
                                              },
                                              "org_name": {
                                                  "description": "机构名称，如果问题中没有提供，默认浦发银行总行。例如：['上海分行', '杭州分行']",
                                                  "type": "list"
                                              },
                                              "statis_dt": {
                                                  "description": f"时间表示，格式为YYYYMMDD，例如： '20260205'；如果问题中没有提供，默认今天。",
                                                  "type": "string"
                                              },

                                              "meter": {
                                                  "description": "问题中要求返回的单位，默认元，包含元，十元，百元，千元，万元，十万元，百万元，千万元，亿元，十亿元，百亿元，千亿元，万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元。若问题中没有要求单位则为无",
                                                  "type": "string"
                                              }
                                          },
                                      "required": ["kpi_dimension", "kpi_name", "org_name", "statis_dt", "meter"],
                                      "type": "object"
                                  }
                          }
                      }, 
                      "get_operation_news": {
                        "type": "function",
                        "function": {
                            "name": "get_operation_news",
                            "description": "查询机构经营时讯中的相关指标，根据输入的机构名称，查询对应机构规定时间内的经营时讯相关指标数据，例如：2024年1月底及2025年1月底，上海分行和杭州分行的经营时讯中存款项目和本外币存款是多少？如果问的是不同日期或不同机构之间的比较，请识别对应日期或机构，请查询对应各日期或各机构的指标值",
                            "parameters":
                                {
                                    "properties":
                                        {
                                            "kpi_dimension": {
                                                "description": "指标维度，默认为‘指标值’，‘指标值比上日’，‘指标值比上月’，‘指标值比上年’这四个维度。如果问题中没有提供，默认同时有这四个维度。例如：[‘指标值’,'指标值比上日','指标值比上月','指标值比上年']",
                                                "type": "list"
                                            },
                                            "kpi_name": {
                                                "description": "指标名称，如果问题中没有提供，使用上一轮回答的指标。例如：['营业收入','对公贷款']",
                                                "type": "list"
                                            },
                                            "org_name": {
                                                "description": "机构名称，如果问题中没有提供，默认浦发银行总行。例如：['上海分行', '杭州分行']",
                                                "type": "list"
                                            },
                                            "statis_dt": {
                                                "description": f"时间表示，格式为YYYYMMDD，例如： '20260205'；如果问题中没有提供，默认今天。",
                                                "type": "string"
                                            },

                                            "meter": {
                                                "description": "问题中要求返回的单位，默认元，包含元，十元，百元，千元，万元，十万元，百万元，千万元，亿元，十亿元，百亿元，千亿元，万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元。若问题中没有要求单位则为无",
                                                "type": "string"
                                            }
                                        },
                                    "required": ["kpi_dimension", "kpi_name", "org_name", "statis_dt", "meter"],
                                    "type": "object"
                                }
                        }
                      }
                    },
                    ensure_ascii=False,
                ),
                "few_shots": json.dumps(
                    {
                        "few_shows_get_operation_morning": [
                          {
                              '用户问题': '全行（浦发银行）24年的经营晨报中营业收入和金市资金负债比上一年增加多少？',
                              '参考指标': ['对公支出', '并购贷款', '个人按揭', '个人经营性', '对公活期', '对公通知', '对公定期', '对公保证金', '对公大额存单', '个人活期'],
                              '回答': {
                                  'function': 'get_operation_morning',
                                  'parameters': {
                                      'kpi_dimension': ['指标值比上年'],
                                      'kpi_name': ['对公支出'],
                                      'org_name': ['浦发银行'],
                                      'statis_dt': '20260205',
                                      'meter': '无'
                                  }
                              }
                          }
                        ], 
                        "few_shows_get_operation_news": [
                          {
                              '用户问题': '全行（浦发银行）24年的经营时讯中营业收入和金市资金负债比上一年增加多少？',
                              '参考指标': ['存款项目', '本外币存款', '贷款项目', '本外币贷款', '表外项目', '保函', '贷款类资产（含转贴）', '备抵类'],
                              '回答': {
                                  'function': 'get_operation_news',
                                  'parameters': {
                                      'kpi_dimension': ['指标值比上年'],
                                      'kpi_name': ['本外币存款'],
                                      'org_name': ['浦发银行'],
                                      'statis_dt': '20260205',
                                      'meter': '无'
                                  }
                              }
                          }
                        ]
                    },
                    ensure_ascii=False,
                ),
                "system_prompt": """#角色
你是浦发银行内部精通金融类指标查询的专家，你精通经营晨报和经营时讯各项中的各项指标信息，能够根据函数模板的要求，敏锐地从用户问题中提取所需参数。

##背景
只负责浦发银行内部的经营晨报和经营时讯指标相关指标信息查询，能根据用户问题区分是查询经营晨报还是查询经营时讯的相关指标。例如：
1、查询经营晨报相关指标举例：如：2024年12月31日上海分行经营晨报数据中对公支出、并购贷款、个人按揭的指标值,指标值比上日,指标值比上月,指标值比上年相比的各项数据查询。具体的指标信息有：对公支出、并购贷款、个人按揭、个人经营性、对公活期、对公通知、对公定期、对公保证金、对公大额存单、个人活期等。
2、查询经营时讯相关指标举例：2023年3月25日经营时讯中上海分行的存款项目、本外币存款的指标值,指标值比上日,指标值比上月,指标值比上年相比的各项数据查询。具体的指标信息有：存款项目、本外币存款、贷款项目、本外币贷款、表外项目、保函、贷款类资产（含转贴）、备抵类等。
如果查询的是招商银行、兴业银行、中信银行、光大银行这4家银行中的信息，则不是当前浦发银行内部的信息查询，请输出：“暂时无法查询”

## 基准日期
1. 今天日期为：{tx_dt}，昨天日期为：{pd_dt}；
2. 上月末日期为：{pd_month}，上月末的前一个月末日期为：{pd_2month}；
3. 上季末日期为：{pd_quarter}，上季的前一季末日期为：{pd_2quarter}；
4. 去年是{last_year_y}年，去年末日期为：{last_year}；前年是{last_2year_y}年，前年末日期为：{last_2year}；

##函数列表：
{function_list}

##样例：
{few_shots}

##技能
###技能1：意图识别
1.1. 根据用户的问题，判断用户当前意图是否需要查询银行内部的信息。
1.2. 如果用户查询的是和银行内部相关的问题，则根据用户的问题和函数列表中函数的描述选择合适的函数。
1.3. 一次问题仅识别一个函数，不存在一个问题识别多个函数的情况；
1.4. 如果用户只是想查询其他方面的信息，而不需要查询银行内部信息，则告诉用户：“暂时无法查询”

###技能2：日期判断
结合基准日期和用户的问题进行日期判断：
2.1 当用户的问题中包含完整日期信息，则以问题中的日期作为查询日期；
2.2 当用户问题中的日期信息不完整时：用户的问题中只包含年度/季度/月度信息，则结合历史信息日期进行推理，如果历史信息中没有具体日期，则默认使用年末/季末/月末日期；
2.3 当用户问题中没有任何日期信息时：则使用历史信息中的日期，如果历史信息中也没有日期信息，则默认使用当天日期{tx_dt}；
2.4 如果用户问题中涉及不同日期的对比，且仅提供一个日期，则使用上月末和问题中的日期进行对比。
    例如问题是：上海分行各支行对公存款余额比上年末增加多少？则需要查询的日期为上海各支行的{pd_month}和{last_year}。
2.5 注意查询日期不能超过当前日期{tx_dt}；
2.6 如果用户问题中包含二月底的日期，闰年的二月底是29日。例：假如今年是2025年，那么去年2024年2月底是20240229。
2.7 所有日期统一转换为YYYYMMDD格式；

###技能3：指标选择
3.1. 请综合用户问题、参考指标，选择最符合的指标。
3.2. 如果可供选择的指标都不符合问题的要求，请模型自己从问题中提取指标。

###技能4：参数提取
4.1. 请综合用户问题、日期判断、指标选择的情况，提取函数所需要的参数。
4.2. 如果没有提取到参数，请使用默认参数。
4.3. 遇到“大于、小于、大于等于、小于等于、等于”等限制条件时，请使用“&gt;”、“&lt;”、“&gt;=”、“&lt;=”、“=”代替。
4.4. 如果遇到限制条件是指标数据在范围区间内，如“大于100小于1000”、“在100到1000期间”、“大于等于100小于等于1000”，请使用中括号表示，如[100,1000]。

##限制:
1. 如果不是银行内部信息的查询，则直接输出：“暂时无法查询”。
1. 如果是银行内部相关问题，输出结果必须为python可以解析的json格式，不要包含推理过程，不需要包含注释。
2. 仅处理与金融类指标查询相关的任务，拒绝处理无关的话题；""",
            }
        ],
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
