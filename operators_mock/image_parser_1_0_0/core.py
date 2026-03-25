# -*- coding: utf-8 -*-
import requests
import json
from typing import Dict, Any, List
from utils import normalize_image_input
from log import logger


def call_llm_service(
        llm_service: Dict[str, Any],
        image_url: str,
        parse_types: List[str]  # 接收多个解析类型
) -> Dict[str, str]:
    """
    重构：一次调用大模型，返回多解析类型的结构化结果
    :param llm_service: LLM服务配置
    :param image_url: 图像URL（Base64/HTTP URL）
    :param parse_types: 解析类型列表（如 ["general_summary", "text_extract"]）
    :return: 结构化解析结果（JSON解析后的字典），失败返回含error的字典
    """
    # 1. 定义各解析类型的指令和字段映射
    type_config = {
        "general_summary": {
            "prompt": "客观、简要描述图片核心内容，无内容时填'NULL'",
            "field": "parser_summary"
        },
        "text_extract": {
            "prompt": "精准提取图片中所有文字，保持原有段落和换行格式，无文字时填'NULL'",
            "field": "parser_text"
        },
        "table_extract": {
            "prompt": "识别图片中的表格并按Markdown格式输出，无表格时填'NULL'",
            "field": "parser_table"
        }
    }

    # 2. 构造组合Prompt（强制JSON输出）
    prompt_parts = []
    output_fields = []
    for p_type in parse_types:
        if p_type not in type_config:
            continue
        prompt_parts.append(f"- {type_config[p_type]['field']}：{type_config[p_type]['prompt']}")
        output_fields.append(type_config[p_type]['field'])

    combined_prompt = f"""
你是专业图像分析助手，请严格按照以下要求分析图片并返回JSON格式结果（仅返回JSON，无任何额外文字）：
需要返回的字段：{', '.join(output_fields)}
各字段要求：
{chr(10).join(prompt_parts)}

JSON格式示例（字段仅包含需要的类型）：
{{
  "parser_summary": "图片核心内容描述",
  "parser_text": "提取的文字内容",
  "parser_table": "| 列1 | 列2 |\\n| --- | --- |\\n| 内容1 | 内容2 |"
}}
"""

    # 3. 构造请求体
    payload = {
        "model": llm_service["model_name"],
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": combined_prompt.strip()}
            ]
        }],
        "temperature": 0.0,  # 保证结果稳定
        "stream": False
    }

    try:
        # 调用LLM接口
        resp = requests.post(
            llm_service["base_url"],
            headers={"Authorization": f"Bearer {llm_service['api_key']}"},
            json=payload,
            timeout=60
        )
        resp.raise_for_status()

        # 解析模型返回的JSON
        llm_response = resp.json()["choices"][0]["message"]["content"].strip()
        result = json.loads(llm_response)

        # 补全未选中的字段（避免KeyError）
        for p_type in parse_types:
            field = type_config[p_type]["field"]
            if field not in result:
                result[field] = "NULL"
        return result

    except requests.exceptions.Timeout:
        return {"error": "LLM API Timeout (60s)"}
    except requests.exceptions.HTTPError as e:
        return {"error": f"LLM API HTTP Error - {e.response.status_code}"}
    except json.JSONDecodeError:
        return {"error": f"LLM返回非JSON格式：{llm_response[:200]}"}
    except Exception as e:
        return {"error": f"Call LLM Failed: {str(e)}"}


def parse_image(
        image_data: str,
        parse_type: List[Dict[str, str]],
        input_format: str,
        llm_service: Dict[str, Any],
        storage_service: Dict[str, Any]
) -> Dict[str, Any]:
    """
    核心解析函数：一次调用大模型完成所有选中类型的解析
    """
    # 1. 输入归一化：转换为可访问的URL
    image_url = normalize_image_input(image_data, input_format, storage_service)
    if not image_url:
        return {
            "parse_status": "failed",
            "parse_types": [i["parsetype"] for i in parse_type],
            "parser_info": {},
            "image_info": {"error": "图像输入归一化失败"}
        }

    # 2. 提取需要的解析类型列表
    selected_types = [item["parsetype"] for item in parse_type]

    # 3. 一次调用大模型获取所有结果
    logger.info(f"\n⏳ 一次性执行解析任务: {selected_types}...")
    parse_results = call_llm_service(llm_service, image_url, selected_types)

    # 4. 处理错误
    if "error" in parse_results:
        return {
            "parse_status": "failed",
            "parse_types": selected_types,
            "parser_info": {"error": parse_results["error"]},
            "image_info": {"image_url": image_url[:100] + "..." if len(image_url) > 100 else image_url}
        }

    # 5. 映射结果（兼容原输出格式）
    type_config = {
        "general_summary": "parser_summary",
        "text_extract": "parser_text",
        "table_extract": "parser_table"
    }
    parser_info = {}
    for p_type in selected_types:
        field = type_config.get(p_type)
        if field:
            parser_info[p_type] = parse_results.get(field, "NULL")

    # 6. 组装最终结果
    return {
        "parse_status": "success",
        "parse_types": selected_types,
        "parser_info": parser_info,
    }