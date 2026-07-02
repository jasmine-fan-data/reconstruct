# -*- coding: utf-8 -*-
from __future__ import annotations
import json
import base64
from typing import Any
from log import logger
from core import map_kpi_to_index
from response import ResMsg, ResponseCode, ResponseMessage
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

# ---------------------------------------------------------------------------

def _default_data() -> dict[str, list]:
    """返回空映射结果结构。"""
    return {"mapped_indices": []}


def _validate(inputs: dict) -> tuple[dict | None, str | None]:
    """校验入口参数，返回 (归一化结果, None) 或 (None, 错误信息)。"""

    # --- kpi_name: 必填, 非空 array[dict | str] ---
    kpi_name_raw = inputs.get("kpi_name")
    if not isinstance(kpi_name_raw, list) or not kpi_name_raw:
        return None, "kpi_name 必须为非空数组"

    kpi_texts: list[str] = []
    for i, item in enumerate(kpi_name_raw):
        if isinstance(item, dict):
            text = item.get("item", "")
        else:
            text = str(item) if item is not None else ""
        text = text.strip()
        if not text:
            logger.warning(f"kpi_name[{i}] 为空，已跳过")
            continue
        kpi_texts.append(text)

    if not kpi_texts:
        return None, "kpi_name 中无有效指标名称"

    # --- emp_id: 必填, 非空 string ---
    emp_id = inputs.get("emp_id")
    if not isinstance(emp_id, str) or not emp_id.strip():
        return None, "emp_id 必须为非空字符串"
    emp_id = emp_id.strip()

    # --- vector_store: 必填, 非空 object ---
    vector_store = inputs.get("vector_store")
    if not isinstance(vector_store, dict) or not vector_store:
        return None, "vector_store 必须为非空对象"

    # --- vector_store 必填子字段校验 + LICENSE 解密（实际环境启用） ---
    _VS_REQUIRED = ("TRS_DATABASE_HOSTS", "TRS_DATABASE_DB", "TRS_DATABASE_LICENSE")
    for _field in _VS_REQUIRED:
        if not vector_store.get(_field):
            return None, f"vector_store.{_field} 必须为非空字符串"
    
    try:
        _license_b64 = vector_store["TRS_DATABASE_LICENSE"]
        _encrypted = base64.b64decode(_license_b64)
        _aes_key = base64.b64decode("YOGzIwUprLGuknUriwkVyw==") 
        _cipher = AES.new(_aes_key, AES.MODE_ECB)
        _decrypted = unpad(_cipher.decrypt(_encrypted), AES.block_size, style="pkcs7")
        _decoded = base64.b64decode(_decrypted).decode("utf-8")
        _cred = json.loads(_decoded)
        vector_store["TRS_DATABASE_DB_USERNAME"] = _cred.get("hybaseUsername")
        vector_store["TRS_DATABASE_DB_PASSWORD"] = _cred.get("hybasePasswd")
        logger.info(f"向量库凭据解密成功，用户: {vector_store['TRS_DATABASE_DB_USERNAME']}")
    except Exception as e:
        return None, f"TRS_DATABASE_LICENSE 解密失败: {e}"

    # --- embedding_service: 必填, 非空 object ---
    embedding_service = inputs.get("embedding_service")
    if not isinstance(embedding_service, dict) or not embedding_service:
        return None, "embedding_service 必须为非空对象"

    # --- rerank_service: 必填, 非空 object ---
    rerank_service = inputs.get("rerank_service")
    if not isinstance(rerank_service, dict) or not rerank_service:
        return None, "rerank_service 必须为非空对象"

    # --- index_config: 必填, 非空 array[object] ---
    index_config_raw = inputs.get("index_config")
    if not isinstance(index_config_raw, list) or not index_config_raw:
        return None, "index_config 必须为非空数组"

    index_config: list[dict[str, Any]] = []
    for i, cfg in enumerate(index_config_raw):
        if not isinstance(cfg, dict):
            return None, f"index_config[{i}] 必须为对象"
        idx_name = cfg.get("index_name")
        if not isinstance(idx_name, str) or not idx_name.strip():
            return None, f"index_config[{i}].index_name 必须为非空字符串"
        top_k = cfg.get("top_k", 5)
        try:
            top_k = int(top_k)
        except (TypeError, ValueError):
            return None, f"index_config[{i}].top_k 必须为整数"
        if top_k < 1 or top_k > 100:
            return None, f"index_config[{i}].top_k 必须在 1~100 之间"
        index_config.append({"index_name": idx_name.strip(), "top_k": top_k})

    # --- rerank_num: 可选, 默认 5, 范围 1~50 ---
    rerank_num = inputs.get("rerank_num", 5)
    try:
        rerank_num = int(rerank_num)
    except (TypeError, ValueError):
        return None, "rerank_num 必须为整数"
    if rerank_num < 1 or rerank_num > 50:
        return None, "rerank_num 必须在 1~50 之间"

    # --- retrieval_score: 可选, 默认 0.7, 范围 0~1 ---
    retrieval_score = inputs.get("retrieval_score", 0.7)
    try:
        retrieval_score = float(retrieval_score)
    except (TypeError, ValueError):
        return None, "retrieval_score 必须为数值"
    if retrieval_score < 0.0 or retrieval_score > 1.0:
        return None, "retrieval_score 必须在 0.0~1.0 之间"

    return {
        "kpi_texts": kpi_texts,
        "emp_id": emp_id,
        "vector_store": vector_store,
        "embedding_service": embedding_service,
        "rerank_service": rerank_service,
        "index_config": index_config,
        "rerank_num": rerank_num,
        "retrieval_score": retrieval_score,
    }, None


# ---------------------------------------------------------------------------
# Entry
# ---------------------------------------------------------------------------

def run(inputs: dict) -> dict:
    """
    指标映射算子入口函数

    将用户提到的指标名称映射到标准指标ID，支持向量召回 + Rerank 精排。
    """
    resp = ResMsg(data=_default_data())

    try:
        # 1. 参数校验
        validated, err = _validate(inputs)
        if err:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {err}",
            )
            return resp.data

        kpi_texts: list[str] = validated["kpi_texts"]
        logger.info(
            f"开始指标映射，有效指标数量: {len(kpi_texts)}, "
            f"索引数量: {len(validated['index_config'])}"
        )

        # 构建服务参数（生产环境启用后在循环内按 index_config 逐个构建）
        embedding_params = {
            **validated["embedding_service"],
            "ModelType": "embedding_service",
            "BranchId": "9901",
        }
        rerank_params = {
            **validated["rerank_service"],
            "ModelType": "rerank_service",
        }

        # 2. 逐个指标映射
        all_mapped: list[dict] = []
        for kpi_text in kpi_texts:
            mapped = map_kpi_to_index(
                kpi_name=kpi_text,
                emp_id=validated["emp_id"],
                vector_store=validated["vector_store"],
                embedding_params=embedding_params,
                rerank_params=rerank_params,
                index_config=validated["index_config"],
                rerank_num=validated["rerank_num"],
                retrieval_score=validated["retrieval_score"],
            )
            if mapped:
                all_mapped.extend(mapped)

        logger.info(f"指标映射完成，成功映射 {len(all_mapped)} 个指标")

        # 3. 成功响应
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"mapped_indices": all_mapped},
        )

    except Exception:
        logger.exception("index_mapper 执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
        )

    return resp.data


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    demo_input = {
        "kpi_name": [
        {"item":"贷款总额"},
        {"item":"存款总额"},
        {"item":"净利润"},
        {"item":"不良贷款率"}
        ],
        "emp_id": "12056243",
        "vector_store": {
        "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
        "TRS_DATABASE_DB": "idx",
        "TRS_DATABASE_LICENSE": "Tq43M5w5iW+QmcQzrO6XydI5c2zuJ7PRLRCHtKK5LBcmFGBG3fey9H7VRHnYkTEjF08x1omcHtweQNhLnL8P7qVk3ZBK3HZsy4YzL8OCm0NVoYXlO/N57mbOtK7/Jlsh"
        },
        "embedding_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
        "ApiName": "bge-m3-fengxian-new"
        },
        "rerank_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
        "ApiName": "bge-rerank-fengxian-new"
        },
        "index_config": [
        {
            "index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd",
            "top_k": 10
        }
        ],
        "rerank_num": 3,
        "retrieval_score": 0.7
    }
    # demo_input = {
    #     "kpi_name": [
    #     {
    #         "item": "流动资产周转率客群均值"
    #     }
    #     ],
    #     "emp_id": "12356",
    #     "vector_store": {
    #     "id": "86855f9fd5dd6cf28d5fee110c574261",
    #     "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
    #     "TRS_DATABASE_DB": "idx",
    #     "TRS_DATABASE_LICENSE": "Tq43M5w5iW+QmcQzrO6XydI5c2zuJ7PRLRCHtKK5LBcmFGBG3fey9H7VRHnYkTEjF08x1omcHtweQNhLnL8P7qVk3ZBK3HZsy4YzL8OCm0NVoYXlO/N57mbOtK7/Jlsh"
    #     },
    #             "embedding_service": {
    #             "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    #             "SourceSysId": "05600004",
    #             "ConsumerId": "10890001",
    #             "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    #             "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
    #             "ApiName": "bge-m3-fengxian-new"
    #         },
    #         "rerank_service": {
    #             "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    #             "SourceSysId": "05600004",
    #             "ConsumerId": "10890001",
    #             "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    #             "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
    #             "ApiName": "bge-rerank-fengxian-new"
    #         },
    #     "index_config": [
    #     {
    #         "index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd",
    #         "top_k": 5
    #     }
    #     ],
    #     "rerank_num": 5,
    #     "retrieval_score": 0.7
    # }
    print("=" * 60)
    print("Index Mapper 算子 - 快速测试")
    print("=" * 60)
    print("\n输入指标:", demo_input["kpi_name"])

    result = run(demo_input)
    print("\n输出结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))

    print("\n" + "=" * 60)
    if result["code"] == 200:
        mapped = result["data"]["mapped_indices"]
        print(f"[OK] 测试成功！映射了 {len(mapped)} 个指标")
        for idx, item in enumerate(mapped, 1):
            print(f"  {idx}. {item['kpi_name']} ({item['scene_name']}) - score: {item['score']:.2f}")
    else:
        print(f"[FAIL] 测试失败: {result['msg']}")
    print("=" * 60)
