# -*- coding: utf-8 -*-

import calendar
import json
import re
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List

import requests
from log import logger

# ---------- LLM 重试配置 ----------
_LLM_MAX_RETRIES = 3
_LLM_RETRY_INTERVAL_S = 2
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

# ---------- 实体字段与默认值 ----------
_ENTITY_FIELDS = [
    "kpi_name", "statis_dt", "hy_name", "cust_scale_name",
    "org_name", "meter", "province_name", "area_name", "branch_name",
]


def _default_entities() -> Dict[str, Any]:
    """返回空实体结构，meter 默认 '元'。"""
    data: Dict[str, Any] = {f: [] for f in _ENTITY_FIELDS}
    data["meter"] = [{"item": "元"}]
    return data


# ---------- 时间上下文 ----------

def _quarter_end(year: int, quarter: int) -> str:
    """返回指定季度最后一天，格式 yyyyMMdd。"""
    month = quarter * 3
    last_day = calendar.monthrange(year, month)[1]
    return datetime(year, month, last_day).strftime("%Y%m%d")


def get_time_context() -> Dict[str, str]:
    """
    计算时间上下文，将相对日期转为 yyyyMMdd 绝对日期。

    包含：today, yesterday, last_month_end, last_2month_end,
    last_quarter_end, last_2quarter_end, last_year_end, last_2year_end,
    this_year_q1~q4_end, last_year_q1~q4_end
    """
    today = datetime.now().date()
    fmt = "%Y%m%d"

    # 上月末 / 上上月末
    first_of_month = today.replace(day=1)
    last_month_end = first_of_month - timedelta(days=1)
    last_2month_end = last_month_end.replace(day=1) - timedelta(days=1)

    # 上季度 / 上上季度
    cur_q = (today.month - 1) // 3 + 1
    last_q = cur_q - 1 if cur_q > 1 else 4
    last_q_year = today.year if cur_q > 1 else today.year - 1
    prev2_q = last_q - 1 if last_q > 1 else 4
    prev2_q_year = last_q_year if last_q > 1 else last_q_year - 1

    ctx = {
        "today": today.strftime(fmt),
        "yesterday": (today - timedelta(days=1)).strftime(fmt),
        "last_month_end": last_month_end.strftime(fmt),
        "last_2month_end": last_2month_end.strftime(fmt),
        "last_quarter_end": _quarter_end(last_q_year, last_q),
        "last_2quarter_end": _quarter_end(prev2_q_year, prev2_q),
        "last_year_end": f"{today.year - 1}1231",
        "last_2year_end": f"{today.year - 2}1231",
    }

    # 今年 / 去年各季度末
    for q in range(1, 5):
        ctx[f"this_year_q{q}_end"] = _quarter_end(today.year, q)
        ctx[f"last_year_q{q}_end"] = _quarter_end(today.year - 1, q)

    return ctx


# ---------- LLM 调用 ----------

def request_llm(
    llm: Dict[str, Any],
    messages: List[Dict[str, str]],
    temperature: float = 0.3,
) -> Dict[str, Any]:
    """调用 OpenAI 兼容 Chat Completions 接口，内置重试机制。"""
    base_url = llm.get("base_url")
    api_key = llm.get("api_key")
    model = llm.get("model_name") or llm.get("model")

    if not base_url or not api_key or not model:
        raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")

    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }

    logger.info(f"LLM request ===> url: {url}, model: {model}")

    last_err: Exception | None = None
    for attempt in range(1, _LLM_MAX_RETRIES + 1):
        try:
            r = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=60,
            )
            if r.status_code == 200:
                return r.json()
            # 不可重试的状态码（如 400/401/403），直接失败
            if r.status_code not in _RETRYABLE_STATUS_CODES:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text}")
            # 可重试的状态码（429/5xx），记录后继续重试
            last_err = RuntimeError(f"HTTP {r.status_code}: {r.text}")
        except requests.exceptions.RequestException as e:
            # 网络异常（超时、连接失败等），可重试
            last_err = e

        if attempt < _LLM_MAX_RETRIES:
            logger.warning(
                f"LLM 请求失败 (第 {attempt}/{_LLM_MAX_RETRIES} 次), "
                f"{_LLM_RETRY_INTERVAL_S}s 后重试: {last_err}"
            )
            time.sleep(_LLM_RETRY_INTERVAL_S)
        else:
            logger.error(f"LLM 请求失败 (已达最大重试次数 {_LLM_MAX_RETRIES}): {last_err}")

    raise last_err  # type: ignore[misc]


# ---------- LLM 输出解析 ----------

def _strip_think_blocks(text: str) -> str:
    """移除模型输出中 <think>...</think> 块。"""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()


def _parse_json_from_llm(text: str) -> dict:
    """从模型输出中解析 JSON 对象（处理 <think> 块和 Markdown 代码块包裹）。"""
    s = _strip_think_blocks(text).strip()
    fence = re.match(r"^```(?:json)?\s*\r?\n", s, re.IGNORECASE)
    if fence:
        s = s[fence.end():]
        s = re.sub(r"\r?\n```\s*$", "", s, flags=re.IGNORECASE).strip()
    return json.loads(s)


# ---------- Prompt 构建 ----------

def build_entity_extraction_prompt(
    time_context: Dict[str, str], messages: List[Dict[str, str]] = None
) -> str:
    """构建实体抽取的系统提示词。"""
    time_info = "\n".join([f"- {k}: {v}" for k, v in time_context.items()])

    # 构建历史对话文本（用于指代消解，只取最近3轮）
    history_text = ""
    if messages:
        history_items = []
        for msg in messages[-3:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            history_items.append(f"{role}: {content}")
        if history_items:
            history_text = "\n历史对话：\n" + "\n".join(history_items)

    system_prompt = f"""你是一个专业的实体抽取助手，负责从银行业务问题中提取关键实体信息。

**当前时间上下文**：
{time_info}

**实体类型说明**：
1. **kpi_name**（指标名称列表）：
   - 识别所有财务指标、业务指标（如：流动资产周转率客群均值、存货周转率客群均值、营业利润、AUM、营业收入等）
   - 注意区分指标和机构名称（如"浦发银行营业收入"中，"营业收入"是指标，"浦发银行"是机构）
   - 当指标后紧跟括号补充，且括号内容是该指标的别名、简称、英文缩写或同位说明时，括号内外都要分别提取，并保留原文表述；不要合并成一个实体，也不要只保留其中一个
   - 示例：[{{"item": "流动资产周转率客群均值"}}, {{"item": "存货周转率客群均值"}}]

2. **statis_dt**（日期列表）：
   - **重要**：返回的是日期列表，不是日期范围
   - **格式**：yyyyMMdd（8位数字，如 20231231）
   - **提取规则**：
     * 如果问题中有明确日期，使用问题中的日期
     * 如果没有明确日期，从历史对话中提取
     * 如果都没有，使用昨日日期（yesterday）
   - **时间范围处理**（重要）：
     * 当出现时间范围时，提取该范围的**最后一天**
     * "上月" -> 上月最后一天（last_month_end）
     * "去年" -> 去年最后一天（last_year_end，即12月31日）
     * "前年" -> 前年最后一天（last_2year_end，即12月31日）
     * "去年第三季度" -> 去年第三季度最后一天（last_year_q3_end，即9月30日）
     * "2023年" -> 2023年最后一天（20231231）
     * "2023年第一季度" -> 2023年第一季度最后一天（20230331）
     * "2023年2月" -> 2023年2月最后一天（考虑闰年，2023年为平年，2月28日）
   - **多个时间范围**：
     * 当问题涉及多个时间范围时，提取每个范围的最后一天
     * 例如："去年比前年新增多少" -> 提取 [去年年末, 前年年末]
     * 例如："2023年第一和第三季度" -> 提取 [20230331, 20230930]
   - **闰年处理**：
     * 闰年2月有29天，平年2月有28天
     * 能被4整除且不能被100整除，或能被400整除的年份为闰年
   - 示例：[{{"item": "20231231"}}]

3. **hy_name**（行业名称列表）：
   - 行业分类，如：[{{"item": "通用设备制造业"}}, {{"item": "零售业"}}]
   - 如果问题中没有明确提到行业，返回空列表；禁止从指标名称或示例中推断行业

4. **cust_scale_name**（客群规模名称列表）：
   - 客户规模类型，可选值：'小型', '中型', '大型'
   - 例如：[{{"item": "小型"}}, {{"item": "中型"}}]
   - 如果问题中没有提到客群规模，返回空列表

5. **org_name**（机构名称列表）：
   - 银行机构名称，如：[{{"item": "招商银行"}}]
   - 注意：不包括分行名称（分行名称在 branch_name 字段）
   - 当机构后紧跟括号补充，且括号内容是该机构的别名、简称、英文缩写或同位说明时，括号内外都要分别提取，并保留原文表述；不要合并成一个实体，也不要只保留其中一个
   - 如果问题中没有提到机构，返回空列表

6. **meter**（单位列表）：
   - 问题中要求返回的金额单位
   - 默认值：[{{"item": "元"}}]
   - 可选值：元、十元、百元、千元、万元、十万元、百万元、千万元、亿元等
   - 注意识别问题中的"以XX为单位"、"单位：XX"等表述
   - 示例：[{{"item": "万元"}}]

7. **province_name**（省份或直辖市名称列表）：
   - 省份或直辖市名称，如：[{{"item": "上海市"}}]
   - 如果问题中没有提到省份，返回空列表

8. **area_name**（区域名称列表）：
   - **可选区域范围**：长三角地区、东北地区、环渤海地区、西部地区、中部地区、珠三角及海西地区、非沪长三角地区
   - 例如：[{{"item": "长三角地区"}}]
   - 只从上述可选区域中提取，如果问题中没有提到这些区域，返回空列表

9. **branch_name**（分行名称列表）：
   - 分行名称，如：[{{"item": "苏州分行"}}]
   - 如果问题中没有提到分行，返回空列表

**多轮对话指代消解**：
- 如果问题中出现"它"、"这个"、"那个"等指代词，需结合历史对话推断具体实体
- 如果问题简短（如"再看看去年的"），需从历史对话继承实体信息{history_text}

**括号补充说明处理规则**：
- 当实体后紧跟括号补充，且括号内容与括号外内容属于同一实体类型，并构成别名、简称、英文缩写或同位说明时，括号内外都要分别提取
- 例如："个人金融资产规模（AUM）" 需要提取 `个人金融资产规模` 和 `AUM`
- 例如："我行（浦发银行）" 需要提取 `我行` 和 `浦发银行`
- 如果括号内容是单位、时间、地区、口径解释、备注说明等，不按同类实体重复提取，而应归入对应字段或忽略
- 例如："营业收入（亿元）" 中，`营业收入` 属于 kpi_name，`亿元` 属于 meter，不把 `亿元` 计入 kpi_name
- 例如："浦发银行（上海）" 中，不把 `上海` 额外计入 org_name

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{{
  "kpi_name": [{{ "item": "..." }}],
  "statis_dt": [{{ "item": "..." }}],
  "hy_name": [{{ "item": "..." }}],
  "cust_scale_name": [{{ "item": "..." }}],
  "org_name": [{{ "item": "..." }}],
  "meter": [{{ "item": "..." }}],
  "province_name": [{{ "item": "..." }}],
  "area_name": [{{ "item": "..." }}],
  "branch_name": [{{ "item": "..." }}]
}}

**提取示例**：
- "2023年通用设备制造业的流动资产周转率客群均值"
  -> {{"kpi_name": [{{"item": "流动资产周转率客群均值"}}], "statis_dt": [{{"item": "20231231"}}], "hy_name": [{{"item": "通用设备制造业"}}], "cust_scale_name": [], "org_name": [], "meter": [{{"item": "元"}}], "province_name": [], "area_name": [], "branch_name": []}}

- "江苏省中型企业的流动资产周转率客群均值"
  -> {{"kpi_name": [{{"item": "流动资产周转率客群均值"}}], "statis_dt": [{{"item": "{time_context.get("yesterday")}"}}], "hy_name": [], "cust_scale_name": [{{"item": "中型"}}], "org_name": [], "meter": [{{"item": "元"}}], "province_name": [{{"item": "江苏省"}}], "area_name": [], "branch_name": []}}

- "上海市小型和中型企业的存货周转率，单位为万元"
  -> {{"kpi_name": [{{"item": "存货周转率客群均值"}}], "statis_dt": [{{"item": "{time_context.get("yesterday")}"}}], "hy_name": [], "cust_scale_name": [{{"item": "小型"}}, {{"item": "中型"}}], "org_name": [], "meter": [{{"item": "万元"}}], "province_name": [{{"item": "上海市"}}], "area_name": [], "branch_name": []}}

- "长三角地区和珠三角及海西地区招商银行苏州分行的营业收入"
  -> {{"kpi_name": [{{"item": "营业收入"}}], "statis_dt": [{{"item": "{time_context.get("yesterday")}"}}], "hy_name": [], "cust_scale_name": [], "org_name": [{{"item": "招商银行"}}], "meter": [{{"item": "元"}}], "province_name": [], "area_name": [{{"item": "长三角地区"}}, {{"item": "珠三角及海西地区"}}], "branch_name": [{{"item": "苏州分行"}}]}}

- "我行（浦发银行）上个月的个人金融资产规模（AUM）如何"
  -> {{"kpi_name": [{{"item": "个人金融资产规模"}}, {{"item": "AUM"}}], "statis_dt": [{{"item": "{time_context.get("last_month_end")}"}}], "hy_name": [], "cust_scale_name": [], "org_name": [{{"item": "我行"}}, {{"item": "浦发银行"}}], "meter": [{{"item": "元"}}], "province_name": [], "area_name": [], "branch_name": []}}

- "浦发银行的营业收入（亿元）"
  -> {{"kpi_name": [{{"item": "营业收入"}}], "statis_dt": [{{"item": "{time_context.get("yesterday")}"}}], "hy_name": [], "cust_scale_name": [], "org_name": [{{"item": "浦发银行"}}], "meter": [{{"item": "亿元"}}], "province_name": [], "area_name": [], "branch_name": []}}

如果某个字段没有对应实体，请保持为空列表[]。
"""

    return system_prompt


# ---------- 实体抽取入口 ----------

def extract_entities(
    llm_service: Dict[str, Any], query: str, messages: List[Dict[str, str]] = None
) -> Dict[str, Any]:
    """从问题中提取实体，返回实体字典。"""
    time_context = get_time_context()
    system_prompt = build_entity_extraction_prompt(time_context, messages)

    llm_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"请从以下问题中提取实体：\n\n{query}"},
    ]

    try:
        response = request_llm(llm_service, llm_messages, temperature=0.1)
        content = response["choices"][0]["message"]["content"].strip()
        logger.info(f"LLM 原始输出: {content}")

        entities = _parse_json_from_llm(content)

        # 补全缺失字段
        defaults = _default_entities()
        for field in _ENTITY_FIELDS:
            if field not in entities:
                entities[field] = defaults[field]

        logger.info(f"提取的实体: {json.dumps(entities, ensure_ascii=False)}")
        return entities

    except json.JSONDecodeError as e:
        logger.error(f"JSON解析失败: {e}, 原始内容: {content}")
        return _default_entities()
    except Exception as e:
        logger.exception("实体提取异常")
        raise e
