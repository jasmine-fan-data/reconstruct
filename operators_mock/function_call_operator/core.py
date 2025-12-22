# -*- coding: utf-8 -*-

import json
import requests
from typing import Dict, Any, List
from log import logger


def request_llm(llm: Dict[str, Any], messages: List[Dict[str, str]], 
                temperature: float = 0.1, tools: List[Dict] = None) -> Dict[str, Any]:
    """
    调用 LLM 服务，支持 Function Call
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
    
    # 如果提供了 tools，则添加到请求中
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    
    logger.info(f"LLM request ===> url: {url}, model: {model}, tools: {len(tools) if tools else 0}")
    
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
        r.raise_for_status()
        return r.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"LLM 请求失败: {str(e)}")
        raise


def get_function_schema(scene: str) -> Dict[str, Any]:
    """
    根据场景获取对应的 Function Schema
    
    参数:
    - scene: 场景标识 (cwfx/cwfxkq/tj_ty/ncma/jg)
    
    返回:
    Function Schema 定义
    """
    schemas = {
        "cwfx": {
            "type": "function",
            "function": {
                "name": "get_index_cwfx",
                "description": "查询除银行业之外的各行各业的财务指标信息，如制造业的行业均值、房地产总资产排名、零售业的平均净利率等",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "kpi_name": {
                            "type": "string",
                            "description": "指标名称，多个指标用逗号分隔"
                        },
                        "statis_dt": {
                            "type": "string",
                            "description": "数据日期，格式YYYYMMDD，多个日期用逗号分隔"
                        },
                        "hy_name": {
                            "type": "string",
                            "description": "行业名称，多个行业用逗号分隔"
                        },
                        "idx_val": {
                            "type": "string",
                            "description": "指标值限制条件，如'>100'、'<1000'、'[100,1000]'"
                        },
                        "orderBy": {
                            "type": "string",
                            "description": "排序方式，如'DESC'降序、'ASC'升序"
                        },
                        "limit": {
                            "type": "string",
                            "description": "返回数量限制"
                        },
                        "meter": {
                            "type": "string",
                            "description": "单位转换，如'亿元'、'万元'"
                        }
                    },
                    "required": ["kpi_name"]
                }
            }
        },
        "cwfxkq": {
            "type": "function",
            "function": {
                "name": "get_index_cwfxkq",
                "description": "查询银行内部客群的财务标准值指标，如某客群的资产收益率、净利润等",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "kpi_name": {
                            "type": "string",
                            "description": "指标名称"
                        },
                        "statis_dt": {
                            "type": "string",
                            "description": "数据日期，格式YYYYMMDD"
                        },
                        "kq_name": {
                            "type": "string",
                            "description": "客群名称"
                        },
                        "hy_name": {
                            "type": "string",
                            "description": "行业名称"
                        }
                    },
                    "required": ["kpi_name"]
                }
            }
        },
        "tj_ty": {
            "type": "function",
            "function": {
                "name": "get_index_tj_ty",
                "description": "查询银行同业对比指标，如各银行的市场份额、存贷款规模等",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "kpi_name": {
                            "type": "string",
                            "description": "指标名称"
                        },
                        "statis_dt": {
                            "type": "string",
                            "description": "数据日期，格式YYYYMMDD"
                        },
                        "bank_name": {
                            "type": "string",
                            "description": "银行名称，多个银行用逗号分隔"
                        },
                        "branch_name": {
                            "type": "string",
                            "description": "分行名称"
                        }
                    },
                    "required": ["kpi_name"]
                }
            }
        },
        "ncma": {
            "type": "function",
            "function": {
                "name": "get_index_ncma",
                "description": "查询银行内部管理会计指标，如各分行的营业收入、成本费用等",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "kpi_name": {
                            "type": "string",
                            "description": "指标名称"
                        },
                        "statis_dt": {
                            "type": "string",
                            "description": "数据日期，格式YYYYMMDD"
                        },
                        "branch_name": {
                            "type": "string",
                            "description": "分行名称"
                        },
                        "department": {
                            "type": "string",
                            "description": "部门名称"
                        }
                    },
                    "required": ["kpi_name"]
                }
            }
        },
        "jg": {
            "type": "function",
            "function": {
                "name": "get_index_jg",
                "description": "查询银行监管报表指标，如资本充足率、不良贷款率等",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "kpi_name": {
                            "type": "string",
                            "description": "指标名称"
                        },
                        "statis_dt": {
                            "type": "string",
                            "description": "数据日期，格式YYYYMMDD"
                        },
                        "report_type": {
                            "type": "string",
                            "description": "报表类型"
                        }
                    },
                    "required": ["kpi_name"]
                }
            }
        }
    }
    
    return schemas.get(scene)


def build_system_prompt(scene: str, time_context: Dict[str, str]) -> str:
    """
    构建 System Prompt
    
    参数:
    - scene: 场景标识
    - time_context: 时间上下文
    
    返回:
    系统提示词
    """
    scene_descriptions = {
        "cwfx": "你是一个专业的财务分析助手，负责帮助用户查询除银行业之外的各行各业的财务指标信息。",
        "cwfxkq": "你是一个专业的客群分析助手，负责帮助用户查询银行内部客群的财务标准值指标。",
        "tj_ty": "你是一个专业的同业分析助手，负责帮助用户查询银行同业对比指标。",
        "ncma": "你是一个专业的管理会计分析助手，负责帮助用户查询银行内部管理会计指标。",
        "jg": "你是一个专业的监管报表分析助手，负责帮助用户查询银行监管报表指标。"
    }
    
    base_prompt = f"""{scene_descriptions.get(scene, "你是一个专业的数据分析助手。")}

你的任务是根据用户的问题和提供的实体信息，准确提取函数调用所需的参数。

## 时间上下文
当前时间参考：
- 今天: {time_context.get("today", "")}
- 昨天: {time_context.get("yesterday", "")}
- 上月末: {time_context.get("last_month_end", "")}
- 上上月末: {time_context.get("last_2month_end", "")}
- 上季末: {time_context.get("last_quarter_end", "")}
- 上上季末: {time_context.get("last_2quarter_end", "")}
- 去年末: {time_context.get("last_year_end", "")}
- 前年末: {time_context.get("last_2year_end", "")}

## 参数提取规则
1. 指标名称(kpi_name): 从用户问题或指标映射结果中提取，多个指标用逗号分隔
2. 数据日期(statis_dt): 将日期转换为YYYYMMDD格式，多个日期用逗号分隔
3. 其他维度: 根据问题中的信息提取行业、客群、银行、分行等维度信息
4. 空值处理: 如果某个参数无法从问题中提取，则留空（空字符串）
5. 参数合并: 相同类型的参数尽量合并为一个函数调用

## 示例
问题: "2023年零售业的营业利润和营业收入怎么样？"
指标: ["营业利润行业均值", "营业收入行业均值"]
应该提取:
{{
  "kpi_name": "营业利润行业均值,营业收入行业均值",
  "statis_dt": "20231231",
  "hy_name": "零售业",
  "idx_val": "",
  "orderBy": "",
  "limit": "",
  "meter": ""
}}
"""
    return base_prompt


def build_user_prompt(query: str, entities: Dict[str, Any], 
                     mapped_indices: List[Dict[str, Any]]) -> str:
    """
    构建 User Prompt
    
    参数:
    - query: 用户问题
    - entities: 实体信息
    - mapped_indices: 指标映射结果
    
    返回:
    用户提示词
    """
    kpi_names = [idx.get("kpi_name", "") for idx in mapped_indices]
    
    prompt = f"""用户问题：{query}

提取的实体信息：
{json.dumps(entities, ensure_ascii=False, indent=2)}

参考指标：
{json.dumps(kpi_names, ensure_ascii=False)}

请根据以上信息，使用函数调用提取所需参数。
"""
    return prompt


def parse_function_call_response(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    解析 LLM 的 Function Call 响应
    
    参数:
    - response: LLM 响应
    
    返回:
    函数参数列表
    """
    function_params = []
    
    try:
        message = response.get("choices", [{}])[0].get("message", {})
        
        # 检查是否有 tool_calls
        tool_calls = message.get("tool_calls", [])
        
        if tool_calls:
            for tool_call in tool_calls:
                func_name = tool_call.get("function", {}).get("name", "")
                arguments_str = tool_call.get("function", {}).get("arguments", "{}")
                
                try:
                    arguments = json.loads(arguments_str)
                except json.JSONDecodeError:
                    logger.warning(f"无法解析函数参数: {arguments_str}")
                    arguments = {}
                
                function_params.append({
                    "function": func_name,
                    "arguments": arguments
                })
        else:
            # 如果没有 tool_calls，尝试从 content 中解析
            content = message.get("content", "")
            if content:
                logger.info(f"未找到 tool_calls，尝试从 content 解析: {content}")
                # 尝试解析 JSON
                try:
                    # 处理可能的 markdown 代码块
                    if "```" in content:
                        lines = content.split("\n")
                        json_lines = []
                        in_code_block = False
                        for line in lines:
                            if line.strip().startswith("```"):
                                in_code_block = not in_code_block
                                continue
                            if in_code_block or not line.strip().startswith("```"):
                                json_lines.append(line)
                        content = "\n".join(json_lines).strip()
                    
                    parsed = json.loads(content)
                    if isinstance(parsed, dict) and "function" in parsed:
                        function_params.append(parsed)
                    elif isinstance(parsed, list):
                        function_params.extend(parsed)
                except json.JSONDecodeError:
                    logger.warning(f"无法从 content 解析函数调用: {content}")
        
    except Exception as e:
        logger.error(f"解析 Function Call 响应失败: {str(e)}")
    
    return function_params


def extract_function_params(
    llm_service: Dict[str, Any],
    query: str,
    entities: Dict[str, Any],
    mapped_indices: List[Dict[str, Any]],
    scene: str,
    time_context: Dict[str, str] = None
) -> List[Dict[str, Any]]:
    """
    使用 LLM Function Call 提取函数参数
    
    参数:
    - llm_service: LLM 服务配置
    - query: 用户问题
    - entities: 实体信息
    - mapped_indices: 指标映射结果
    - scene: 场景标识
    - time_context: 时间上下文
    
    返回:
    函数参数列表
    """
    if not time_context:
        time_context = {}
    
    # 获取场景对应的 Function Schema
    schema = get_function_schema(scene)
    if not schema:
        logger.warning(f"未找到场景 {scene} 的 Function Schema")
        return []
    
    # 构建 System Prompt
    system_prompt = build_system_prompt(scene, time_context)
    
    # 构建 User Prompt
    user_prompt = build_user_prompt(query, entities, mapped_indices)
    
    # 构建消息
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    
    # 调用 LLM
    try:
        response = request_llm(
            llm_service,
            messages,
            temperature=0.1,
            tools=[schema]
        )
        
        logger.info(f"LLM Function Call 响应: {json.dumps(response, ensure_ascii=False)}")
        
        # 解析响应
        function_params = parse_function_call_response(response)
        
        # 验证必填参数
        for param in function_params:
            arguments = param.get("arguments", {})
            if not arguments.get("kpi_name"):
                logger.warning(f"函数调用缺少必填参数 kpi_name: {param}")
        
        return function_params
        
    except Exception as e:
        logger.error(f"Function Call 提取失败: {str(e)}")
        return []

