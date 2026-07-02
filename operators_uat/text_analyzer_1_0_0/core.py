# -*- coding: utf-8 -*-
"""
Text Analyzer 算子核心逻辑

实现文本分析的核心功能：
- 分词 (tokenization)
- 词性标注 (pos_tagging)
- 关键词提取 (keywords)
- 主题识别 (topic)
- 意图识别 (intent)
- 情感分析 (sentiment)
- 风险分析 (risk)
"""

import json
import re
import requests
from typing import Dict, Any, List, Optional

import jieba
import jieba.posseg as pseg

from log import logger
from response import LLMServiceError, AnalysisError


# 词性标签映射（jieba 词性到中文名称）
POS_TAG_MAP = {
    "n": "名词",
    "nr": "人名",
    "ns": "地名",
    "nt": "机构名",
    "nz": "其他专名",
    "v": "动词",
    "vd": "副动词",
    "vn": "名动词",
    "a": "形容词",
    "ad": "副形词",
    "an": "名形词",
    "d": "副词",
    "m": "数量词",
    "q": "量词",
    "r": "代词",
    "p": "介词",
    "c": "连词",
    "u": "助词",
    "xc": "其他虚词",
    "w": "标点符号",
    "t": "时间词",
    "f": "方位词",
    "s": "处所词",
    "b": "区别词",
    "z": "状态词",
    "y": "语气词",
    "e": "叹词",
    "o": "拟声词",
    "i": "成语",
    "l": "习用语",
    "j": "简称略语",
    "k": "后接成分",
    "h": "前接成分",
    "g": "语素",
    "x": "非语素字",
    "eng": "英文",
    "uj": "助词",
    "ul": "助词",
    "uz": "助词",
}


def tokenize(text: str) -> List[Dict[str, str]]:
    """
    对文本进行分词
    
    使用 jieba 分词器对中文文本进行分词处理。
    
    Args:
        text: 待分词的文本
        
    Returns:
        分词结果列表，每个元素为 {"token": "词语"}
        
    Raises:
        AnalysisError: 分词处理失败
    """
    try:
        logger.info(f"开始分词，文本长度: {len(text)}")
        
        # 使用 jieba 进行分词
        words = jieba.cut(text, cut_all=False)
        tokens = [{"token": word} for word in words]
        
        logger.info(f"分词完成，共 {len(tokens)} 个词")
        return tokens
        
    except Exception as e:
        logger.error(f"分词失败: {str(e)}", exc_info=True)
        raise AnalysisError(
            message="分词处理失败",
            detail=str(e),
            analysis_type="tokenization"
        )


def pos_tag(text: str) -> List[Dict[str, str]]:
    """
    对文本进行词性标注
    
    使用 jieba.posseg 进行分词和词性标注。
    
    Args:
        text: 待标注的文本
        
    Returns:
        词性标注结果列表，每个元素为 {"token": "词语", "pos": "词性标签", "pos_name": "词性名称"}
        
    Raises:
        AnalysisError: 词性标注处理失败
    """
    try:
        logger.info(f"开始词性标注，文本长度: {len(text)}")
        
        # 使用 jieba.posseg 进行词性标注
        words = pseg.cut(text)
        pos_tags = []
        
        for word, flag in words:
            pos_name = POS_TAG_MAP.get(flag, "未知")
            pos_tags.append({
                "token": word,
                "pos": flag,
                "pos_name": pos_name
            })
        
        logger.info(f"词性标注完成，共 {len(pos_tags)} 个词")
        return pos_tags
        
    except Exception as e:
        logger.error(f"词性标注失败: {str(e)}", exc_info=True)
        raise AnalysisError(
            message="词性标注处理失败",
            detail=str(e),
            analysis_type="pos_tagging"
        )


def call_llm(
    llm_service: Dict[str, Any],
    system_prompt: str,
    user_content: str,
    temperature: float = 0.1
) -> Dict[str, Any]:
    """
    调用 LLM 服务
    
    Args:
        llm_service: LLM服务配置，包含 base_url, api_key, model_name
        system_prompt: 系统提示词
        user_content: 用户输入内容
        temperature: 温度参数，默认 0.1（较低温度保证输出稳定性）
        
    Returns:
        LLM 响应结果
        
    Raises:
        LLMServiceError: LLM 服务调用失败
    """
    base_url = llm_service.get("base_url")
    api_key = llm_service.get("api_key")
    model_name = llm_service.get("model_name") or llm_service.get("model")
    
    if not base_url or not api_key or not model_name:
        raise LLMServiceError(
            message="缺少必要的 LLM 配置项",
            detail="需要 base_url、api_key、model_name"
        )
    
    # 处理 URL
    base_url = base_url.rstrip("/")
    if not base_url.endswith("/chat/completions"):
        url = base_url + "/chat/completions"
    else:
        url = base_url
    
    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
        "Host": "msmp-llm.spdbbiz.com"
    }
    
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ],
        "temperature": temperature,
        "stream": False
    }
    
    logger.info(f"LLM request ===> url: {url}, model: {model_name}")
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=120)
        
        if response.status_code != 200:
            raise LLMServiceError(
                message="LLM 服务返回错误",
                detail=response.text,
                status_code=response.status_code
            )
        
        return response.json()
        
    except requests.exceptions.Timeout:
        raise LLMServiceError(message="请求超时", detail="请稍后重试")
    except requests.exceptions.ConnectionError:
        raise LLMServiceError(message="无法连接到 LLM 服务", detail="请检查网络连接")
    except Exception as e:
        if isinstance(e, LLMServiceError):
            raise
        raise LLMServiceError(message="请求异常", detail=str(e))


def parse_llm_json_response(response: Dict[str, Any]) -> Dict[str, Any]:
    """
    解析 LLM 响应中的 JSON 内容
    
    Args:
        response: LLM 响应结果
        
    Returns:
        解析后的 JSON 对象
        
    Raises:
        AnalysisError: 解析失败
    """
    try:
        choices = response.get("choices", [])
        if not choices:
            raise AnalysisError(message="LLM 响应中没有 choices 字段")
        
        message = choices[0].get("message", {})
        content = message.get("content", "").strip()
        
        if not content:
            raise AnalysisError(message="LLM 响应内容为空")
        
        logger.debug(f"LLM 原始输出: {content}")
        
        # 处理可能的 markdown 代码块包裹
        if content.startswith("```"):
            lines = content.split("\n")
            content_lines = []
            in_code_block = False
            for line in lines:
                if line.startswith("```"):
                    in_code_block = not in_code_block
                    continue
                content_lines.append(line)
            content = "\n".join(content_lines).strip()
        
        # 尝试提取 JSON 对象
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            content = json_match.group()
        
        return json.loads(content)
        
    except json.JSONDecodeError as e:
        raise AnalysisError(message="JSON 解析失败", detail=str(e))
    except Exception as e:
        if isinstance(e, AnalysisError):
            raise
        raise AnalysisError(message="解析异常", detail=str(e))


def extract_keywords(
    text: str,
    llm_service: Dict[str, Any],
    top_k: int = 10
) -> List[Dict[str, Any]]:
    """
    使用 LLM 提取关键词
    
    Args:
        text: 待分析的文本
        llm_service: LLM 服务配置
        top_k: 提取的关键词数量
        
    Returns:
        关键词列表，每个元素为 {"keyword": "关键词", "weight": 权重, "pos": "词性"}
        
    Raises:
        LLMServiceError: LLM 服务调用失败
        AnalysisError: 分析处理失败
    """
    try:
        logger.info(f"开始提取关键词，top_k: {top_k}")
        
        system_prompt = f"""你是一个专业的文本分析助手，负责从文本中提取关键词。

**任务要求**：
1. 从给定文本中提取最多 {top_k} 个最重要的关键词
2. 为每个关键词给出权重（0-1之间），权重越高表示越重要
3. 尽可能给出关键词的词性（n名词/v动词/a形容词等）

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{{
  "keywords": [
    {{"keyword": "关键词", "weight": 0.95, "pos": "n"}}
  ]
}}

**注意事项**：
- 关键词应该是文本中最能代表主题的词语
- 权重应该根据词语在文本中的重要程度给出
- 如果无法确定词性，pos 字段可以为空字符串
"""
        
        user_content = f"请从以下文本中提取关键词：\n\n{text}"
        
        response = call_llm(llm_service, system_prompt, user_content)
        result = parse_llm_json_response(response)
        
        keywords = result.get("keywords", [])
        
        # 验证和规范化结果
        validated_keywords = []
        for kw in keywords:
            if not isinstance(kw, dict) or "keyword" not in kw:
                continue
            validated_keywords.append({
                "keyword": str(kw.get("keyword", "")),
                "weight": float(kw.get("weight", 0.5)),
                "pos": str(kw.get("pos", ""))
            })
        
        logger.info(f"关键词提取完成，共 {len(validated_keywords)} 个关键词")
        return validated_keywords
        
    except (LLMServiceError, AnalysisError):
        raise
    except Exception as e:
        logger.error(f"关键词提取失败: {str(e)}", exc_info=True)
        raise AnalysisError(
            message="关键词提取失败",
            detail=str(e),
            analysis_type="keywords"
        )


def identify_topic(
    text: str,
    llm_service: Dict[str, Any],
    topic_options: List[str] = None
) -> Dict[str, Any]:
    """
    使用 LLM 识别主题
    
    Args:
        text: 待分析的文本
        llm_service: LLM 服务配置
        topic_options: 主题候选列表（为空则自动识别）
        
    Returns:
        主题识别结果 {"label": "主题", "confidence": 置信度, "candidates": [...]}
        
    Raises:
        LLMServiceError: LLM 服务调用失败
        AnalysisError: 分析处理失败
    """
    try:
        logger.info(f"开始主题识别，候选主题数: {len(topic_options) if topic_options else 0}")
        
        if topic_options:
            options_str = "、".join(topic_options)
            system_prompt = f"""你是一个专业的文本分析助手，负责识别文本的主题类别。

**任务要求**：
1. 从给定的候选主题中选择最匹配的主题：{options_str}
2. 给出置信度（0-1之间）
3. 给出所有候选主题的置信度分布

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{{
  "label": "最匹配的主题",
  "confidence": 0.9,
  "candidates": [
    {{"label": "主题1", "confidence": 0.9}},
    {{"label": "主题2", "confidence": 0.1}}
  ]
}}
"""
        else:
            system_prompt = """你是一个专业的文本分析助手，负责识别文本的主题类别。

**任务要求**：
1. 自动识别文本的主题类别
2. 给出置信度（0-1之间）
3. 给出可能的候选主题及其置信度

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{
  "label": "识别出的主题",
  "confidence": 0.9,
  "candidates": [
    {"label": "主题1", "confidence": 0.9},
    {"label": "主题2", "confidence": 0.1}
  ]
}
"""
        
        user_content = f"请识别以下文本的主题：\n\n{text}"
        
        response = call_llm(llm_service, system_prompt, user_content)
        result = parse_llm_json_response(response)
        
        # 规范化结果
        topic_result = {
            "label": str(result.get("label", "")),
            "confidence": float(result.get("confidence", 0.5)),
            "candidates": []
        }
        
        for candidate in result.get("candidates", []):
            if isinstance(candidate, dict):
                topic_result["candidates"].append({
                    "label": str(candidate.get("label", "")),
                    "confidence": float(candidate.get("confidence", 0))
                })
        
        logger.info(f"主题识别完成: {topic_result['label']} (置信度: {topic_result['confidence']})")
        return topic_result
        
    except (LLMServiceError, AnalysisError):
        raise
    except Exception as e:
        logger.error(f"主题识别失败: {str(e)}", exc_info=True)
        raise AnalysisError(
            message="主题识别失败",
            detail=str(e),
            analysis_type="topic"
        )


def identify_intent(
    text: str,
    llm_service: Dict[str, Any],
    intent_options: List[str] = None
) -> Dict[str, Any]:
    """
    使用 LLM 识别意图
    
    Args:
        text: 待分析的文本
        llm_service: LLM 服务配置
        intent_options: 意图候选列表（为空则自动识别）
        
    Returns:
        意图识别结果 {"label": "意图", "confidence": 置信度, "candidates": [...]}
        
    Raises:
        LLMServiceError: LLM 服务调用失败
        AnalysisError: 分析处理失败
    """
    try:
        logger.info(f"开始意图识别，候选意图数: {len(intent_options) if intent_options else 0}")
        
        if intent_options:
            options_str = "、".join(intent_options)
            system_prompt = f"""你是一个专业的文本分析助手，负责识别用户的意图。

**任务要求**：
1. 从给定的候选意图中选择最匹配的意图：{options_str}
2. 给出置信度（0-1之间）
3. 给出所有候选意图的置信度分布

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{{
  "label": "最匹配的意图",
  "confidence": 0.9,
  "candidates": [
    {{"label": "意图1", "confidence": 0.9}},
    {{"label": "意图2", "confidence": 0.1}}
  ]
}}
"""
        else:
            system_prompt = """你是一个专业的文本分析助手，负责识别用户的意图。

**任务要求**：
1. 自动识别文本中表达的用户意图
2. 给出置信度（0-1之间）
3. 给出可能的候选意图及其置信度

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{
  "label": "识别出的意图",
  "confidence": 0.9,
  "candidates": [
    {"label": "意图1", "confidence": 0.9},
    {"label": "意图2", "confidence": 0.1}
  ]
}
"""
        
        user_content = f"请识别以下文本的用户意图：\n\n{text}"
        
        response = call_llm(llm_service, system_prompt, user_content)
        result = parse_llm_json_response(response)
        
        # 规范化结果
        intent_result = {
            "label": str(result.get("label", "")),
            "confidence": float(result.get("confidence", 0.5)),
            "candidates": []
        }
        
        for candidate in result.get("candidates", []):
            if isinstance(candidate, dict):
                intent_result["candidates"].append({
                    "label": str(candidate.get("label", "")),
                    "confidence": float(candidate.get("confidence", 0))
                })
        
        logger.info(f"意图识别完成: {intent_result['label']} (置信度: {intent_result['confidence']})")
        return intent_result
        
    except (LLMServiceError, AnalysisError):
        raise
    except Exception as e:
        logger.error(f"意图识别失败: {str(e)}", exc_info=True)
        raise AnalysisError(
            message="意图识别失败",
            detail=str(e),
            analysis_type="intent"
        )


def analyze_sentiment(
    text: str,
    llm_service: Dict[str, Any]
) -> Dict[str, Any]:
    """
    使用 LLM 进行情感分析
    
    Args:
        text: 待分析的文本
        llm_service: LLM 服务配置
        
    Returns:
        情感分析结果 {"label": "positive/negative/neutral", "confidence": 置信度, "score": 情感得分}
        
    Raises:
        LLMServiceError: LLM 服务调用失败
        AnalysisError: 分析处理失败
    """
    try:
        logger.info("开始情感分析")
        
        system_prompt = """你是一个专业的文本分析助手，负责分析文本的情感倾向。

**任务要求**：
1. 分析文本的情感倾向：positive（正面）、negative（负面）、neutral（中性）
2. 给出置信度（0-1之间）
3. 给出情感得分（-1到1之间，负数表示负面情感，正数表示正面情感，0表示中性）

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{
  "label": "positive/negative/neutral",
  "confidence": 0.9,
  "score": 0.5
}

**注意事项**：
- label 只能是 positive、negative、neutral 三个值之一
- confidence 表示分类的置信度
- score 表示情感的强度和方向
"""
        
        user_content = f"请分析以下文本的情感倾向：\n\n{text}"
        
        response = call_llm(llm_service, system_prompt, user_content)
        result = parse_llm_json_response(response)
        
        # 规范化结果
        label = str(result.get("label", "neutral")).lower()
        if label not in ["positive", "negative", "neutral"]:
            label = "neutral"
        
        sentiment_result = {
            "label": label,
            "confidence": float(result.get("confidence", 0.5)),
            "score": float(result.get("score", 0))
        }
        
        # 确保 score 在 [-1, 1] 范围内
        sentiment_result["score"] = max(-1, min(1, sentiment_result["score"]))
        
        logger.info(f"情感分析完成: {sentiment_result['label']} (置信度: {sentiment_result['confidence']}, 得分: {sentiment_result['score']})")
        return sentiment_result
        
    except (LLMServiceError, AnalysisError):
        raise
    except Exception as e:
        logger.error(f"情感分析失败: {str(e)}", exc_info=True)
        raise AnalysisError(
            message="情感分析失败",
            detail=str(e),
            analysis_type="sentiment"
        )


def analyze_risk(
    text: str,
    llm_service: Dict[str, Any]
) -> Dict[str, Any]:
    """
    使用 LLM 进行风险分析
    
    Args:
        text: 待分析的文本
        llm_service: LLM 服务配置
        
    Returns:
        风险分析结果 {"has_risk": bool, "risk_labels": [...], "confidence": 置信度}
        
    Raises:
        LLMServiceError: LLM 服务调用失败
        AnalysisError: 分析处理失败
    """
    try:
        logger.info("开始风险分析")
        
        system_prompt = """你是一个专业的文本安全分析助手，负责识别文本中的风险信号。

**任务要求**：
1. 分析文本是否存在风险信号
2. 识别具体的风险类型（如：涉政、敏感词、违规信息、欺诈信息、色情低俗、暴力恐怖等）
3. 给出置信度（0-1之间）

**输出格式**：
请严格按照以下 JSON 格式输出，不要添加任何额外说明：
{
  "has_risk": true/false,
  "risk_labels": ["风险类型1", "风险类型2"],
  "confidence": 0.9
}

**注意事项**：
- has_risk 为布尔值，表示是否存在风险
- risk_labels 为风险类型列表，如果没有风险则为空数组
- confidence 表示风险判断的置信度
- 请保守判断，避免误报
"""
        
        user_content = f"请分析以下文本是否存在风险信号：\n\n{text}"
        
        response = call_llm(llm_service, system_prompt, user_content)
        result = parse_llm_json_response(response)
        
        # 规范化结果
        has_risk = result.get("has_risk", False)
        if isinstance(has_risk, str):
            has_risk = has_risk.lower() == "true"
        
        risk_labels = result.get("risk_labels", [])
        if not isinstance(risk_labels, list):
            risk_labels = []
        
        risk_result = {
            "has_risk": bool(has_risk),
            "risk_labels": [str(label) for label in risk_labels],
            "confidence": float(result.get("confidence", 0.5))
        }
        
        logger.info(f"风险分析完成: has_risk={risk_result['has_risk']}, labels={risk_result['risk_labels']}")
        return risk_result
        
    except (LLMServiceError, AnalysisError):
        raise
    except Exception as e:
        logger.error(f"风险分析失败: {str(e)}", exc_info=True)
        raise AnalysisError(
            message="风险分析失败",
            detail=str(e),
            analysis_type="risk"
        )


def analyze_text(
    text: str,
    analysis_types: List[str],
    llm_service: Dict[str, Any] = None,
    top_k_keywords: int = 10,
    topic_options: List[str] = None,
    intent_options: List[str] = None
) -> Dict[str, Any]:
    """
    文本分析主入口函数
    
    根据指定的分析类型对文本进行分析。
    
    Args:
        text: 待分析的文本
        analysis_types: 分析类型列表
        llm_service: LLM 服务配置（需要 LLM 的分析类型必须提供）
        top_k_keywords: 关键词提取数量
        topic_options: 主题候选列表
        intent_options: 意图候选列表
        
    Returns:
        分析结果字典，包含请求的各类分析结果
        
    Raises:
        LLMServiceError: LLM 服务调用失败
        AnalysisError: 分析处理失败
    """
    # 需要 LLM 的分析类型
    llm_required_types = {"keywords", "topic", "intent", "sentiment", "risk"}
    
    # 检查是否需要 LLM
    needs_llm = bool(set(analysis_types) & llm_required_types)
    if needs_llm and not llm_service:
        raise AnalysisError(
            message="缺少 LLM 服务配置",
            detail=f"分析类型 {set(analysis_types) & llm_required_types} 需要配置 llm_service"
        )
    
    result = {}
    
    # 执行各类分析
    for analysis_type in analysis_types:
        logger.info(f"执行分析类型: {analysis_type}")
        
        if analysis_type == "tokenization":
            result["tokens"] = tokenize(text)
            
        elif analysis_type == "pos_tagging":
            result["pos_tags"] = pos_tag(text)
            
        elif analysis_type == "keywords":
            result["keywords"] = extract_keywords(text, llm_service, top_k_keywords)
            
        elif analysis_type == "topic":
            result["topic"] = identify_topic(text, llm_service, topic_options)
            
        elif analysis_type == "intent":
            result["intent"] = identify_intent(text, llm_service, intent_options)
            
        elif analysis_type == "sentiment":
            result["sentiment"] = analyze_sentiment(text, llm_service)
            
        elif analysis_type == "risk":
            result["risk"] = analyze_risk(text, llm_service)
            
        else:
            logger.warning(f"未知的分析类型: {analysis_type}")
    
    return result
