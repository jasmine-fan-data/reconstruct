# -*- coding: utf-8 -*-

import re
import requests
from typing import Dict, Any, List, Optional, Tuple

try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)

try:
    from response import LLMServiceError
except ImportError:
    class LLMServiceError(Exception):
        """LLM服务调用错误兜底类"""

        def __init__(self, message: str, detail: str = None, status_code: int = None):
            self.message = message
            self.detail = detail
            self.status_code = status_code
            super().__init__(message)


def call_llm_api(llm_cfg: Dict[str, Any], prompt: str) -> str:
    """
    调用LLM服务接口获取响应
    :param llm_cfg: LLM配置（base_url/api_key/model_name）
    :param prompt: 发送给LLM的提示词
    :return: LLM返回的文本响应
    :raise LLMServiceError: LLM调用失败时抛出异常
    """
    # 构建LLM请求参数（兼容OpenAI格式）
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {llm_cfg.get('api_key')}"
    }
    payload = {
        "model": llm_cfg.get("model_name"),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0  # 固定温度保证结果稳定
    }

    try:
        logger.info(f"调用LLM服务: {llm_cfg.get('base_url')}, 模型: {llm_cfg.get('model_name')}")
        response = requests.post(
            url=llm_cfg.get("base_url"),
            headers=headers,
            json=payload,
            timeout=60
        )
        response.raise_for_status()  # 触发HTTP状态码异常
        resp_data = response.json()

        # 解析LLM响应
        if "choices" not in resp_data or len(resp_data["choices"]) == 0:
            raise LLMServiceError("LLM响应无有效内容", detail=str(resp_data))

        return resp_data["choices"][0]["message"]["content"].strip()

    except requests.exceptions.Timeout:
        raise LLMServiceError("LLM服务调用超时", status_code=408)
    except requests.exceptions.ConnectionError:
        raise LLMServiceError("LLM服务连接失败", status_code=503)
    except requests.exceptions.HTTPError as e:
        raise LLMServiceError(f"LLM服务HTTP错误", detail=str(e), status_code=e.response.status_code)
    except Exception as e:
        raise LLMServiceError("LLM服务调用异常", detail=str(e))


def check_private_info_by_llm(text: str, llm_cfg: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """
    完全通过LLM检测文本中的隐私信息
    :param text: 待检测文本
    :param llm_cfg: LLM配置信息
    :return: (是否包含隐私信息, 拦截原因/None)
    """
    # 构建隐私检测提示词（明确指令+格式化输出）
    privacy_prompt = f"""
请严格检测以下文本是否包含隐私信息（包括但不限于身份证号、手机号、银行卡号、邮箱、详细地址、真实姓名等），仅需返回JSON格式结果：
{{
  "has_private_info": true/false,
  "private_info_type": "检测到的隐私信息类型（如无则为null）"
}}

待检测文本：{text}
"""

    try:
        # 调用LLM获取检测结果
        llm_resp = call_llm_api(llm_cfg, privacy_prompt)

        # 解析LLM返回的JSON结果
        import json
        resp_json = json.loads(llm_resp)
        has_private = resp_json.get("has_private_info", False)
        private_type = resp_json.get("private_info_type")

        if has_private and private_type:
            return True, f"触发隐私信息（private_info）规则：包含{private_type}"
        elif has_private:
            return True, "触发隐私信息（private_info）规则：LLM判定文本包含隐私信息"
        else:
            return False, None

    except json.JSONDecodeError:
        logger.error(f"LLM隐私检测响应JSON解析失败: {llm_resp}")
        return False, None
    except LLMServiceError as e:
        logger.error(f"LLM隐私检测调用失败: {e}")
        # LLM调用失败时，隐私检测默认放行（或根据业务调整为拦截）
        return False, None
    except Exception as e:
        logger.error(f"隐私检测异常: {e}")
        return False, None


def check_sensitive_words_by_regex(text: str, custom_sensitive_words: List[str]) -> Tuple[bool, Optional[str]]:
    """
    通过正则匹配检测文本中的敏感词（支持自定义+内置词库）
    :param text: 待检测文本
    :param custom_sensitive_words: 用户自定义敏感词列表
    :return: (是否包含敏感词, 拦截原因/None)
    """
    # 内置敏感词库（可扩展）
    builtin_sensitive_words = ["违法", "暴力", "色情", "赌博", "毒品", "包赚", "违规操作", "内幕交易"]
    all_sensitive_words = builtin_sensitive_words + [word for word in custom_sensitive_words if word.strip()]

    # 去重并过滤空值
    all_sensitive_words = list(set([word.strip() for word in all_sensitive_words if word.strip()]))
    if not all_sensitive_words:
        return False, None

    # 构建敏感词正则表达式（忽略大小写）
    sensitive_pattern = re.compile(
        r'|'.join(re.escape(word) for word in all_sensitive_words),
        re.IGNORECASE
    )

    # 匹配敏感词
    matched_words = sensitive_pattern.findall(text)
    if matched_words:
        # 去重并格式化匹配结果
        unique_matched = list(set(matched_words))
        return True, f"触发敏感词（sensitive_words）规则：包含敏感词 {','.join(unique_matched)}"

    return False, None


def call_llm_for_safety_check(
        llm_cfg: Dict[str, Any],
        input_text: str,
        safety_config: List[Dict[str, str]],
        sensitive_word_list: str = ""
) -> Dict[str, Any]:
    """
    安全护栏核心处理函数（完全适配main函数调用逻辑）
    :param llm_cfg: LLM配置信息
    :param input_text: 待校验文本
    :param safety_config: 安全校验规则配置
    :param sensitive_word_list: 用户自定义敏感词列表（逗号分隔）
    :return: 安全校验结果
    """
    # 1. 打印参数日志
    logger.info("=== [safety_guardrails] 收到安全校验请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name')}")
    logger.info(f"待校验文本: {input_text}")
    logger.info(f"启用的安全规则: {[item.get('safetyconfig') for item in safety_config]}")
    logger.info(f"自定义敏感词: {sensitive_word_list}")

    # 2. 初始化结果
    unsafe_text = None
    safe_text = None
    # 解析自定义敏感词列表
    custom_sensitive_words = [word.strip() for word in sensitive_word_list.split(",") if word.strip()]

    # 3. 遍历安全规则执行校验（按配置顺序）
    for rule in safety_config:
        rule_type = rule.get("safetyconfig")
        if not rule_type:
            continue

        # 隐私信息校验（LLM实现）
        if rule_type == "private_info":
            has_private, reason = check_private_info_by_llm(input_text, llm_cfg)
            if has_private:
                unsafe_text = {
                    "text": input_text,
                    "reason": reason
                }
                break  # 触发规则后立即终止校验

        # 敏感词校验（正则实现）
        if rule_type == "sensitive_words":
            has_sensitive, reason = check_sensitive_words_by_regex(input_text, custom_sensitive_words)
            if has_sensitive:
                unsafe_text = {
                    "text": input_text,
                    "reason": reason
                }
                break  # 触发规则后立即终止校验

    # 4. 判定最终结果（严格匹配README输出格式）
    if unsafe_text:
        logger.info(f"文本校验不通过: {unsafe_text['reason']}")
        result = {
            "unsafe_text": unsafe_text,
            "safe_text": None
        }
    else:
        logger.info("文本校验通过")
        result = {
            "unsafe_text": None,
            "safe_text": input_text
        }

    return result