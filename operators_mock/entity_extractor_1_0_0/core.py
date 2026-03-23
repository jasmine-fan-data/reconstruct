# -*- coding: utf-8 -*-

import json
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, List
from log import logger


def is_leap_year(year: int) -> bool:
    """判断是否为闰年"""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def get_month_last_day(year: int, month: int) -> int:
    """获取指定年月的最后一天，考虑闰年"""
    if month in [1, 3, 5, 7, 8, 10, 12]:
        return 31
    elif month in [4, 6, 9, 11]:
        return 30
    else:  # 2月
        return 29 if is_leap_year(year) else 28


def get_quarter_end_date(year: int, quarter: int) -> datetime:
    """
    获取指定年份和季度的最后一天
    quarter: 1-4 表示第1-4季度
    """
    if quarter == 1:
        month = 3
    elif quarter == 2:
        month = 6
    elif quarter == 3:
        month = 9
    else:  # quarter == 4
        month = 12

    last_day = get_month_last_day(year, month)
    return datetime(year, month, last_day).date()


def get_time_context() -> Dict[str, str]:
    """
    计算时间上下文，支持相对日期转绝对日期
    日期格式为 yyyyMMdd（8位数字）

    返回：
    {
        "today": "20251223",
        "yesterday": "20251222",
        "last_month_end": "20251130",
        "last_2month_end": "20251031",
        "last_quarter_end": "20250930",
        "last_2quarter_end": "20250630",
        "last_year_end": "20241231",
        "last_2year_end": "20231231",
        "this_year_q1_end": "20250331",
        "this_year_q2_end": "20250630",
        "this_year_q3_end": "20250930",
        "this_year_q4_end": "20251231",
        "last_year_q1_end": "20240331",
        "last_year_q2_end": "20240630",
        "last_year_q3_end": "20240930",
        "last_year_q4_end": "20241231"
    }
    """
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)

    # 计算上月末
    first_day_this_month = today.replace(day=1)
    last_month_end = first_day_this_month - timedelta(days=1)

    # 计算上上月末
    first_day_last_month = last_month_end.replace(day=1)
    last_2month_end = first_day_last_month - timedelta(days=1)

    # 计算上季度末
    current_quarter = (today.month - 1) // 3 + 1
    if current_quarter == 1:
        last_quarter = 4
        last_quarter_year = today.year - 1
    else:
        last_quarter = current_quarter - 1
        last_quarter_year = today.year
    last_quarter_end = get_quarter_end_date(last_quarter_year, last_quarter)

    # 计算上上季度末
    if last_quarter == 1:
        last_2quarter = 4
        last_2quarter_year = last_quarter_year - 1
    else:
        last_2quarter = last_quarter - 1
        last_2quarter_year = last_quarter_year
    last_2quarter_end = get_quarter_end_date(last_2quarter_year, last_2quarter)

    # 今年各季度末
    this_year_q1_end = get_quarter_end_date(today.year, 1)
    this_year_q2_end = get_quarter_end_date(today.year, 2)
    this_year_q3_end = get_quarter_end_date(today.year, 3)
    this_year_q4_end = get_quarter_end_date(today.year, 4)

    # 去年各季度末
    last_year = today.year - 1
    last_year_q1_end = get_quarter_end_date(last_year, 1)
    last_year_q2_end = get_quarter_end_date(last_year, 2)
    last_year_q3_end = get_quarter_end_date(last_year, 3)
    last_year_q4_end = get_quarter_end_date(last_year, 4)

    # 去年末和前年末
    last_year_end = datetime(today.year - 1, 12, 31).date()
    last_2year_end = datetime(today.year - 2, 12, 31).date()

    # 格式化为 yyyyMMdd
    return {
        "today": today.strftime("%Y%m%d"),
        "yesterday": yesterday.strftime("%Y%m%d"),
        "last_month_end": last_month_end.strftime("%Y%m%d"),
        "last_2month_end": last_2month_end.strftime("%Y%m%d"),
        "last_quarter_end": last_quarter_end.strftime("%Y%m%d"),
        "last_2quarter_end": last_2quarter_end.strftime("%Y%m%d"),
        "last_year_end": last_year_end.strftime("%Y%m%d"),
        "last_2year_end": last_2year_end.strftime("%Y%m%d"),
        "this_year_q1_end": this_year_q1_end.strftime("%Y%m%d"),
        "this_year_q2_end": this_year_q2_end.strftime("%Y%m%d"),
        "this_year_q3_end": this_year_q3_end.strftime("%Y%m%d"),
        "this_year_q4_end": this_year_q4_end.strftime("%Y%m%d"),
        "last_year_q1_end": last_year_q1_end.strftime("%Y%m%d"),
        "last_year_q2_end": last_year_q2_end.strftime("%Y%m%d"),
        "last_year_q3_end": last_year_q3_end.strftime("%Y%m%d"),
        "last_year_q4_end": last_year_q4_end.strftime("%Y%m%d"),
    }


def request_llm(llm: Dict[str, Any], messages: List[Dict[str, str]], temperature: float = 0.3) -> Dict[str, Any]:
    """
    调用 LLM 服务
    """
    base_url = llm.get("base_url")
    api_key = llm.get("api_key")
    model = llm.get("model_name") or llm.get("model")

    if not base_url or not api_key or not model:
        raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")

    base_url = base_url.rstrip("/")
    if base_url.endswith("/chat/completions"):
        url = base_url
    else:
        url = base_url + "/chat/completions"

    payload = {"model": model, "messages": messages, "temperature": temperature, "stream": False}

    logger.info(f"LLM request ===> url: {url}, model: {model}")

    try:
        r = requests.post(
            url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=60,
        )

        if r.status_code != 200:
            logger.error(f"LLM request failed: {r.text}")
            raise RuntimeError(f"LLM请求失败: {r.text}")

        return r.json()
    except Exception as e:
        logger.exception("LLM请求异常")
        raise e


def build_entity_extraction_prompt(
    query: str, time_context: Dict[str, str], messages: List[Dict[str, str]] = None
) -> str:
    """
    构建实体抽取的系统提示词
    """
    # 格式化时间上下文
    time_info = "\n".join([f"- {k}: {v}" for k, v in time_context.items()])

    # 构建历史对话文本（用于指代消解）
    history_text = ""
    if messages:
        history_items = []
        for msg in messages[-3:]:  # 只取最近3轮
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
   - 如果问题中没有提到行业，返回空列表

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


def extract_entities(llm_service: Dict[str, Any], query: str, messages: List[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    从问题中提取实体

    参数：
    - llm_service: LLM服务配置
    - query: 用户问题
    - messages: 历史对话消息

    返回：
    实体字典
    """
    # 获取时间上下文
    time_context = get_time_context()

    # 构建提示词
    system_prompt = build_entity_extraction_prompt(query, time_context, messages)

    # 构建消息
    llm_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"请从以下问题中提取实体：\n\n{query}"},
    ]

    # 调用LLM
    try:
        response = request_llm(llm_service, llm_messages, temperature=0.1)

        # 提取结果
        content = response["choices"][0]["message"]["content"].strip()
        logger.info(f"LLM 原始输出: {content}")

        # 尝试解析JSON
        # 处理可能的markdown代码块包裹
        if content.startswith("```"):
            # 移除代码块标记
            lines = content.split("\n")
            content = "\n".join([line for line in lines if not line.startswith("```")])
            content = content.strip()

        entities = json.loads(content)

        # 验证必需字段
        required_fields = [
            "kpi_name",
            "statis_dt",
            "hy_name",
            "cust_scale_name",
            "org_name",
            "meter",
            "province_name",
            "area_name",
            "branch_name",
        ]

        for field in required_fields:
            if field not in entities:
                if field in [
                    "kpi_name",
                    "statis_dt",
                    "hy_name",
                    "cust_scale_name",
                    "org_name",
                    "province_name",
                    "area_name",
                    "branch_name",
                ]:
                    entities[field] = []
                elif field == "meter":
                    entities[field] = [{"item": "元"}]

        logger.info(f"提取的实体: {json.dumps(entities, ensure_ascii=False)}")

        return entities

    except json.JSONDecodeError as e:
        logger.error(f"JSON解析失败: {e}, 原始内容: {content}")
        # 返回空实体结构
        return {
            "kpi_name": [],
            "statis_dt": [],
            "hy_name": [],
            "cust_scale_name": [],
            "org_name": [],
            "meter": [{"item": "元"}],
            "province_name": [],
            "area_name": [],
            "branch_name": [],
        }
    except Exception as e:
        logger.exception("实体提取异常")
        raise e
