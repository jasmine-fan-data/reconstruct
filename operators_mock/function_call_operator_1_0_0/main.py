# -*- coding: utf-8 -*-

import json
from .log import logger
from .core import extract_function_params, group_indices_by_scene
from .time_utils import calculate_time_context
from .response import ResponseCode, ResponseMessage


def run(inputs):
    """
    函数调用算子入口函数
    
    输入参数：
    - rewritten_query: string, 非必填, 问题重写后的输入
    - expanded_queries: array, 非必填, 问题扩展后的输入
    - messages: array, 必填, 用户的原始输入
    - mapped_indices: array, 必填, 指标映射结果（包含场景信息）
    - emp_id: string, 必填, 员工ID
    - sense_list: array, 非必填, 允许查询的口径列表
    - llm_service: json, 必填, LLM服务连接信息
    
    输出参数：
    - function_params: array, 提取的函数参数列表，每个元素包含 function, parameters, scene
    """
    try:
        # 参数提取
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries") or []
        messages = inputs.get("messages") or []
        mapped_indices = inputs.get("mapped_indices") or []
        emp_id = inputs.get("emp_id", "")
        sense_list = inputs.get("sense_list") or []
        llm_service = inputs.get("llm_service") or {}
        
        # 参数校验
        if not messages:
            logger.error("参数校验失败：messages 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：messages 不能为空",
                "data": {
                    "function_params": []
                }
            }
        
        if not llm_service:
            logger.error("参数校验失败：llm_service 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：llm_service 不能为空",
                "data": {
                    "function_params": []
                }
            }
        
        if not mapped_indices:
            logger.warning("mapped_indices 为空，无法提取函数参数")
            return {
                "code": ResponseCode.SUCCESS,
                "msg": "mapped_indices 为空，无法提取函数参数",
                "data": {
                    "function_params": []
                }
            }
        
        # 确定实际使用的查询文本：优先使用 rewritten_query，否则使用 messages 中的最后一条用户消息
        query = rewritten_query
        if not query:
            # 从 messages 中提取最后一条用户消息
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    query = msg.get("content", "")
                    break
        
        if not query:
            logger.error("参数校验失败：无法从 rewritten_query 或 messages 中提取有效的查询内容")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：无法提取有效的查询内容",
                "data": {
                    "function_params": []
                }
            }
        
        # 在算子内计算时间上下文
        time_context = calculate_time_context()
        logger.info(f"计算时间上下文: {time_context}")
        
        # 将指标按场景分组，并根据 sense_list 过滤
        scene_groups = group_indices_by_scene(mapped_indices, sense_list)
        if not scene_groups:
            logger.error("无法从 mapped_indices 中检测到场景")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "无法从 mapped_indices 中检测到场景",
                "data": {
                    "function_params": []
                }
            }
        
        # 打印输入日志
        sense_list_info = f"sense_list: {sense_list}" if sense_list else "sense_list: 未设置（允许所有口径）"
        query_source = "rewritten_query" if rewritten_query else "messages"
        logger.info(f"function_call_operator 输入参数 ===> query: {query} (来源: {query_source}), "
                   f"场景数量: {len(scene_groups)}, mapped_indices: {len(mapped_indices)} 条, "
                   f"expanded_queries: {len(expanded_queries)} 条, "
                   f"emp_id: {emp_id}, {sense_list_info}")
        
        # 串行处理每个场景，收集所有函数调用
        all_function_params = []
        
        for scene, scene_indices in scene_groups.items():
            logger.info(f"处理场景: {scene}, 指标数量: {len(scene_indices)}")
            
            # 执行函数参数提取（每个场景只选择最合适的一个函数）
            scene_function_params = extract_function_params(
                llm_service=llm_service,
                query=query,
                mapped_indices=scene_indices,  # 只传入该场景的指标
                scene=scene,
                time_context=time_context
            )
            
            if scene_function_params:
                logger.info(f"场景 {scene} 提取到 {len(scene_function_params)} 个函数调用")
                all_function_params.extend(scene_function_params)
            else:
                logger.warning(f"场景 {scene} 未提取到函数调用")
        
        # 返回成功结果
        logger.info(f"function_call_operator 总共提取到 {len(all_function_params)} 个函数调用")
        
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "function_params": all_function_params
            }
        }
        
    except Exception as e:
        logger.exception("function_call_operator 执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "function_params": []
            }
        }


if __name__ == '__main__':
    # 测试用例 - 财务分析场景
    demo_input = {
        "rewritten_query": "2023年零售业的营业利润和营业收入怎么样？",
        "expanded_queries": [],
        "messages": [
            {
                "role": "user",
                "content": "今年零售业的营业利润和营业收入"
            }
        ],
        "mapped_indices": [
            {
                "kpi_name": "营业利润行业均值",
                "kpi_id": "COCAZ00010013BA1001M_001",
                "scene": "cwfx_index",
                "scene_name": "上市公司标准值口径",
                "metadata": {
                    "knowledge_content": "营业利润行业均值",
                    "knowledge_id": "COCAZ00010013BA1001M_001",
                    "label_1_id": "cwfx_index",
                    "backup_field1": "万元"
                }
            },
            {
                "kpi_name": "营业收入行业均值",
                "kpi_id": "COCAZ00010013BA1001M_002",
                "scene": "cwfx_index",
                "scene_name": "上市公司标准值口径",
                "metadata": {
                    "knowledge_content": "营业收入行业均值",
                    "knowledge_id": "COCAZ00010013BA1001M_002",
                    "label_1_id": "cwfx_index",
                    "backup_field1": "万元"
                }
            }
        ],
        "emp_id": "12056243",
        "sense_list": ["cwfx_index", "ncma_index"],  # 只允许查询财务分析和管会口径
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        }
    }
    
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))

