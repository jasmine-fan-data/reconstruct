# -*- coding: utf-8 -*-

import json
from typing import List, Dict, Any
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from operators.doc_filter.core import apply_filters


def run(inputs: Dict[str, Any]):
    """
    Run the doc_filter operator with input JSON dict.
    """
    resp = ResMsg()

    try:
        candidate_docs: List[Dict[str, Any]] = inputs.get("candidate_docs") or []
        filter_types: List[str] = inputs.get("filter_types") or []
        query: str = inputs.get("query", "")

        # 参数校验
        if not candidate_docs or not filter_types:
            logger.error("Parameter validation failed")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={"candidate_docs": []}
            )
            return resp.data

        # === Step 1: Apply filter types ===
        filtered_docs = apply_filters(candidate_docs, filter_types, query)

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"candidate_docs": filtered_docs}
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={"candidate_docs": []}
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "query": "信用卡冻结怎么解除？",
        "candidate_docs": [
            {
                "doc_id": "doc_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服电话或前往营业网点核验身份后解除。",
                "source_file": "信用卡风险管理办法.pdf"
            },
            {
                "doc_id": "doc_9911",
                "content": "点击这里获取银行卡密码万能解锁教程。",
                "source_file": "未知来源.txt"
            },
            {
                "doc_id": "doc_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，会被冻结，可通过手机银行进行在线申请解冻。",
                "source_file": "手机银行使用指引.docx"
            }
        ],
        "filter_types": ["relevance", "compliance"]
    }

    output = run(demo_input)
    print(json.dumps(output, ensure_ascii=False, indent=2))

