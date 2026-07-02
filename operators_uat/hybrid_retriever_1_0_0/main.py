import json

from log import logger
#from hybrid_retriever.core import hybrid_search
from core import hybrid_search
from response import ResponseCode, ResponseMessage
from utils import build_effective_query,add_error,get_errors_str
import copy 
from response import ResMsg, ResponseCode, ResponseMessage
def run(inputs):
    resp = ResMsg()
    try:
        # 参数提取
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries", [])
        embedding_service = inputs.get("embedding_service")
        vector_store = inputs.get("vector_store")
        index_config = inputs.get("index_config")
        
        # 参数校验
        if not embedding_service or not index_config or not vector_store:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data
        top_k = index_config[0]["top_k"] 
        embedding_service_new = copy.deepcopy(embedding_service)
        #embedding_service["ModelSDKUrl"] = "http://21.64.210.175/api/esf/gateway"
        embedding_service_new["ModelType"] = "embedding_service"
        embedding_service_new["BranchId"] = "9901"    
        # 使用重写后的 query，否则使用 messages 中最后一条 user 的 content    
        query = build_effective_query(rewritten_query, expanded_queries, messages)    
        vector_params = copy.deepcopy(vector_store)
        vector_params["index"] = index_config[0]["index_name"] 
        vector_params["top_k"] = index_config[0]["top_k"] 
        #vector_params["threshold"] = confidence_threshold #0.5
        vector_params["query"] = query
        # 这里不真正使用 vector_store / index_name，只做模拟，所以取一个最大 top_k 即可
        top_k = vector_params["top_k"]
        log_prefix="【混合检索】"
        candidate_docs = hybrid_search(query, vector_params,top_k, expanded_queries, embedding_service_new, index_config,log_prefix)
        resp.update( code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data = {
                "candidate_docs": candidate_docs
            })
        return resp.data

    except Exception as e:
        logger.exception("hybrid_retriever run() 内发生业务异常")
        add_error(e)
        errors_str = get_errors_str()
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"业务处理失败: {errors_str}" if errors_str else f"业务处理失败: {str(e)}",
            data={"candidate_docs": []}
        )
        return resp.data


if __name__ == '__main__':
    demo_input = {
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "大额存单的利率优惠有哪些",
          "expanded_queries": [
            "目前哪家银行的大额存单利率最高？",
            "大额存单的起存金额和对应利率分别是多少？",
            "定期存款与大额存单相比，哪个利率更优惠？"
          ],
          "vector_store": {                        
            "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
                        "TRS_DATABASE_DB": "kep",
                        "TRS_DATABASE_LICENSE": "nysyo+OHfp5HPzEqFnIIyAsYNRjsCGeWKohjalD4BZ+nIjz5yAll0EHDoHlWpp+4cTmpQw+B+cW8rzMuRPQHRMjoCROiJPxaX0gS2OChIPNC3nrRKtQPHk8sZpJptlpoJubBNti7DIcRkRmXHGUo0GNGiT4ba87gGJKX7jkqVCxyFR12PqGQxPZAGH9g+cmN"
                        },
          "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
            "ApiName": "bge-m3-fengxian-new"
          },
          "index_config": [
            {
              "index_name": "merge_gp_202506185",
              "top_k": 3
            }
          ]
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
print(11)    