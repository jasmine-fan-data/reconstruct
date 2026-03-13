# -*- coding: utf-8 -*-
import requests
import base64
import os
import mimetypes
from typing import Dict, Any, List, Optional


def file_to_base64(file_path: str, with_prefix: bool = False) -> Optional[str]:
    """
    【优化1】读取本地任意图片/PDF并转换为base64编码字符串
    :param file_path: 本地文件的绝对/相对路径
    :param with_prefix: 是否返回带 data:{mime_type};base64, 前缀的base64
    :return: base64编码字符串（失败返回None）
    """
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        print(f"错误：文件路径无效或不存在 → {file_path}")
        return None

    try:
        # 动态获取文件的 MIME 类型 (例如: image/jpeg, image/png, application/pdf)
        mime_type, _ = mimetypes.guess_type(file_path)
        if mime_type is None:
            mime_type = "application/octet-stream"  # 默认二进制类型

        with open(file_path, "rb") as f:
            file_bytes = f.read()

        base64_str = base64.b64encode(file_bytes).decode("utf-8")

        # 动态添加正确的前缀
        if with_prefix:
            base64_str = f"data:{mime_type};base64,{base64_str}"

        print(f"✅ 文件转换成功！类型：{mime_type}，base64长度：{len(base64_str)} 字符")
        return base64_str

    except PermissionError:
        print(f"错误：无权限读取文件 → {file_path}")
        return None
    except Exception as e:
        print(f"错误：文件转换失败 → {str(e)}")
        return None


def call_llm_service(image_service: Dict[str, Any], image_base64: str, parse_type: str) -> str:
    """调用大模型视觉接口核心逻辑"""

    # 【优化2】重构Prompt：增加角色设定、明确输出约束（避免废话）、兜底策略
    prompts = {
        "image_description": "你是一个专业的图像分析助手。请客观、详尽地描述这张图片的核心内容。",
        "text_extract": "请精准提取图片中的所有文字，并尽量保持原有的段落和换行格式。要求：直接输出提取的文字结果，如果图片中没有任何文字，请仅输出 'NULL'。",
        "table_struct_extract": "请识别图片中的表格，并严格按照Markdown表格格式输出（包含表头和单元格数据）。要求：直接输出Markdown代码，**不要**包含任何解释性语言。如果图片中不包含任何表格，请仅输出 'NULL'。"
    }

    payload = {
        "model": image_service["model_name"],
        "messages": [{
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": image_base64
                    }
                },
                {
                    "type": "text",
                    "text": prompts[parse_type],
                }
            ]
        }],
        "temperature": 0.0,  # 保证提取结果的稳定性
        "stream": False
    }

    resp = requests.post(
        image_service["base_url"],
        headers={"Authorization": f"Bearer {image_service['api_key']}"},
        json=payload,
        timeout=30
    )

    # 增加HTTP状态码校验，方便排查API级错误
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def parse_image(
        image_data: str,
        parse_type: List[Dict[str, str]],
        input_format: str,
        image_service: Dict[str, Any],
        storage_service: Dict[str, Any]
) -> Dict[str, Any]:
    """核心解析函数"""
    image_base64 = image_data

    type_map = {
        "general_summary": "image_description",
        "text_extract": "text_extract",
        "table_extract": "table_struct_extract"
    }

    parse_results = {}

    # 【优化3】独立异常处理，互不影响
    for item in parse_type:
        p_type = item["parsetype"]

        # 如果传入了不支持的类型，安全跳过
        if p_type not in type_map:
            parse_results[p_type] = "Error: Unsupported parse type."
            continue

        try:
            print(f"⏳ 正在执行解析任务: {p_type}...")
            result = call_llm_service(image_service, image_base64, type_map[p_type])
            parse_results[p_type] = result
            print(f"✅ 解析任务完成: {p_type}")

        except requests.exceptions.Timeout:
            print(f"❌ 解析超时: {p_type}")
            parse_results[p_type] = "Error: LLM API Timeout."

        except Exception as e:
            print(f"❌ 解析失败: {p_type} → {str(e)}")
            parse_results[p_type] = f"Error: {str(e)}"

    return {
        "parse_status": "success" if any(not str(v).startswith("Error:") for v in parse_results.values()) else "failed",
        "parse_types": [i["parsetype"] for i in parse_type],
        "parse_results": parse_results,
        "image_info": {"input_format": input_format, "base64_length": len(image_base64)}
    }