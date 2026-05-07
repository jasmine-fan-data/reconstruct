# -*- coding: utf-8 -*-

from __future__ import annotations

import hashlib
from typing import Any

from log import logger


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_SCENE_MAPPING: dict[str, str] = {
    "cwfx_index": "上市公司标准值口径",
    "cwfxkq_index": "行内客户标准值口径",
    "tj_ty_index": "同业指标口径",
    "ncma_index": "内部经营指标口径",
    "jg_index": "监管指标口径",
}

# 场景元数据配置（用于动态生成 mock 数据）
_SCENE_CONFIG: dict[str, dict[str, str]] = {
    "cwfxkq_index": {
        "doc_id": "CWFXKQ_INDEX_METADATA",
        "doc_name": "财务分析客群指标元数据",
        "label_1_name": "财务分析客群指标查询",
        "label_1_id": "cwfxkq_index",
        "label_2_name": "客群指标",
        "label_2_id": "KQZB",
    },
}

# Mock 数据共用的日期范围描述
_DATE_RANGE = "2021年12月31日至2024年12月31日各年末数据范围"


def _build_metadata(
    *,
    doc_id: str,
    doc_name: str,
    label_1_name: str,
    label_1_id: str,
    label_2_name: str,
    label_2_id: str,
    knowledge_id: str,
    knowledge_content: str,
    search_method: str = "MDI",
    data_source: str = "财报分析",
    dep_name: str = "总行数管",
    unit: str = "万元",
) -> dict[str, str]:
    """构建标准 metadata 字典，减少 Mock 数据的重复。"""
    return {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": doc_id,
        "doc_name": doc_name,
        "is_valid": "1",
        "label_1_name": label_1_name,
        "label_1_id": label_1_id,
        "label_2_name": label_2_name,
        "label_2_id": label_2_id,
        "label_3_name": "None",
        "label_3_id": "None",
        "label_4_name": "None",
        "label_4_id": "None",
        "knowledge_id": knowledge_id,
        "knowledge_content": knowledge_content,
        "knowledge_sup": knowledge_content,
        "knowledge_scope": "None",
        "search_method": search_method,
        "data_source": data_source,
        "dep_name": dep_name,
        "backup_field1": unit,
        "backup_field2": "None",
        "backup_field3": "None",
        "backup_field4": _DATE_RANGE,
        "backup_field5": "None",
    }


# ---------------------------------------------------------------------------
# Mock 指标知识库（预定义数据，模拟向量库中的实际元数据格式）
# ---------------------------------------------------------------------------

# 定义格式: (content, doc_id, doc_name, l1_name, l1_id, l2_name, l2_id,
#             knowledge_id, search_method, data_source, dep_name, unit)
_MOCK_RAW: list[tuple[str, ...]] = [
    ("营业利润行业均值", "CWFX_INDEX_METADATA", "财务分析指标元数据",
     "财务分析指标查询", "cwfx_index", "行业均值", "HYJZ",
     "gd0200101", "MDI", "财报分析", "总行数管", "万元"),
    ("营业收入行业均值", "CWFX_INDEX_METADATA", "财务分析指标元数据",
     "财务分析指标查询", "cwfx_index", "行业均值", "HYJZ",
     "gd0200102", "MDI", "财报分析", "总行数管", "万元"),
    ("总资产", "CWFX_INDEX_METADATA", "财务分析指标元数据",
     "财务分析指标查询", "cwfx_index", "资产类", "ZCL",
     "gd0200103", "MDI", "财报分析", "总行数管", "万元"),
    ("净利润", "CWFX_INDEX_METADATA", "财务分析指标元数据",
     "财务分析指标查询", "cwfx_index", "利润类", "LRL",
     "gd0200104", "MDI", "财报分析", "总行数管", "万元"),
    ("营业收入行业均值（行内客户）", "CWFXKQ_INDEX_METADATA", "财务分析客群指标元数据",
     "财务分析客群指标查询", "cwfxkq_index", "客群行业均值", "KQHYJZ",
     "gd0200218", "MDI", "财报分析", "总行数管", "元"),
    ("存贷款规模", "TJ_TY_INDEX_METADATA", "同业指标元数据",
     "同业指标查询", "tj_ty_index", "规模指标", "GMZB",
     "gd0300105", "MDI", "同业数据", "总行金融市场部", "亿元"),
    ("营业收入", "NCMA_INDEX_METADATA", "管会指标元数据",
     "内部经营指标查询", "ncma_index", "收入类", "SRL",
     "gd0400106", "ANJING", "管会系统", "总行计财部", "万元"),
    ("资本充足率", "JG_INDEX_METADATA", "监管指标元数据",
     "监管指标查询", "jg_index", "资本类", "ZBL",
     "gd0500107", "MDI", "监管报表", "总行风险管理部", "%"),
]

MOCK_INDEX_KNOWLEDGE: list[dict[str, Any]] = [
    {
        "content": row[0],
        "metadata": _build_metadata(
            doc_id=row[1], doc_name=row[2],
            label_1_name=row[3], label_1_id=row[4],
            label_2_name=row[5], label_2_id=row[6],
            knowledge_id=row[7],
            knowledge_content=row[0],
            search_method=row[8], data_source=row[9],
            dep_name=row[10], unit=row[11],
        ),
    }
    for row in _MOCK_RAW
]


# ---------------------------------------------------------------------------
# Mock Functions
# ---------------------------------------------------------------------------

def _generate_mock_index_data(kpi_name: str, scene: str = "cwfxkq_index") -> dict[str, Any]:
    """动态生成指标的 Mock 数据。"""
    hash_hex = hashlib.md5(kpi_name.encode("utf-8")).hexdigest()[:8]
    config = _SCENE_CONFIG.get(scene, _SCENE_CONFIG["cwfxkq_index"])

    return {
        "content": kpi_name,
        "metadata": _build_metadata(
            doc_id=config["doc_id"],
            doc_name=config["doc_name"],
            label_1_name=config["label_1_name"],
            label_1_id=config["label_1_id"],
            label_2_name=config["label_2_name"],
            label_2_id=config["label_2_id"],
            knowledge_id=f"gd{hash_hex}",
            knowledge_content=kpi_name,
            unit="元",
        ),
    }


def _char_overlap_ratio(a: str, b: str) -> float:
    """两个字符串的共同字符占比（0~1）。"""
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    return len(common) / max(len(a), len(b))


def _mock_vector_search(
    query_text: str, index_name: str, top_k: int = 5,
) -> list[dict[str, Any]]:
    """
    Mock 向量检索 — 字符串匹配模拟，未匹配时动态生成 cwfxkq_index 数据。

    返回的 score 范围 [1.0, 2.0]，其中 1.95 表示精确/包含匹配。
    """
    logger.info(f"[Mock] 向量检索: {query_text}, index_name: {index_name}, top_k: {top_k}")

    results: list[dict[str, Any]] = []
    for item in MOCK_INDEX_KNOWLEDGE:
        content = item["content"]
        if query_text in content or content in query_text:
            score = 1.95
        else:
            score = 1.0 + _char_overlap_ratio(query_text, content)
        results.append({
            "score": score,
            "content": content,
            "metadata": item["metadata"],
            "index_name": index_name,
        })

    results.sort(key=lambda x: x["score"], reverse=True)

    # 无高质量匹配时动态生成
    if not results or results[0]["score"] < 1.5:
        logger.info(f"[Mock] 未找到高质量匹配，为 '{query_text}' 动态生成 cwfxkq_index 数据")
        mock_data = _generate_mock_index_data(query_text)
        results.insert(0, {
            "score": 1.95,
            "content": mock_data["content"],
            "metadata": mock_data["metadata"],
            "index_name": index_name,
        })

    results = results[:top_k]
    logger.info(f"[Mock] 向量检索完成，索引 {index_name} 召回 {len(results)} 条")
    return results


def _mock_rerank(
    query: str, candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Mock Rerank 精排 — 根据字符串精确度重新打分。

    返回新列表，不修改原始 candidates。
    """
    if not candidates:
        return []

    logger.info(f"[Mock] Rerank 精排: query={query}, candidates 数量={len(candidates)}")

    scored: list[dict[str, Any]] = []
    for cand in candidates:
        content = cand.get("content", "")
        if query == content:
            rerank_score = 0.98
        elif query in content:
            rerank_score = 0.90
        elif content in query:
            rerank_score = 0.85
        else:
            rerank_score = 0.70 + 0.15 * _char_overlap_ratio(query, content)

        scored.append({**cand, "rerank_score": rerank_score})

    scored.sort(key=lambda x: x["rerank_score"], reverse=True)
    logger.info(f"[Mock] Rerank 完成，返回 {len(scored)} 条结果")
    return scored


# ---------------------------------------------------------------------------
# Core mapping logic
# ---------------------------------------------------------------------------

def get_scene_name(scene_id: str) -> str:
    """获取场景中文名称。"""
    return _SCENE_MAPPING.get(scene_id, scene_id)


def map_kpi_to_index(
    kpi_name: str,
    emp_id: str,
    vector_store: dict[str, Any],
    embedding_service: dict[str, Any],
    rerank_service: dict[str, Any],
    index_config: list[dict[str, Any]],
    rerank_num: int = 5,
    retrieval_score: float = 0.7,
) -> list[dict[str, Any]]:
    """
    将指标名称映射到标准指标 ID（Mock 实现）。

    返回映射结果列表（最多 rerank_num 条）。
    """
    try:
        logger.info(f"开始映射指标: {kpi_name}, 索引配置数量: {len(index_config)}")

        # 1. 多索引向量召回
        all_results: list[dict[str, Any]] = []
        for cfg in index_config:
            index_name = cfg.get("index_name", "")
            top_k = cfg.get("top_k", 5)
            # vector_params = {
            #     **vector_store,
            #     "index": index_name,
            #     "top_k": top_k,
            # }
            all_results.extend(_mock_vector_search(kpi_name, index_name, top_k))

        logger.info(f"从 {len(index_config)} 个索引召回共 {len(all_results)} 条结果")

        # 2. 过滤低分结果（score 范围 [1.0, 2.0] → 归一化到 [0, 1]）
        filtered: list[dict[str, Any]] = []
        for r in all_results:
            norm_score = max(r["score"] - 1.0, 0.0)
            if norm_score >= retrieval_score:
                filtered.append({**r, "normalized_score": norm_score})

        logger.info(f"召回 {len(all_results)} 条，阈值过滤后剩余 {len(filtered)} 条")

        if not filtered:
            logger.warning(f"指标 '{kpi_name}' 召回结果全部低于阈值 {retrieval_score}")
            return []

        # 3. Rerank 精排（返回新列表，不修改 filtered）
        reranked = _mock_rerank(kpi_name, filtered)[:rerank_num]

        # 4. 构建映射结果
        mapped: list[dict[str, Any]] = []
        for r in reranked:
            meta = r.get("metadata", {})
            mapped.append({
                "kpi_name": r.get("content", ""),
                "kpi_id": meta.get("knowledge_id", ""),
                "scene": meta.get("label_1_id", ""),
                "scene_name": get_scene_name(meta.get("label_1_id", "")),
                "score": r.get("rerank_score", r.get("normalized_score", 0)),
                "metadata": meta,
            })

        logger.info(f"指标 '{kpi_name}' 映射完成，返回 {len(mapped)} 条结果")
        return mapped

    except Exception as e:
        logger.exception(f"指标映射异常: {kpi_name}, {e}")
        return []
