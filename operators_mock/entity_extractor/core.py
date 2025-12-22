# -*- coding: utf-8 -*-

import json
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, List
from log import logger


def get_time_context() -> Dict[str, str]:
    """
    计算时间上下文，支持相对日期转绝对日期
    
    返回：
    {
        "today": "2025-12-22",
        "yesterday": "2025-12-21",
        "last_month_end": "2025-11-30",
        "last_2month_end": "2025-10-31",
        "last_quarter_end": "2025-09-30",
        "last_2quarter_end": "2025-06-30",
        "last_year_end": "2024-12-31",
        "last_2year_end": "2023-12-31"
    }
    """
    today = datetime.now().date()
    
    # 计算上月末
    first_day_this_month = today.replace(day=1)
    last_month_end = first_day_this_month - timedelta(days=1)
    
    # 计算上上月末
    first_day_last_month = last_month_end.replace(day=1)
    last_2month_end = first_day_last_month - timedelta(days=1)
    
    # 计算季度末（3个月前的月末）
    month_3_ago = today.month - 3
    year_offset = 0
    if month_3_ago <= 0:
        month_3_ago += 12
        year_offset = -1
    
    quarter_date = today.replace(year=today.year + year_offset, month=month_3_ago)
    first_day_quarter = quarter_date.replace(day=1)
    last_quarter_end = first_day_quarter - timedelta(days=1)
    
    # 计算上上季度末（6个月前的月末）
    month_6_ago = today.month - 6
    year_offset_2q = 0
    if month_6_ago <= 0:
        month_6_ago += 12
        year_offset_2q = -1
    
    quarter_2_date = today.replace(year=today.year + year_offset_2q, month=month_6_ago)
    first_day_2quarter = quarter_2_date.replace(day=1)
    last_2quarter_end = first_day_2quarter - timedelta(days=1)
    
    # 计算去年末和前年末
    last_year_end = today.replace(year=today.year - 1, month=12, day=31)
    last_2year_end = today.replace(year=today.year - 2, month=12, day=31)
    
    return {
        "today": today.strftime("%Y-%m-%d"),
        "yesterday": (today - timedelta(days=1)).strftime("%Y-%m-%d"),
        "last_month_end": last_month_end.strftime("%Y-%m-%d"),
        "last_2month_end": last_2month_end.strftime("%Y-%m-%d"),
        "last_quarter_end": last_quarter_end.strftime("%Y-%m-%d"),
        "last_2quarter_end": last_2quarter_end.strftime("%Y-%m-%d"),
        "last_year_end": last_year_end.strftime("%Y-%m-%d"),
        "last_2year_end": last_2year_end.strftime("%Y-%m-%d")
    }


def request_llm(llm: Dict[str, Any], messages: List[Dict[str, str]], 
                temperature: float = 0.3) -> Dict[str, Any]:
    """
    调用 LLM 服务
    """
    base_url = llm.get("base_url")
    api_key = llm.get("api_key")
    model = llm.get("model_name") or llm.get("model")
    
    if not base_url or not api_key or not model:
        raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")
    
    url = base_url.rstrip("/") + "/chat/completions"
    
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": False
    }
    
    logger.info(f"LLM request ===> url: {url}, model: {model}")
    
    try:
        r = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=60
        )
        
        if r.status_code != 200:
            logger.error(f"LLM request failed: {r.text}")
            raise RuntimeError(f"LLM请求失败: {r.text}")
        
        return r.json()
    except Exception as e:
        logger.exception("LLM请求异常")
        raise e


def build_entity_extraction_prompt(query: str, time_context: Dict[str, str], 
                                   messages: List[Dict[str, str]] = None) -> str:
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
1. **kpi_names**（指标名称列表）：
   - 识别所有财务指标、业务指标（如：营业利润、营业收入、资产总额、不良贷款率等）
   - 注意区分指标和机构名称（如"浦发银行营业收入"中，"营业收入"是指标，"浦发银行"是机构）
   
2. **time_range**（时间范围）：
   - start_date: 开始日期（格式：YYYY-MM-DD）
   - end_date: 结束日期（格式：YYYY-MM-DD）
   - 相对日期转换规则：
     * "今天" -> today
     * "昨天" -> yesterday  
     * "上月末" -> last_month_end
     * "上季末" -> last_quarter_end
     * "去年" -> last_year_end 的全年范围
     * "2023年" -> "2023-01-01" 到 "2023-12-31"
     * 如无明确时间，返回 null

3. **organization**（机构列表）：
   - 银行机构名称（如：浦发银行、建设银行、分行名称等）
   - 注意与行业名称区分

4. **industry**（行业列表）：
   - 行业分类（如：零售业、制造业、金融业等）

5. **cust_scale**（客群类型）：
   - 客户群体（如：小型、中型、大型等）

6. **region**（地区列表）：
   - 地区名称（如：华东地区、上海、深圳等）

7. **graph_type**（图表类型）：
   - 可选值：柱状图、折线图、饼图、表格等
   - 根据问题语境推断，如"趋势"用折线图，"对比"用柱状图
   - 如无明确要求，默认为 "表格"

8. **other_conditions**（其他条件）：
   - 其他查询条件（如：排名、同比、环比等）

**多轮对话指代消解**：
- 如果问题中出现"它"、"这个"、"那个"等指代词，需结合历史对话推断具体实体
- 如果问题简短（如"再看看去年的"），需从历史对话继承实体信息{history_text}

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{{
  "kpi_names": [],
  "time_range": {{"start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD"}},
  "organization": [],
  "industry": [],
  "cust_scale": [],
  "region": [],
  "graph_type": "表格",
  "other_conditions": {{}}
}}

如果某个字段没有对应实体，请保持为空列表[]或空对象{{}}。
"""
    
    return system_prompt


def extract_entities(llm_service: Dict[str, Any], query: str, 
                    messages: List[Dict[str, str]] = None) -> Dict[str, Any]:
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
        {"role": "user", "content": f"请从以下问题中提取实体：\n\n{query}"}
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
        required_fields = ["kpi_names", "time_range", "organization", "industry", 
                          "customer_group", "region", "graph_type", "other_conditions"]
        
        for field in required_fields:
            if field not in entities:
                if field in ["kpi_names", "organization", "industry", 
                            "customer_group", "region"]:
                    entities[field] = []
                elif field == "time_range":
                    entities[field] = {"start_date": None, "end_date": None}
                elif field == "graph_type":
                    entities[field] = "表格"
                elif field == "other_conditions":
                    entities[field] = {}
        
        logger.info(f"提取的实体: {json.dumps(entities, ensure_ascii=False)}")
        
        return entities
        
    except json.JSONDecodeError as e:
        logger.error(f"JSON解析失败: {e}, 原始内容: {content}")
        # 返回空实体结构
        return {
            "kpi_names": [],
            "time_range": {"start_date": None, "end_date": None},
            "organization": [],
            "industry": [],
            "customer_group": [],
            "region": [],
            "graph_type": "表格",
            "other_conditions": {}
        }
    except Exception as e:
        logger.exception("实体提取异常")
        raise e

