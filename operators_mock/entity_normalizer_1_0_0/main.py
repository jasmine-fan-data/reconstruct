# -*- coding: utf-8 -*-

import json
from typing import Any, Dict

from core import ENTITY_KNOWLEDGE_TYPE_MAP, normalize_entities
from log import logger
from response import ResponseCode, ResponseMessage, ResMsg


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Entity normalizer operator entry.

    Args:
        inputs: Operator input parameters.

    Returns:
        Standard response with normalized entity list.
    """
    resp = ResMsg()
    try:
        entities = str(inputs.get("entities") or "")
        entity_type = str(inputs.get("entity_type") or "")
        scene = str(inputs.get("scene") or "")

        if not entities:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL + ": entities 不能为空",
                data={},
            )
            return resp.data
        if entity_type not in ENTITY_KNOWLEDGE_TYPE_MAP:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL + ": entity_type 非法",
                data={},
            )
            return resp.data
        if not scene:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL + ": scene 不能为空",
                data={},
            )
            return resp.data

        vector_store = inputs.get("vector_store") or {}
        embedding_service = inputs.get("embedding_service") or {}
        index_config_input = inputs.get("index_config") or []
        index_config = [item for item in index_config_input if isinstance(item, dict)]

        normalized = normalize_entities(entities, entity_type, scene, "", vector_store, embedding_service)
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"normalized": normalized},
        )
        return resp.data

    except Exception as exc:
        logger.exception("entity_normalizer 执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL + ": " + str(exc),
            data={},
        )
        return resp.data


if __name__ == "__main__":
    _VECTOR_STORE = {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "index_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx",
    }
    _EMBEDDING_SERVICE = {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "embedding_service",
        "ApiName": "bge-m3-fengxian-new",
    }

    test_cases = [
        {
            "desc": "bank 类型精确匹配 - tj_ty_index 场景（含别名）",
            "inputs": {
                "entities": "浦发银行,工商银行",
                "entity_type": "bank",
                "scene": "tj_ty_index",
                "vector_store": _VECTOR_STORE,
                "embedding_service": _EMBEDDING_SERVICE,
                "index_config": [{"index_name": "entity_index", "top_k": 1}],
            },
        },
        {
            "desc": "industry 类型向量检索兜底 - cwfx_index 场景",
            "inputs": {
                "entities": "通用设备制造业",
                "entity_type": "industry",
                "scene": "cwfx_index",
                "vector_store": _VECTOR_STORE,
                "embedding_service": _EMBEDDING_SERVICE,
                "index_config": [{"index_name": "entity_index", "top_k": 1}],
            },
        },
        {
            "desc": "branch 类型精确匹配 - jg_index 场景",
            "inputs": {
                "entities": "总行",
                "entity_type": "branch",
                "scene": "jg_index",
                "vector_store": _VECTOR_STORE,
                "embedding_service": _EMBEDDING_SERVICE,
                "index_config": [{"index_name": "entity_index", "top_k": 1}],
            },
        },
        {
            "desc": "customer_group 类型向量检索 - cwfxkq_index 场景",
            "inputs": {
                "entities": "中型",
                "entity_type": "customer_group",
                "scene": "cwfxkq_index",
                "vector_store": _VECTOR_STORE,
                "embedding_service": _EMBEDDING_SERVICE,
                "index_config": [{"index_name": "entity_index", "top_k": 1}],
            },
        },
        {
            "desc": "org 类型未命中 - id 返回空字符串",
            "inputs": {
                "entities": "不存在的机构",
                "entity_type": "org",
                "scene": "ncma_index",
                "vector_store": _VECTOR_STORE,
                "embedding_service": _EMBEDDING_SERVICE,
                "index_config": [{"index_name": "entity_index", "top_k": 1}],
            },
        },
        {
            "desc": "entities 为空 - 参数校验失败",
            "inputs": {
                "entities": "",
                "entity_type": "org",
                "scene": "ncma_index",
                "vector_store": {},
                "embedding_service": {},
                "index_config": [],
            },
        },
        {
            "desc": "entity_type 非法 - 参数校验失败",
            "inputs": {
                "entities": "上海分行",
                "entity_type": "unknown_type",
                "scene": "ncma_index",
                "vector_store": {},
                "embedding_service": {},
                "index_config": [],
            },
        },
        {
            "desc": "scene 为空 - 参数校验失败",
            "inputs": {
                "entities": "浦发银行",
                "entity_type": "bank",
                "scene": "",
                "vector_store": {},
                "embedding_service": {},
                "index_config": [],
            },
        },
    ]
    for case in test_cases:
        print(f"\n[{case['desc']}]")
        result = run(case["inputs"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
