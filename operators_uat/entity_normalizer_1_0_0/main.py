# -*- coding: utf-8 -*-

import base64
import json
from typing import Any, Dict

try:
    from Cryptodome.Cipher import AES
    from Cryptodome.Util.Padding import unpad
except ImportError:  # pragma: no cover - 兼容 Crypto 命名空间
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import unpad

from core import (
    ENTITY_TYPE_INDUSTRY,
    ENTITY_TYPE_ORG,
    ORG_ID_TYPE_LENGTH_MAP,
    OUTPUT_ENTITY_TYPE_MAP,
    normalize_entities,
)
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

VALID_ENTITY_TYPES = {ENTITY_TYPE_ORG, ENTITY_TYPE_INDUSTRY}
VALID_ORG_ID_TYPES = set(ORG_ID_TYPE_LENGTH_MAP.keys())
VALID_INCLUDE_HIERARCHY_VALUES = {"yes", "no"}


def _parse_bool_flag(value: Any) -> str:
    """将层级查询参数标准化为 yes/no。"""
    normalized = str(value or "").strip().lower()
    if normalized in {"", "no", "false", "0", "n"}:
        return "no"
    if normalized in {"yes", "true", "1", "y"}:
        return "yes"
    return normalized


def _validate_inputs(inputs: Dict[str, Any]) -> tuple[bool, str]:
    """校验并预处理输入参数。"""

    # 1. 基础参数校验
    entities = str(inputs.get("entities") or "").strip()
    if not entities:
        return False, "参数校验失败: entities 不能为空"
    entity_list = [item.strip() for item in entities.replace("，", ",").split(",") if item.strip()]
    if not entity_list:
        return False, "参数校验失败: entities 至少需要包含一个有效实体"

    entity_type = str(inputs.get("entity_type") or "").strip().lower()
    if entity_type not in VALID_ENTITY_TYPES:
        return False, f"参数校验失败: entity_type 无效，支持值为 {VALID_ENTITY_TYPES}"

    org_id_type = str(inputs.get("org_id_type") or "org_id_8").strip().lower()
    if org_id_type not in VALID_ORG_ID_TYPES:
        return False, f"参数校验失败: org_id_type 无效，支持值为 {VALID_ORG_ID_TYPES}"

    include_hierarchy = _parse_bool_flag(inputs.get("include_hierarchy", "no"))
    if include_hierarchy not in VALID_INCLUDE_HIERARCHY_VALUES:
        return False, "参数校验失败: include_hierarchy 无效，支持值为 yes/no"

    # 更新处理后的值
    inputs["entity_type"] = entity_type
    inputs["org_id_type"] = org_id_type
    inputs["include_hierarchy"] = include_hierarchy

    # 2. 向量库配置校验（如果提供）
    vector_store = inputs.get("vector_store") or {}
    embedding_service = inputs.get("embedding_service") or {}

    if vector_store:
        if not isinstance(vector_store, dict):
            return False, "参数校验失败: vector_store 必须为对象类型"

        required_vector_fields = ["TRS_DATABASE_HOSTS", "TRS_DATABASE_DB", "TRS_DATABASE_LICENSE"]
        for field in required_vector_fields:
            if not vector_store.get(field):
                return False, f"参数校验失败: vector_store 缺少必需字段 '{field}'"

        # LICENSE 解密
        try:
            b1 = base64.b64decode(vector_store["TRS_DATABASE_LICENSE"])
            aes_key = base64.b64decode("YOGzIwUprLGuknUriwkVyw==")
            cipher = AES.new(aes_key, AES.MODE_ECB)
            decrypted = unpad(cipher.decrypt(b1), AES.block_size, style="pkcs7")
            decoded_json = base64.b64decode(decrypted).decode("utf-8")
            decoded_dict = json.loads(decoded_json)
            
            vector_store["TRS_DATABASE_DB_USERNAME"] = decoded_dict.get("hybaseUsername")
            vector_store["TRS_DATABASE_DB_PASSWORD"] = decoded_dict.get("hybasePasswd")
        except Exception as e:
            return False, f"参数校验失败: TRS LICENSE 解析错误, {e}"

        if not embedding_service:
            return False, "参数校验失败: 提供 vector_store 时必须同时提供 embedding_service"

    # 3. Embedding 服务校验（如果提供）
    if embedding_service:
        if not isinstance(embedding_service, dict):
            return False, "参数校验失败: embedding_service 必须为对象类型"

        required_emb_fields = ["ModelSDKUrl", "SourceSysId", "ConsumerId", "ServiceAdr", "ServiceAction", "ApiName"]
        for field in required_emb_fields:
            if not embedding_service.get(field):
                return False, f"参数校验失败: embedding_service 缺少必需字段 '{field}'"

    # 4. 索引配置校验
    index_config = inputs.get("index_config") or []
    if index_config:
        if not isinstance(index_config, list):
            return False, "参数校验失败: index_config 必须为数组类型"
        inputs["index_config"] = [item for item in index_config if isinstance(item, dict)]

        if inputs["index_config"]:
            try:
                top_k = int(inputs["index_config"][0].get("top_k", 3))
                if top_k < 1:
                    return False, "参数校验失败: index_config[0].top_k 必须 >= 1"
            except (TypeError, ValueError):
                return False, "参数校验失败: index_config[0].top_k 必须为整数"

    # 5. 检索阈值校验
    retrieve_score = inputs.get("retrieve_score", 0.3)
    try:
        retrieve_score = float(retrieve_score)
        if not (0 <= retrieve_score <= 1):
            return False, "参数校验失败: retrieve_score 必须在 [0, 1] 范围内"
        inputs["retrieve_score"] = retrieve_score
    except (TypeError, ValueError):
        return False, "参数校验失败: retrieve_score 必须为数值类型"

    # 6. 行业实体特殊校验
    if entity_type == ENTITY_TYPE_INDUSTRY:
        if not vector_store:
            return False, "参数校验失败: 行业实体必须提供 vector_store"
        if not embedding_service:
            return False, "参数校验失败: 行业实体必须提供 embedding_service"
        if not inputs.get("index_config") or not str(inputs["index_config"][0].get("index_name") or "").strip():
            return False, "参数校验失败: 行业实体必须提供 index_config[0].index_name"

    return True, ""


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """实体标准化算子入口。"""
    resp = ResMsg()
    entity_type = str(inputs.get("entity_type") or "").strip().lower()
    default_data = {
        "entity_type": OUTPUT_ENTITY_TYPE_MAP.get(entity_type, ""),
        "normalized": [],
    }

    try:
        # 参数校验（直接修改 inputs）
        is_valid, error_msg = _validate_inputs(inputs)
        if not is_valid:
            resp.update(code=ResponseCode.PARAM_FAIL, msg=error_msg, data=default_data)
            return resp.data

        # 提取参数
        index_config = inputs.get("index_config") or []
        index_name = ""
        retrieve_num = 3
        if index_config:
            index_name = str(index_config[0].get("index_name") or "").strip()
            retrieve_num = int(index_config[0].get("top_k", 3))

        # 调用核心逻辑
        result = normalize_entities(
            entities=str(inputs.get("entities") or ""),
            entity_type=inputs["entity_type"],
            org_id_type=inputs["org_id_type"],
            include_hierarchy=inputs["include_hierarchy"] == "yes",
            vector_store=inputs.get("vector_store") or {},
            embedding_service=inputs.get("embedding_service") or {},
            index_name=index_name,
            retrieve_num=retrieve_num,
            retrieve_score=inputs["retrieve_score"],
        )

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data

    except Exception as exc:
        logger.exception("entity_normalizer execution failed")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(exc)}",
            data=default_data,
        )
        return resp.data


if __name__ == "__main__":
    _VECTOR_STORE = { 
        "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
        "TRS_DATABASE_DB": "idx",
        "TRS_DATABASE_LICENSE": "Tq43M5w5iW+QmcQzrO6XydI5c2zuJ7PRLRCHtKK5LBcmFGBG3fey9H7VRHnYkTEjF08x1omcHtweQNhLnL8P7qVk3ZBK3HZsy4YzL8OCm0NVoYXlO/N57mbOtK7/Jlsh"
    }
    _EMBEDDING_SERVICE = {
        "ModelType":"embedding_service",
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr":"http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction":"urn:/AIIfcCptyGtwStmSvc",
        "BranchId":"9901",
        "ApiName":"bge-m3-fengxian-new"
    }

    test_cases = [
        {
            "desc": "org local exact match",
            "inputs": {
                "entities": "北京分行,北分",
                "entity_type": "org"
            },
        },
        {
            "desc": "industry vector config required",
            "inputs": {
                "entities": "金融业",
                "entity_type": "industry",
                "vector_store": _VECTOR_STORE,
                "embedding_service": _EMBEDDING_SERVICE,
                "index_config": [{"index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd", "top_k": 1}],
            },
        },
    ]
    for case in test_cases:
        print(f"\n[{case['desc']}]")
        result = run(case["inputs"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
