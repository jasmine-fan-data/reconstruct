# -*- coding: utf-8 -*-
"""
五个场景对应两类底层接口：
  - api_send_esf：cwfx_index, cwfxkq_index, tj_ty_index, jg_index
  - api_send_ggxx：ncma_index（7 个子函数）
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from typing import Any, Callable
from Hybase_retrieve_func import retrieve_org, retrieve_level_with_id, retrieve_down_org_with_name
from log import logger

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

_ENTITY_TYPES = {
    "hy": ("hy_id", "hy_name"),
    "org": ("org_id", "org_name"),
    "branch": ("branch_id", "branch_name"),
    "cust_scale": ("cust_scale", "cust_scale_name"),
    "area": ("area_id", "area_name"),
    "province": ("province_id", "province_name"),
}

# 场景名
SCENE_CWFX = "cwfx_index"
SCENE_CWFXKQ = "cwfxkq_index"
SCENE_TJ_TY = "tj_ty_index"
SCENE_JG = "jg_index"
SCENE_NCMA = "ncma_index"
SCENE_RTBN = "rtbn_index"

# cwfx_index 固定参数
CWFX_MDI_ID = "COCAZ00010013BA1001M"
CWFX_SELECT_WD = "idx_name,idx_cd,idy_name,idx_dt"
CWFX_PT_DT = "2025-07-30"  # pt_dt = '2025-07-30'
CWFX_VALID_YEAR_COUNT = 6  # 行业数据集只包含最近6个年末日期

# cwfxkq_index 固定参数
CWFXKQ_MDI_ID = "COCAZ00010856BA1001D"
CWFXKQ_SELECT_WD = "index_name,index_id,indus_type_name,cust_scale_name,index_dt"
CWFXKQ_PT_DT = "2025-07-31"  # pt_dt = '2025-07-31'
CWFXKQ_VALID_YEAR_COUNT = 4  # 行业数据集只包含最近4个年末日期

# tj_ty_index 客户系列指标 mdiId 前缀
TJ_TY_CUSTOMER_PREFIXES = (
    "CODEP00010027",
    "CODEP00010028",
    "CODEP00010029",
    "CODEP00010030",
)
TJ_TY_FULL_BANK_KEYWORD = "全行"
TJ_TY_VALID_BANKS = ("浦发银行", "招商银行", "兴业银行", "中信银行", "光大银行")
TJ_TY_VALID_AREAS = ("长三角地区", "东北地区", "环渤海地区", "西部地区", "中部地区", "珠三角及海西地区", "非沪长三角地区")

# tj_ty_index 数据窗口（月末粒度）：约 [今月-OLDEST_MONTHS, 今月-NEWEST_MONTHS]
# 服务端无数据时按月（不良贷款类按季度）滑动重试至多 3 次，客户端先把日期对齐到该窗口内最近的月末，可避免触发重试。
TJ_TY_OLDEST_MONTHS = 24
TJ_TY_NEWEST_MONTHS = 4

# tj_ty_index 自动追加 BRANCH LIKE '%合计%' 的省份
TJ_TY_PROVINCES_WITH_BRANCH_HEZHI = (
    "广东省",
    "江苏省",
    "辽宁省",
    "福建省",
    "山东省",
    "浙江省",
)

# jg_index 固定参数
JG_SELECT_WD = "DATA_DT, ORG_NM"
JG_DEFAULT_ORG = "浦发境内"  # 用户问"全行"时的机构名

# jg_index 数据窗口（月末粒度）：[JG_OLDEST_DATE, 不晚于今日的最近月末]
# 服务端无数据时按月（或按季度）滑动重试至多 3 次，客户端先把日期对齐到窗口内最近的月末，可避免触发重试。
JG_OLDEST_DATE = "2024-04-30"

# ncma_index 默认机构
NCMA_DEFAULT_ORG = "浦发银行"
NCMA_FUNCTIONS = (
    "get_index",
    "get_branch",
    "get_sum_index",
    "get_top_branch",
    "get_orgsub_index",
    "get_branch_rank",
    "get_rate_increase_rank",
)

# rtbn_index 默认机构
RTBN_DEFAULT_ORG = "浦发银行"

# 转义规则
_ESCAPE_TOKENS = (("<=", "&lt;="), (">=", "&gt;="), ("<", "&lt;"), (">", "&gt;"))


# ---------------------------------------------------------------------------
# 通用工具
# ---------------------------------------------------------------------------

def _parse_list_or_str(value: Any) -> list[str]:
    """字符串/列表 -> 去空白的字符串列表，支持逗号分隔。"""
    if not value:
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str):
        return [x.strip() for x in value.split(",") if x.strip()]
    return []


def _parse_arguments(param: dict) -> dict:
    """解析 arguments，兼容 JSON 字符串和字典。"""
    raw = param.get("arguments") or param.get("parameters") or {}
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            logger.warning(f"arguments JSON 解析失败: {raw[:100]}")
            return {}
    return raw if isinstance(raw, dict) else {}


def _yyyymmdd_to_dashed(date_str: str) -> str:
    """YYYYMMDD -> YYYY-MM-DD；已是带横线则原样返回。"""
    if not date_str:
        return ""
    s = date_str.strip()
    if "-" in s:
        return s
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s


def _split_dates_dashed(value: Any) -> list[str]:
    """LLM 输入（YYYYMMDD 多日期逗号分隔） -> dashed 日期列表。"""
    return [_yyyymmdd_to_dashed(p) for p in _parse_list_or_str(value)]


def _escape_value_filter(filter_str: str) -> str:
    """对未转义的 <, >, <=, >= 进行 HTML 转义。"""
    if not filter_str:
        return ""
    s = filter_str
    if "&lt;" in s or "&gt;" in s:
        return s
    for token, escaped in _ESCAPE_TOKENS:
        s = s.replace(token, escaped)
    return s


def _quote_in(values: list[str]) -> str:
    """生成单引号 IN 子句的值部分：('A', 'B')。"""
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def _date_in(values: list[str]) -> str:
    """生成 date 前缀 IN 子句的值部分：(date'A') 或 (date '...', date '...')。"""
    if len(values) == 1:
        return f"(date'{values[0]}')"
    return "(" + ", ".join(f"date '{v}'" for v in values) + ")"


def _generate_serial_no() -> str:
    """流水号：YYYYMMDD + HHMMSS + 毫秒(3位) + 随机(2位)。"""
    now = datetime.now()
    ms = now.microsecond // 1000
    return f"{now:%Y%m%d%H%M%S}{ms:03d}{random.randint(0, 99):02d}"


def _select_dl(count: int) -> str:
    """selectDL 为 '000,' 重复 count 次"""
    return "000," * max(count, 1)


# ---------------------------------------------------------------------------
# ESF 公共结构
# ---------------------------------------------------------------------------

def _esf_payload(
    *,
    mdi_id: str,
    select_wd: str,
    select_dl: str,
    where_param: str,
    order_by: str,
    limit: str,
) -> dict:
    return {
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": select_dl,
        "whereParam": where_param,
        "orderBy": order_by or "",
        "limit": limit or "",
        "serialNo": _generate_serial_no(),
    }


def _format_order_by(prefix: str, order: str) -> str:
    o = (order or "").strip().lower()
    if not o or not prefix:
        return ""
    return f"{prefix} {o}"


def _cwfx_year_end_dates(
    year_count: int = CWFX_VALID_YEAR_COUNT,
    today: datetime | None = None,
) -> list[str]:
    """当前年往前推 year_count 年的 12-31，按时间升序返回。"""
    today = today or datetime.now()
    cy = today.year
    return [f"{y}-12-31" for y in range(cy - year_count, cy)]


def _apply_cwfx_date_rule(
    dates: list[str],
    year_count: int = CWFX_VALID_YEAR_COUNT,
) -> list[str]:
    """日期规则：
    - 空输入 → 返回全部合法年末日期
    - 超过最近年末（last_year） → 改为最近年末
    - 早于最老年末（last_nyear） → 改为最老年末
    - 范围内但非合法年末日期 → snap 到最近的合法年末（距离相等时取较新一个），
      避免触发接口层的自动修正重试
    - 非法日期字符串（如 2023-09-31、2023-13-01）→ 跳过
    去重后保持原顺序；若全部输入非法则退回全部合法年末日期。
    """
    valid = _cwfx_year_end_dates(year_count)
    if not dates:
        return valid
    last_year, last_nyear = valid[-1], valid[0]
    valid_set = set(valid)
    valid_dts = [(v, datetime.strptime(v, "%Y-%m-%d")) for v in valid]
    out: list[str] = []
    seen: set[str] = set()
    for d in dates:
        if d > last_year:
            d = last_year
        elif d < last_nyear:
            d = last_nyear
        elif d not in valid_set:
            try:
                d_dt = datetime.strptime(d, "%Y-%m-%d")
            except ValueError:
                logger.warning(f"_apply_cwfx_date_rule 跳过非法日期: {d}")
                continue
            d = min(
                reversed(valid_dts),
                key=lambda pair: abs((pair[1] - d_dt).days),
            )[0]
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out or valid


def _month_end(year: int, month: int) -> datetime:
    if month == 12:
        return datetime(year, 12, 31)
    return datetime(year, month + 1, 1) - timedelta(days=1)


def _shift_month_end(today: datetime, months_back: int) -> datetime:
    """today 所在月往前推 months_back 个月，返回该月月末。"""
    y, m = today.year, today.month - months_back
    while m <= 0:
        m += 12
        y -= 1
    return _month_end(y, m)


def _tj_ty_month_end_dates(
    today: datetime | None = None,
    oldest_months: int = TJ_TY_OLDEST_MONTHS,
    newest_months: int = TJ_TY_NEWEST_MONTHS,
) -> list[str]:
    """tj_ty 可用月末日期（升序）：约 [今月-oldest_months, 今月-newest_months]。"""
    today = today or datetime.now()
    upper = _shift_month_end(today, newest_months)
    lower = _shift_month_end(today, oldest_months)
    out: list[str] = []
    y, m = lower.year, lower.month
    while datetime(y, m, 1) <= datetime(upper.year, upper.month, 1):
        out.append(_month_end(y, m).strftime("%Y-%m-%d"))
        m += 1
        if m > 12:
            m = 1
            y += 1
    return out


def _apply_tj_ty_date_rule(dates: list[str]) -> list[str]:
    """tj_ty 日期规则：
    - 空输入 → 原样返回（由调用方决定是否加默认）
    - 超过窗口上界 → snap 到最新月末
    - 早于窗口下界 → snap 到最老月末
    - 范围内非月末 → snap 到最近月末（距离相等时取较新一个）
    去重保序。
    """
    valid = _tj_ty_month_end_dates()
    if not dates or not valid:
        return list(dates)
    last, first = valid[-1], valid[0]
    valid_set = set(valid)
    valid_dts = [(v, datetime.strptime(v, "%Y-%m-%d")) for v in valid]
    out: list[str] = []
    seen: set[str] = set()
    for d in dates:
        if d > last:
            d = last
        elif d < first:
            d = first
        elif d not in valid_set:
            d_dt = datetime.strptime(d, "%Y-%m-%d")
            d = min(
                reversed(valid_dts),
                key=lambda pair: abs((pair[1] - d_dt).days),
            )[0]
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def _jg_month_end_dates(
    today: datetime | None = None,
    oldest_date: str = JG_OLDEST_DATE,
) -> list[str]:
    """jg 可用月末日期（升序）：[oldest_date, 不晚于 today 的最近月末]。"""
    today = today or datetime.now()
    lower = datetime.strptime(oldest_date, "%Y-%m-%d")
    upper = _month_end(today.year, today.month)
    if upper > today:
        upper = _shift_month_end(today, 1)
    out: list[str] = []
    y, m = lower.year, lower.month
    while datetime(y, m, 1) <= datetime(upper.year, upper.month, 1):
        out.append(_month_end(y, m).strftime("%Y-%m-%d"))
        m += 1
        if m > 12:
            m = 1
            y += 1
    return out


def _apply_jg_date_rule(dates: list[str]) -> list[str]:
    """jg 日期规则：
    - 空输入 → 原样返回（由调用方决定是否加默认）
    - 早于 2024-04-30 → snap 到最老月末
    - 晚于最新可用月末（不超过当前日期）→ snap 到最新月末
    - 范围内非月末 → snap 到最近月末（距离相等时取较新一个）
    去重保序。
    """
    valid = _jg_month_end_dates()
    if not dates or not valid:
        return list(dates)
    last, first = valid[-1], valid[0]
    valid_set = set(valid)
    valid_dts = [(v, datetime.strptime(v, "%Y-%m-%d")) for v in valid]
    out: list[str] = []
    seen: set[str] = set()
    for d in dates:
        if d > last:
            d = last
        elif d < first:
            d = first
        elif d not in valid_set:
            d_dt = datetime.strptime(d, "%Y-%m-%d")
            d = min(
                reversed(valid_dts),
                key=lambda pair: abs((pair[1] - d_dt).days),
            )[0]
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def _collect_named_ids(
    arg_key: str,
    entity_bucket: str,
    expr: str,
    arguments: dict,
    entities: dict,
    emp_id: str,
    vector_store: dict | None,
    embedding_service: dict | None,
    index_config: list | None,
) -> list[str]:
    """解析 arguments[arg_key] → 调 retrieve_org → 写 entities[entity_bucket]，返回去重前的 id 列表。"""
    ids: list[str] = []
    names: list[str] = []
    for name in _parse_list_or_str(arguments.get(arg_key)):
        rnames, rids = retrieve_org(
            emp_id, name, expr, vector_store, embedding_service, index_config,
        )
        for rid, rname in zip(rids, rnames):
            if not rid:
                continue
            ids.append(rid)
            names.append(rname)
            entities[entity_bucket][rid] = rname
    if names:
        arguments[arg_key] = ",".join(names)
    return ids


# ---------------------------------------------------------------------------
# 场景一：cwfx_index（财务分析行业指标）
# ---------------------------------------------------------------------------

def _build_cwfx(
    arguments: dict,
    entities: dict,
    id_maps: list[dict],
    emp_id: str,
    vector_store: dict | None,
    embedding_service: dict | None,
    index_config: list | None,
) -> list[dict]:
    # conds = [f"pt_dt = '{str(date.today() - timedelta(days=2))}'"] # prod
    conds = [f"pt_dt = '{CWFX_PT_DT}'"] # uat

    # 日期校正（边界裁剪 + 空输入填充全部6个年末日期）
    dates = _apply_cwfx_date_rule(_split_dates_dashed(arguments.get("statis_dt")), CWFX_VALID_YEAR_COUNT)
    conds.append(f"idx_dt in {_quote_in(dates)}")

    extra = (
        f'extra:("\\"knowledge_type\\": \\"HY\\"" '
        f'AND "\\"label_1_id\\": \\"{SCENE_CWFX}\\"")'
    )
    hy_ids = _collect_named_ids(
        "hy_name", "hy", extra, arguments, entities,
        emp_id, vector_store, embedding_service, index_config,
    )
    if hy_ids:
        conds.append(f"idy_cd in {_quote_in(hy_ids)}")
    
    kpi_ids = [item.get("kpi_id", "") for item in id_maps if item.get("kpi_id")]
    if kpi_ids:
        conds.append(f"idx_cd in {_quote_in(kpi_ids)}")

    idx_val = (arguments.get("idx_val") or "").strip() if isinstance(arguments.get("idx_val"), str) else ""
    if idx_val:
        conds.append(f"idx_val {_escape_value_filter(idx_val)}")

    return [_esf_payload(
        mdi_id=CWFX_MDI_ID,
        select_wd=CWFX_SELECT_WD,
        select_dl="000",
        where_param=" and ".join(conds),
        order_by=_format_order_by(CWFX_MDI_ID, arguments.get("orderBy", "")),
        limit=str(arguments.get("limit") or ""),
    )]


# ---------------------------------------------------------------------------
# 场景二：cwfxkq_index（财务分析客群指标）
# ---------------------------------------------------------------------------

def _build_cwfxkq(
    arguments: dict,
    entities: dict,
    id_maps: list[dict],
    emp_id: str,
    vector_store: dict | None,
    embedding_service: dict | None,
    index_config: list | None,
) -> list[dict]:
    # conds = [f"pt_dt = '{str(date.today() - timedelta(days=2))}'"] # prod
    conds = [f"pt_dt = '{CWFXKQ_PT_DT}'"] # uat

    # 日期校正（边界裁剪 + 空输入填充全部4个年末日期）
    dates = _apply_cwfx_date_rule(_split_dates_dashed(arguments.get("statis_dt")), CWFXKQ_VALID_YEAR_COUNT)
    conds.append(f"idx_dt in {_quote_in(dates)}")

    extra1 = (
        f'extra:("\\"knowledge_type\\": \\"HY\\"" '
        f'AND "\\"label_1_id\\": \\"{SCENE_CWFXKQ}\\"")'
    )
    hy_ids = _collect_named_ids(
        "hy_name", "hy", extra1, arguments, entities,
        emp_id, vector_store, embedding_service, index_config,
    )
    if hy_ids:
        conds.append(f"indus_type in {_quote_in(hy_ids)}")

    kpi_ids = [item.get("kpi_id", "") for item in id_maps if item.get("kpi_id")]
    if kpi_ids:
        conds.append(f"index_id in {_quote_in(kpi_ids)}")

    extra2 = (
        f'extra:("\\"knowledge_type\\": \\"KQ\\"" '
        f'AND "\\"label_1_id\\": \\"{SCENE_CWFXKQ}\\"")'
    )
    cust_ids = _collect_named_ids(
        "cust_scale_name", "cust_scale", extra2, arguments, entities,
        emp_id, vector_store, embedding_service, index_config,
    )
    if cust_ids:
        conds.append(f"cust_scale in {_quote_in(cust_ids)}")

    idx_val = (arguments.get("index_value_n") or "").strip() if isinstance(arguments.get("index_value_n"), str) else ""
    if idx_val:
        conds.append(f"index_value_n {_escape_value_filter(idx_val)}")

    return [_esf_payload(
        mdi_id=CWFXKQ_MDI_ID,
        select_wd=CWFXKQ_SELECT_WD,
        select_dl="000",
        where_param=" and ".join(conds),
        order_by=_format_order_by(CWFXKQ_MDI_ID, arguments.get("orderBy", "")),
        limit=str(arguments.get("limit") or ""),
    )]


# ---------------------------------------------------------------------------
# 场景三：tj_ty_index（统计同业指标）
# ---------------------------------------------------------------------------

def _classify_tj_ty(kpi_id: str, kpi_name: str) -> str:
    """指标类别：customer / all_bank / peer。"""
    if any(kpi_id.startswith(p) for p in TJ_TY_CUSTOMER_PREFIXES):
        return "customer"
    if TJ_TY_FULL_BANK_KEYWORD in (kpi_name or ""):
        return "all_bank"
    return "peer"


def _tj_ty_meta(category: str) -> tuple[str, str]:
    """返回 (date_field, select_wd)。"""
    if category == "customer":
        return "DATA_DT", "DATA_DT, ORG, AREA, PROVINCE, BRANCH"
    if category == "all_bank":
        return "DATA_DT", "DATA_DT, ORG"
    return "DATE_DT", "DATE_DT, ORG, AREA, PROVINCE, BRANCH"


def _build_tj_ty_where(category: str, dates: list[str], arguments: dict) -> str:
    date_field, _ = _tj_ty_meta(category)
    conds: list[str] = []

    if dates:
        conds.append(f"{date_field} IN {_date_in(dates)}")

    org_names = _parse_list_or_str(arguments.get("org_name"))
    org_valid = [o for o in org_names if o in TJ_TY_VALID_BANKS]
    if org_valid:
        conds.append(f"ORG IN {_quote_in(org_valid)}")

    # 全行类指标不适用区域/省份/分行过滤
    if category != "all_bank":
        area_names = _parse_list_or_str(arguments.get("area_name"))
        area_valid = [a for a in area_names if a in TJ_TY_VALID_AREAS]
        if area_valid:
            conds.append(f"AREA IN {_quote_in(area_valid)} AND PROVINCE LIKE '%合计%'")

        province_names = _parse_list_or_str(arguments.get("province_name"))
        if province_names:
            piece = f"PROVINCE IN {_quote_in(province_names)}"
            if any(p in TJ_TY_PROVINCES_WITH_BRANCH_HEZHI for p in province_names):
                piece += " AND BRANCH LIKE '%合计%'"
            conds.append(piece)

        branch_names = _parse_list_or_str(arguments.get("branch_name"))
        if branch_names:
            conds.append(f"BRANCH IN {_quote_in(branch_names)}")

    return " AND ".join(conds)


def _build_tj_ty(
    arguments: dict,
    entities: dict,
    id_maps: list[dict],
    emp_id: str,
    vector_store: dict | None,
    embedding_service: dict | None,
    index_config: list | None,
) -> list[dict]:
    for ent in ("org", "area", "province", "branch"):
        _, name_field = _ENTITY_TYPES[ent]
        extra = (
            f'extra:("\\"knowledge_type\\": \\"{ent.upper()}\\"" '
            f'AND "\\"label_1_id\\": \\"{SCENE_TJ_TY}\\"")'
        )
        _collect_named_ids(
            name_field, ent, extra, arguments, entities,
            emp_id, vector_store, embedding_service, index_config,
        )

    kpi_ids = [item.get("kpi_id", "") for item in id_maps if item.get("kpi_id")]
    kpi_names = [item.get("kpi_name", "") for item in id_maps if item.get("kpi_name")]
    if len(kpi_names) < len(kpi_ids):
        kpi_names = kpi_names + [""] * (len(kpi_ids) - len(kpi_names))
    # 按指标类别分组
    groups: dict[str, list[str]] = {"customer": [], "all_bank": [], "peer": []}
    for kid, kname in zip(kpi_ids, kpi_names):
        groups[_classify_tj_ty(kid, kname)].append(kid)

    dates = _apply_tj_ty_date_rule(_split_dates_dashed(arguments.get("statis_dt")))
    order_input = arguments.get("orderBy", "")
    limit = str(arguments.get("limit") or "")

    requests: list[dict] = []
    for category, mdis in groups.items():
        if not mdis:
            continue
        _, select_wd = _tj_ty_meta(category)
        mdi_id_str = ",".join(mdis)
        requests.append(_esf_payload(
            mdi_id=mdi_id_str,
            select_wd=select_wd,
            select_dl=_select_dl(len(mdis)),
            where_param=_build_tj_ty_where(category, dates, arguments),
            order_by=_format_order_by(mdi_id_str, order_input),
            limit=limit,
        ))
    return requests


# ---------------------------------------------------------------------------
# 场景四：jg_index（机构指标）
# ---------------------------------------------------------------------------

def _build_jg(    
    arguments: dict,
    entities: dict,
    id_maps: list[dict],
    emp_id: str,
    vector_store: dict | None,
    embedding_service: dict | None,
    index_config: list | None,
) -> list[dict]:
    branch_names = _parse_list_or_str(arguments.get("branch_name"))
    if not branch_names:
        #  未指定分行默认 ('浦发境内') 代表全行
        arguments["branch_name"] = JG_DEFAULT_ORG
    else:
        extra = (
            f'extra:("\\"knowledge_type\\": \\"ORG\\"" '
            f'AND "\\"label_1_id\\": \\"{SCENE_JG}\\"")'
        )
        _collect_named_ids(
            "branch_name", "branch", extra, arguments, entities,
            emp_id, vector_store, embedding_service, index_config,
        )

    dates = _apply_jg_date_rule(_split_dates_dashed(arguments.get("statis_dt")))

    conds: list[str] = []
    if dates:
        conds.append(f"DATA_DT IN {_date_in(dates)}")
    conds.append(f"ORG_NM IN {_quote_in(arguments.get('branch_name'))}")

    kpi_ids = [item.get("kpi_id", "") for item in id_maps if item.get("kpi_id")]
    mdi_id_str = ",".join(kpi_ids)
    return [_esf_payload(
        mdi_id=mdi_id_str,
        select_wd=JG_SELECT_WD,
        select_dl=_select_dl(len(kpi_ids)),
        where_param=" AND ".join(conds),
        order_by=_format_order_by(mdi_id_str, arguments.get("orderBy", "")),
        limit=str(arguments.get("limit") or ""),
    )]


# ---------------------------------------------------------------------------
# 场景五：ncma_index（管理会计指标，api_send_ggxx）
# ---------------------------------------------------------------------------

def _ncma_dates(arguments: dict) -> str:
    """ncma 日期保持 YYYYMMDD 格式逗号分隔。"""
    return ",".join(_parse_list_or_str(arguments.get("statis_dt")))


_NCMA_LEVEL_SHIFT = {("1",): "2", ("2",): "3", ("3",): "4"}


def _build_ncma(
    function_name: str,
    arguments: dict,
    entities: dict,
    id_maps: list[dict],
    emp_id: str,
    vector_store: dict | None,
    embedding_service: dict | None,
    index_config: list | None,
) -> list[dict]:
    """ncma_index 7 子函数 -> ggxx 请求参数字典。返回单元素列表。"""
    fname = function_name.strip()
    kpi_id_str = ",".join(item.get("kpi_id", "") for item in id_maps if item.get("kpi_id"))

    payload: dict[str, Any] = {
        "function": function_name,
        "emp_id": emp_id,
        "statis_dt": _ncma_dates(arguments),
        "kpi_id": kpi_id_str,
    }

    extra = (
        f'extra:("\\"knowledge_type\\": \\"ORG\\"" '
        f'AND "\\"label_1_id\\": \\"{SCENE_NCMA}\\"")'
    )

    def resolve_ids(arg_key: str) -> list[str]:
        ids: list[str] = []
        for name in _parse_list_or_str(arguments.get(arg_key)):
            _, rids = retrieve_org(
                emp_id, name, extra, vector_store, embedding_service, index_config,
            )
            ids.extend(rids)
        return ids

    def shifted_levels(ids: list[str]) -> list[str]:
        levels: list[str] = []
        for oid in ids:
            _, org_lev = retrieve_level_with_id(emp_id, vector_store, index_config, oid)
            levels.append(_NCMA_LEVEL_SHIFT.get(tuple(org_lev or ()), "2"))
        return levels

    if fname in ("get_index", "get_sum_index"):
        org_ids = _collect_named_ids(
            "org_name", "org", extra, arguments, entities,
            emp_id, vector_store, embedding_service, index_config,
        )
        if not org_ids and fname == "get_index":
            default_id = "00000001"
            entities["org"][default_id] = NCMA_DEFAULT_ORG
            org_ids = [default_id]
        payload["org_id"] = ",".join(org_ids)

    elif fname == "get_branch":
        raw = arguments.get("range_value") or arguments.get("condition") or ""
        parts = [p.strip() for p in str(raw).split(",") if p.strip()]
        payload["range_value"] = ",".join(_escape_value_filter(p) for p in parts)
        payload["org_lev_cd"] = ",".join(shifted_levels(resolve_ids("lev2_org_name")))

    elif fname == "get_top_branch":
        lev2_ids = resolve_ids("lev2_org_name")
        payload["lev2_org_id"] = ",".join(lev2_ids)
        payload["org_lev_cd"] = ",".join(shifted_levels(lev2_ids))
        payload["desc_no"] = str(arguments.get("desc_no") or "3")

    elif fname == "get_orgsub_index":
        org_sub_ids: list[str] = []
        for entry in arguments.get("orgsub") or []:
            for parent_name, include_self in (entry or {}).items():
                parent_names, parent_ids = retrieve_org(
                    emp_id, parent_name, extra, vector_store, embedding_service, index_config,
                )
                if include_self == "0":
                    for pid, pname in zip(parent_ids, parent_names):
                        if pid:
                            entities["org"][pid] = pname
                            org_sub_ids.append(pid)
                for pname in parent_names:
                    sub_ids, sub_names = retrieve_down_org_with_name(
                        emp_id, vector_store, index_config, pname,
                    )
                    for sid, sname in zip(sub_ids, sub_names):
                        if sid:
                            entities["org"][sid] = sname
                            org_sub_ids.append(sid)
        payload["org_id"] = ",".join(org_sub_ids)

    elif fname == "get_branch_rank":
        lev2_ids = resolve_ids("lev2_org_name")
        payload["lev2_org_id"] = ",".join(lev2_ids)
        payload["org_lev_cd"] = ",".join(shifted_levels(lev2_ids))
        payload["lev3_org_id"] = ",".join(resolve_ids("lev3_org_name"))

    elif fname == "get_rate_increase_rank":
        lev2_ids = resolve_ids("lev2_org_name")
        payload["lev2_org_id"] = ",".join(lev2_ids)
        payload["org_lev_cd"] = ",".join(shifted_levels(lev2_ids))
        payload["desc_no"] = str(arguments.get("desc_no") or "3")

    else:
        logger.warning(f"未识别的 ncma 子函数: {fname}")
        return []

    return [payload]


# ---------------------------------------------------------------------------
# 场景六：rtbn_index
# ---------------------------------------------------------------------------

def _normalize_dt_for_time10min(value: Any) -> str:
    """规整 statis_dt 为 'YYYY-MM-DD HH:MM:SS' 格式以适配 time_10min。

    支持的输入形式：
    - None / 空 -> 当前时间
    - 列表 -> 取首个元素
    - YYYYMMDD / YYYY-MM-DD -> 该日期 + 当前时分秒
    - YYYYMMDDHHMMSS / YYYY-MM-DD HH:MM:SS -> 整体格式化
    - 其他无法识别 -> 当前时间
    """
    if isinstance(value, list):
        value = value[0] if value else ""
    s = value.strip() if isinstance(value, str) else ""
    now = datetime.now()
    if not s:
        return now.strftime("%Y-%m-%d %H:%M:%S")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y%m%d%H%M%S"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    date_part = s.split(" ")[0]
    dashed = _yyyymmdd_to_dashed(date_part)
    try:
        d = datetime.strptime(dashed, "%Y-%m-%d")
        return f"{d:%Y-%m-%d} {now:%H:%M:%S}"
    except ValueError:
        logger.warning(f"statis_dt 格式无法识别，使用当前时间: {s}")
        return now.strftime("%Y-%m-%d %H:%M:%S")


def time_10min(Year_Month_Day: str, Back_10Min: int, Get_Type: str):
    """
    1、经营晨报此函数的功能：经营晨报如果时间是当天，需要把时间改为前一天。例如如果当天是“20260304 00：00：00”则把时间改为“20260303 00：00：00”

    2、经营时讯此函数的功能：
    对时间进行特殊处理
   （1）如用户提问没有具体时间，即返回当前时点整10分的最新数据（10分钟已更新，如当前的10分钟未查到，则往前推10分钟）；
   （2）如用户提问问具体某一日数据，则返回后一天0点数据，如2025年12月15日指标数据，则返回2025年12月15日0点数据。
    参数：
        Year_Month_Day：日期字符串,格式要求为"YYYY-MM-DD"
        Back_10Min:向前提前的分钟数。参数值为0-不提前，10-提前10分钟，20-提前20分钟
    返回：
        str：符合要求的时间字符串，格式要求是"YYYY-MM-DD"
    """
    logger.info(f'调用每取时间10分的上一个的整数Year_Month_Day:{Year_Month_Day}+{type(Year_Month_Day)}')
    # 参数校验：确保非空/非NULL
    if not Year_Month_Day or Year_Month_Day.strip() == "":
        logger.info(f'日期Year_Month_Day传入为空:{Year_Month_Day}')
        return
    # 解析传入的日期字符串（确保格式正确）
    try:
        input_date = datetime.strptime(Year_Month_Day.strip(), '%Y-%m-%d %H:%M:%S').date()

    except ValueError:
        logger.info(f'日期Year_Month_Day传入格式错误，需要为“YYYY-MM-DD HH:MM:SS”,现在输入的格式为{Year_Month_Day}')
        return
    # 获取服务器当前日期（本地系统日期）

    server_date = datetime.now().date()

    # 规则判断与处理
    if input_date != server_date:
        # 规则1：日期不同，返回传入日期后一天的00：00：00（如用户提问问具体某一日数据，则返回后一天0点数据，如2025年12月15日指标数据，则返回2025年12月15日0点数据。）
        # next_day = input_date + timedelta(days=1)
        # logger.info(f'next_day的值为{next_day}')
        return f"{input_date.strftime('%Y-%m-%d')} 00:00:00"
    else:
        if Get_Type == 'morning':
            # 经营晨报如果时间是当天，需要把时间改为前一天。例如如果当天是“20260304 00：00：00”则把时间改为“20260303 00：00：00”
            now = datetime.now()
            # 计算分钟数除以10的商，得到整10分钟的基数（例如17分--1；7分--0），后续根据函数传入的偏移量Back_10Min调节。
            target_time = (now - timedelta(days=1)).date()
            logger.info(f'target_time的值为{target_time}')
            return target_time.strftime('%Y-%m-%d %H:%M:%S')
        else:
            # 规则2：日期相同，计算当前时间的整10分钟（不足提取前一个）
            now = datetime.now()
            # 计算分钟数除以10的商，得到整10分钟的基数（例如17分--1；7分--0），后续根据函数传入的偏移量Back_10Min调节。
            ten_minute_base = (now.minute // 10) * 10 - Back_10Min
            # 构造目标时间（小时不变，分钟为整10分，秒，微妙置为0）
            target_time = now.replace(minute=ten_minute_base, second=0, microsecond=0)

            logger.info(f'target_time的值为{target_time}')
            return target_time.strftime('%Y-%m-%d %H:%M:%S')


def _build_rtbn(
    function_name: str,
    arguments: dict,
    entities: dict,
    id_maps: list[dict],
    emp_id: str,
    vector_store: dict | None,
    embedding_service: dict | None,
    index_config: list | None,
) -> list[dict]:
    fname = function_name.strip()
    kpi_id_str = ",".join(item.get("kpi_id", "") for item in id_maps if item.get("kpi_id"))
    if not kpi_id_str:
        return []
    payload: dict[str, Any] = {
        "kpi_dimension": "kpi_value,kpi_diff_d,kpi_diff_m,kpi_diff_y",
        "kpi_id": kpi_id_str,
        "user_id": emp_id,
    }

    extra = (
        f'extra:("\\"knowledge_type\\": \\"ORG\\"" '
        f'AND "\\"label_1_id\\": \\"{SCENE_RTBN}\\"")'
    )

    if "org_name" in arguments:
        org_ids = _collect_named_ids(
            "org_name", "org", extra, arguments, entities,
            emp_id, vector_store, embedding_service, index_config,
        )
        if not org_ids:
            default_id = "9900"
            entities["org"][default_id] = RTBN_DEFAULT_ORG
            org_ids = [default_id]
        payload["org_id"] = ",".join(org_ids)
    if "orgsub" in arguments:
        org_sub_ids: list[str] = []
        for entry in arguments.get("orgsub") or []:
            for parent_name, include_self in (entry or {}).items():
                parent_names, parent_ids = retrieve_org(
                    emp_id, parent_name, extra, vector_store, embedding_service, index_config,
                )
                if include_self == "0":
                    for pid, pname in zip(parent_ids, parent_names):
                        if pid:
                            entities["org"][pid] = pname
                            org_sub_ids.append(pid)
                for pname in parent_names:
                    sub_ids, sub_names = retrieve_down_org_with_name(
                        emp_id, vector_store, index_config, pname,
                    )
                    for sid, sname in zip(sub_ids, sub_names):
                        if sid:
                            entities["org"][sid] = sname
                            org_sub_ids.append(sid)
        payload["org_id"] = ",".join(org_sub_ids)
    if fname == "get_operation_morning":
        payload["type"] = "morning"
        payload["statis_dt"] = time_10min(
            _normalize_dt_for_time10min(arguments.get("statis_dt")), 0, "morning"
        )
    elif fname == "get_operation_news":
        payload["type"] = "news"
        payload["statis_dt"] = time_10min(
            _normalize_dt_for_time10min(arguments.get("statis_dt")), 0, "news"
        )
    else:
        logger.warning(f"未识别的 rtbn 子函数: {fname}")
        return []
    return [payload]

# ---------------------------------------------------------------------------
# 公开接口
# ---------------------------------------------------------------------------

_SCENE_BUILDERS: dict[str, tuple[str, Callable]] = {
    SCENE_CWFX: ("esf", _build_cwfx),
    SCENE_CWFXKQ: ("esf", _build_cwfxkq),
    SCENE_TJ_TY: ("esf", _build_tj_ty),
    SCENE_JG: ("esf", _build_jg),
    SCENE_NCMA: ("ggxx", _build_ncma),
    SCENE_RTBN: ("ggxx", _build_rtbn),
}

# 兼容简化场景名（cwfx, cwfxkq, tj_ty, jg, ncma）
_SCENE_ALIASES = {
    "cwfx": SCENE_CWFX,
    "cwfxkq": SCENE_CWFXKQ,
    "tj_ty": SCENE_TJ_TY,
    "jg": SCENE_JG,
    "ncma": SCENE_NCMA,
    "rtbn": SCENE_RTBN,
}


def normalize_and_build_requests(
    function_params: list[dict[str, Any]],
    mapped_indices: list[dict[str, Any]],
    scene_to_id_map: dict[str, list] | None = None,
    emp_id: str = "",
    vector_store: dict | None = None,
    embedding_service: dict | None = None,
    index_config: list | None = None,   
) -> tuple[list[dict[str, Any]], dict[str, dict[str, str]]]:
    """
    标准化参数并构建 API 请求列表，同时收集实体映射关系。

    参数：
        function_params: 函数参数列表（每项含 function, arguments, scene）
        kpi_name_to_id_map: 指标名称到映射数据的字典（来自 mapped_indices）
        emp_id: 员工 ID，仅 ncma_index 子函数使用

    返回：
        (api_requests, entities)
        - api_requests: list[{function, request_type, api_params, scene}]
        - entities: 按类型分类的 ID->名称映射
    """
    # entity 定义逻辑变更
    entities: dict[str, dict[str, str]] = {t: {} for t in _ENTITY_TYPES}

    kpi_meter_map = {}
    for idx in mapped_indices:
        kpi_id = idx.get("kpi_id")
        meter = idx.get("metadata", {}).get("backup_field1", "")
        date_range = idx.get("metadata", {}).get("backup_field4", "")
        kpi_name = idx.get("kpi_name")
        kpi_meter_map[kpi_id] = {
            "kpi_name": kpi_name,
            "kpi_meter": meter,
            "date_range": date_range,
        }
    entities["kpi"] = kpi_meter_map

    api_requests: list[dict[str, Any]] = []

    for param in function_params:
        function_name = param.get("function", "")
        scene = param.get("scene", "")
        scene = _SCENE_ALIASES.get(scene, scene)
        arguments = _parse_arguments(param)

        builder = _SCENE_BUILDERS.get(scene)
        if builder is None:
            logger.warning(f"未识别的场景: {scene}，跳过 function={function_name}")
            continue

        request_type, build_fn = builder
        logger.info(f"开始构建请求: function={function_name}, scene={scene}")

        id_maps = (scene_to_id_map or {}).get(scene, [])

        if scene in (SCENE_NCMA, SCENE_RTBN):
            built_list = build_fn(function_name, arguments, entities, id_maps,
                                  emp_id, vector_store, embedding_service, index_config)
        else:
            built_list = build_fn(arguments, entities, id_maps, 
                                  emp_id, vector_store, embedding_service, index_config)

        for built in built_list:
            api_requests.append({
                "function": function_name,
                "request_type": request_type,
                "api_params": json.dumps(built, ensure_ascii=False),
                "scene": scene,
            })

        logger.info(f"构建完成: scene={scene}, function={function_name}, 输出 {len(built_list)} 条")

    return api_requests, entities
