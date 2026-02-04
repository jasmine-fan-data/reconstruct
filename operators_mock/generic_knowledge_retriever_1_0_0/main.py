# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage
from core import generic_search


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    通用知识检索算子入口函数
    
    支持多表配置、灵活过滤条件、多种检索策略、阈值控制，
    结果以JSON字符串透传，适配不同表结构。
    
    Args:
        inputs: 输入参数字典，包含：
            - messages: 用户消息历史
            - rewritten_query: 重写后的问题（可选）
            - expanded_queries: 扩展后的问题（可选）
            - vector_store: 向量库连接信息
            - embedding_service: Embedding服务配置
            - index_config: 索引配置列表
              - vector_field: 向量字段名（默认 feature）
              - remove_vector_field: 是否去除向量字段（默认 True）
    
    Returns:
        标准响应结构：
        {
            "code": 200,
            "msg": "请求成功",
            "data": {
                "retrieval_results": [...],
                "total_count": int
            }
        }
    """
    try:
        # 1. 参数解析
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries", [])
        vector_store = inputs.get("vector_store", {})
        embedding_service = inputs.get("embedding_service", {})
        index_config_list = inputs.get("index_config", [])
        
        # 2. 参数校验
        if not messages:
            logger.error("参数校验失败: messages 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败: messages 不能为空",
                "data": {}
            }
        
        if not vector_store:
            logger.error("参数校验失败: vector_store 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败: vector_store 不能为空",
                "data": {}
            }
        
        if not embedding_service:
            logger.error("参数校验失败: embedding_service 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败: embedding_service 不能为空",
                "data": {}
            }
        
        if not index_config_list:
            logger.error("参数校验失败: index_config 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败: index_config 不能为空",
                "data": {}
            }
        
        # 3. 构建查询文本
        # 优先使用 rewritten_query，否则使用 messages 中最后一条 user 的 content
        if rewritten_query:
            query = rewritten_query
        else:
            user_msgs = [m.get("content", "") for m in messages if m.get("role") == "user"]
            query = user_msgs[-1] if user_msgs else ""
        
        if not query:
            logger.error("无法获取有效的查询文本")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败: 无法获取有效的查询文本",
                "data": {}
            }
        
        logger.info(f"开始通用知识检索，查询: {query}")
        logger.info(f"索引配置数量: {len(index_config_list)}")
        
        # 4. 遍历 index_config，对每个索引执行检索
        retrieval_results = []
        total_count = 0
        
        for idx, index_config in enumerate(index_config_list):
            # 确保配置是字典格式
            if isinstance(index_config, dict):
                config = index_config
            else:
                # 兼容处理：如果是其他格式，尝试转换
                config = {
                    "index_name": str(index_config) if index_config else f"index_{idx}",
                    "top_k": 5,
                    "threshold": 0.0,
                    "retrieval_mode": "hybrid",
                    "vector_field": "feature",
                    "remove_vector_field": True,
                    "filter": ""
                }
            
            # 执行检索
            result = generic_search(
                query=query,
                expanded_queries=expanded_queries,
                embedding_service=embedding_service,
                index_config=config
            )
            
            retrieval_results.append(result)
            total_count += result.get("count", 0)
        
        logger.info(f"通用知识检索完成，共检索 {len(retrieval_results)} 个索引，总计 {total_count} 条结果")
        
        # 5. 返回标准响应
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "retrieval_results": retrieval_results,
                "total_count": total_count
            }
        }
    
    except Exception as e:
        logger.exception("generic_knowledge_retriever run() 内发生业务异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {}
        }


if __name__ == '__main__':
    # 测试用例
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡被冻结了怎么办？"}
        ],
        "rewritten_query": "信用卡冻结解除方法",
        "expanded_queries": [
            {"query": "如何解冻信用卡"},
            {"query": "信用卡被冻结的原因"}
        ],
        "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_DB": "index_qa_db",
            "TRS_DATABASE_LICENSE": "xxxx"
        },
        "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "embedding_service",
            "ApiName": "bge-m3-fengxian-new"
        },
        "index_config": [
            {
                "index_name": "knowledge_base_1",
                "top_k": 3,
                "threshold": 0.7,
                "retrieval_mode": "hybrid",
                "vector_field": "feature",
                "remove_vector_field": True,
                "filter": "is_valid='有效'"
            },
            {
                "index_name": "faq_index",
                "top_k": 2,
                "threshold": 0.8,
                "retrieval_mode": "vector",
                "vector_field": "feature",
                "remove_vector_field": True,
                "filter": ""
            }
        ]
    }
    
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
