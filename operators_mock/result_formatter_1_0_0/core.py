# -*- coding: utf-8 -*-

import pandas as pd
import requests
import uuid
from typing import List, Dict, Any
from .log import logger


# 场景名称映射：scene标识 -> 中文描述
SCENE_NAME_MAPPING = {
    'ncma_index': '内部经营指标口径，来源于管理会计系统',
    'cwfx_index': '上市公司标准值口径，来源于财务分析组件',
    'cwfxkq_index': '行内客户标准值口径，来源于财务分析组件',
    'jg_index': '监管指标口径，来源于金融监管统计报送系统',
    'tj_ty_index': '同业指标口径，来源于金融监管统计报送系统'
}


class LLMServiceError(Exception):
    """LLM服务调用异常"""
    pass


def convert_to_markdown(data_list: List[Dict[str, Any]]) -> str:
    """
    将数据列表转换为Markdown表格

    参数：
        data_list: 数据列表，每个元素是一个字典

    返回：
        str: Markdown格式的表格字符串
    """
    if not data_list:
        return ""

    try:
        # 如果 data_list 是字符串，先解析为列表
        if isinstance(data_list, str):
            import json
            data_list = json.loads(data_list)

        # 转换为DataFrame
        df = pd.DataFrame(data_list)

        # 手动生成Markdown表格（不依赖tabulate）
        # 获取列名
        columns = df.columns.tolist()

        # 构建表头行
        header = "| " + " | ".join(str(col) for col in columns) + " |"

        # 构建分隔行
        separator = "| " + " | ".join("---" for _ in columns) + " |"

        # 构建数据行
        rows = []
        for _, row in df.iterrows():
            row_str = "| " + " | ".join(str(val) if val is not None else "" for val in row) + " |"
            rows.append(row_str)

        # 组合成完整的Markdown表格
        markdown_table = "\n".join([header, separator] + rows)

        return markdown_table

    except Exception as e:
        logger.error(f"转换Markdown表格失败: {e}")
        return ""


def build_tables_content(index_query_result: List[Dict[str, Any]]) -> str:
    """
    构建所有场景的表格内容

    参数：
        index_query_result: index_query_caller的输出结果列表

    返回：
        str: 合并的Markdown表格内容
    """
    import json
    table_parts = []

    logger.info(f"开始构建表格内容，共 {len(index_query_result)} 个场景")

    for idx, item in enumerate(index_query_result):
        scene = item.get("scene", "")
        data = item.get("data", [])
        request_type = item.get("request_type", "")

        # 数据验证
        if not scene:
            logger.warning(f"第 {idx + 1} 项数据缺少 scene 字段，跳过")
            continue

        if not data:
            logger.warning(f"场景 [{scene}] 的 data 为空，跳过")
            continue

        # 解析 JSON 字符串为列表
        try:
            if isinstance(data, str):
                data_list = json.loads(data)
            else:
                data_list = data
        except Exception as e:
            logger.error(f"场景 [{scene}] 的 data 解析失败: {e}")
            continue

        if not isinstance(data_list, list) or len(data_list) == 0:
            logger.warning(f"场景 [{scene}] 解析后的 data_list 为空，跳过")
            continue

        logger.debug(f"处理场景 [{scene}]，接口类型: {request_type}，数据行数: {len(data_list)}")

        # 获取场景名称
        scene_name = SCENE_NAME_MAPPING.get(scene, f"未知场景({scene})")

        # 转换为Markdown表格
        markdown_table = convert_to_markdown(data_list)

        if markdown_table:
            # 组合：场景名称 + 表格
            table_parts.append(f"**{scene_name}**\n\n{markdown_table}")
            logger.info(f"场景 [{scene}] 表格构建成功，数据行数: {len(data_list)}")

    # 用双换行分隔不同场景的表格
    full_content = "\n\n".join(table_parts)

    logger.info(f"表格内容构建完成，共 {len(table_parts)} 个有效场景")

    return full_content


def format_scene_result(scene: str, data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    格式化单个场景的查询结果

    参数：
        scene: 场景标识
        data: 数据列表或JSON字符串

    返回：
        dict: 格式化后的结果，包含 content_no, content, score
    """
    import json
    # 获取场景中文名称
    scene_name = SCENE_NAME_MAPPING.get(scene, f"未知场景({scene})")

    # 解析数据
    try:
        if isinstance(data, str):
            data_list = json.loads(data)
        else:
            data_list = data
    except Exception as e:
        logger.error(f"场景 [{scene}] 的数据解析失败: {e}")
        return None

    # 转换数据为Markdown表格
    markdown_table = convert_to_markdown(data_list)

    if not markdown_table:
        logger.warning(f"场景 [{scene}] 的数据转换为Markdown失败")
        return None

    # 组合内容：场景名称（加粗）+ 换行 + Markdown表格
    content = f"**{scene_name}**\n\n{markdown_table}"

    logger.info(f"场景 [{scene}] 格式化成功，数据行数: {len(data_list)}")

    return {
        "content_no": scene,
        "content": content,
        "score": 1.0  # 精确查询结果，默认评分为1.0
    }

def call_llm_for_answer(
    llm_service: Dict[str, Any],
    messages: List[Dict[str, Any]],
    tables_content: str
) -> Dict[str, Any]:
    """
    调用LLM生成最终回答
    
    参数：
        llm_service: LLM服务配置
        messages: 用户对话历史
        tables_content: 表格内容
    
    返回：
        dict: LLM响应结果（OpenAI格式）
    """
    base_url = llm_service.get("base_url", "")
    api_key = llm_service.get("api_key", "")
    model_name = llm_service.get("model_name", "qwen2.5-72b")
    
    if not base_url:
        raise LLMServiceError("llm_service.base_url 不能为空")
    
    if not api_key:
        raise LLMServiceError("llm_service.api_key 不能为空")
    
    base_url = base_url.rstrip("/")
    if base_url.endswith("/chat/completions"):
        url = base_url
    else:
        url = base_url + "/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    # 构建系统提示词
    system_prompt = (
        "你是一名专业的金融数据分析助手。请根据用户的问题和提供的指标查询结果，"
        "生成准确、专业的自然语言回答。回答应该：\n"
        "1. 直接回答用户的问题，给出关键数据\n"
        "2. 语言简洁清晰，重点突出\n"
        "3. 在回答后附带完整的表格数据供用户参考\n"
        "4. 如果有多个场景的数据，分别说明"
    )
    
    # 构建用户提示词
    user_content = f"查询结果如下：\n\n{tables_content}\n\n请根据以上数据回答用户的问题。"
    
    # 构建完整的消息列表
    full_messages = [
        {"role": "system", "content": system_prompt}
    ]
    
    # 添加历史对话
    if messages:
        full_messages.extend(messages)
    
    # 添加当前查询结果
    full_messages.append({
        "role": "user",
        "content": user_content
    })
    
    payload = {
        "model": model_name,
        "messages": full_messages,
        "temperature": llm_service.get("temperature", 0.3),
        "stream": False
    }
    
    logger.info(f"调用LLM服务: {url}, 模型: {model_name}")
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=60)
        
        if response.status_code != 200:
            error_msg = f"LLM服务调用失败: {response.status_code} - {response.text}"
            logger.error(error_msg)
            raise LLMServiceError(error_msg)
        
        result = response.json()
        logger.info(f"LLM调用成功，生成内容长度: {len(result.get('choices', [{}])[0].get('message', {}).get('content', ''))}")
        
        return result
        
    except requests.exceptions.Timeout:
        raise LLMServiceError("LLM服务调用超时")
    except requests.exceptions.RequestException as e:
        raise LLMServiceError(f"LLM服务调用异常: {str(e)}")


def generate_answer_with_tables(
    messages: List[Dict[str, Any]],
    index_query_result: List[Dict[str, Any]],
    llm_service: Dict[str, Any]
) -> Dict[str, Any]:
    """
    根据查询结果生成带表格的LLM回答
    
    参数：
        messages: 用户对话历史
        index_query_result: 指标查询结果
        llm_service: LLM服务配置
    
    返回：
        dict: 标准的OpenAI格式响应，包含LLM回答和表格
    """
    # 1. 构建表格内容
    tables_content = build_tables_content(index_query_result)
    
    if not tables_content:
        logger.warning("表格内容为空，无法生成回答")
        # 返回一个默认响应
        return {
            "id": f"chatcmpl-{uuid.uuid4()}",
            "object": "chat.completion",
            "model": llm_service.get("model_name", "qwen2.5-72b"),
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "抱歉，未能查询到相关数据。",
                    "reference": []
                },
                "finish_reason": "stop"
            }],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            }
        }
    
    # 2. 调用LLM生成回答
    try:
        llm_response = call_llm_for_answer(llm_service, messages, tables_content)
    except LLMServiceError as e:
        logger.error(f"LLM调用失败: {e}")
        # 返回一个包含表格但没有LLM回答的响应
        return {
            "id": f"chatcmpl-{uuid.uuid4()}",
            "object": "chat.completion",
            "model": llm_service.get("model_name", "qwen2.5-72b"),
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": f"以下是查询结果：\n\n{tables_content}",
                    "reference": []
                },
                "finish_reason": "stop"
            }],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            }
        }
    
    # 3. 在LLM回答后附加表格内容
    choices = llm_response.get("choices", [])
    if choices and "message" in choices[0]:
        message = choices[0]["message"]
        original_content = message.get("content", "")
        
        # 将LLM的回答和表格合并
        # 如果LLM回答中已经包含了表格，则不重复添加
        if tables_content not in original_content:
            combined_content = f"{original_content}\n\n{tables_content}"
        else:
            combined_content = original_content
        
        message["content"] = combined_content
        
        # 设置reference为空列表（指标查询场景不需要文档引用）
        message["reference"] = []
        
        choices[0]["message"] = message
        llm_response["choices"] = choices
    
    logger.info("回答生成成功，已附加表格内容")
    
    return llm_response
