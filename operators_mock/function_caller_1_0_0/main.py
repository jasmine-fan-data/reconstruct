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
        "rewritten_query": "2023年零售业的营业利润和营业收入怎么样？",
        "expanded_queries": [],
        "messages": [{"role": "user", "content": "今年零售业的营业利润和营业收入"}],
        "mapped_indices": [
            {
                "kpi_name": "营业利润行业均值",
                "kpi_id": "COCAZ00010013BA1001M_001",
                "scene": "cwfx_index",
                "scene_name": "上市公司标准值口径",
                "metadata": {
                    "knowledge_content": "营业利润行业均值",
                    "knowledge_id": "COCAZ00010013BA1001M_001",
                    "label_1_id": "cwfx_index",
                    "backup_field1": "万元",
                },
            },
            {
                "kpi_name": "营业收入行业均值",
                "kpi_id": "COCAZ00010013BA1001M_002",
                "scene": "cwfx_index",
                "scene_name": "上市公司标准值口径",
                "metadata": {
                    "knowledge_content": "营业收入行业均值",
                    "knowledge_id": "COCAZ00010013BA1001M_002",
                    "label_1_id": "cwfx_index",
                    "backup_field1": "万元",
                },
            },
        ],
        "emp_id": "12056243",
        "sense_list": [{"sense": "cwfx_index"}, {"sense": "ncma_index"}],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen2.5-7B-Instruct",
        },
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
