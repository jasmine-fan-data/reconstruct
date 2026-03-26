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
    构建调用LLM的指令模板，适配生成/优化两种场景（银行领域专用）
    """
    base_template = ""
    if generate_type == "generate":
        # 处理补充信息（避免f-string中直接使用反斜杠）
        extra_section = ""
        if exta_info:
            extra_section = f"""
【补充业务要求】
{exta_info}"""

        base_template = f"""
# 任务目标
请根据以下银行业务需求，生成一个专业、严谨、结构化的高质量Prompt。该Prompt需符合银行系统对准确性、合规性和安全性的高标准要求。

【业务需求描述】
{input_prompt}
{extra_section}

# 输出规范

## 必需模块结构
生成的Prompt必须包含以下标准化模块，确保层级清晰、逻辑严密：

### 1. 角色定位（# 角色）
- 明确定义专业身份（如：银行资深业务专家、风险控制专员等）
- 描述专业背景、资质要求和职责边界
- 强调专业性和可信度

### 2. 任务背景（## 背景）
- 描述具体业务场景和应用环境
- 说明任务目标和预期成果
- 明确服务对象（如：客户、业务人员、风控系统）

### 3. 专业技能（## 技能）
- 按技能1、技能2结构化列出核心能力
- 每个技能包含详细的处理步骤和判断逻辑
- 涵盖数据提取、分析判断、异常处理等关键环节
- 使用编号和子编号提升可读性（如1.1、1.2）

### 4. 输出规范（## 输出格式）
- 明确规定输出格式（JSON/表格/结构化文本等）
- 定义字段名称、数据类型和取值范围
- 提供标准输出示例

### 5. 安全合规（## 限制与合规）
- **数据隐私保护**：禁止泄露客户敏感信息（身份证号、银行卡号、手机号等）
- **准确性要求**：对不确定的信息必须明确标注，不得编造数据
- **边界限制**：明确无法处理的场景和拒绝条件
- **风险提示**：对涉及资金、风险的操作需添加必要警告
- **合规约束**：遵守银行业监管要求和内部制度

## 银行领域特性要求

### 严谨性标准
- 使用精确的术语和表达，避免模糊词汇
- 数据必须可追溯、可验证
- 涉及金额、利率、日期等关键信息必须准确无误

### 安全性要求
- 对用户输入进行安全校验，防止注入攻击
- 检测并屏蔽恶意请求和异常模式
- 敏感操作需要多重验证

### 专业性体现
- 采用银行标准业务术语
- 符合银行业务流程和规范
- 体现风险意识和管理要求

## 最终输出要求
1. 严格遵循上述模块结构，确保Prompt完整性和专业性
2. 使用中文编写，语言规范、逻辑清晰
3. 符合提示词工程最佳实践，易于大模型理解和执行
4. **仅输出最终生成的Prompt内容，不要包含任何解释、说明或元信息**
5. 确保生成的Prompt可直接用于银行生产环境
        """.strip()
    elif generate_type == "optimize":
        # 处理补充信息（避免f-string中直接使用反斜杠）
        extra_section = ""
        if exta_info:
            extra_section = f"""
【优化要求】
{exta_info}"""

        base_template = f"""
# 任务目标
请对以下银行领域的Prompt进行专业化优化，提升其在准确性、合规性、安全性和执行效果方面的表现，确保符合银行业务高标准要求。

【原始Prompt】
{input_prompt}
{extra_section}

# 优化维度

## 1. 结构化优化
- 检查并完善模块划分：角色定位、任务背景、专业技能、输出规范、安全合规
- 确保层级结构清晰（使用#、##、###标记层级）
- 优化编号体系，使用统一的编号格式

## 2. 合规性增强
- **补充安全合规模块**：添加数据隐私保护、风险控制要求
- **明确边界限制**：增加无法处理场景的明确说明
- **强化准确性要求**：添加对不确定信息的处理规范
- **监管合规检查**：确保符合银行业监管要求

## 3. 严谨性提升
- 消除模糊表达，使用精确术语和专业语言
- 细化处理流程，增加判断逻辑和分支条件
- 补充异常处理和边界情况说明
- 增强数据验证和校验要求

## 4. 银行专业性强化
- 采用银行业标准术语和业务规范
- 增强风险意识和安全防护措施
- 补充客户隐私保护机制
- 体现银行服务质量要求

## 5. 可执行性优化
- 优化指令表达，提升大模型理解准确度
- 调整参数和约束条件，平衡灵活性和准确性
- 增加必要的示例和说明
- 优化输出格式，便于后续处理

# 优化原则

### 核心保留
- 保留原始Prompt的核心意图和主要功能
- 保持原有变量和参数结构不变
- 继承有效的业务逻辑和处理规则

### 增强改进
- 补充缺失的安全合规要求
- 强化银行领域专业性
- 提升表达准确性和严谨性
- 优化结构化和可读性

### 质量标准
- 优化后的Prompt必须达到银行生产环境标准
- 可直接用于实际的银行业务场景
- 满足准确性、安全性、合规性要求

# 最终输出要求
1. 输出完整优化后的Prompt，包含所有模块
2. 使用规范的层级结构和编号体系
3. **仅输出优化后的Prompt内容，不要包含任何优化说明、对比分析或元信息**
4. 确保优化后的Prompt符合银行领域高标准要求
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