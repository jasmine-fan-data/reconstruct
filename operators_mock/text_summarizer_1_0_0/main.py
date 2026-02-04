# -*- coding: utf-8 -*-
"""
文本归纳总结算子主入口

对长文本或多段内容进行语义压缩与重点提炼。
支持摘要型总结和要点型总结两种模式。
"""

import json
import traceback
from typing import Dict, Any

from log import logger
from core import generate_summary
from response import (
    ResMsg,
    ResponseCode,
    ResponseMessage
)


def run(input_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    算子主入口函数

    Args:
        input_data: 输入参数字典，包含:
            - summary_type: 总结类型（summary 或 tree，必填）
            - content: 待总结的文档内容列表（必填）
            - llm_service: LLM 服务配置（必填）
            - summary_config: 总结配置参数（可选）

    Returns:
        Dict: 标准响应字典，包含:
            - code: 状态码
            - msg: 响应消息
            - data: 响应数据（包含 success、summary_type、summary/tree_summary）
    """
    response = ResMsg()

    try:
        # 参数校验
        validation_result = _validate_input(input_data)
        if validation_result is not True:
            response.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL
            )
            response.add_field("error_detail", validation_result)
            logger.warning(f"参数校验失败: {validation_result}")
            return response.data

        # 提取参数
        summary_type = input_data.get("summary_type")
        content = input_data.get("content", [])
        llm_service = input_data.get("llm_service", {})
        summary_config = input_data.get("summary_config", {})

        # 调用核心业务逻辑
        result = generate_summary(
            summary_type=summary_type,
            content=content,
            llm_service=llm_service,
            summary_config=summary_config
        )

        # 成功响应
        response.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=result
        )
        logger.info(f"文本总结成功，类型: {summary_type}")

        return response.data

    except ValueError as e:
        # 业务逻辑错误（如不支持的总结类型）
        error_msg = str(e)
        response.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL
        )
        response.add_field("error", {
            "code": "INVALID_SUMMARY_TYPE",
            "message": error_msg
        })
        logger.warning(f"业务逻辑错误: {error_msg}")
        return response.data

    except Exception as e:
        # 未知错误
        error_msg = f"文本总结失败: {str(e)}"
        error_detail = traceback.format_exc()
        logger.error(f"{error_msg}\n{error_detail}")

        response.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL
        )
        response.add_field("error", {
            "code": "SUMMARY_GENERATION_FAILED",
            "message": error_msg,
            "detail": str(e)
        })
        return response.data


def _validate_input(input_data: Dict[str, Any]) -> bool | str:
    """
    输入参数校验

    Args:
        input_data: 输入参数字典

    Returns:
        True: 校验通过
        str: 校验失败错误信息
    """
    if not isinstance(input_data, dict):
        return "输入参数必须为字典类型"

    # 必填参数校验
    summary_type = input_data.get("summary_type")
    if not summary_type or not isinstance(summary_type, str):
        return "缺少必填参数 summary_type 或参数类型错误"

    if summary_type not in ["summary", "tree"]:
        return "summary_type 参数值无效，必须为 'summary' 或 'tree'"

    content = input_data.get("content")
    if content is None or not isinstance(content, list):
        return "缺少必填参数 content 或参数类型错误"

    if not content:
        return "content 参数不能为空列表"

    # 校验 content 数组中的每个元素
    for idx, item in enumerate(content):
        if not isinstance(item, dict):
            return f"content[{idx}] 必须为字典类型"

        if "content" not in item:
            return f"content[{idx}] 缺少必填字段 'content'"

        if "doc_name" not in item:
            return f"content[{idx}] 缺少必填字段 'doc_name'"

    llm_service = input_data.get("llm_service")
    if not llm_service or not isinstance(llm_service, dict):
        return "缺少必填参数 llm_service 或参数类型错误"

    # llm_service 内部字段校验
    if not llm_service.get("base_url"):
        return "llm_service 缺少必填字段 base_url"
    if not llm_service.get("api_key"):
        return "llm_service 缺少必填字段 api_key"
    if not llm_service.get("model_name"):
        return "llm_service 缺少必填字段 model_name"

    # 可选参数校验
    summary_config = input_data.get("summary_config")
    if summary_config is not None and not isinstance(summary_config, dict):
        return "summary_config 参数类型错误，必须为字典类型"

    return True


if __name__ == "__main__":
    # 测试用例 - 摘要型总结
    test_input_summary = {
        "summary_type": "summary",
        "content": [
            {
                "content": "2023年度财务报告显示，公司总营收达到150亿元，同比增长15%。其中，主营业务收入120亿元，占比80%，净利润率达到12%。",
                "doc_name": "财务对比分析v1"
            },
            {
                "content": "慢性病管理市场规模持续扩大，预计2025年将突破5000亿元。糖尿病、高血压等疾病的患病人数逐年上升，数字化健康管理成为重要趋势。",
                "doc_name": "慢性病行业研究报告"
            }
        ],
        "llm_service": {
            "base_url": "https://api.xxx.com/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "qwen2.5-7b"
        },
        "summary_config": {
            "summary_max_len": "25000",
            "summary_max_words": "51000"
        }
    }

    # 测试用例 - 要点型总结
    test_input_tree = {
        "summary_type": "tree",
        "content": [
            {
                "content": "智能制造行业报告：工业4.0推动制造业数字化转型，智能工厂建设加速，预计2025年市场规模超过4万亿元。",
                "doc_name": "智能制造行业研究报告"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        }
    }

    # 执行测试
    print("=" * 60)
    print("测试摘要型总结:")
    print("=" * 60)
    result_summary = run(test_input_summary)
    print(json.dumps(result_summary, ensure_ascii=False, indent=2))

    print("\n" + "=" * 60)
    print("测试要点型总结:")
    print("=" * 60)
    result_tree = run(test_input_tree)
    print(json.dumps(result_tree, ensure_ascii=False, indent=2))
