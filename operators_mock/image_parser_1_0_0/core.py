# -*- coding: utf-8 -*-
import requests
from typing import Dict, Any, List
from utils import normalize_image_input

def call_llm_service(
    llm_service: Dict[str, Any],
    image_url: str,
    parse_type: str
) -> str:
    """
    调用大模型视觉接口执行解析
    :param llm_service: LLM服务配置
    :param image_url: 图像URL（Base64/HTTP URL）
    :param parse_type: 解析类型
    :return: 解析结果（失败返回错误信息）
    """
    # 定义解析提示词（标准化输出格式）
    prompts = {
        "image_description": "你是专业图像分析助手，请客观、详尽描述图片核心内容，仅输出描述结果。",
        "text_extract": "精准提取图片中所有文字，保持原有段落和换行格式。无文字时仅输出'NULL'，不添加任何解释。",
        "table_struct_extract": "识别图片中的表格并按Markdown格式输出。无表格时仅输出'NULL'，不添加任何解释。"
    }

    # 构造请求体
    payload = {
        "model": llm_service["model_name"],
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": prompts[parse_type]}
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
            timeout=30
        )
        resp.raise_for_status()  # 触发HTTP错误
        return resp.json()["choices"][0]["message"]["content"].strip()

    except requests.exceptions.Timeout:
        return "Error: LLM API Timeout (30s)"
    except requests.exceptions.HTTPError as e:
        return f"Error: LLM API HTTP Error - {e.response.status_code}"
    except Exception as e:
        return f"Error: {str(e)}"

def parse_image(
    image_data: str,
    parse_type: List[Dict[str, str]],
    input_format: str,
    llm_service: Dict[str, Any],
    storage_service: Dict[str, Any]
) -> Dict[str, Any]:
    """
    核心解析函数：统一处理三种输入格式
    :param image_data: 原始图像数据
    :param parse_type: 解析类型列表
    :param input_format: 输入格式（base64/url/storage）
    :param llm_service: LLM服务配置
    :param storage_service: 对象存储配置
    :return: 解析结果
    """
    # 1. 输入归一化：转换为可访问的URL
    image_url = normalize_image_input(image_data, input_format, storage_service)
    if not image_url:
        return {
            "parse_status": "failed",
            "parse_types": [i["parsetype"] for i in parse_type],
            "parse_results": {},
            "image_info": {"error": "图像输入归一化失败"}
        }

    # 2. 映射解析类型（兼容外部传入的类型名）
    type_map = {
        "general_summary": "image_description",
        "text_extract": "text_extract",
        "table_extract": "table_struct_extract"
    }

    # 3. 执行解析（独立处理每个解析类型，互不影响）
    parse_results = {}
    for item in parse_type:
        p_type = item["parsetype"]
        target_type = type_map.get(p_type)

        if not target_type:
            parse_results[p_type] = f"Error: Unsupported parse type '{p_type}'"
            continue

        print(f"\n⏳ 正在执行解析任务: {p_type}...")
        result = call_llm_service(llm_service, image_url, target_type)
        parse_results[p_type] = result
        print(f"✅ 解析任务完成: {p_type}")

    # 4. 组装结果
    return {
        "parse_status": "success" if any(not str(v).startswith("Error:") for v in parse_results.values()) else "failed",
        "parse_types": [i["parsetype"] for i in parse_type],
        "parse_results": parse_results,
        "image_info": {
            "input_format": input_format,
            "image_url": image_url[:100] + "..." if len(image_url) > 100 else image_url
        }
    }