# -*- coding: utf-8 -*-
"""
result_formatter 核心逻辑
将查询结果转换为中文 Markdown 表格，并调用 LLM 生成自然语言回答。
"""
from __future__ import annotations

import json
import uuid
from typing import Any

import pandas as pd
import requests

from log import logger


# ---------------------------------------------------------------------------
# 模块常量
# ---------------------------------------------------------------------------
# 场景标识 -> 中文描述
_SCENE_NAME_MAPPING: dict[str, str] = {
    "ncma_index":   "内部经营指标口径，来源于管理会计系统",
    "cwfx_index":   "上市公司标准值口径，来源于财务分析组件",
    "cwfxkq_index": "行内客户标准值口径，来源于财务分析组件",
    "jg_index":     "监管指标口径，来源于金融监管统计报送系统",
    "tj_ty_index":  "同业指标口径，来源于金融监管统计报送系统",
}

# 各场景英文 key -> 中文 key 转换；__ignore__ 列表中的字段直接丢弃
_KEY_MAPPING_BY_SCENE: dict[str, dict[str, Any]] = {
    'cwfx_index': {
        'kpi_value': '指标值',
        'kpi_name': '指标名',
        'industry_name': '行业名',
        'statis_dt': '数据日期',
        'index_dt': '数据日期',
        'rank': '排名',
        # 需要忽略的字段（不输出）
        '__ignore__': ['idx_cd', 'idy_cd']
    },
    'cwfxkq_index': {
        'kpi_value': '指标值',
        'kpi_name': '指标名',
        'industry_name': '行业名',
        'cust_scale_name': '客群规模',
        'statis_dt': '数据日期',
        'index_dt': '数据日期',
        'rank': '排名',
        # 需要忽略的字段（不输出）
        '__ignore__': ['index_id', 'indus_type']
    },
    'tj_ty_index': {
        'org_name': '机构名称',
        'area_name': '区域名称',
        'province_name': '省份',
        'branch': '分行',
        'statis_dt': '统计日期',
        'rank': '排名',
        'kpi_value': '指标值',
        'kpi_name': '指标名'
    },
    'jg_index': {
        'kpi_value': '指标值',
        'kpi_name': '指标名',
        'branch': '分行',
        'statis_dt': '统计日期',
    },
    'ncma_index': {
        'kpi_value': '指标值',
        'kpi_name': '指标名',
        'index_substract': '指标差值',
        'index_increase': '指标增幅',
        'org_id': '机构号',
        'org_name': '机构名',
        'statis_dt': '数据日期',
        'org_level': '机构层级',
        'area_name': '区域名',
        'area_id': '区域编号',
        'rank': '排名',
        'rate_increase': '增长率'
    }
}

# 需要截断为 YYYY-MM-DD 的日期字段
_DATE_FIELDS: frozenset[str] = frozenset({
    "DATE_DT", "DATA_DT", "statis_dt", "idx_dt", "index_dt",
})

# 需要按百分比格式化的字段
_PERCENT_FIELDS: frozenset[str] = frozenset({"increase", "rate_increase"})

_LLM_SYSTEM_PROMPT = (
    "# 角色\n"
    "你是一个精通金融类指标查询的专家，能够结合查询结果给用户最终回答。\n\n"
    "# 润色回答规则\n"
    "1. **简洁原则**：减少描述性语句，不要自由发挥，尽可能简洁。提取的指标仅供参考，主要参考用户的原始问题进行回答。\n\n"
    "2. **日期处理**：如果查询结果中有日期，以查询结果中的日期为准；如果查询结果中没有日期，则以用户问题中的日期为准。\n\n"
    "3. **多口径结果处理**：\n"
    "   - 当查询结果中有多个口径的结果时，选择最符合的指标口径进行回答，并说明数据来源\n"
    "   - 如果涉及多个口径的数据，分别说明各口径来源，表述可自然灵活，如\"据监管指标口径...\"、"
    "\"根据内部经营指标口径...\"、\"按上市公司标准值口径...\"等\n"
    "   - **特别注意：不要将各指标口径的内容混在一起**\n"
    "   - 内部经营指标口径的数据只用于回答浦发银行相关问题\n\n"
    "4. **单位处理**：当用户问题和查询结果中均没有指明指标值单位时，默认单位为\"元\"。\n\n"
    "5. **异常结果处理**：\n"
    "   - 如果查询结果是\"指标未识别\"，回答\"当前查询的指标不在问答范围内，请查看指标清单获取指标查询范围。\"\n"
    "   - 如果查询结果中有msg信息（如\"完全无权限\"、\"无数据\"等），请基于msg信息进行回答，并说明数据来源\n"
    "     例如：查询结果msg为\"完全无权限\"，可回答\"内部经营指标口径暂无权限\"或\"据内部经营指标口径，当前暂无权限\"\n\n"
    "6. **境外分行**：如果用户问题涉及香港分行、伦敦分行、新加坡分行，直接回复\"境外分行指标数据暂未引入\"\n\n"
    "7. **非金融指标问题**：如果用户问题与金融指标查询无关，回复\"我是指标问答助手，专注于金融类指标查询与分析，"
    "暂不提供其他类型问题解答服务，如您有金融指标相关问题，请随时告诉我吧，很乐意为您解答~\"\n\n"
    "# 输出格式\n"
    "1. 用中文回答\n"
    "2. 直接回答用户问题，给出关键数据\n"
    "3. 语言简洁清晰，重点突出\n"
    "4. 如果有多个场景的数据，分别说明各口径来源，表述自然流畅"
    "5. 对于引用数据中较大的金额，回答时适当进行单位转换，如使用'万元'、'百万元'、'亿元'等单位"
    "6. 当数据缺失时，告知用户当前指标对应数据存储的日期范围"
)


class LLMServiceError(Exception):
    """LLM 服务调用异常"""
    pass


# ---------------------------------------------------------------------------
# 数据转换工具
# ---------------------------------------------------------------------------
def _coerce_data_list(data: Any) -> list[dict] | None:
    """将 data 字段统一为 list[dict]；解析失败返回 None。"""
    if isinstance(data, list):
        return data
    if isinstance(data, str) and data.strip():
        try:
            parsed = json.loads(data)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError as e:
            logger.error(f"data 字段 JSON 解析失败: {e}")
    return None


def _format_value(scene: str, key: str, value: Any) -> Any:
    """对单个 (scene, key, value) 应用业务规则的格式化。"""
    if value is None:
        return value

    # 日期截断
    if key in _DATE_FIELDS and len(str(value)) > 10:
        return str(value)[:10]

    # 百分比格式化
    if key in _PERCENT_FIELDS:
        try:
            return f"{float(value) * 100:.2f}%"
        except (ValueError, TypeError):
            return value

    # jg_index 场景的金额放大并千分位
    if scene == "jg_index" and key == "kpi_value":
        try:
            return f"{float(value) * 10000:,.2f}"
        except (ValueError, TypeError):
            return value

    # cwfxkq_index 客群规模空值显示
    if scene == "cwfxkq_index" and key == "cust_scale_name" and value == "":
        return "/"

    return value


def _convert_keys_to_chinese(
    data_list: list[dict[str, Any]],
    scene: str,
    index_dict: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """将一行行的英文 key 转换为中文 key，并按业务规则格式化值。"""
    if not data_list:
        return []

    scene_mapping = _KEY_MAPPING_BY_SCENE.get(scene, {})
    ignore_keys: set[str] = set(scene_mapping.get("__ignore__", []))
    index_id_set: set[str] = set(index_dict.values()) if index_dict else set()

    converted = []
    for item in data_list:
        new_item: dict[str, Any] = {}
        for eng_key, raw_value in item.items():
            if eng_key in ignore_keys or eng_key == "__ignore__":
                continue

            value = _format_value(scene, eng_key, raw_value)

            # kpi_id 通过 index_dict 还原指标名
            if eng_key == "kpi_id" and index_dict:
                value = index_dict.get(str(value), value)

            # 列名本身就是指标 ID（出现在 index_dict.values 中），统一归入"指标名"列
            if index_id_set and eng_key in index_id_set:
                new_item["指标名"] = value
                continue

            chi_key = scene_mapping.get(eng_key, eng_key)
            if chi_key == "__ignore__":
                continue
            new_item[chi_key] = value
        converted.append(new_item)
    return converted


def _to_markdown_table(data_list: list[dict[str, Any]]) -> str:
    """将一组字典转换为 Markdown 表格字符串。"""
    if not data_list:
        return ""
    try:
        df = pd.DataFrame(data_list)
        columns = df.columns.tolist()
        header = "| " + " | ".join(str(col) for col in columns) + " |"
        separator = "| " + " | ".join("---" for _ in columns) + " |"
        rows = [
            "| " + " | ".join("" if v is None else str(v) for v in row) + " |"
            for _, row in df.iterrows()
        ]
        return "\n".join([header, separator, *rows])
    except Exception as e:
        logger.error(f"转换 Markdown 表格失败: {e}")
        return ""


def _build_tables_content(query_result: list[dict[str, Any]]) -> tuple[str, str]:
    """遍历所有场景，拼装合并后的 Markdown 表格内容。

    返回:
        (full_content, full_content_for_answer):
        full_content 包含所有数据；full_content_for_answer 排除带 msg 字段的提示行。
    """
    logger.info(f"开始构建表格内容，共 {len(query_result)} 个场景")

    table_parts: list[str] = []
    table_parts_for_answer: list[str] = []
    for idx, item in enumerate(query_result, start=1):
        scene = item.get("scene", "")
        if not scene:
            logger.warning(f"第 {idx} 项数据缺少 scene 字段，跳过")
            continue

        data_list = _coerce_data_list(item.get("data"))
        if not data_list:
            logger.warning(f"场景 [{scene}] 的 data 为空或解析失败，跳过")
            continue

        scene_name = _SCENE_NAME_MAPPING.get(scene, f"未知场景({scene})")
        data_list_for_answer = [d for d in data_list if "msg" not in d]

        converted = _convert_keys_to_chinese(data_list, scene)
        markdown_table = _to_markdown_table(converted)

        if markdown_table:
            table_parts.append(f"**{scene_name}**\n\n{markdown_table}")
            logger.info(f"场景 [{scene}] 表格构建成功，数据行数: {len(converted)}")

        if data_list_for_answer:
            converted_answer = _convert_keys_to_chinese(data_list_for_answer, scene)
            markdown_table_answer = _to_markdown_table(converted_answer)
            if markdown_table_answer:
                table_parts_for_answer.append(f"**{scene_name}**\n\n{markdown_table_answer}")

    full_content = "\n\n".join(table_parts)
    full_content_for_answer = "\n\n".join(table_parts_for_answer)
    logger.info(
        f"表格构建完成: 完整 {len(table_parts)} 段 / 答案 {len(table_parts_for_answer)} 段"
    )
    return full_content, full_content_for_answer


# ---------------------------------------------------------------------------
# LLM 调用
# ---------------------------------------------------------------------------
def _build_chat_url(base_url: str) -> str:
    """统一拼装出 OpenAI 兼容的 /chat/completions URL。"""
    base_url = base_url.rstrip("/")
    if base_url.endswith("/chat/completions"):
        return base_url
    return base_url + "/chat/completions"


def _empty_response(model_name: str, content: str) -> dict[str, Any]:
    """构造一个 OpenAI 兼容的兜底响应。"""
    return {
        "id": f"chatcmpl-{uuid.uuid4()}",
        "object": "chat.completion",
        "model": model_name,
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": content, "reference": []},
            "finish_reason": "stop",
        }],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


def _call_llm(
    llm_service: dict[str, Any],
    messages: list[dict[str, Any]],
    tables_content: str,
) -> dict[str, Any]:
    """调用 LLM 服务并返回 OpenAI 兼容响应。"""
    url = _build_chat_url(llm_service["base_url"])
    model_name = llm_service.get("model_name", "qwen2.5-72b")
    headers = {
        "Authorization": f"{llm_service['api_key']}",
        "Content-Type": "application/json",
    }

    full_messages: list[dict[str, Any]] = [{"role": "system", "content": _LLM_SYSTEM_PROMPT}]
    if messages:
        full_messages.extend(messages)
    full_messages.append({
        "role": "user",
        "content": f"查询结果如下：\n\n{tables_content}\n\n请根据以上数据回答用户的问题。",
    })

    payload = {
        "model": model_name,
        "messages": full_messages,
        "temperature": llm_service.get("temperature", 0.3),
        "stream": False,
    }

    logger.info(f"调用 LLM 服务: {url}, 模型: {model_name}")
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=60)
    except requests.exceptions.Timeout:
        raise LLMServiceError("LLM 服务调用超时")
    except requests.exceptions.RequestException as e:
        raise LLMServiceError(f"LLM 服务调用异常: {e}")

    if response.status_code != 200:
        raise LLMServiceError(f"LLM 服务调用失败: {response.status_code} - {response.text}")

    result = response.json()
    content_len = len(result.get("choices", [{}])[0].get("message", {}).get("content", ""))
    logger.info(f"LLM 调用成功，生成内容长度: {content_len}")
    return result


# ---------------------------------------------------------------------------
# 公共入口
# ---------------------------------------------------------------------------
def generate_answer_with_tables(
    messages: list[dict[str, Any]],
    query_result: list[dict[str, Any]],
    llm_service: dict[str, Any],
) -> dict[str, Any]:
    """
    根据查询结果生成带表格的 LLM 回答。

    参数：
        messages: 用户对话历史
        query_result: 指标查询结果（每项含 scene / data / request_type）
        llm_service: LLM 服务配置（base_url / api_key / model_name 等）

    返回：
        dict: 标准 OpenAI 格式响应。LLM 调用失败时回退到只展示表格。
    """
    model_name = llm_service.get("model_name", "qwen2.5-72b")
    tables_content, tables_content_for_answer = _build_tables_content(query_result)

    if not tables_content:
        logger.warning("表格内容为空，无法生成回答")
        fallback =  "抱歉，未能生成回答，且未查询到相关数据。"
        return _empty_response(model_name, fallback)
    try:
        llm_response = _call_llm(llm_service, messages, tables_content)
    except LLMServiceError as e:
        logger.error(f"LLM 调用失败，返回纯表格响应: {e}")
        raise e


    # 在 LLM 回答后附加表格内容（避免重复）
    choices = llm_response.get("choices") or []
    if choices and isinstance(choices[0], dict) and "message" in choices[0]:
        message = choices[0]["message"]
        original_content = message.get("content") or ""
        if tables_content and tables_content not in original_content:
            message["content"] = f"{original_content}\n\n{tables_content}"
        message["reference"] = []
    llm_response.pop("prefill_time", None)
    llm_response.pop("decode_time_arr", None)
    logger.info("回答生成成功，已附加表格内容")
    return llm_response
