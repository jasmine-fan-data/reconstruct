# -*- coding: utf-8 -*-

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

# Maps entity_type (algorithm input) to knowledge_type (data column value)
ENTITY_KNOWLEDGE_TYPE_MAP: Dict[str, str] = {
    "branch": "ORG",
    "org": "ORG",
    "area": "ORG",
    "province": "ORG",
    "bank": "ORG",
    "industry": "HY",
    "customer_group": "KQ",
}

# ORG-type entities support DataFrame exact-name lookup first
# (mirrors original get_para_id on index_qa_org_{chat_label} SQLite table)
_ORG_ENTITY_TYPES = {"branch", "org", "area", "province", "bank"}

# Chinese → English column mapping for the original knowledge Excel format.
# The knowledge Excel (向量数据库加载内容.xlsx) is the canonical source file;
# the original project loaded it into SQLite tables (index_qa_knowledge,
# index_qa_org_{chat_label}, etc.) for query performance.
# We load the same Excel and split into in-memory DataFrames instead.
_CN_COL_MAP: Dict[str, str] = {
    "日期": "statis_dt",
    "知识类型": "knowledge_type",
    "文档编号": "doc_id",
    "文档名称": "doc_name",
    "是否有效": "is_valid",
    "场景一级分类": "label_1_name",
    "场景一级编号": "label_1_id",
    "场景二级分类": "label_2_name",
    "场景二级编号": "label_2_id",
    "场景三级分类": "label_3_name",
    "场景三级编号": "label_3_id",
    "场景四级分类": "label_4_name",
    "场景四级编号": "label_4_id",
    "知识编号": "knowledge_id",
    "知识内容": "knowledge_content",
    "知识补充": "knowledge_sup",
    "知识口径": "knowledge_scope",
    "查询方式": "search_method",
    "数据来源": "data_source",
    "主管部门": "dep_name",
    "备用字段1": "backup_field1",
    "备用字段2": "backup_field2",
    "备用字段3": "backup_field3",
    "备用字段4": "backup_field4",
    "备用字段5": "backup_field5",
}

# The label column used as chat_label scope.
# label_1_id represents the top-level scene (tj_ty_index, ncma_index, etc.)
_CHAT_LABEL_COL = "label_1_id"

# In-memory DataFrames split by knowledge_type, mirroring the original SQLite table split:
#   index_qa_org_{chat_label}  → _ORG_DF  (knowledge_type == "ORG")
#   (HY / KQ rows stay in _HY_DF / _KQ_DF for mock fuzzy fallback only)
_ORG_DF: Optional[pd.DataFrame] = None
_HY_DF: Optional[pd.DataFrame] = None
_KQ_DF: Optional[pd.DataFrame] = None


def _default_records() -> List[Dict[str, str]]:
    """Return default mock rows in knowledge Excel column format when no data file is found."""
    def _row(kt, kid, kc, ks, l1_id, **extra) -> Dict[str, str]:
        return {
            "statis_dt": "20240101",
            "knowledge_type": kt,
            "doc_id": kid,
            "doc_name": kc,
            "is_valid": "1",
            "label_1_name": l1_id,
            "label_1_id": l1_id,
            "label_2_name": "",
            "label_2_id": "",
            "label_3_name": "",
            "label_3_id": "",
            "label_4_name": "",
            "label_4_id": "",
            "knowledge_id": kid,
            "knowledge_content": kc,
            "knowledge_sup": ks,
            "knowledge_scope": "",
            "search_method": "",
            "data_source": "",
            "dep_name": "",
            "backup_field1": extra.get("backup_field1", ""),
            "backup_field2": "",
            "backup_field3": "",
            "backup_field4": "",
            "backup_field5": "",
        }

    return [
        _row("ORG", "00000001", "浦发银行", "浦发,SPD", "tj_ty_index"),
        _row("ORG", "00000002", "工商银行", "工行,ICBC", "tj_ty_index"),
        _row("ORG", "ORG001", "上海分行", "沪分行", "ncma_index"),
        _row("ORG", "BR001", "总行", "", "jg_index"),
        _row("ORG", "PROV31", "上海", "沪", "tj_ty_index"),
        _row("ORG", "AREA_EAST", "华东", "华东地区", "tj_ty_index"),
        _row("HY", "HY001", "通用设备制造业", "通用设备", "cwfx_index"),
        _row("KQ", "KQ001", "中型", "中型企业", "cwfxkq_index"),
    ]


def _load_and_split() -> None:
    """Load entity data file and split into per-knowledge-type DataFrames.

    Mirrors the original project's init_db approach:
    - Original: knowledge Excel → SQLite tables (index_qa_knowledge,
      index_qa_org_{chat_label}, index_qa_index_alter_{chat_label})
    - Here: knowledge Excel → in-memory DataFrames split by knowledge_type

    Column mapping: Chinese headers from original Excel → English field names.
    chat_label is read from label_1_id (top-level scene label).
    Entity attributes: knowledge_id → id, knowledge_content → name,
    knowledge_sup → name_alter (alias, for secondary name matching).
    """
    global _ORG_DF, _HY_DF, _KQ_DF

    current_dir = Path(os.path.dirname(os.path.abspath(__file__)))
    xlsx_path = current_dir / "data" / "entity_data.xlsx"
    csv_path = current_dir / "data" / "entity_data.csv"

    df: Optional[pd.DataFrame] = None
    if csv_path.exists():
        try:
            df = pd.read_csv(csv_path, dtype=str)
        except Exception:
            pass
    if df is None:
        df = pd.DataFrame(_default_records())

    # Normalize Chinese column names to English
    df = df.rename(columns={k: v for k, v in _CN_COL_MAP.items() if k in df.columns})

    # Validate minimum required columns
    required = {"knowledge_type", "knowledge_id", "knowledge_content"}
    if not required.issubset(set(df.columns)):
        df = pd.DataFrame(_default_records())

    # Ensure optional columns exist
    for col in ("knowledge_sup", _CHAT_LABEL_COL, "is_valid"):
        if col not in df.columns:
            df[col] = ""

    # Cast all to str and fill NaN
    for col in df.columns:
        df[col] = df[col].fillna("").astype(str)

    # Filter valid rows only (is_valid != "0")
    df = df[df["is_valid"] != "0"].copy()

    # Split into separate DataFrames by knowledge_type, mirroring original SQLite table split
    _ORG_DF = df[df["knowledge_type"] == "ORG"].reset_index(drop=True)
    _HY_DF = df[df["knowledge_type"] == "HY"].reset_index(drop=True)
    _KQ_DF = df[df["knowledge_type"] == "KQ"].reset_index(drop=True)


def _get_df_for_type(knowledge_type: str) -> pd.DataFrame:
    """Return the pre-split DataFrame for the given knowledge_type."""
    if _ORG_DF is None:
        _load_and_split()
    mapping = {"ORG": _ORG_DF, "HY": _HY_DF, "KQ": _KQ_DF}
    return mapping.get(knowledge_type, pd.DataFrame())


def _lookup_by_name(query: str, entity_type: str, chat_label: str) -> Tuple[str, str]:
    """Exact-name lookup in the ORG DataFrame.

    Mirrors original get_para_id behavior:
        SELECT knowledge_id, knowledge_content
        FROM index_qa_org_{chat_label}
        WHERE knowledge_content = '{query}'

    Falls back to knowledge_sup (alias column) when primary name does not match.

    Args:
        query: Entity name to search.
        entity_type: Entity type (one of _ORG_ENTITY_TYPES).
        chat_label: Scene label (maps to label_1_id in data file).

    Returns:
        Tuple of (id, name). Both are empty strings when not found.
    """
    df = _get_df_for_type("ORG")
    if df.empty:
        return "", ""

    # Scope to the current chat_label scene (mirrors index_qa_org_{chat_label} table)
    scoped = df[df[_CHAT_LABEL_COL] == chat_label] if chat_label else df

    # Primary: exact match on knowledge_content (mirrors WHERE name='{query}')
    matched = scoped[scoped["knowledge_content"] == query]
    if not matched.empty:
        row = matched.iloc[0]
        return str(row["knowledge_id"]), str(row["knowledge_content"])

    # Secondary: exact match on knowledge_sup (alias, mirrors name_alter column)
    if "knowledge_sup" in scoped.columns:
        for _, row in scoped.iterrows():
            sup_names = [s.strip() for s in str(row["knowledge_sup"]).split(",") if s.strip()]
            if query in sup_names:
                return str(row["knowledge_id"]), str(row["knowledge_content"])

    return "", ""


def _vector_retrieve(
    query: str,
    knowledge_type: str,
    emp_id: str,
    vector_store: Dict,
    embedding_service: Dict,
) -> Tuple[str, str]:
    """Vector retrieval fallback (mirrors original retrieve_org).

    In production, this calls the embedding service to vectorize the query, then
    queries the vector store with filter:
        extra:"knowledge_type\\": \\"{knowledge_type}"
    and returns the top-1 result's (knowledge_id, knowledge_content).

    Currently falls back to fuzzy DataFrame match for mock/development use.

    Args:
        query: Entity name to search.
        knowledge_type: Vector filter type (ORG / HY / KQ).
        emp_id: Employee ID for embedding service auth.
        vector_store: Vector store connection config.
        embedding_service: Embedding service connection config.

    Returns:
        Tuple of (id, name).
    """
    # TODO: replace with real vector retrieval:
    #   1. Call embedding_service to vectorize query
    #   2. Search vector_store with filter extra:"knowledge_type\": \"{knowledge_type}"
    #   3. Return top-1 result's (knowledge_id, knowledge_content)
    return _fuzzy_fallback(query, knowledge_type)


def _fuzzy_fallback(query: str, knowledge_type: str) -> Tuple[str, str]:
    """Mock fallback: fuzzy name match within the knowledge_type DataFrame.

    Args:
        query: Entity name.
        knowledge_type: ORG / HY / KQ.

    Returns:
        Tuple of (id, name), or ("", query) when nothing matches.
    """
    df = _get_df_for_type(knowledge_type)
    if df.empty:
        return "", query

    query_norm = query.strip()
    for _, row in df.iterrows():
        name = str(row["knowledge_content"]).strip()
        sup = str(row.get("knowledge_sup", "")).strip()
        # Exact match
        if query_norm == name:
            return str(row["knowledge_id"]), name
        # Alias exact match
        if sup:
            sup_names = [s.strip() for s in sup.split(",") if s.strip()]
            if query_norm in sup_names:
                return str(row["knowledge_id"]), name
        # Substring fuzzy match
        if query_norm in name or name in query_norm:
            return str(row["knowledge_id"]), name
    return "", query


def normalize_entities(
    entities: str,
    entity_type: str,
    chat_label: str,
    emp_id: str = "",
    vector_store: Optional[Dict] = None,
    embedding_service: Optional[Dict] = None,
) -> List[Dict[str, str]]:
    """Normalize entity names to system IDs following get_para_id + retrieve_org pattern.

    Data is loaded from the standard knowledge Excel format (same columns as the original
    向量数据库加载内容.xlsx) and split in-memory by knowledge_type, mirroring the original
    project's SQLite table split (index_qa_org_{chat_label}, index_qa_knowledge, etc.).

    Processing strategy:
    - ORG entities (branch/org/area/province/bank):
        Step 1: Exact knowledge_content match in ORG DataFrame, scoped by chat_label
                (mirrors get_para_id on index_qa_org_{chat_label})
        Step 2: knowledge_sup (alias) match in same scope
        Step 3: Vector retrieval fallback (mirrors retrieve_org with ORG filter)
    - HY (industry) / KQ (customer_group):
        Step 1: Vector retrieval directly (mirrors hy_stand / cust_scale_stand,
                which skip SQLite and go straight to retrieve_org)

    Args:
        entities: Comma-separated entity names.
        entity_type: Entity type enum value.
        chat_label: Scene label (maps to label_1_id in the data file).
        emp_id: Employee ID for embedding service auth.
        vector_store: Vector store connection config.
        embedding_service: Embedding service connection config.

    Returns:
        List of dicts with "name" and "id" keys.
    """
    names = [item.strip() for item in (entities or "").split(",") if item.strip()]
    if not names:
        return []

    knowledge_type = ENTITY_KNOWLEDGE_TYPE_MAP.get(entity_type, "ORG")
    vs = vector_store or {}
    es = embedding_service or {}
    result: List[Dict[str, str]] = []

    for name in names:
        entity_id = ""
        normalized_name = name

        if entity_type in _ORG_ENTITY_TYPES:
            # Step 1 & 2: exact DataFrame lookup (mirrors get_para_id)
            entity_id, normalized_name = _lookup_by_name(name, entity_type, chat_label)

        if not entity_id:
            # Step 3: vector retrieval fallback (mirrors retrieve_org)
            entity_id, normalized_name = _vector_retrieve(name, knowledge_type, emp_id, vs, es)

        result.append({"name": normalized_name, "id": entity_id})

    return result
