# -*- coding: utf-8 -*-

import json
from typing import Any, Dict

from core import generate_report
from log import logger
from response import ResponseCode, ResponseMessage


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """报告生成算子入口函数。

    将上游大模型的富文本输出与各节点的图片、表格、代码块、卡片等元信息
    解析聚合为统一的 Markdown 富文本。

    Args:
        inputs: 算子输入参数，包含:
            - raw_text: str, 待处理文本
            - metadata: dict, 富文本元信息（可选字段：image, card, table, code）

    Returns:
        标准响应格式，data 字段为生成的 Markdown 富文本字符串。
    """
    try:
        # === 1. 参数提取 ===
        raw_text = inputs.get("raw_text", "")
        metadata = inputs.get("metadata", {})

        # === 2. 参数校验 ===
        if raw_text is not None and not isinstance(raw_text, str):
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL + ": raw_text 必须是字符串类型",
                "data": "",
            }

        if metadata is not None and not isinstance(metadata, dict):
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL + ": metadata 必须是对象类型",
                "data": "",
            }

        # raw_text 和 metadata 均为空时返回空字符串
        if not raw_text and not metadata:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL + ": raw_text 和 metadata 不能同时为空",
                "data": "",
            }

        # === 3. 生成报告 ===
        result = generate_report(raw_text or "", metadata or {})

        # === 4. 成功返回 ===
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result,
        }

    except Exception:
        logger.exception("report_generator 执行异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": "",
        }


if __name__ == "__main__":
    test_cases = [
        {
            "desc": "完整 metadata（图片+表格+代码+卡片）",
            "inputs": {
                "raw_text": "这是大模型的输出结果，可能包含<thinking>思考过程</thinking>以及正文内容。",
                "metadata": {
                    "image": {
                        "url": "https://example.com/chart.png",
                        "alt": "月度趋势图",
                        "action": "preview_image",
                    },
                    "table": {
                        "headers": [{"column": "指标"}, {"column": "数量"}],
                        "rows": [
                            {"row": [{"data": "DAU"}, {"data": "500000"}]},
                            {"row": [{"data": "MAU"}, {"data": "2000000"}]},
                        ],
                    },
                    "code": {
                        "language": "python",
                        "content": "print('Hello, World!')",
                    },
                    "card": {
                        "title": "执行全量测试套件",
                        "desc": "运行完整的单元测试、集成测试和E2E测试，生成覆盖率报告",
                        "action_payload": {
                            "action": "run_test_suite",
                            "test_types": ["unit", "integration", "e2e"],
                            "parallel": True,
                        },
                    },
                },
            },
        },
        {
            "desc": "仅 raw_text，无 metadata",
            "inputs": {
                "raw_text": "纯文本内容，没有附带任何元信息。<thinking>这段应该被移除</thinking>保留这段。",
                "metadata": {},
            },
        },
        {
            "desc": "仅 metadata（图片+表格），raw_text 为空",
            "inputs": {
                "raw_text": "",
                "metadata": {
                    "table": {
                        "headers": [{"column": "名称"}, {"column": "状态"}],
                        "rows": [
                            {"row": [{"data": "服务A"}, {"data": "正常"}]},
                        ],
                    },
                    "image": {
                        "url": "https://example.com/img.png",
                        "alt": "截图",
                        "action": "preview_image",
                    },
                },
            },
        },
        {
            "desc": "参数校验：raw_text 和 metadata 同时为空",
            "inputs": {
                "raw_text": "",
                "metadata": {},
            },
        },
    ]

    for case in test_cases:
        print(f"\n{'=' * 60}")
        print(f"[{case['desc']}]")
        print("=" * 60)
        result = run(case["inputs"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
