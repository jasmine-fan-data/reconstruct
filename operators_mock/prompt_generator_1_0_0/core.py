# -*- coding: utf-8 -*-

from typing import Dict, Any
import logging
import requests
import json

# 日志配置
try:
    from log import logger
except ImportError:
    logger = logging.getLogger(__name__)

# 导入自定义异常
try:
    from response import LLMServiceError, AnalysisError
except ImportError:
    # 兼容异常导入失败的情况
    class LLMServiceError(Exception):
        pass


    class AnalysisError(Exception):
        pass


def build_prompt_template(input_prompt: str, generate_type: str, exta_info: str = None) -> str:
    """
    构建调用LLM的指令模板，适配生成/优化两种场景
    """
    base_template = ""
    if generate_type == "generate":
        base_template = f"""
请根据以下任务描述，生成一个高质量、结构化的Prompt：

【任务描述】
{input_prompt}

{"【补充要求】" + exta_info if exta_info else ""}

【输出要求】
1. Prompt需包含角色、任务、要求三个核心模块
2. 语言规范、逻辑清晰，符合大模型提示词工程最佳实践
3. 仅返回最终生成的Prompt内容，不要额外解释
        """.strip()
    elif generate_type == "optimize":
        base_template = f"""
请优化以下基础Prompt，提升其在大模型中的执行效果：

【原始Prompt】
{input_prompt}

{"【优化要求】" + exta_info if exta_info else ""}

【输出要求】
1. 保留核心意图，优化语言表达和结构
2. 补充必要的角色定义、任务边界、输出规范
3. 仅返回优化后的Prompt内容，不要额外解释
        """.strip()
    return base_template


def call_llm_for_prompt(
        llm_cfg: Dict[str, Any],
        input_prompt: str,
        generate_type: str,
        exta_info: str = None
):
    """
    真实调用LLM服务生成/优化Prompt的核心函数
    Args:
        llm_cfg: LLM调用配置，包含base_url/api_key/model_name
        input_prompt: 原始任务描述/待优化提示词
        generate_type: 任务类型（generate/optimize）
        exta_info: 补充信息（可选）
    Returns:
        dict: 包含generate_prompt字段的结果
    Raises:
        LLMServiceError: LLM服务调用失败时抛出
        AnalysisError: Prompt生成/优化结果解析失败时抛出
    """
    # 1. 校验入参
    if not all([llm_cfg.get("base_url"), llm_cfg.get("api_key"), llm_cfg.get("model_name")]):
        raise LLMServiceError(
            message="LLM配置不完整",
            detail=f"缺少必要配置项：base_url={llm_cfg.get('base_url')}, api_key={bool(llm_cfg.get('api_key'))}, model_name={llm_cfg.get('model_name')}"
        )

    # 2. 构建调用LLM的指令
    prompt = build_prompt_template(input_prompt, generate_type, exta_info)
    logger.info(f"=== [prompt_generator] 构建的LLM指令 ===\n{prompt}")

    # 3. 构造LLM请求参数（兼容OpenAI接口规范）
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {llm_cfg['api_key']}"
    }

    payload = {
        "model": llm_cfg["model_name"],
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.7,  # 适中的随机性，保证生成质量
        "max_tokens": 2000,  # 足够的长度容纳Prompt
    }

    # 4. 调用LLM服务
    try:
        logger.info(f"调用LLM服务: {llm_cfg['base_url']}, 模型: {llm_cfg['model_name']}")
        response = requests.post(
            url=llm_cfg["base_url"],
            headers=headers,
            data=json.dumps(payload, ensure_ascii=False),
            timeout=30  # 设置30秒超时
        )
        # 检查HTTP状态码
        response.raise_for_status()
    except requests.exceptions.Timeout:
        raise LLMServiceError(
            message="LLM服务调用超时",
            detail=f"连接{llm_cfg['base_url']}超时（30秒）",
            status_code=408
        )
    except requests.exceptions.ConnectionError:
        raise LLMServiceError(
            message="LLM服务连接失败",
            detail=f"无法连接到{llm_cfg['base_url']}，请检查服务地址是否正确",
            status_code=503
        )
    except requests.exceptions.HTTPError as e:
        raise LLMServiceError(
            message="LLM服务返回错误",
            detail=f"HTTP错误: {str(e)}, 响应内容: {response.text if 'response' in locals() else '无'}",
            status_code=response.status_code if 'response' in locals() else None
        )
    except Exception as e:
        raise LLMServiceError(
            message="LLM服务调用异常",
            detail=f"未知异常: {str(e)}"
        )

    # 5. 解析LLM响应
    try:
        resp_json = response.json()
        # 提取生成的内容（兼容OpenAI格式）
        if "choices" not in resp_json or len(resp_json["choices"]) == 0:
            raise AnalysisError(
                message="LLM响应格式异常",
                detail=f"响应中无choices字段: {resp_json}",
                analysis_type=generate_type
            )

        generate_prompt = resp_json["choices"][0]["message"]["content"].strip()

        if not generate_prompt:
            raise AnalysisError(
                message="Prompt生成/优化结果为空",
                detail=f"LLM返回空内容，原始响应: {resp_json}",
                analysis_type=generate_type
            )

        logger.info(f"=== [prompt_generator] {generate_type}成功 ===")
        return {
            "generate_prompt": generate_prompt
        }
    except KeyError as e:
        raise AnalysisError(
            message="LLM响应解析失败",
            detail=f"缺少关键字段: {str(e)}, 响应内容: {resp_json}",
            analysis_type=generate_type
        )
    except json.JSONDecodeError:
        raise AnalysisError(
            message="LLM响应不是有效的JSON格式",
            detail=f"响应内容: {response.text}",
            analysis_type=generate_type
        )
    except Exception as e:
        raise AnalysisError(
            message="Prompt结果解析异常",
            detail=f"未知异常: {str(e)}, 响应内容: {response.text}",
            analysis_type=generate_type
        )