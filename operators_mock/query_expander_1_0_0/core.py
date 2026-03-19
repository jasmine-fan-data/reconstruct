# -*- coding: utf-8 -*-
import requests
from typing import Dict, Any, List

# 兼容项目内log模块和原生logging
try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


class LLMServiceError(Exception):
    """扩展问题生成服务异常类（对齐原代码异常体系）"""
    pass


def build_expand_messages(
        messages: List[Dict[str, Any]],
        expand_type: str,
        expand_size: int,
        extra_context: str
) -> List[Dict[str, str]]:
    """
    构造生成扩展问题的 messages 列表，整合历史上下文、扩展类型、数量要求和额外信息。
    """
    # 映射扩展类型的描述（让大模型理解不同扩展方向的要求）
    expand_type_desc = {
        "broaden": "广度扩展：围绕既定核心问题，延伸生成场景适配、替代选项、基础认知等各类关联问题，全面拓宽提问范围与覆盖面",
        "deepen": "深度扩展：聚焦核心问题的核心细节与关键要点，生成深挖底层规则、细则条款、评判依据、实操标准的专业纵深型追问",
        "diverse_angles": "多维度扩展：跳出单一视角，从用户、实操、利弊、特殊情况等不同立场，生成差异化且不重复的关联问题"
    }

    # 系统提示词：明确大模型的任务和输出格式
    system_content = (
        "你是一个专业的问题扩展助手，需要根据用户提供的对话上下文，生成指定类型和数量的扩展问题。\n"
        f"【扩展类型要求】：{expand_type_desc.get(expand_type, expand_type_desc['broaden'])}\n"
        f"【生成数量】：严格生成 {expand_size} 个扩展问题\n"
        f"【额外上下文】：{extra_context if extra_context else '无'}\n"
        "输出要求：\n"
        "1. 仅输出扩展问题列表，每个问题单独一行，不要编号、不要解释、不要额外话术；\n"
        "2. 问题语言通俗易懂；\n"
        "3. 确保生成的问题数量严格匹配要求，不要多也不要少。"
    )

    # 构建 messages 列表
    expand_messages = [{"role": "system", "content": system_content}]

    # 加入历史对话上下文
    if messages:
        for msg in messages:
            role = msg.get("role")
            content = msg.get("content")
            if role and content:
                expand_messages.append({"role": role, "content": content})

    # 最终用户指令（兜底提醒生成要求）
    expand_messages.append({
        "role": "user",
        "content": f"请按照要求生成 {expand_size} 个{expand_type_desc[expand_type]}的扩展问题，仅输出问题列表（每行一个）。"
    })

    return expand_messages


def call_llm_for_expand(
        llm_cfg: Dict[str, Any],
        messages: List[Dict[str, Any]],
        expand_type: str = "broaden",
        expand_size: int = 3,
        extra_context: str = ""
) -> Dict[str, List[Dict[str, str]]]:
    """
    真实调用大模型的扩展问题生成核心函数（非 Mock 版本）。
    调用大模型生成指定类型、数量的扩展问题，返回标准化格式结果。

    :param llm_cfg: 大模型配置（base_url/api_key/model_name等）
    :param messages: 对话上下文消息列表
    :param expand_type: 扩展方向（broaden/deepen/diverse_angles）
    :param expand_size: 期望生成的扩展问题数量
    :param extra_context: 额外上下文信息
    :return: 包含expanded_queries的字典，对齐业务约定格式
    """
    # 1. 核心参数合法性校验
    if expand_size <= 0:
        raise LLMServiceError(f"扩展问题数量必须为正整数，当前值: {expand_size}")

    valid_expand_types = ["broaden", "deepen", "diverse_angles"]
    if expand_type not in valid_expand_types:
        raise LLMServiceError(
            f"不支持的扩展方向: {expand_type}，仅支持 {valid_expand_types}"
        )

    # 2. 打印参数日志（保持原日志粒度）
    logger.info("=== [Real query_expander] 收到扩展问题生成请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name', '未知模型')}")
    logger.info(f"扩展方向: {expand_type} | 生成数量: {expand_size}")
    logger.info(f"对话上下文数: {len(messages) if messages else 0}")
    logger.info(f"额外上下文: {extra_context if extra_context else '无'}")

    # 3. 校验大模型配置（对齐原风格转换函数的配置校验）
    base_url = llm_cfg.get("base_url")
    api_key = llm_cfg.get("api_key")
    model_name = llm_cfg.get("model_name")
    if not base_url:
        raise LLMServiceError("llm_cfg.base_url 配置缺失")
    if not api_key:
        raise LLMServiceError("llm_cfg.api_key 配置缺失")
    if not model_name:
        raise LLMServiceError("llm_cfg.model_name 配置缺失")

    # 4. 构建大模型请求参数
    url = base_url.rstrip("/")
    headers = {
        "Authorization": "Bearer " + api_key,
        "Content-Type": "application/json",
    }

    # 构建请求的 messages
    payload_messages = build_expand_messages(messages, expand_type, expand_size, extra_context)

    payload = {
        "model": model_name,
        "stream": False,  # 强制非流式
        "messages": payload_messages,
        "temperature": llm_cfg.get("temperature", 0.6),  # 扩展问题生成适度发散即可
        "max_tokens": llm_cfg.get("max_tokens", 500)  # 限制生成长度，避免冗余
    }

    try:
        # 5. 调用大模型接口（设置60秒超时）
        logger.info("开始调用大模型生成扩展问题...")
        response = requests.post(url, json=payload, headers=headers, timeout=60)

        if response.status_code != 200:
            raise LLMServiceError(f"大模型请求失败: {response.status_code} - {response.text}")

        # 6. 解析大模型响应
        data = response.json()
        llm_raw_text = data["choices"][0]["message"]["content"].strip()

        # 解析文本为扩展问题列表（按行分割，过滤空行）
        expanded_queries = []
        for line in llm_raw_text.split("\n"):
            line = line.strip()
            if line:  # 跳过空行
                expanded_queries.append({"expanded_query": line})

        # 兜底处理：如果生成的数量不足，补充提示（可选，根据业务需求调整）
        if len(expanded_queries) < expand_size:
            logger.warning(f"大模型生成的扩展问题数量不足（生成{len(expanded_queries)}个，要求{expand_size}个）")
        # 截取到指定数量（避免生成过多）
        final_queries = expanded_queries[:expand_size]

        logger.info(f"成功生成 {len(final_queries)} 个扩展问题")
        logger.info("=== [Real query_expander] 扩展问题生成请求处理完成 ===")

        # 7. 返回标准化格式
        return {
            "expanded_queries": final_queries
        }

    except requests.exceptions.RequestException as e:
        logger.error(f"大模型网络请求异常: {str(e)}")
        raise LLMServiceError(f"网络请求失败: {str(e)}")
    except (KeyError, IndexError, ValueError) as e:
        logger.error(f"大模型响应解析异常: {str(e)}，响应内容: {data if 'data' in locals() else '无'}")
        raise LLMServiceError(f"响应格式异常，无法解析: {str(e)}")