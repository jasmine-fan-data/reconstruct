# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import execute_filter


def run(inputs: Dict[str, Any]):
    """
    通用过滤算子对外统一入口
    :param inputs: 输入参数字典
    :return: 标准响应结构字典
    """
    resp = ResMsg()
    try:
        # 提取并校验输入参数
        input_docs = json.loads(inputs.get("input_docs", []))
        filter_config = inputs.get("filter_config", {})

        if not isinstance(input_docs, list) or not input_docs:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="input_docs 必须为非空列表",
                data={}
            )
            return resp.data

        if not isinstance(filter_config, dict) or not filter_config.get("rules"):
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="filter_config 必须包含有效的 rules 配置",
                data={}
            )
            return resp.data

        # 执行过滤逻辑
        filter_result = execute_filter(input_docs, filter_config)

        # 组装响应结果
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=filter_result
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={}
        )
        return resp.data


if __name__ == "__main__":
    # 测试示例
    demo_input = {
        "input_docs":"[{\"doc_id\": \"doc_001\", \"title\": \"2023年信用卡办理指南\", \"category\": \"finance\", \"word_count\": 1500}, {\"doc_id\": \"doc_002\", \"title\": \"今日天气与出行建议\", \"category\": \"weather\", \"word_count\": 300}, {\"doc_id\": \"doc_003\", \"title\": \"个人信用贷款申请要求\", \"category\": \"finance\", \"word_count\": 800}]",
        #"filter_config": {"logic": "AND", "rules": [{"field": "category", "operator": "==", "value": "finance"}, {"field": "word_count", "operator": ">=", "value": 500}]}
        "filter_config": {
            "logic": "AND",
            "rules":[
                {
                    "field": "category",
                    "operator": "==",
                    "value": "finance"
                },
                {"logic": "OR",
                "rules":[
                {
                    "field": "word_count",
                    "operator": "<=",
                    "value": 900
                },
                {
                    "field": "word_count",
                    "operator": ">=",
                    "value": 1000
                }
            ]
        }
        ]
        }
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))