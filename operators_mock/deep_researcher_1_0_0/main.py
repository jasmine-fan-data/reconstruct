import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage
from core import agentic_rag_deep_research


def run(inputs: Dict[str, Any]):
    """
    算子入口函数，执行深度研究流程。
    输入输出需与 operator.yml 保持一致。
    """
    try:
        # 从输入中提取参数（与 operator.yml 中 param_id 对应）
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")
        
        # 向量化服务和索引配置
        vector_store = inputs.get("vector_store", {})
        embedding_service = inputs.get("embedding_service", {})
        rerank_service = inputs.get("rerank_service", {})
        index_config = inputs.get("index_config", [])
        rerank_num = inputs.get("rerank_num", 3)
        retrieval_score = inputs.get("retrieval_score", 0.7)
        
        # LLM 服务配置
        llm_service = inputs.get("llm_service", {})
        
        # 深度研究配置（支持用户传入，否则使用默认值）
        deep_research_config = inputs.get("deep_research_config", {})
        
        # 参数校验
        if not messages and not rewritten_query:
            logger.error(f"参数校验失败: 缺少messages或rewritten_query")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }
        
        # 使用重写后的 query，否则使用 messages 中最后一条 user 的 content
        if rewritten_query:
            query = rewritten_query
        else:
            user_msgs = [m.get("content", "") for m in messages if m.get("role") == "user"]
            query = user_msgs[-1] if user_msgs else ""
        
        if not query:
            logger.error(f"参数校验失败: query为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }
        
        logger.info(f"深度研究算子接收查询: {query}")
        
        # 调用深度研究核心函数，传递所有配置
        result = agentic_rag_deep_research(
            query=query,
            llm_config=llm_service,
            deep_research_config=deep_research_config,
            vector_store=vector_store,
            embedding_service=embedding_service,
            rerank_service=rerank_service,
            index_config=index_config,
            rerank_num=rerank_num,
            retrieval_score=retrieval_score
        )
        
        # 格式化响应
        response_data = {
            "answer": result.get("answer", ""),
            "retrieved_items": result.get("retrieved_items", []),
            "plan": result.get("plan", []),
            "intermediate_results": result.get("intermediate_results", {})
        }
        
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": response_data
        }
    
    except Exception as e:
        logger.exception("深度研究算子执行异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == '__main__':
    # 测试用例
    demo_input = {
        "messages": [
            {"role": "user", "content": "养殖行业的研究报告对于普惠业务有什么启示？"}
        ],
        "rewritten_query": "养殖行业融资需求与普惠产品设计",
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
            "ServiceAction": "AIIfcCptyGtwStmSvc",
            "ApiName": "bge-m3-fengxian-new"
          },
        "rerank_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "AIIfcCptyGtwStmSvc",
            "ApiName": "bge-rerank-fengxian-new"
          },
          "index_config": [
            {
              "index_name": "index_metadata",
              "top_k": 5
            }
          ],
        "rerank_num": 3,
        "retrieval_score": 0.7,
        "deep_research_config": {
            "max_total_iterations": 5,
            "max_step_iterations": 2,
            "planning": {
                "min_steps": 3,
                "max_steps": 5
            },
            "reasoning": {
                "max_answer_length": 500
            },
            "answer": {
                "target_length": 800,
                "max_length": 2000
            },
            "replanning": {
                "enable_replan": True,
                "max_replan_count": 2,
                "replan_scope": "remaining"  # 可选: remaining(推荐)/step/reset
            }
        },
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        }

    }
    
    result = run(demo_input)
    print("\n=== 深度研究结果 ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
