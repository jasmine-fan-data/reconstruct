# -*- coding: utf-8 -*-
"""
NER Extractor 算子核心逻辑

实现命名实体识别的核心功能：
- LLM 调用
- 实体提取与解析
- 位置计算
- 频次统计
- 上下文提取
"""

import json
import re
import requests
from typing import Dict, Any, List, Optional, Tuple
from collections import Counter

from log import logger
from response import LLMServiceError, EntityParseError


# 预定义实体类型配置
PREDEFINED_ENTITY_TYPES = {
    "PER": {
        "type_id": "PER",
        "type_name": "人名",
        "description": "人物的姓名，包括中文姓名、英文姓名、昵称等",
        "examples": ["张三", "李四", "王五", "John Smith", "Alice"]
    },
    "ORG": {
        "type_id": "ORG",
        "type_name": "机构名",
        "description": "组织机构、公司、政府部门、学校、社团等名称",
        "examples": ["阿里巴巴", "腾讯", "北京大学", "财政部", "红十字会"]
    },
    "LOC": {
        "type_id": "LOC",
        "type_name": "地点",
        "description": "地理位置，包括国家、城市、地区、街道、建筑物等",
        "examples": ["北京市", "上海市", "纽约", "长城", "故宫", "南京路"]
    },
    "TIME": {
        "type_id": "TIME",
        "type_name": "时间",
        "description": "时间表达，包括具体日期、时间点、时间段、年份、季节等",
        "examples": ["2024年", "今天", "昨天", "上周", "下午3点", "2024年3月15日"]
    },
    "MONEY": {
        "type_id": "MONEY",
        "type_name": "金额",
        "description": "货币金额，包括人民币、美元等货币数值",
        "examples": ["100元", "50万美元", "¥200", "$1000", "一千五百万"]
    },
    "NUM": {
        "type_id": "NUM",
        "type_name": "编号",
        "description": "编号、序列号、证件号、电话号码等数字标识",
        "examples": ["身份证号110101199001011234", "电话13800138000", "订单号20240315001"]
    },
    "PRODUCT": {
        "type_id": "PRODUCT",
        "type_name": "产品",
        "description": "产品、商品、服务的名称",
        "examples": ["iPhone", "华为Mate60", "Windows 11", "Office 365", "阿里云"]
    },
    "EVENT": {
        "type_id": "EVENT",
        "type_name": "事件",
        "description": "事件、活动、会议、项目等命名",
        "examples": ["北京奥运会", "G20峰会", "春节", "双十一购物节", "项目启动会"]
    },
    "KPI": {
        "type_id": "KPI",
        "type_name": "指标",
        "description": "业务指标、绩效指标、统计数据名称",
        "examples": ["利润率", "营业收入", "转化率", "客户满意度", "月活跃用户数"]
    },
}

# 保留向后兼容的简单映射
ENTITY_TYPE_MAP = {type_id: config["type_name"] for type_id, config in PREDEFINED_ENTITY_TYPES.items()}

# 默认实体类型
DEFAULT_ENTITY_TYPES = ["PER", "ORG", "LOC", "TIME", "MONEY", "KPI"]


def build_extraction_prompt(text: str, entity_types: List[str], custom_entities: List[Dict[str, Any]] = None) -> str:
    """
    构建实体抽取的系统提示词

    Args:
        text: 待抽取的文本
        entity_types: 需要识别的实体类型列表
        custom_entities: 自定义实体配置

    Returns:
        系统提示词字符串
    """
    # 构建自定义实体类型说明
    custom_descriptions = []
    all_types = []
    if custom_entities:
        for entity_config in custom_entities:
            type_id = entity_config.get("type_id", "")
            type_name = entity_config.get("type_name", "")
            examples = entity_config.get("examples", [])
            description = entity_config.get("description", "")

            all_types.append(type_id)

            # 处理示例，支持字符串列表或对象列表
            example_list = []
            if examples:
                first_ex = examples[0]
                if isinstance(first_ex, dict):
                    example_list = [ex.get("item", "") for ex in examples if ex.get("item")]
                else:
                    example_list = [str(ex) for ex in examples]

            example_str = "、".join(example_list[:5]) if example_list else "无"
            custom_descriptions.append(f"- {type_id}（{type_name}）：{description}，示例：{example_str}")

    # 构建预定义实体类型说明
    type_descriptions = []
    for type_id in entity_types:
        if type_id in PREDEFINED_ENTITY_TYPES:

            if all_types and type_id in all_types:
                continue

            entity_config = PREDEFINED_ENTITY_TYPES[type_id]
            type_name = entity_config["type_name"]
            description = entity_config.get("description", "")
            examples = entity_config.get("examples", [])

            # 处理示例
            example_str = "、".join(examples[:5]) if examples else "无"

            # 构建完整的实体类型描述
            if description:
                type_descriptions.append(f"- {type_id}（{type_name}）：{description}，示例：{example_str}")
            else:
                type_descriptions.append(f"- {type_id}（{type_name}），示例：{example_str}")

    all_type_descriptions = custom_descriptions + type_descriptions
    all_type_descriptions_str = "\n".join(all_type_descriptions)

    system_prompt = f"""你是一个专业的命名实体识别(NER)助手，负责从文本中抽取关键实体信息。

**预定义实体类型**：
{all_type_descriptions_str}

**任务要求**：
1. 从给定文本中识别所有属于上述类型的实体
2. 对每个识别出的实体，提供其文本内容、类型标识、类型名称和置信度（0-1之间）
3. 同一实体在文本中多次出现时，只需返回一次
4. 置信度根据实体识别的确定程度给出，通常0.9以上表示非常确定

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{{
  "entities": [
    {{
      "text": "实体文本",
      "type": "类型标识",
      "type_name": "类型名称",
      "confidence": 0.95
    }}
  ]
}}

**注意事项**：
- 只识别文本中明确出现的实体，不要推断或猜测
- 实体文本必须与原文完全一致
- 如果没有识别到任何实体，返回空数组 {{"entities": []}}
"""
    print(system_prompt)
    return system_prompt


def call_llm(
    llm_service: Dict[str, Any], system_prompt: str, user_content: str, temperature: float = 0.1
) -> Dict[str, Any]:
    """
    调用 LLM 服务

    Args:
        llm_service: LLM服务配置
        system_prompt: 系统提示词
        user_content: 用户输入内容
        temperature: 温度参数

    Returns:
        LLM 响应结果

    Raises:
        LLMServiceError: LLM 服务调用失败
    """
    base_url = llm_service.get("base_url")
    api_key = llm_service.get("api_key")
    model_name = llm_service.get("model_name") or llm_service.get("model")

    if not base_url or not api_key or not model_name:
        raise LLMServiceError("缺少必要的 LLM 配置项（base_url、api_key、model_name）")

    # 处理 URL
    base_url = base_url.rstrip("/")
    if not base_url.endswith("/chat/completions"):
        url = base_url + "/chat/completions"
    else:
        url = base_url

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
        "Host": "msmp-llm.spdbbiz.com"
    }

    payload = {
        "model": model_name,
        "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_content}],
        "temperature": temperature,
        "stream": False,
    }

    logger.info(f"LLM request ===> url: {url}, model: {model_name}")

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=60)

        if response.status_code != 200:
            raise LLMServiceError(response.text, response.status_code)

        return response.json()

    except requests.exceptions.Timeout:
        raise LLMServiceError("请求超时，请稍后重试")
    except requests.exceptions.ConnectionError:
        raise LLMServiceError("无法连接到 LLM 服务")
    except Exception as e:
        if isinstance(e, LLMServiceError):
            raise
        raise LLMServiceError(f"请求异常: {str(e)}")


def parse_llm_response(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    解析 LLM 响应，提取实体列表

    Args:
        response: LLM 响应结果

    Returns:
        实体列表

    Raises:
        EntityParseError: 解析失败
    """
    try:
        choices = response.get("choices", [])
        if not choices:
            raise EntityParseError("LLM 响应中没有 choices 字段")

        message = choices[0].get("message", {})
        content = message.get("content", "").strip()

        if not content:
            raise EntityParseError("LLM 响应内容为空")

        logger.debug(f"LLM 原始输出: {content}")

        # 处理可能的 markdown 代码块包裹
        if content.startswith("```"):
            lines = content.split("\n")
            # 移除首尾的代码块标记
            content_lines = []
            in_code_block = False
            for line in lines:
                if line.startswith("```"):
                    in_code_block = not in_code_block
                    continue
                if in_code_block or not line.startswith("```"):
                    content_lines.append(line)
            content = "\n".join(content_lines).strip()

        # 尝试提取 JSON 对象
        # 有时 LLM 可能在 JSON 前后添加额外文本
        json_match = re.search(r"\{[\s\S]*\}", content)
        if json_match:
            content = json_match.group()

        result = json.loads(content)

        entities = result.get("entities", [])

        # 验证实体结构
        validated_entities = []
        for entity in entities:
            if not isinstance(entity, dict):
                continue
            if "text" not in entity or "type" not in entity:
                continue
            validated_entities.append(
                {
                    "text": str(entity.get("text", "")),
                    "type": str(entity.get("type", "")),
                    "type_name": str(entity.get("type_name", "")),
                    "confidence": float(entity.get("confidence", 0.8)),
                }
            )

        return validated_entities

    except json.JSONDecodeError as e:
        raise EntityParseError(f"JSON 解析失败: {str(e)}", content)
    except Exception as e:
        if isinstance(e, EntityParseError):
            raise
        raise EntityParseError(f"解析异常: {str(e)}")


def find_all_positions(text: str, entity_text: str) -> List[Tuple[int, int]]:
    """
    查找实体在文本中的所有位置

    Args:
        text: 原始文本
        entity_text: 实体文本

    Returns:
        位置列表，每个元素为 (start_offset, end_offset)
    """
    positions = []
    start = 0

    while True:
        pos = text.find(entity_text, start)
        if pos == -1:
            break
        positions.append((pos, pos + len(entity_text)))
        start = pos + 1

    return positions


def calculate_frequency(text: str, entity_text: str) -> int:
    """
    计算实体在文本中的出现频次

    Args:
        text: 原始文本
        entity_text: 实体文本

    Returns:
        出现频次
    """
    return text.count(entity_text)


def extract_context(text: str, start_offset: int, end_offset: int, context_window: int = 20) -> str:
    """
    提取实体的上下文

    Args:
        text: 原始文本
        start_offset: 实体起始位置
        end_offset: 实体结束位置
        context_window: 上下文窗口大小（单侧字符数）

    Returns:
        包含实体的上下文字符串
    """
    # 计算上下文范围
    context_start = max(0, start_offset - context_window)
    context_end = min(len(text), end_offset + context_window)

    return text[context_start:context_end]


def enrich_entities(
    text: str,
    entities: List[Dict[str, Any]],
    return_positions: bool = True,
    return_frequency: bool = True,
    return_context: bool = False,
    context_window: int = 20,
) -> List[Dict[str, Any]]:
    """
    丰富实体信息，添加位置、频次、上下文等

    Args:
        text: 原始文本
        entities: 基础实体列表
        return_positions: 是否返回位置信息
        return_frequency: 是否返回频次
        return_context: 是否返回上下文
        context_window: 上下文窗口大小

    Returns:
        丰富后的实体列表
    """
    enriched_entities = []

    for entity in entities:
        entity_text = entity.get("text", "")

        # 查找位置
        positions = find_all_positions(text, entity_text)

        if not positions:
            # 如果在文本中找不到实体，可能是 LLM 误识别，跳过
            logger.warning(f"实体 '{entity_text}' 在文本中未找到，已跳过")
            continue

        # 取第一次出现的位置
        start_offset, end_offset = positions[0]

        enriched = {
            "text": entity_text,
            "type": entity.get("type", ""),
            "type_name": entity.get("type_name", ""),
            "confidence": entity.get("confidence", 0.8),
        }

        # 添加位置信息
        if return_positions:
            enriched["start_offset"] = start_offset
            enriched["end_offset"] = end_offset

        # 添加频次
        if return_frequency:
            enriched["frequency"] = calculate_frequency(text, entity_text)

        # 添加上下文
        if return_context:
            enriched["context"] = extract_context(text, start_offset, end_offset, context_window)

        enriched_entities.append(enriched)

    return enriched_entities


def build_entity_summary(entities: List[Dict[str, Any]]) -> Dict[str, int]:
    """
    构建实体统计摘要（按类型分组计数）

    Args:
        entities: 实体列表

    Returns:
        按类型统计的字典
    """
    type_counter = Counter()

    for entity in entities:
        entity_type = entity.get("type", "UNKNOWN")
        type_counter[entity_type] += 1

    return dict(type_counter)


def extract_entities(
    text: str,
    llm_service: Dict[str, Any],
    entity_types: List[str] = None,
    custom_entities: List[Dict[str, Any]] = None,
    return_positions: bool = True,
    return_frequency: bool = True,
    return_context: bool = False,
    context_window: int = 20,
) -> Dict[str, Any]:
    """
    命名实体识别核心入口函数

    Args:
        text: 待抽取的文本内容
        llm_service: LLM 服务配置
        entity_types: 需要识别的实体类型列表
        custom_entities: 自定义业务实体配置
        return_positions: 是否返回实体位置信息
        return_frequency: 是否返回出现频次
        return_context: 是否返回实体上下文
        context_window: 上下文窗口大小

    Returns:
        包含 entities 和 entity_summary 的结果字典

    Raises:
        LLMServiceError: LLM 服务调用失败
        EntityParseError: 实体解析失败
    """
    # 使用默认实体类型
    if not entity_types:
        entity_types = DEFAULT_ENTITY_TYPES

    # 补充自定义实体类型到类型映射
    if custom_entities:
        for custom in custom_entities:
            type_id = custom.get("type_id", "")
            type_name = custom.get("type_name", "")
            if type_id and type_name:
                ENTITY_TYPE_MAP[type_id] = type_name
                if type_id not in entity_types:
                    entity_types.append(type_id)

    # 构建提示词
    system_prompt = build_extraction_prompt(text, entity_types, custom_entities)
    user_content = f"请从以下文本中提取实体：\n\n{text}"

    # 调用 LLM
    logger.info(f"开始实体抽取，文本长度: {len(text)}, 实体类型: {entity_types}")
    response = call_llm(llm_service, system_prompt, user_content)

    # 解析响应
    raw_entities = parse_llm_response(response)
    logger.info(f"LLM 识别出 {len(raw_entities)} 个实体")

    # 丰富实体信息
    enriched_entities = enrich_entities(
        text=text,
        entities=raw_entities,
        return_positions=return_positions,
        return_frequency=return_frequency,
        return_context=return_context,
        context_window=context_window,
    )

    # 构建统计摘要
    entity_summary = build_entity_summary(enriched_entities)

    logger.info(f"实体抽取完成，有效实体: {len(enriched_entities)}, 统计: {entity_summary}")

    return {"entities": enriched_entities, "entity_summary": entity_summary}
