## 0. 变更说明

相较于一期，接口发生的变化如下：

- 输入、输出的结构有所调整
- 算子支持指定具体版本
- 支持了算子的单独调试（独立接口）
- 去除了模板的流式支持（暂时用不到）

## 1. 算子调试

### 1.1 接口请求

```shell
$ curl -X POST http://127.0.0.1:8000/runtime/operator/execute \
  -H "Content-Type: application/json" \
  -d @test_operators.json | jq '.'
```

test_operators.json的内容：

```json
{
    "trace_id": "trace_1763913018290_4451dda2",
    "operator_id": "21f919cdfb1f83655474052df2429f25",
    "operator_code": "query_rewriter",
    "operator_name": "重写扩展算子",
    "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9",
    "operator_version": "1.0.0",
    "published_path": "operators/query_rewriter_1_0_0.zip",
    "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
    "operators_type_name": "知识问答类别",
    "inputs": {
        "messages": [
            {
                "role": "user",
                "content": "我想办理大额存单，有什么利率优惠吗？"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "rewrite_rounds": 2,
        "expand_size": 3
    }
}
```

### 1.2 接口返回

```json
{
  "code": 200,
  "message": "ok",
  "data": {
    "run_id": "run-1767073402364",
    "trace_id": "trace_1763913018290_4451dda2",
    "status": "success",
    "start_time": "2025-12-30 13:43:22",
    "end_time": "2025-12-30 13:43:31",
    "latency_ms": 9408,
    "operator_code": "query_rewriter",
    "operator_type": "知识问答类别",
    "operator_version": "1.0.0",
    "output": {
      "code": 200,
      "msg": "请求成功",
      "data": {
        "rewritten_query": "办理大额存单 利率优惠",
        "expanded_queries": [
          {
            "query": "办理大额定期存款有哪些利率优惠？"
          },
          {
            "query": "如何申请大额存单享受优惠利率？"
          },
          {
            "query": "哪家银行的大额存单利率有特别优惠？"
          }
        ]
      }
    },
    "inputs": {
      "messages": [
        {
          "role": "user",
          "content": "我想办理大额存单，有什么利率优惠吗？"
        }
      ],
      "llm_service": {
        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
        "model_name": "Qwen/Qwen3-14B"
      },
      "rewrite_rounds": 2,
      "expand_size": 3
    },
    "logs": [
      {
        "node": "query_rewriter",
        "node_id": "query_rewriter_1767073402",
        "operator_id": "21f919cdfb1f83655474052df2429f25",
        "operator_code": "query_rewriter",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 9408,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          },
          "rewrite_rounds": 2,
          "expand_size": 3
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "rewritten_query": "办理大额存单 利率优惠",
            "expanded_queries": [
              {
                "query": "办理大额定期存款有哪些利率优惠？"
              },
              {
                "query": "如何申请大额存单享受优惠利率？"
              },
              {
                "query": "哪家银行的大额存单利率有特别优惠？"
              }
            ]
          }
        },
        "start_time": "2025-12-30 13:43:22",
        "end_time": "2025-12-30 13:43:31",
        "is_final_output": false
      }
    ],
    "error": null
  }
}
```

## 2. 模板调试

### 2.1 接口请求

测试脚本：

```shell
$ curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @test_template_v2.json | jq '.
```

若要修改测试问题，修改 test_template_v2.json 的 messages 参数即可。

```
1、走开放域：介绍一下量子计算
2、走FAQ：银行卡密码忘了怎么办？
3、走混合检索：如何办理信用卡？
4、走指标查询：查询2023年通用设备制造业小型企业的流动资产周转率客群均值
```

test_template_v2.json的内容：

```json
{
    "trace_id": "trace_1763913018290_4451dda2",
    "template": {
        "id": "2233e0f6068da2267fd2cd03ee2ba923",
        "name": "二期问答编排模板",
        "description": "完整的问答编排流程，包含开放问答、知识问答、指标问答三个意图分支",
        "version": "1.0.0"
    },
    "messages": [
        {
            "role": "user",
            "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"
        }
    ],
    "flow_json": {
        "nodes": [
            {
                "id": "n1_query_rewriter",
                "name": "查询重写器",
                "operator_id": "21f919cdfb1f83655474052df2429f25",
                "operator_code": "query_rewriter",
                "operator_name": "重写扩展算子",
                "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9",
                "operator_version": "1.0.0",
                "published_path": "operators/query_rewriter_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                        "model_name": "Qwen/Qwen3-14B"
                    },
                    "rewrite_rounds": 2,
                    "expand_size": 3
                }
            },
            {
                "id": "n2_intent_classifier",
                "name": "意图分类器",
                "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6",
                "operator_code": "intent_classifier",
                "operator_name": "意图识别算子",
                "operator_version_id": "07a19001d11a426654dcc92093d15929",
                "operator_version": "1.0.0",
                "published_path": "operators/intent_classifier_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                        "model_name": "Qwen/Qwen3-14B"
                    },
                    "intents": [
                        "open_domain",
                        "knowledge_base",
                        "index_base"
                    ]
                }
            },
            {
                "id": "n3_open_domain_answer",
                "name": "开放域回答",
                "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
                "operator_code": "answer_aggregator",
                "operator_name": "答案聚合算子",
                "operator_version_id": "8d98a9fa842866a161708abf91de508f",
                "operator_version": "1.0.0",
                "published_path": "operators/answer_aggregator_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "candidate_docs": [],
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                        "model_name": "Qwen/Qwen3-14B"
                    }
                }
            },
            {
                "id": "n4_faq_retriever",
                "name": "FAQ检索器",
                "operator_id": "af4693a4e007f03c1fea47cded2b64e1",
                "operator_code": "faq_retriever",
                "operator_name": "FAQ检索算子",
                "operator_version_id": "92dce379327f8423fb5dc5e18c15901a",
                "operator_version": "1.0.0",
                "published_path": "operators/faq_retriever_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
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
                        "ServiceAction": "sk-xxxx",
                        "ApiName": "bge-m3-fengxian-new"
                    },
                    "index_config": [
                        {
                            "index_name": "bank_faq_index",
                            "top_k": 5
                        }
                    ],
                    "confidence_threshold": 0.85
                }
            },
            {
                "id": "n5_faq_answer",
                "name": "FAQ回答生成",
                "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
                "operator_code": "answer_aggregator",
                "operator_name": "答案聚合算子",
                "operator_version_id": "8d98a9fa842866a161708abf91de508f",
                "operator_version": "1.0.0",
                "published_path": "operators/answer_aggregator_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "candidate_docs": "${n4_faq_retriever.data.candidates}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                        "model_name": "Qwen/Qwen3-14B"
                    }
                }
            },
            {
                "id": "n6_hybrid_retriever",
                "name": "混合检索器",
                "operator_id": "8cd2937b5b1df843febb93ce9cc57f30",
                "operator_code": "hybrid_retriever",
                "operator_name": "混合检索算子",
                "operator_version_id": "3c634bcde8b64b1b2ad4cf7a846ed436",
                "operator_version": "1.0.0",
                "published_path": "operators/hybrid_retriever_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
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
                        "ServiceAction": "sk-xxxx",
                        "ApiName": "bge-m3-fengxian-new"
                    },
                    "index_config": [
                        {
                            "index_name": "document_index1",
                            "top_k": 10
                        }
                    ]
                }
            },
            {
                "id": "n7_reranker",
                "name": "文档重排器",
                "operator_id": "25e34d1523f7fecfd6bed66006aad381",
                "operator_code": "doc_reranker",
                "operator_name": "重排序算子",
                "operator_version_id": "6c33ff4356f746c5c3af727154392250",
                "operator_version": "1.0.0",
                "published_path": "operators/doc_reranker_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "candidate_docs": "${n6_hybrid_retriever.data.candidate_docs}",
                    "rerank_service": {
                        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
                        "SourceSysId": "05600004",
                        "ConsumerId": "10890001",
                        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
                        "ServiceAction": "sk-xxxx",
                        "ApiName": "bge-rerank-fengxian-new"
                    },
                    "top_k": 5
                }
            },
            {
                "id": "n8_data_filter",
                "name": "数据过滤器",
                "operator_id": "6d766ed7b946ed28e52fa7301a64730c",
                "operator_code": "data_filter",
                "operator_name": "筛选过滤算子",
                "operator_version_id": "ec43d2e105e5f5655dab5f97e04c91c7",
                "operator_version": "1.0.0",
                "published_path": "operators/data_filter_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "candidate_docs": "${n7_reranker.data.candidate_docs}",
                    "filter_types": [
                        "relevance",
                        "compliance"
                    ]
                }
            },
            {
                "id": "n9_hybrid_answer",
                "name": "混合回答生成",
                "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
                "operator_code": "answer_aggregator",
                "operator_name": "答案聚合算子",
                "operator_version_id": "8d98a9fa842866a161708abf91de508f",
                "operator_version": "1.0.0",
                "published_path": "operators/answer_aggregator_1_0_0.zip",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "candidate_docs": "${n8_data_filter.data.candidate_docs}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                        "model_name": "Qwen/Qwen3-14B"
                    }
                }
            },
            {
                "id": "n10_entity_extractor",
                "name": "实体抽取器",
                "operator_id": "7c6e92afd2b60dcf293b0ec060d1e0e9",
                "operator_code": "entity_extractor",
                "operator_name": "实体抽取算子",
                "operator_version_id": "3f94b4a818daa2bd449b848a7991b689",
                "operator_version": "1.0.0",
                "published_path": "operators/entity_extractor_1_0_0.zip",
                "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
                "operators_type_name": "指标问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                        "model_name": "Qwen/Qwen3-14B"
                    }
                }
            },
            {
                "id": "n11_index_mapper",
                "name": "指标映射器",
                "operator_id": "5dda5e8f1bc4b1b6ac3b9df285e94c4e",
                "operator_code": "index_mapper",
                "operator_name": "指标映射算子",
                "operator_version_id": "04873aa129b919d255b6ae3242be22a3",
                "operator_version": "1.0.0",
                "published_path": "operators/index_mapper_1_0_0.zip",
                "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
                "operators_type_name": "指标问答类别",
                "inputs": {
                    "kpi_name": "${n10_entity_extractor.data.kpi_name}",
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
            },
            {
                "id": "n12_function_call_operator",
                "name": "函数调用器",
                "operator_id": "118d5de0f70361888e21725a868bba3e",
                "operator_code": "function_call_operator",
                "operator_name": "函数调用算子",
                "operator_version_id": "847c2b2d03193c126499926a3120ab94",
                "operator_version": "1.0.0",
                "published_path": "operators/function_call_operator_1_0_0.zip",
                "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
                "operators_type_name": "指标问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "mapped_indices": "${n11_index_mapper.data.mapped_indices}",
                    "emp_id": "12056243",
                    "sense_list": [],
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                        "model_name": "Qwen/Qwen3-14B"
                    }
                }
            },
            {
                "id": "n13_parameter_normalizer",
                "name": "参数标准化器",
                "operator_id": "a572b520b3a9309214f5d0795eb3effd",
                "operator_code": "parameter_normalizer",
                "operator_name": "参数标准化算子",
                "operator_version_id": "ed1db2902a886f04eabc06a731d9c705",
                "operator_version": "1.0.0",
                "published_path": "operators/parameter_normalizer_1_0_0.zip",
                "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
                "operators_type_name": "指标问答类别",
                "inputs": {
                    "function_params": "${n12_function_call_operator.data.function_params}",
                    "mapped_indices": "${n11_index_mapper.data.mapped_indices}",
                    "emp_id": "12056243",
                    "vector_store": {
                        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                        "TRS_DATABASE_DB": "index_qa_db",
                        "TRS_DATABASE_LICENSE": "xxxx"
                    },
                    "index_config": [
                        {
                            "index_name": "entity_mapping",
                            "top_k": 5
                        }
                    ],
                    "embedding_service": {
                        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
                        "SourceSysId": "05600004",
                        "ConsumerId": "10890001",
                        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
                        "ServiceAction": "AIIfcCptyGtwStmSvc",
                        "ApiName": "bge-m3-fengxian-new"
                    }
                }
            },
            {
                "id": "n14_index_query_caller",
                "name": "指标查询调用器",
                "operator_id": "f698c64b0e92cbed83cf8e1d895b30eb",
                "operator_code": "index_query_caller",
                "operator_name": "查询调用算子",
                "operator_version_id": "be6191f127868b02711185e557ef7a5b",
                "operator_version": "1.0.0",
                "published_path": "operators/index_query_caller_1_0_0.zip",
                "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
                "operators_type_name": "指标问答类别",
                "inputs": {
                    "api_requests": "${n13_parameter_normalizer.data.api_requests}",
                    "entities_mapping": "${n13_parameter_normalizer.data.entities_mapping}",
                    "emp_id": "12056243",
                    "mdi_service": {
                        "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
                        "source_sys_id": "03650004",
                        "consumer_id": "05600004",
                        "rule_name": "get_mdi_index",
                        "token": "mdi_token_xxxx"
                    },
                    "ggxx_service": {
                        "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
                        "source_sys_id": "03650005",
                        "consumer_id": "05600005",
                        "rule_name": "get_ggxx_index",
                        "token": "ggxx_token_yyyy"
                    },
                    "call_esf_url": "http://localhost:8080",
                    "max_retry": 3,
                    "enable_fallback": true
                }
            },
            {
                "id": "n15_result_formatter",
                "name": "结果格式化器",
                "operator_id": "58aed362fa8831a85babd0e99ee8ca22",
                "operator_code": "result_formatter",
                "operator_name": "结果格式化算子",
                "operator_version_id": "40178784736aa27d2634632a1257f45a",
                "operator_version": "1.0.0",
                "published_path": "operators/result_formatter_1_0_0.zip",
                "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
                "operators_type_name": "指标问答类别",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "query_result": "${n14_index_query_caller.data.query_result}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                        "model_name": "Qwen/Qwen3-14B"
                    }
                }
            }
        ],
        "edges": [
            {
                "source": "n1_query_rewriter",
                "target": "n2_intent_classifier"
            },
            {
                "source": "n2_intent_classifier",
                "target": "n3_open_domain_answer",
                "condition": "data.intent_label == 'open_domain'"
            },
            {
                "source": "n2_intent_classifier",
                "target": "n4_faq_retriever",
                "condition": "data.intent_label == 'knowledge_base'"
            },
            {
                "source": "n4_faq_retriever",
                "target": "n5_faq_answer",
                "condition": "data.hit == True"
            },
            {
                "source": "n4_faq_retriever",
                "target": "n6_hybrid_retriever",
                "condition": "data.hit == False"
            },
            {
                "source": "n6_hybrid_retriever",
                "target": "n7_reranker"
            },
            {
                "source": "n7_reranker",
                "target": "n8_data_filter"
            },
            {
                "source": "n8_data_filter",
                "target": "n9_hybrid_answer"
            },
            {
                "source": "n2_intent_classifier",
                "target": "n10_entity_extractor",
                "condition": "data.intent_label == 'index_base'"
            },
            {
                "source": "n10_entity_extractor",
                "target": "n11_index_mapper"
            },
            {
                "source": "n11_index_mapper",
                "target": "n12_function_call_operator"
            },
            {
                "source": "n12_function_call_operator",
                "target": "n13_parameter_normalizer"
            },
            {
                "source": "n13_parameter_normalizer",
                "target": "n14_index_query_caller"
            },
            {
                "source": "n14_index_query_caller",
                "target": "n15_result_formatter"
            }
        ],
        "entry_node": [
            {
                "node_id": "n1_query_rewriter",
                "operator_code": "query_rewriter"
            }
        ],
        "output_nodes": [
            {
                "node_id": "n3_open_domain_answer",
                "operator_code": "answer_aggregator"
            },
            {
                "node_id": "n5_faq_answer",
                "operator_code": "answer_aggregator"
            },
            {
                "node_id": "n9_hybrid_answer",
                "operator_code": "answer_aggregator"
            },
            {
                "node_id": "n15_result_formatter",
                "operator_code": "result_formatter"
            }
        ]
    }
}
```

### 2.2 接口返回

```json
{
  "code": 200,
  "message": "ok",
  "data": {
    "run_id": "run-1767677761338-a4afc325",
    "trace_id": "trace_1763913018290_4451dda2",
    "status": "success",
    "start_time": "2026-01-06 13:36:01",
    "end_time": "2026-01-06 13:36:47",
    "latency_ms": 45666,
    "messages": [
      {
        "role": "user",
        "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"
      }
    ],
    "output": {
      "id": "019b91cea4bfe2e01bcbd5dfe9e22d1a",
      "object": "chat.completion",
      "created": 1767677797,
      "model": "Qwen/Qwen3-14B",
      "choices": [
        {
          "index": 0,
          "message": {
            "role": "assistant",
            "content": "\n\n根据您提供的查询结果，2023年制造业小型企业的**总资产周转率**为**2.35**，但表格中未包含**通用设备制造业**细分行业的流动资产周转率数据。当前数据仅能提供制造业整体的总资产周转率均值，无法直接回答通用设备制造业的流动资产周转率问题。\n\n**附：查询结果表格**\n| kpi_name        | kpi_value | industry_name | cust_scale_name | statis_dt   |\n|-----------------|-----------|---------------|-----------------|-------------|\n| 总资产周转率    | 2.35      | 制造业        | 小型            | 2023-12-31  |\n| 总资产周转率    | 2.78      | 制造业        | 大型            | 2023-12-31  |\n\n**说明**：\n1. 数据场景为制造业整体，未细分到通用设备制造业。\n2. 指标名称为“总资产周转率”，而非“流动资产周转率”，两者计算口径不同（流动资产周转率 = 营业收入 / 流动资产总额，总资产周转率 = 营业收入 / 总资产）。若需流动资产周转率，建议补充相关数据或明确是否需估算。\n\n**未知场景(cwfxkq)**\n\n| kpi_name | kpi_value | industry_name | cust_scale_name | statis_dt |\n| --- | --- | --- | --- | --- |\n| 总资产周转率 | 2.35 | 制造业 | 小型 | 2023-12-31 |\n| 总资产周转率 | 2.78 | 制造业 | 大型 | 2023-12-31 |",
            "reasoning_content": "\n好的，用户现在需要查询的是2023年通用设备制造业小型企业的流动资产周转率客群均值。不过，根据提供的查询结果，表格里显示的是总资产周转率，而不是流动资产周转率。这可能是个问题，因为用户问的是流动资产周转率，但数据里只有总资产周转率。\n\n首先，我需要确认用户的问题是否准确，或者是否有数据上的误解。用户可能混淆了总资产周转率和流动资产周转率，或者数据源可能没有提供流动资产的具体数据。在这种情况下，我应该指出这个差异，并说明现有数据的情况。\n\n接下来，查看表格中的数据。表格里有两个条目，都是总资产周转率，制造业，分别对应小型和大型企业，日期都是2023-12-31。小型企业的总资产周转率是2.35，大型的是2.78。用户的问题是关于通用设备制造业的，但表格中的industry_name是“制造业”，而没有具体细分到通用设备制造业。这可能意味着数据是整个制造业的均值，而不是特定的通用设备制造业。\n\n这时候，我需要考虑是否有可能数据中没有细分到通用设备制造业，或者用户的问题可能需要更广泛的解释。如果数据只提供了制造业整体的数值，而没有具体到通用设备制造业，那么可能需要告知用户这一点，并说明当前数据是制造业整体的，而不是特定子行业。\n\n另外，用户提到“客群均值”，可能是指客户群体的平均值，但这里的kpi_value可能已经是针对小型企业的均值了。不过，表格中的cust_scale_name是“小型”和“大型”，所以可能每个规模对应的是该规模企业的平均周转率。\n\n所以，回答用户时，我需要明确说明：查询结果中没有流动资产周转率的数据，只有总资产周转率，且行业是制造业整体而非通用设备制造业。然后给出总资产周转率的数值，并指出可能的差异，建议用户确认是否需要其他数据或更细分的行业信息。\n\n最后，附上表格数据，让用户清楚看到现有数据的情况，避免误解。同时，保持回答简洁，重点突出关键数据和存在的问题。",
            "reference": []
          },
          "finish_reason": "stop"
        }
      ],
      "usage": {
        "prompt_tokens": 233,
        "completion_tokens": 730,
        "total_tokens": 963,
        "completion_tokens_details": {
          "reasoning_tokens": 445
        }
      },
      "system_fingerprint": ""
    },
    "logs": [
      {
        "node": "查询重写器",
        "node_id": "n1_query_rewriter",
        "operator_id": "21f919cdfb1f83655474052df2429f25",
        "operator_code": "query_rewriter",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 3040,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          },
          "rewrite_rounds": 2,
          "expand_size": 3
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "rewritten_query": "查询2023年通用设备制造业中小型企业的流动资产周转率的客户群体平均值",
            "expanded_queries": [
              {
                "query": "2023年通用设备制造业中小型企业流动资产周转率的行业平均水平是多少？"
              },
              {
                "query": "查找2023年通用设备制造业中型企业的流动资产周转率数据及客户群体平均值"
              },
              {
                "query": "2023年通用设备制造业小型企业流动资产周转率的客户平均值是多少？"
              }
            ]
          }
        },
        "start_time": "2026-01-06 13:36:01",
        "end_time": "2026-01-06 13:36:04",
        "is_final_output": false
      },
      {
        "node": "意图分类器",
        "node_id": "n2_intent_classifier",
        "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6",
        "operator_code": "intent_classifier",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 25,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"
            }
          ],
          "rewritten_query": "查询2023年通用设备制造业中小型企业的流动资产周转率的客户群体平均值",
          "expanded_queries": [
            {
              "query": "2023年通用设备制造业中小型企业流动资产周转率的行业平均水平是多少？"
            },
            {
              "query": "查找2023年通用设备制造业中型企业的流动资产周转率数据及客户群体平均值"
            },
            {
              "query": "2023年通用设备制造业小型企业流动资产周转率的客户平均值是多少？"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          },
          "intents": [
            "open_domain",
            "knowledge_base",
            "index_base"
          ]
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "intent_label": "index_base",
            "confidence": 0.95
          }
        },
        "start_time": "2026-01-06 13:36:04",
        "end_time": "2026-01-06 13:36:04",
        "is_final_output": false
      },
      {
        "node": "开放域回答",
        "node_id": "n3_open_domain_answer",
        "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
        "operator_code": "answer_aggregator",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null,
        "is_final_output": false
      },
      {
        "node": "FAQ检索器",
        "node_id": "n4_faq_retriever",
        "operator_id": "af4693a4e007f03c1fea47cded2b64e1",
        "operator_code": "faq_retriever",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null,
        "is_final_output": false
      },
      {
        "node": "FAQ回答生成",
        "node_id": "n5_faq_answer",
        "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
        "operator_code": "answer_aggregator",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null,
        "is_final_output": false
      },
      {
        "node": "混合检索器",
        "node_id": "n6_hybrid_retriever",
        "operator_id": "8cd2937b5b1df843febb93ce9cc57f30",
        "operator_code": "hybrid_retriever",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null,
        "is_final_output": false
      },
      {
        "node": "文档重排器",
        "node_id": "n7_reranker",
        "operator_id": "25e34d1523f7fecfd6bed66006aad381",
        "operator_code": "doc_reranker",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null,
        "is_final_output": false
      },
      {
        "node": "数据过滤器",
        "node_id": "n8_data_filter",
        "operator_id": "6d766ed7b946ed28e52fa7301a64730c",
        "operator_code": "data_filter",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null,
        "is_final_output": false
      },
      {
        "node": "混合回答生成",
        "node_id": "n9_hybrid_answer",
        "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
        "operator_code": "answer_aggregator",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null,
        "is_final_output": false
      },
      {
        "node": "实体抽取器",
        "node_id": "n10_entity_extractor",
        "operator_id": "7c6e92afd2b60dcf293b0ec060d1e0e9",
        "operator_code": "entity_extractor",
        "operator_version": "1.0.0",
        "operator_type": "指标问答类别",
        "status": "success",
        "latency_ms": 23681,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"
            }
          ],
          "rewritten_query": "查询2023年通用设备制造业中小型企业的流动资产周转率的客户群体平均值",
          "expanded_queries": [
            {
              "query": "2023年通用设备制造业中小型企业流动资产周转率的行业平均水平是多少？"
            },
            {
              "query": "查找2023年通用设备制造业中型企业的流动资产周转率数据及客户群体平均值"
            },
            {
              "query": "2023年通用设备制造业小型企业流动资产周转率的客户平均值是多少？"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          }
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "kpi_name": [
              "流动资产周转率客群均值"
            ],
            "statis_dt": [
              "20231231"
            ],
            "hy_name": [
              "通用设备制造业"
            ],
            "cust_scale_name": [
              "小型",
              "中型"
            ],
            "org_name": [],
            "meter": "元",
            "province_name": [],
            "area_name": [],
            "branch_name": []
          }
        },
        "start_time": "2026-01-06 13:36:04",
        "end_time": "2026-01-06 13:36:28",
        "is_final_output": false
      },
      {
        "node": "指标映射器",
        "node_id": "n11_index_mapper",
        "operator_id": "5dda5e8f1bc4b1b6ac3b9df285e94c4e",
        "operator_code": "index_mapper",
        "operator_version": "1.0.0",
        "operator_type": "指标问答类别",
        "status": "success",
        "latency_ms": 46,
        "error": null,
        "inputs": {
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
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "mapped_indices": [
              {
                "kpi_name": "流动资产周转率客群均值",
                "kpi_id": "gd3c1762d0",
                "scene": "cwfxkq_index",
                "scene_name": "行内客户标准值口径",
                "score": 0.98,
                "metadata": {
                  "statis_dt": "20250711",
                  "knowledge_type": "INDEX",
                  "doc_id": "CWFXKQ_INDEX_METADATA",
                  "doc_name": "财务分析客群指标元数据",
                  "is_valid": "1",
                  "label_1_name": "财务分析客群指标查询",
                  "label_1_id": "cwfxkq_index",
                  "label_2_name": "客群指标",
                  "label_2_id": "KQZB",
                  "label_3_name": "None",
                  "label_3_id": "None",
                  "label_4_name": "None",
                  "label_4_id": "None",
                  "knowledge_id": "gd3c1762d0",
                  "knowledge_content": "流动资产周转率客群均值",
                  "knowledge_sup": "流动资产周转率客群均值",
                  "knowledge_scope": "None",
                  "search_method": "MDI",
                  "data_source": "财报分析",
                  "dep_name": "总行数管",
                  "backup_field1": "元",
                  "backup_field2": "None",
                  "backup_field3": "None",
                  "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                  "backup_field5": "None"
                }
              }
            ]
          }
        },
        "start_time": "2026-01-06 13:36:28",
        "end_time": "2026-01-06 13:36:28",
        "is_final_output": false
      },
      {
        "node": "函数调用器",
        "node_id": "n12_function_call_operator",
        "operator_id": "118d5de0f70361888e21725a868bba3e",
        "operator_code": "function_call_operator",
        "operator_version": "1.0.0",
        "operator_type": "指标问答类别",
        "status": "success",
        "latency_ms": 8322,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"
            }
          ],
          "rewritten_query": "查询2023年通用设备制造业中小型企业的流动资产周转率的客户群体平均值",
          "expanded_queries": [
            {
              "query": "2023年通用设备制造业中小型企业流动资产周转率的行业平均水平是多少？"
            },
            {
              "query": "查找2023年通用设备制造业中型企业的流动资产周转率数据及客户群体平均值"
            },
            {
              "query": "2023年通用设备制造业小型企业流动资产周转率的客户平均值是多少？"
            }
          ],
          "mapped_indices": [
            {
              "kpi_name": "流动资产周转率客群均值",
              "kpi_id": "gd3c1762d0",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.98,
              "metadata": {
                "statis_dt": "20250711",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群指标",
                "label_2_id": "KQZB",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "gd3c1762d0",
                "knowledge_content": "流动资产周转率客群均值",
                "knowledge_sup": "流动资产周转率客群均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            }
          ],
          "emp_id": "12056243",
          "sense_list": [],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          }
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "function_params": [
              {
                "function": "get_index_cwfxkq",
                "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
                "scene": "cwfxkq_index"
              }
            ]
          }
        },
        "start_time": "2026-01-06 13:36:28",
        "end_time": "2026-01-06 13:36:36",
        "is_final_output": false
      },
      {
        "node": "参数标准化器",
        "node_id": "n13_parameter_normalizer",
        "operator_id": "a572b520b3a9309214f5d0795eb3effd",
        "operator_code": "parameter_normalizer",
        "operator_version": "1.0.0",
        "operator_type": "指标问答类别",
        "status": "success",
        "latency_ms": 43,
        "error": null,
        "inputs": {
          "function_params": [
            {
              "function": "get_index_cwfxkq",
              "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
              "scene": "cwfxkq_index"
            }
          ],
          "mapped_indices": [
            {
              "kpi_name": "流动资产周转率客群均值",
              "kpi_id": "gd3c1762d0",
              "scene": "cwfxkq_index",
              "scene_name": "行内客户标准值口径",
              "score": 0.98,
              "metadata": {
                "statis_dt": "20250711",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群指标",
                "label_2_id": "KQZB",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "gd3c1762d0",
                "knowledge_content": "流动资产周转率客群均值",
                "knowledge_sup": "流动资产周转率客群均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
              }
            }
          ],
          "emp_id": "12056243",
          "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_DB": "index_qa_db",
            "TRS_DATABASE_LICENSE": "xxxx"
          },
          "index_config": [
            {
              "index_name": "entity_mapping",
              "top_k": 5
            }
          ],
          "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "AIIfcCptyGtwStmSvc",
            "ApiName": "bge-m3-fengxian-new"
          }
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "api_requests": [
              {
                "function": "get_index_cwfxkq",
                "request_type": "mdi",
                "api_params": {
                  "mdiId": "COCAZ00010013BA1001M",
                  "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
                  "selectDL": "000",
                  "whereParam": "{\"idx_cd\": [\"gd3c1762d0\"], \"idx_dt\": [\"2023-12-31\"], \"idy_cd\": [\"HY001\"], \"cust_scale_name\": [\"中型\"]}",
                  "orderBy": "",
                  "limit": ""
                },
                "scene": "cwfxkq"
              }
            ],
            "entities_mapping": "{\"kpi\": {\"gd3c1762d0\": \"流动资产周转率客群均值\"}, \"industry\": {\"HY001\": \"通用设备制造业\"}, \"organization\": {}, \"customer_group\": {\"KQ001\": \"中型\"}, \"bank\": {}, \"department\": {}}"
          }
        },
        "start_time": "2026-01-06 13:36:36",
        "end_time": "2026-01-06 13:36:36",
        "is_final_output": false
      },
      {
        "node": "指标查询调用器",
        "node_id": "n14_index_query_caller",
        "operator_id": "f698c64b0e92cbed83cf8e1d895b30eb",
        "operator_code": "index_query_caller",
        "operator_version": "1.0.0",
        "operator_type": "指标问答类别",
        "status": "success",
        "latency_ms": 31,
        "error": null,
        "inputs": {
          "api_requests": [
            {
              "function": "get_index_cwfxkq",
              "request_type": "mdi",
              "api_params": {
                "mdiId": "COCAZ00010013BA1001M",
                "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
                "selectDL": "000",
                "whereParam": "{\"idx_cd\": [\"gd3c1762d0\"], \"idx_dt\": [\"2023-12-31\"], \"idy_cd\": [\"HY001\"], \"cust_scale_name\": [\"中型\"]}",
                "orderBy": "",
                "limit": ""
              },
              "scene": "cwfxkq"
            }
          ],
          "entities_mapping": "{\"kpi\": {\"gd3c1762d0\": \"流动资产周转率客群均值\"}, \"industry\": {\"HY001\": \"通用设备制造业\"}, \"organization\": {}, \"customer_group\": {\"KQ001\": \"中型\"}, \"bank\": {}, \"department\": {}}",
          "emp_id": "12056243",
          "mdi_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "get_mdi_index",
            "token": "mdi_token_xxxx"
          },
          "ggxx_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
            "source_sys_id": "03650005",
            "consumer_id": "05600005",
            "rule_name": "get_ggxx_index",
            "token": "ggxx_token_yyyy"
          },
          "call_esf_url": "http://localhost:8080",
          "max_retry": 3,
          "enable_fallback": true
        },
        "output": {
          "code": 200,
          "msg": "success",
          "data": {
            "query_result": [
              {
                "request_type": "mdi",
                "scene": "cwfxkq",
                "data": "[{\"kpi_name\":\"总资产周转率\",\"kpi_value\":\"2.35\",\"industry_name\":\"制造业\",\"cust_scale_name\":\"小型\",\"statis_dt\":\"2023-12-31\"},{\"kpi_name\":\"总资产周转率\",\"kpi_value\":\"2.78\",\"industry_name\":\"制造业\",\"cust_scale_name\":\"大型\",\"statis_dt\":\"2023-12-31\"}]"
              }
            ]
          }
        },
        "start_time": "2026-01-06 13:36:36",
        "end_time": "2026-01-06 13:36:36",
        "is_final_output": false
      },
      {
        "node": "结果格式化器",
        "node_id": "n15_result_formatter",
        "operator_id": "58aed362fa8831a85babd0e99ee8ca22",
        "operator_code": "result_formatter",
        "operator_version": "1.0.0",
        "operator_type": "指标问答类别",
        "status": "success",
        "latency_ms": 10238,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"
            }
          ],
          "rewritten_query": "查询2023年通用设备制造业中小型企业的流动资产周转率的客户群体平均值",
          "expanded_queries": [
            {
              "query": "2023年通用设备制造业中小型企业流动资产周转率的行业平均水平是多少？"
            },
            {
              "query": "查找2023年通用设备制造业中型企业的流动资产周转率数据及客户群体平均值"
            },
            {
              "query": "2023年通用设备制造业小型企业流动资产周转率的客户平均值是多少？"
            }
          ],
          "query_result": [
            {
              "request_type": "mdi",
              "scene": "cwfxkq",
              "data": "[{\"kpi_name\":\"总资产周转率\",\"kpi_value\":\"2.35\",\"industry_name\":\"制造业\",\"cust_scale_name\":\"小型\",\"statis_dt\":\"2023-12-31\"},{\"kpi_name\":\"总资产周转率\",\"kpi_value\":\"2.78\",\"industry_name\":\"制造业\",\"cust_scale_name\":\"大型\",\"statis_dt\":\"2023-12-31\"}]"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          }
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "id": "019b91cea4bfe2e01bcbd5dfe9e22d1a",
            "object": "chat.completion",
            "created": 1767677797,
            "model": "Qwen/Qwen3-14B",
            "choices": [
              {
                "index": 0,
                "message": {
                  "role": "assistant",
                  "content": "\n\n根据您提供的查询结果，2023年制造业小型企业的**总资产周转率**为**2.35**，但表格中未包含**通用设备制造业**细分行业的流动资产周转率数据。当前数据仅能提供制造业整体的总资产周转率均值，无法直接回答通用设备制造业的流动资产周转率问题。\n\n**附：查询结果表格**\n| kpi_name        | kpi_value | industry_name | cust_scale_name | statis_dt   |\n|-----------------|-----------|---------------|-----------------|-------------|\n| 总资产周转率    | 2.35      | 制造业        | 小型            | 2023-12-31  |\n| 总资产周转率    | 2.78      | 制造业        | 大型            | 2023-12-31  |\n\n**说明**：\n1. 数据场景为制造业整体，未细分到通用设备制造业。\n2. 指标名称为“总资产周转率”，而非“流动资产周转率”，两者计算口径不同（流动资产周转率 = 营业收入 / 流动资产总额，总资产周转率 = 营业收入 / 总资产）。若需流动资产周转率，建议补充相关数据或明确是否需估算。\n\n**未知场景(cwfxkq)**\n\n| kpi_name | kpi_value | industry_name | cust_scale_name | statis_dt |\n| --- | --- | --- | --- | --- |\n| 总资产周转率 | 2.35 | 制造业 | 小型 | 2023-12-31 |\n| 总资产周转率 | 2.78 | 制造业 | 大型 | 2023-12-31 |",
                  "reasoning_content": "\n好的，用户现在需要查询的是2023年通用设备制造业小型企业的流动资产周转率客群均值。不过，根据提供的查询结果，表格里显示的是总资产周转率，而不是流动资产周转率。这可能是个问题，因为用户问的是流动资产周转率，但数据里只有总资产周转率。\n\n首先，我需要确认用户的问题是否准确，或者是否有数据上的误解。用户可能混淆了总资产周转率和流动资产周转率，或者数据源可能没有提供流动资产的具体数据。在这种情况下，我应该指出这个差异，并说明现有数据的情况。\n\n接下来，查看表格中的数据。表格里有两个条目，都是总资产周转率，制造业，分别对应小型和大型企业，日期都是2023-12-31。小型企业的总资产周转率是2.35，大型的是2.78。用户的问题是关于通用设备制造业的，但表格中的industry_name是“制造业”，而没有具体细分到通用设备制造业。这可能意味着数据是整个制造业的均值，而不是特定的通用设备制造业。\n\n这时候，我需要考虑是否有可能数据中没有细分到通用设备制造业，或者用户的问题可能需要更广泛的解释。如果数据只提供了制造业整体的数值，而没有具体到通用设备制造业，那么可能需要告知用户这一点，并说明当前数据是制造业整体的，而不是特定子行业。\n\n另外，用户提到“客群均值”，可能是指客户群体的平均值，但这里的kpi_value可能已经是针对小型企业的均值了。不过，表格中的cust_scale_name是“小型”和“大型”，所以可能每个规模对应的是该规模企业的平均周转率。\n\n所以，回答用户时，我需要明确说明：查询结果中没有流动资产周转率的数据，只有总资产周转率，且行业是制造业整体而非通用设备制造业。然后给出总资产周转率的数值，并指出可能的差异，建议用户确认是否需要其他数据或更细分的行业信息。\n\n最后，附上表格数据，让用户清楚看到现有数据的情况，避免误解。同时，保持回答简洁，重点突出关键数据和存在的问题。",
                  "reference": []
                },
                "finish_reason": "stop"
              }
            ],
            "usage": {
              "prompt_tokens": 233,
              "completion_tokens": 730,
              "total_tokens": 963,
              "completion_tokens_details": {
                "reasoning_tokens": 445
              }
            },
            "system_fingerprint": ""
          }
        },
        "start_time": "2026-01-06 13:36:36",
        "end_time": "2026-01-06 13:36:46",
        "is_final_output": true
      }
    ],
    "flow_json": {
      "nodes": [
        {
          "id": "n1_query_rewriter",
          "operator_id": "21f919cdfb1f83655474052df2429f25",
          "name": "查询重写器",
          "operator_code": "query_rewriter",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/query_rewriter_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            },
            "rewrite_rounds": 2,
            "expand_size": 3
          },
          "operator_name": "重写扩展算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n2_intent_classifier",
          "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6",
          "name": "意图分类器",
          "operator_code": "intent_classifier",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/intent_classifier_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            },
            "intents": [
              "open_domain",
              "knowledge_base",
              "index_base"
            ]
          },
          "operator_name": "意图识别算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n3_open_domain_answer",
          "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
          "name": "开放域回答",
          "operator_code": "answer_aggregator",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/answer_aggregator_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": [],
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n4_faq_retriever",
          "operator_id": "af4693a4e007f03c1fea47cded2b64e1",
          "name": "FAQ检索器",
          "operator_code": "faq_retriever",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/faq_retriever_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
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
              "ServiceAction": "sk-xxxx",
              "ApiName": "bge-m3-fengxian-new"
            },
            "index_config": [
              {
                "index_name": "bank_faq_index",
                "top_k": 5
              }
            ],
            "confidence_threshold": 0.85
          },
          "operator_name": "FAQ检索算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n5_faq_answer",
          "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
          "name": "FAQ回答生成",
          "operator_code": "answer_aggregator",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/answer_aggregator_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n4_faq_retriever.data.candidates}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n6_hybrid_retriever",
          "operator_id": "8cd2937b5b1df843febb93ce9cc57f30",
          "name": "混合检索器",
          "operator_code": "hybrid_retriever",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/hybrid_retriever_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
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
              "ServiceAction": "sk-xxxx",
              "ApiName": "bge-m3-fengxian-new"
            },
            "index_config": [
              {
                "index_name": "document_index1",
                "top_k": 10
              }
            ]
          },
          "operator_name": "混合检索算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n7_reranker",
          "operator_id": "25e34d1523f7fecfd6bed66006aad381",
          "name": "文档重排器",
          "operator_code": "doc_reranker",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/doc_reranker_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n6_hybrid_retriever.data.candidate_docs}",
            "rerank_service": {
              "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
              "SourceSysId": "05600004",
              "ConsumerId": "10890001",
              "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
              "ServiceAction": "sk-xxxx",
              "ApiName": "bge-rerank-fengxian-new"
            },
            "top_k": 5
          },
          "operator_name": "重排序算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n8_data_filter",
          "operator_id": "6d766ed7b946ed28e52fa7301a64730c",
          "name": "数据过滤器",
          "operator_code": "data_filter",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/data_filter_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n7_reranker.data.candidate_docs}",
            "filter_types": [
              "relevance",
              "compliance"
            ]
          },
          "operator_name": "筛选过滤算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n9_hybrid_answer",
          "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
          "name": "混合回答生成",
          "operator_code": "answer_aggregator",
          "operator_version": "1.0.0",
          "operators_type": "知识问答类别",
          "published_path": "operators/answer_aggregator_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n8_data_filter.data.candidate_docs}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别"
        },
        {
          "id": "n10_entity_extractor",
          "operator_id": "7c6e92afd2b60dcf293b0ec060d1e0e9",
          "name": "实体抽取器",
          "operator_code": "entity_extractor",
          "operator_version": "1.0.0",
          "operators_type": "指标问答类别",
          "published_path": "operators/entity_extractor_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "实体抽取算子",
          "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
          "operators_type_name": "指标问答类别"
        },
        {
          "id": "n11_index_mapper",
          "operator_id": "5dda5e8f1bc4b1b6ac3b9df285e94c4e",
          "name": "指标映射器",
          "operator_code": "index_mapper",
          "operator_version": "1.0.0",
          "operators_type": "指标问答类别",
          "published_path": "operators/index_mapper_1_0_0.zip",
          "inputs": {
            "kpi_name": "${n10_entity_extractor.data.kpi_name}",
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
          },
          "operator_name": "指标映射算子",
          "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
          "operators_type_name": "指标问答类别"
        },
        {
          "id": "n12_function_call_operator",
          "operator_id": "118d5de0f70361888e21725a868bba3e",
          "name": "函数调用器",
          "operator_code": "function_call_operator",
          "operator_version": "1.0.0",
          "operators_type": "指标问答类别",
          "published_path": "operators/function_call_operator_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "mapped_indices": "${n11_index_mapper.data.mapped_indices}",
            "emp_id": "12056243",
            "sense_list": [],
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "函数调用算子",
          "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
          "operators_type_name": "指标问答类别"
        },
        {
          "id": "n13_parameter_normalizer",
          "operator_id": "a572b520b3a9309214f5d0795eb3effd",
          "name": "参数标准化器",
          "operator_code": "parameter_normalizer",
          "operator_version": "1.0.0",
          "operators_type": "指标问答类别",
          "published_path": "operators/parameter_normalizer_1_0_0.zip",
          "inputs": {
            "function_params": "${n12_function_call_operator.data.function_params}",
            "mapped_indices": "${n11_index_mapper.data.mapped_indices}",
            "emp_id": "12056243",
            "vector_store": {
              "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
              "TRS_DATABASE_DB": "index_qa_db",
              "TRS_DATABASE_LICENSE": "xxxx"
            },
            "index_config": [
              {
                "index_name": "entity_mapping",
                "top_k": 5
              }
            ],
            "embedding_service": {
              "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
              "SourceSysId": "05600004",
              "ConsumerId": "10890001",
              "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
              "ServiceAction": "AIIfcCptyGtwStmSvc",
              "ApiName": "bge-m3-fengxian-new"
            }
          },
          "operator_name": "参数标准化算子",
          "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
          "operators_type_name": "指标问答类别"
        },
        {
          "id": "n14_index_query_caller",
          "operator_id": "f698c64b0e92cbed83cf8e1d895b30eb",
          "name": "指标查询调用器",
          "operator_code": "index_query_caller",
          "operator_version": "1.0.0",
          "operators_type": "指标问答类别",
          "published_path": "operators/index_query_caller_1_0_0.zip",
          "inputs": {
            "api_requests": "${n13_parameter_normalizer.data.api_requests}",
            "entities_mapping": "${n13_parameter_normalizer.data.entities_mapping}",
            "emp_id": "12056243",
            "mdi_service": {
              "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
              "source_sys_id": "03650004",
              "consumer_id": "05600004",
              "rule_name": "get_mdi_index",
              "token": "mdi_token_xxxx"
            },
            "ggxx_service": {
              "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
              "source_sys_id": "03650005",
              "consumer_id": "05600005",
              "rule_name": "get_ggxx_index",
              "token": "ggxx_token_yyyy"
            },
            "call_esf_url": "http://localhost:8080",
            "max_retry": 3,
            "enable_fallback": true
          },
          "operator_name": "查询调用算子",
          "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
          "operators_type_name": "指标问答类别"
        },
        {
          "id": "n15_result_formatter",
          "operator_id": "58aed362fa8831a85babd0e99ee8ca22",
          "name": "结果格式化器",
          "operator_code": "result_formatter",
          "operator_version": "1.0.0",
          "operators_type": "指标问答类别",
          "published_path": "operators/result_formatter_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "query_result": "${n14_index_query_caller.data.query_result}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "结果格式化算子",
          "operators_type_id": "27ce6cfbbb3bce184fdf7a7e3cb1d582",
          "operators_type_name": "指标问答类别"
        }
      ],
      "edges": [
        {
          "source": "n1_query_rewriter",
          "target": "n2_intent_classifier",
          "condition": null
        },
        {
          "source": "n2_intent_classifier",
          "target": "n3_open_domain_answer",
          "condition": "data.intent_label == 'open_domain'"
        },
        {
          "source": "n2_intent_classifier",
          "target": "n4_faq_retriever",
          "condition": "data.intent_label == 'knowledge_base'"
        },
        {
          "source": "n4_faq_retriever",
          "target": "n5_faq_answer",
          "condition": "data.hit == True"
        },
        {
          "source": "n4_faq_retriever",
          "target": "n6_hybrid_retriever",
          "condition": "data.hit == False"
        },
        {
          "source": "n6_hybrid_retriever",
          "target": "n7_reranker",
          "condition": null
        },
        {
          "source": "n7_reranker",
          "target": "n8_data_filter",
          "condition": null
        },
        {
          "source": "n8_data_filter",
          "target": "n9_hybrid_answer",
          "condition": null
        },
        {
          "source": "n2_intent_classifier",
          "target": "n10_entity_extractor",
          "condition": "data.intent_label == 'index_base'"
        },
        {
          "source": "n10_entity_extractor",
          "target": "n11_index_mapper",
          "condition": null
        },
        {
          "source": "n11_index_mapper",
          "target": "n12_function_call_operator",
          "condition": null
        },
        {
          "source": "n12_function_call_operator",
          "target": "n13_parameter_normalizer",
          "condition": null
        },
        {
          "source": "n13_parameter_normalizer",
          "target": "n14_index_query_caller",
          "condition": null
        },
        {
          "source": "n14_index_query_caller",
          "target": "n15_result_formatter",
          "condition": null
        }
      ],
      "entry_node": [
        "n1_query_rewriter"
      ],
      "output_nodes": [
        "n3_open_domain_answer",
        "n5_faq_answer",
        "n9_hybrid_answer",
        "n15_result_formatter"
      ]
    },
    "template": {
      "id": "2233e0f6068da2267fd2cd03ee2ba923",
      "name": "二期问答编排模板",
      "description": "完整的问答编排流程，包含开放问答、知识问答、指标问答三个意图分支",
      "version": "1.0.0"
    }
  }
}
```

