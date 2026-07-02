# -*- coding: utf-8 -*-

import csv
import json
import logging
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List, Optional

from trs_select import execute_select, query_embedding

logger = logging.getLogger(__name__)

ENTITY_TYPE_ORG = "org"
ENTITY_TYPE_INDUSTRY = "industry"
OUTPUT_ENTITY_TYPE_MAP = {
    ENTITY_TYPE_ORG: "ORG",
    ENTITY_TYPE_INDUSTRY: "INDUSTRY",
}
ORG_ID_TYPE_LENGTH_MAP = {
    "org_id_8": 8,
    "org_id_4": 4,
}
ORG_ID_TYPE_FILE_MAP = {
    "org_id_8": "index_qa_org_ncma_index.csv",
    "org_id_4": "index_qa_org_rtbn_index.csv",
}

_DEFAULT_RETRIEVE_SCORE = 0.3
_DEFAULT_RETRIEVE_NUM = 3

# 机构数据缓存: {org_id_type: {"by_id": {}, "by_name": {}, "by_alias": {}, "children_map": {}}}
_ORG_DATA_CACHE: Dict[str, Dict] = {}


def _load_org_data(org_id_type: str) -> Dict:
    """加载机构数据，构建多索引字典。"""
    if org_id_type in _ORG_DATA_CACHE:
        return _ORG_DATA_CACHE[org_id_type]

    file_name = ORG_ID_TYPE_FILE_MAP[org_id_type]
    csv_path = Path(__file__).resolve().parent / "data" / file_name

    data = {
        "by_id": {},
        "by_name": {},
        "by_alias": {},
        "children_map": {},
    }

    if not csv_path.exists():
        logger.warning("[entity_normalizer] 机构数据文件不存在: %s", csv_path)
        _ORG_DATA_CACHE[org_id_type] = data
        return data

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            org_id = (row.get("机构号") or "").strip()
            org_name = (row.get("机构名称") or "").strip()
            org_level = (row.get("机构层级") or "").strip()
            parent_name = (row.get("机构信息") or "").strip()
            aliases_str = (row.get("机构别称") or "").strip()

            if not org_id or not org_name:
                continue

            record = {
                "id": org_id,
                "name": org_name,
                "level": org_level,
                "parent_name": parent_name,
            }

            # 主索引：机构号、机构名称
            data["by_id"][org_id] = record
            data["by_name"][org_name] = record

            # 别称索引
            for alias in aliases_str.split("|"):
                alias = alias.strip()
                if alias and alias not in data["by_alias"]:
                    data["by_alias"][alias] = record

            # 子机构索引（按上级机构名称分组）
            if parent_name:
                if parent_name not in data["children_map"]:
                    data["children_map"][parent_name] = []
                data["children_map"][parent_name].append({
                    "id": org_id,
                    "name": org_name,
                    "level": org_level,
                })

    _ORG_DATA_CACHE[org_id_type] = data
    logger.debug("[entity_normalizer] 加载机构数据完成: %s, 共 %d 条", org_id_type, len(data["by_id"]))
    return data


def _split_entities(entities: str) -> List[str]:
    """将输入实体串拆分为列表。"""
    normalized = (entities or "").replace("，", ",")
    return [item.strip() for item in normalized.split(",") if item.strip()]


def _empty_normalized(name: str) -> Dict[str, str]:
    """构造未命中的标准返回。"""
    return {
        "source": name,
        "id": "",
        "name": name,
        "level": "",
        "extra": "",
    }


def _lookup_org_record(query: str, org_id_type: str) -> Optional[Dict[str, str]]:
    """在本地机构表中按名称或别称精确查询。O(1) 复杂度。"""
    data = _load_org_data(org_id_type)

    # 1. 先按名称查
    if query in data["by_name"]:
        return data["by_name"][query]

    # 2. 再按别称查
    if query in data["by_alias"]:
        return data["by_alias"][query]

    return None


def _find_org_by_id(org_id: str, org_id_type: str) -> Optional[Dict[str, str]]:
    """按机构号查询。"""
    data = _load_org_data(org_id_type)
    return data["by_id"].get(org_id)


def _get_org_children(org_name: str, org_id_type: str) -> List[Dict[str, str]]:
    """获取子机构列表。"""
    data = _load_org_data(org_id_type)
    return data["children_map"].get(org_name, [])


def _parse_vector_extra(extra_str: Any) -> Dict[str, Any]:
    """解析向量库 extra 字段。"""
    if not isinstance(extra_str, str) or not extra_str.strip():
        return {}

    try:
        extra = json.loads(extra_str)
    except (TypeError, json.JSONDecodeError):
        return {}

    return extra if isinstance(extra, dict) else {}


def _vector_retrieve_record(
    query: str,
    knowledge_type: str,
    vector_store: Dict[str, Any],
    embedding_service: Dict[str, Any],
    index_name: str,
    retrieve_num: int,
    retrieve_score: float,
    expected_id_length: Optional[int] = None,
) -> Optional[Dict[str, str]]:
    """执行向量检索并返回首个有效候选。"""
    if not vector_store or not embedding_service or not index_name:
        return None

    log_prefix = f"[entity_normalizer][{knowledge_type}] "

    try:
        vector_params = deepcopy(vector_store)
        vector_params["index"] = index_name
        embedding_str = query_embedding(query, embedding_service, log_prefix)
        base_expr = f'extra:"knowledge_type\\": \\"{knowledge_type}"'
        trs_results = execute_select(
            base_expr=base_expr,
            vector_params=vector_params,
            query=embedding_str,
            k=retrieve_num,
            log_prefix=log_prefix,
            querytype="embedding",
        )
    except Exception:
        logger.exception("%s向量检索失败: query=%s", log_prefix, query)
        return None

    for item in trs_results:
        relevance = float(item.get("relevance", 0.0))
        if relevance <= retrieve_score:
            continue

        extra = _parse_vector_extra(item.get("extra", ""))
        record_id = str(extra.get("knowledge_id", "")).strip()
        record_name = str(extra.get("knowledge_content", "")).strip()
        if not record_id or not record_name:
            continue

        if expected_id_length is not None and len(record_id) != expected_id_length:
            continue

        return {
            "id": record_id,
            "name": record_name,
            "level": str(extra.get("label_3_id", "")).strip(),
            "parent_name": str(extra.get("knowledge_scope", "")).strip(),
        }

    return None


def _build_org_extra(record: Dict[str, str], org_id_type: str) -> str:
    """构造机构层级扩展信息。"""
    data = _load_org_data(org_id_type)
    parent: Dict[str, str] = {}
    children: List[Dict[str, str]] = []
    record_name = str(record.get("name", "")).strip()
    parent_name = str(record.get("parent_name", "")).strip()

    # 查找上级机构
    if parent_name and parent_name in data["by_name"]:
        parent_record = data["by_name"][parent_name]
        parent = {
            "id": parent_record["id"],
            "name": parent_record["name"],
            "level": parent_record["level"],
        }

    # 查找子机构
    if record_name:
        children = data["children_map"].get(record_name, [])

    return json.dumps(
        {
            "parent": parent,
            "children": children,
        },
        ensure_ascii=False,
    )


def _normalize_org_entity(
    query: str,
    org_id_type: str,
    include_hierarchy: bool,
    vector_store: Dict[str, Any],
    embedding_service: Dict[str, Any],
    index_name: str,
    retrieve_num: int,
    retrieve_score: float,
) -> Dict[str, str]:
    """标准化机构实体。"""
    record = _lookup_org_record(query, org_id_type)
    if record is None:
        record = _vector_retrieve_record(
            query=query,
            knowledge_type="ORG",
            vector_store=vector_store,
            embedding_service=embedding_service,
            index_name=index_name,
            retrieve_num=retrieve_num,
            retrieve_score=retrieve_score,
            expected_id_length=ORG_ID_TYPE_LENGTH_MAP[org_id_type],
        )

        # 向量检索命中后，尝试从本地数据补充完整信息
        if record is not None:
            local_record = _find_org_by_id(record["id"], org_id_type)
            if local_record is not None:
                record = local_record

    if record is None:
        result = _empty_normalized(query)
        if include_hierarchy:
            result["extra"] = json.dumps(
                {"parent": {}, "children": []},
                ensure_ascii=False,
            )
        return result

    return {
        "source": query,
        "id": record["id"],
        "name": record["name"],
        "level": record["level"],
        "extra": _build_org_extra(record, org_id_type) if include_hierarchy else "",
    }


def _normalize_industry_entity(
    query: str,
    vector_store: Dict[str, Any],
    embedding_service: Dict[str, Any],
    index_name: str,
    retrieve_num: int,
    retrieve_score: float,
) -> Dict[str, str]:
    """标准化行业实体。"""
    record = _vector_retrieve_record(
        query=query,
        knowledge_type="HY",
        vector_store=vector_store,
        embedding_service=embedding_service,
        index_name=index_name,
        retrieve_num=max(1, retrieve_num),
        retrieve_score=retrieve_score,
    )

    if record is None:
        return _empty_normalized(query)

    return {
        "source": query,
        "id": record["id"],
        "name": record["name"],
        "level": "",
        "extra": "",
    }


def normalize_entities(
    entities: str,
    entity_type: str,
    org_id_type: str = "org_id_8",
    include_hierarchy: bool = False,
    vector_store: Optional[Dict[str, Any]] = None,
    embedding_service: Optional[Dict[str, Any]] = None,
    index_name: str = "",
    retrieve_num: int = _DEFAULT_RETRIEVE_NUM,
    retrieve_score: float = _DEFAULT_RETRIEVE_SCORE,
) -> Dict[str, Any]:
    """统一处理机构和行业实体标准化。"""
    names = _split_entities(entities)
    vector_store = vector_store or {}
    embedding_service = embedding_service or {}
    normalized: List[Dict[str, str]] = []

    for name in names:
        if entity_type == ENTITY_TYPE_ORG:
            normalized.append(
                _normalize_org_entity(
                    query=name,
                    org_id_type=org_id_type,
                    include_hierarchy=include_hierarchy,
                    vector_store=vector_store,
                    embedding_service=embedding_service,
                    index_name=index_name,
                    retrieve_num=retrieve_num,
                    retrieve_score=retrieve_score,
                )
            )
        else:
            normalized.append(
                _normalize_industry_entity(
                    query=name,
                    vector_store=vector_store,
                    embedding_service=embedding_service,
                    index_name=index_name,
                    retrieve_num=retrieve_num,
                    retrieve_score=retrieve_score,
                )
            )

    return {
        "entity_type": OUTPUT_ENTITY_TYPE_MAP[entity_type],
        "normalized": normalized,
    }
