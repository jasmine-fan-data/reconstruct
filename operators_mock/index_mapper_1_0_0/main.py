# -*- coding: utf-8 -*-

import json
from log import logger
from core import map_kpi_to_index
from response import ResponseCode, ResponseMessage


def run(inputs):
    """
    指标映射算子入口函数
    
    功能：将用户提到的指标名称映射到标准指标ID，支持向量召回+Rerank精排
    
    参数:
        inputs: 输入参数字典
            - kpi_name: 指标名称列表 (必填)
            - emp_id: 员工ID (必填)
            - vector_store: 向量检索库配置 (必填)
            - embedding_service: Embedding服务配置 (必填)
            - rerank_service: Rerank服务配置 (必填)
            - index_config: 索引配置列表 (必填)，格式: [{"index_name": "index1", "top_k": 5}, ...]
            - rerank_num: Rerank后取前N条 (可选，默认5)
            - retrieval_score: 召回相似度阈值 (可选，默认0.7)
    
    返回:
        {
            "code": 200,
            "msg": "请求成功",
            "data": {
                "mapped_indices": [...]
            }
        }
    """
    try:
        # 获取输入参数
        kpi_name = inputs.get("kpi_name") or []
        emp_id = inputs.get("emp_id") or ""
        vector_store = inputs.get("vector_store") or {}
        embedding_service = inputs.get("embedding_service") or {}
        rerank_service = inputs.get("rerank_service") or {}
        index_config = inputs.get("index_config") or []
        rerank_num = inputs.get("rerank_num", 5)
        retrieval_score = inputs.get("retrieval_score", 0.7)
        
        # 参数校验
        if not kpi_name:
            logger.warning("kpi_name为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "指标名称列表不能为空",
                "data": {
                    "mapped_indices": []
                }
            }
        
        if not emp_id:
            logger.warning("emp_id为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "员工ID不能为空",
                "data": {
                    "mapped_indices": []
                }
            }
        
        if not vector_store or not embedding_service or not rerank_service:
            logger.warning("服务配置不完整")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "向量库或服务配置不完整",
                "data": {
                    "mapped_indices": []
                }
            }
        
        if not index_config:
            logger.warning("index_config为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "索引配置列表不能为空",
                "data": {
                    "mapped_indices": []
                }
            }
        
        logger.info(f"开始指标映射，输入指标数量: {len(kpi_name)}, 索引数量: {len(index_config)}")
        
        # 对每个指标进行映射
        all_mapped_indices = []
        
        for kpi_name_item in kpi_name:
            if not kpi_name_item or not kpi_name_item.strip():
                logger.warning(f"跳过空指标名称")
                continue
            
            # 调用核心映射函数
            mapped_results = map_kpi_to_index(
                kpi_name=kpi_name_item.strip(),
                emp_id=emp_id,
                vector_store=vector_store,
                embedding_service=embedding_service,
                rerank_service=rerank_service,
                index_config=index_config,
                rerank_num=rerank_num,
                retrieval_score=retrieval_score
            )
            
            # 添加映射结果（core.py中已限制为rerank_num条）
            if mapped_results:
                all_mapped_indices.extend(mapped_results)
        
        logger.info(f"指标映射完成，成功映射 {len(all_mapped_indices)} 个指标")
        
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "mapped_indices": all_mapped_indices
            }
        }
        
    except Exception:
        logger.exception("index_mapper执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {
                "mapped_indices": []
            }
        }


if __name__ == '__main__':
    # 简单测试用例
    print("=" * 60)
    print("Index Mapper 算子 - 快速测试")
    print("=" * 60)
    
    demo_input = {
          "kpi_name": [
            "流动资产周转率客群均值"
          ],
          "emp_id": "12056243",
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
          "retrieval_score": 0.7
        }
    
    print("\n输入指标:", demo_input["kpi_name"])
    result = run(demo_input)
    print("\n输出结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    
    print("\n" + "=" * 60)
    if result["code"] == 200:
        print(f"[OK] 测试成功！映射了 {len(result['data']['mapped_indices'])} 个指标")
        for idx, item in enumerate(result['data']['mapped_indices'], 1):
            print(f"  {idx}. {item['kpi_name']} ({item['scene_name']}) - score: {item['score']:.2f}")
    else:
        print(f"[FAIL] 测试失败: {result['msg']}")
    print("=" * 60)
    
    print("\n[提示] 运行 'python test_cases.py' 查看完整测试套件")

