## 0. 变更说明

二期：相较于一期，接口发生的变化如下：

- 输入、输出的结构有所调整
- 算子支持指定具体版本
- 支持了算子的单独调试（独立接口）
- 去除了模板的流式支持（暂时用不到）

三期：相较于二期，接口发生的变化如下：

- 模板调试支持了重试相关参数
- 新增了whl算子包的打包接口

五期：相较于三期，接口发生的变化如下：

- 模板执行支持 stream 流式，由参数控制
- 流式参数非必传，默认不开（兼容老接口）
- 若主动开启了流式，则以 SSE 格式返回

五期：相较于上个版本，接口发生的变化如下：

- 支持在模板编排里插入可执行的代码节点

## 1. 算子调试-非流式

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
            "api_key": "sk-xxx",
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
        "api_key": "sk-xxx",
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
            "api_key": "sk-xxx",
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

## 2. 模板调试-非流式

### 2.1 接口请求

测试脚本：

```shell
$ curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @test_knowledge_template_v1.json | jq '.'
```

若要修改测试问题，修改 test_knowledge_template_v1.json 的 messages 参数即可。

```
1、走开放域：介绍一下量子计算
2、走FAQ：银行卡密码忘了怎么办？
3、走混合检索：如何办理信用卡？
```

test_knowledge_template_v1.json的内容：

```json
{
    "trace_id": "trace_1763913018290_4451dda1",
    "stream": false,
    "template": {
        "id": "2233e0f6068da2267fd2cd03ee2ba922",
        "name": "一期知识问答编排模板",
        "description": "处理银行业务相关问题的智能问答流程，包括查询重写、意图分类、FAQ检索、混合检索和答案聚合等",
        "version": "1.0.0"
    },
    "messages": [
        {
            "role": "user",
            "content": "我想办理大额存单，有什么利率优惠吗？"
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b701",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,
                "inputs": {
                    "messages": "${messages}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-xxx",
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b702",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-xxx",
                        "model_name": "Qwen/Qwen3-14B"
                    },
                    "intents": [
                        "open_domain",
                        "knowledge_base"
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b703",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,                
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "candidate_docs": [],
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-xxx",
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b704",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,                
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "intent_label": "knowledge_base",
                    "vector_store": {
                        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                        "TRS_DATABASE_DB": "xxxx",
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
                            "index_name": "bank_faq_deposit",
                            "top_k": 5
                        },
                        {
                            "index_name": "bank_faq_loan",
                            "top_k": 10
                        },
                        {
                            "index_name": "bank_faq_wealth",
                            "top_k": 8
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b705",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,                
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "candidate_docs": "${n4_faq_retriever.data.candidates}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-xxx",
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b706",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,                
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "vector_store": {
                        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                        "TRS_DATABASE_DB": "xxxx",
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
                            "index_name": "bank_doc_products",
                            "top_k": 5
                        },
                        {
                            "index_name": "bank_doc_policies",
                            "top_k": 10
                        },
                        {
                            "index_name": "bank_doc_operations",
                            "top_k": 8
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b707",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,                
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b708",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,                
                "inputs": {
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-xxx",
                        "model_name": "Qwen/Qwen3-14B"
                    },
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b709",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,                
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "candidate_docs": "${n8_data_filter.data.candidate_docs}",
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-xxx",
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
    "run_id": "run-1770185649078-377e7fdb",
    "trace_id": "trace_1763913018290_4451dda1",
    "status": "success",
    "start_time": "2026-02-04 14:14:09",
    "end_time": "2026-02-04 14:14:14",
    "latency_ms": 5041,
    "messages": [
      {
        "role": "user",
        "content": "我想办理大额存单，有什么利率优惠吗？"
      }
    ],
    "output": {
      "id": "019c27497bc58e3c142788229063549b",
      "object": "chat.completion",
      "created": 1770185653,
      "model": "Qwen/Qwen3-14B",
      "choices": [
        {
          "index": 0,
          "message": {
            "role": "assistant",
            "content": "关于大额存单的利率优惠，目前我行提供的大额存单产品利率根据市场情况和客户资质有所不同，具体优惠信息请以手机银行或营业网点的最新公告为准。建议您登录手机银行查看当前可选的大额存单产品，或前往就近的,
            "reference": [
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4998,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行使用指引.docx",
                  "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "操作指南",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "手机银行",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-20 14:15:00"
                }
              },
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.4685,
                "metadata": {
                  "doc_id": "doc_3421",
                  "name": "信用卡风险管理办法.pdf",
                  "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                  "sharing_scope": "面向员工知识",
                  "department": "风险管理部门",
                  "knowledge_field": "风险管理",
                  "knowledge_type": "政策文件",
                  "knowledge_column": "信用卡业务",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-01-15 10:30:00"
                }
              },
              {
                "retriever_from": "text_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.4406,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "银行卡密码安全规范.pdf",
                  "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                  "sharing_scope": "面向员工知识",
                  "department": "安全合规部",
                  "knowledge_field": "安全管理",
                  "knowledge_type": "规范文件",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-10 09:45:00"
                }
              },
              {
                "retriever_from": "text_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4302,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行使用指引.docx",
                  "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "操作指南",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "手机银行",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-20 14:15:00"
                }
              },
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.419,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "银行卡密码安全规范.pdf",
                  "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                  "sharing_scope": "面向员工知识",
                  "department": "安全合规部",
                  "knowledge_field": "安全管理",
                  "knowledge_type": "规范文件",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-10 09:45:00"
                }
              }
            ]
          },
          "finish_reason": "stop"
        }
      ],
      "usage": {
        "prompt_tokens": 245,
        "completion_tokens": 79,
        "total_tokens": 324,
        "completion_tokens_details": {
          "reasoning_tokens": 0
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
        "latency_ms": 2388,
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
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
          },
          "rewrite_rounds": 2,
          "expand_size": 3
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "rewritten_query": "我想办理大额存单，有什么利率优惠吗？",
            "expanded_queries": [
              {
                "query": "大额存单目前有哪些利率优惠政策？"
              },
              {
                "query": "办理大额存单可以享受哪些利息优惠？"
              },
              {
                "query": "现在银行的大额存单利率是否有特别优惠活动？"
              }
            ]
          }
        },
        "start_time": "2026-02-04 14:14:09",
        "end_time": "2026-02-04 14:14:11",
        "is_final_output": false,
        "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
      },
      {
        "node": "意图分类器",
        "node_id": "n2_intent_classifier",
        "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6",
        "operator_code": "intent_classifier",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 732,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "我想办理大额存单，有什么利率优惠吗？",
          "expanded_queries": [
            {
              "query": "大额存单目前有哪些利率优惠政策？"
            },
            {
              "query": "办理大额存单可以享受哪些利息优惠？"
            },
            {
              "query": "现在银行的大额存单利率是否有特别优惠活动？"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
          },
          "intents": [
            "open_domain",
            "knowledge_base"
          ]
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "intent_label": "knowledge_base",
            "confidence": 0.95
          }
        },
        "start_time": "2026-02-04 14:14:11",
        "end_time": "2026-02-04 14:14:12",
        "is_final_output": false,
        "operator_version_id": "07a19001d11a426654dcc92093d15929",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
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
        "is_final_output": false,
        "operator_version_id": "8d98a9fa842866a161708abf91de508f",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
      },
      {
        "node": "FAQ检索器",
        "node_id": "n4_faq_retriever",
        "operator_id": "af4693a4e007f03c1fea47cded2b64e1",
        "operator_code": "faq_retriever",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 250,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "我想办理大额存单，有什么利率优惠吗？",
          "expanded_queries": [
            {
              "query": "大额存单目前有哪些利率优惠政策？"
            },
            {
              "query": "办理大额存单可以享受哪些利息优惠？"
            },
            {
              "query": "现在银行的大额存单利率是否有特别优惠活动？"
            }
          ],
          "intent_label": "knowledge_base",
          "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_DB": "xxxx",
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
              "index_name": "bank_faq_deposit",
              "top_k": 5
            },
            {
              "index_name": "bank_faq_loan",
              "top_k": 10
            },
            {
              "index_name": "bank_faq_wealth",
              "top_k": 8
            }
          ],
          "confidence_threshold": 0.85
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "hit": false,
            "faq_id": "",
            "faq_answer": "",
            "candidates": [
              {
                "retriever_from": "faq_res",
                "content_no": "doc_1187",
                "content": "问题：银行卡密码记不清了怎么办？\n答案：银行卡密码可通过手机银行安全中心进行重置。",
                "score": 0.8047,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行操作手册.docx",
                  "corpus": "若记不清银行卡密码，可通过登录手机银行APP，进入安全中心功能，按照指引完成密码重置操作。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "数字银行",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "自助服务",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-15 14:20:00"
                }
              },
              {
                "retriever_from": "faq_res",
                "content_no": "doc_2095",
                "content": "问题：银行卡密码忘了咋办？\n答案：忘记银行卡密码时，可前往柜台办理重置手续。",
                "score": 0.8015,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "柜台服务规范.pdf",
                  "corpus": "若忘记银行卡密码，客户可前往银行柜台，出示有效身份证件，由柜员协助办理密码重置业务。",
                  "sharing_scope": "面向员工知识",
                  "department": "运营管理部",
                  "knowledge_field": "柜面服务",
                  "knowledge_type": "服务规范",
                  "knowledge_column": "账户服务",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-05 11:10:00"
                }
              },
              {
                "retriever_from": "faq_res",
                "content_no": "doc_3421",
                "content": "问题：银行卡密码忘了怎么办？\n答案：请携带身份证前往任意营业网点办理密码重置。",
                "score": 0.7974,
                "metadata": {
                  "doc_id": "doc_3421",
                  "name": "银行卡业务指南.pdf",
                  "corpus": "若忘记银行卡密码，为保障账户安全，请携带本人有效身份证件前往任意银行营业网点办理密码重置手续。",
                  "sharing_scope": "面向客户知识",
                  "department": "个人银行部",
                  "knowledge_field": "账户管理",
                  "knowledge_type": "操作指南",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-01-10 09:30:00"
                }
              }
            ]
          }
        },
        "start_time": "2026-02-04 14:14:12",
        "end_time": "2026-02-04 14:14:12",
        "is_final_output": false,
        "operator_version_id": "92dce379327f8423fb5dc5e18c15901a",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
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
        "is_final_output": false,
        "operator_version_id": "8d98a9fa842866a161708abf91de508f",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
      },
      {
        "node": "混合检索器",
        "node_id": "n6_hybrid_retriever",
        "operator_id": "8cd2937b5b1df843febb93ce9cc57f30",
        "operator_code": "hybrid_retriever",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 36,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "我想办理大额存单，有什么利率优惠吗？",
          "expanded_queries": [
            {
              "query": "大额存单目前有哪些利率优惠政策？"
            },
            {
              "query": "办理大额存单可以享受哪些利息优惠？"
            },
            {
              "query": "现在银行的大额存单利率是否有特别优惠活动？"
            }
          ],
          "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_DB": "xxxx",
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
              "index_name": "bank_doc_products",
              "top_k": 5
            },
            {
              "index_name": "bank_doc_policies",
              "top_k": 10
            },
            {
              "index_name": "bank_doc_operations",
              "top_k": 8
            }
          ]
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "candidate_docs": [
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.9498,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "银行卡密码安全规范.pdf",
                  "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                  "sharing_scope": "面向员工知识",
                  "department": "安全合规部",
                  "knowledge_field": "安全管理",
                  "knowledge_type": "规范文件",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-10 09:45:00"
                }
              },
              {
                "retriever_from": "text_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.8925,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "银行卡密码安全规范.pdf",
                  "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                  "sharing_scope": "面向员工知识",
                  "department": "安全合规部",
                  "knowledge_field": "安全管理",
                  "knowledge_type": "规范文件",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-10 09:45:00"
                }
              },
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.8463,
                "metadata": {
                  "doc_id": "doc_3421",
                  "name": "信用卡风险管理办法.pdf",
                  "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                  "sharing_scope": "面向员工知识",
                  "department": "风险管理部门",
                  "knowledge_field": "风险管理",
                  "knowledge_type": "政策文件",
                  "knowledge_column": "信用卡业务",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-01-15 10:30:00"
                }
              },
              {
                "retriever_from": "text_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.8311,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行使用指引.docx",
                  "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "操作指南",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "手机银行",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-20 14:15:00"
                }
              },
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.8256,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行使用指引.docx",
                  "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "操作指南",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "手机银行",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-20 14:15:00"
                }
              }
            ]
          }
        },
        "start_time": "2026-02-04 14:14:12",
        "end_time": "2026-02-04 14:14:12",
        "is_final_output": false,
        "operator_version_id": "3c634bcde8b64b1b2ad4cf7a846ed436",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
      },
      {
        "node": "文档重排器",
        "node_id": "n7_reranker",
        "operator_id": "25e34d1523f7fecfd6bed66006aad381",
        "operator_code": "doc_reranker",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 36,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "我想办理大额存单，有什么利率优惠吗？",
          "expanded_queries": [
            {
              "query": "大额存单目前有哪些利率优惠政策？"
            },
            {
              "query": "办理大额存单可以享受哪些利息优惠？"
            },
            {
              "query": "现在银行的大额存单利率是否有特别优惠活动？"
            }
          ],
          "candidate_docs": [
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_2095",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "score": 0.9498,
              "metadata": {
                "doc_id": "doc_2095",
                "name": "银行卡密码安全规范.pdf",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "sharing_scope": "面向员工知识",
                "department": "安全合规部",
                "knowledge_field": "安全管理",
                "knowledge_type": "规范文件",
                "knowledge_column": "密码管理",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-03-10 09:45:00"
              }
            },
            {
              "retriever_from": "text_res",
              "content_no": "chunk_2095",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "score": 0.8925,
              "metadata": {
                "doc_id": "doc_2095",
                "name": "银行卡密码安全规范.pdf",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "sharing_scope": "面向员工知识",
                "department": "安全合规部",
                "knowledge_field": "安全管理",
                "knowledge_type": "规范文件",
                "knowledge_column": "密码管理",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-03-10 09:45:00"
              }
            },
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_3421",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "score": 0.8463,
              "metadata": {
                "doc_id": "doc_3421",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope": "面向员工知识",
                "department": "风险管理部门",
                "knowledge_field": "风险管理",
                "knowledge_type": "政策文件",
                "knowledge_column": "信用卡业务",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-01-15 10:30:00"
              }
            },
            {
              "retriever_from": "text_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.8311,
              "metadata": {
                "doc_id": "doc_1187",
                "name": "手机银行使用指引.docx",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "sharing_scope": "面向客户知识",
                "department": "电子银行部",
                "knowledge_field": "操作指南",
                "knowledge_type": "使用手册",
                "knowledge_column": "手机银行",
                "type": "Word文档",
                "is_valid": "有效",
                "datetime": "2024-02-20 14:15:00"
              }
            },
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.8256,
              "metadata": {
                "doc_id": "doc_1187",
                "name": "手机银行使用指引.docx",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "sharing_scope": "面向客户知识",
                "department": "电子银行部",
                "knowledge_field": "操作指南",
                "knowledge_type": "使用手册",
                "knowledge_column": "手机银行",
                "type": "Word文档",
                "is_valid": "有效",
                "datetime": "2024-02-20 14:15:00"
              }
            }
          ],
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
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "candidate_docs": [
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4998,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行使用指引.docx",
                  "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "操作指南",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "手机银行",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-20 14:15:00"
                }
              },
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.4685,
                "metadata": {
                  "doc_id": "doc_3421",
                  "name": "信用卡风险管理办法.pdf",
                  "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                  "sharing_scope": "面向员工知识",
                  "department": "风险管理部门",
                  "knowledge_field": "风险管理",
                  "knowledge_type": "政策文件",
                  "knowledge_column": "信用卡业务",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-01-15 10:30:00"
                }
              },
              {
                "retriever_from": "text_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.4406,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "银行卡密码安全规范.pdf",
                  "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                  "sharing_scope": "面向员工知识",
                  "department": "安全合规部",
                  "knowledge_field": "安全管理",
                  "knowledge_type": "规范文件",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-10 09:45:00"
                }
              },
              {
                "retriever_from": "text_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4302,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行使用指引.docx",
                  "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "操作指南",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "手机银行",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-20 14:15:00"
                }
              },
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.419,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "银行卡密码安全规范.pdf",
                  "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                  "sharing_scope": "面向员工知识",
                  "department": "安全合规部",
                  "knowledge_field": "安全管理",
                  "knowledge_type": "规范文件",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-10 09:45:00"
                }
              }
            ]
          }
        },
        "start_time": "2026-02-04 14:14:12",
        "end_time": "2026-02-04 14:14:12",
        "is_final_output": false,
        "operator_version_id": "6c33ff4356f746c5c3af727154392250",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
      },
      {
        "node": "数据过滤器",
        "node_id": "n8_data_filter",
        "operator_id": "6d766ed7b946ed28e52fa7301a64730c",
        "operator_code": "data_filter",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 38,
        "error": null,
        "inputs": {
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
          },
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "我想办理大额存单，有什么利率优惠吗？",
          "expanded_queries": [
            {
              "query": "大额存单目前有哪些利率优惠政策？"
            },
            {
              "query": "办理大额存单可以享受哪些利息优惠？"
            },
            {
              "query": "现在银行的大额存单利率是否有特别优惠活动？"
            }
          ],
          "candidate_docs": [
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.4998,
              "metadata": {
                "doc_id": "doc_1187",
                "name": "手机银行使用指引.docx",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "sharing_scope": "面向客户知识",
                "department": "电子银行部",
                "knowledge_field": "操作指南",
                "knowledge_type": "使用手册",
                "knowledge_column": "手机银行",
                "type": "Word文档",
                "is_valid": "有效",
                "datetime": "2024-02-20 14:15:00"
              }
            },
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_3421",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "score": 0.4685,
              "metadata": {
                "doc_id": "doc_3421",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope": "面向员工知识",
                "department": "风险管理部门",
                "knowledge_field": "风险管理",
                "knowledge_type": "政策文件",
                "knowledge_column": "信用卡业务",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-01-15 10:30:00"
              }
            },
            {
              "retriever_from": "text_res",
              "content_no": "chunk_2095",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "score": 0.4406,
              "metadata": {
                "doc_id": "doc_2095",
                "name": "银行卡密码安全规范.pdf",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "sharing_scope": "面向员工知识",
                "department": "安全合规部",
                "knowledge_field": "安全管理",
                "knowledge_type": "规范文件",
                "knowledge_column": "密码管理",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-03-10 09:45:00"
              }
            },
            {
              "retriever_from": "text_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.4302,
              "metadata": {
                "doc_id": "doc_1187",
                "name": "手机银行使用指引.docx",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "sharing_scope": "面向客户知识",
                "department": "电子银行部",
                "knowledge_field": "操作指南",
                "knowledge_type": "使用手册",
                "knowledge_column": "手机银行",
                "type": "Word文档",
                "is_valid": "有效",
                "datetime": "2024-02-20 14:15:00"
              }
            },
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_2095",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "score": 0.419,
              "metadata": {
                "doc_id": "doc_2095",
                "name": "银行卡密码安全规范.pdf",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "sharing_scope": "面向员工知识",
                "department": "安全合规部",
                "knowledge_field": "安全管理",
                "knowledge_type": "规范文件",
                "knowledge_column": "密码管理",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-03-10 09:45:00"
              }
            }
          ],
          "filter_types": [
            "relevance",
            "compliance"
          ]
        },
        "output": {
          "data": {
            "candidate_docs": [
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4998,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行使用指引.docx",
                  "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "操作指南",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "手机银行",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-20 14:15:00"
                }
              },
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.4685,
                "metadata": {
                  "doc_id": "doc_3421",
                  "name": "信用卡风险管理办法.pdf",
                  "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                  "sharing_scope": "面向员工知识",
                  "department": "风险管理部门",
                  "knowledge_field": "风险管理",
                  "knowledge_type": "政策文件",
                  "knowledge_column": "信用卡业务",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-01-15 10:30:00"
                }
              },
              {
                "retriever_from": "text_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.4406,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "银行卡密码安全规范.pdf",
                  "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                  "sharing_scope": "面向员工知识",
                  "department": "安全合规部",
                  "knowledge_field": "安全管理",
                  "knowledge_type": "规范文件",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-10 09:45:00"
                }
              },
              {
                "retriever_from": "text_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4302,
                "metadata": {
                  "doc_id": "doc_1187",
                  "name": "手机银行使用指引.docx",
                  "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                  "sharing_scope": "面向客户知识",
                  "department": "电子银行部",
                  "knowledge_field": "操作指南",
                  "knowledge_type": "使用手册",
                  "knowledge_column": "手机银行",
                  "type": "Word文档",
                  "is_valid": "有效",
                  "datetime": "2024-02-20 14:15:00"
                }
              },
              {
                "retriever_from": "emb_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.419,
                "metadata": {
                  "doc_id": "doc_2095",
                  "name": "银行卡密码安全规范.pdf",
                  "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                  "sharing_scope": "面向员工知识",
                  "department": "安全合规部",
                  "knowledge_field": "安全管理",
                  "knowledge_type": "规范文件",
                  "knowledge_column": "密码管理",
                  "type": "PDF文档",
                  "is_valid": "有效",
                  "datetime": "2024-03-10 09:45:00"
                }
              }
            ]
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2026-02-04 14:14:12",
        "end_time": "2026-02-04 14:14:12",
        "is_final_output": false,
        "operator_version_id": "ec43d2e105e5f5655dab5f97e04c91c7",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
      },
      {
        "node": "混合回答生成",
        "node_id": "n9_hybrid_answer",
        "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
        "operator_code": "answer_aggregator",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 1482,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "我想办理大额存单，有什么利率优惠吗？",
          "expanded_queries": [
            {
              "query": "大额存单目前有哪些利率优惠政策？"
            },
            {
              "query": "办理大额存单可以享受哪些利息优惠？"
            },
            {
              "query": "现在银行的大额存单利率是否有特别优惠活动？"
            }
          ],
          "candidate_docs": [
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.4998,
              "metadata": {
                "doc_id": "doc_1187",
                "name": "手机银行使用指引.docx",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "sharing_scope": "面向客户知识",
                "department": "电子银行部",
                "knowledge_field": "操作指南",
                "knowledge_type": "使用手册",
                "knowledge_column": "手机银行",
                "type": "Word文档",
                "is_valid": "有效",
                "datetime": "2024-02-20 14:15:00"
              }
            },
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_3421",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "score": 0.4685,
              "metadata": {
                "doc_id": "doc_3421",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope": "面向员工知识",
                "department": "风险管理部门",
                "knowledge_field": "风险管理",
                "knowledge_type": "政策文件",
                "knowledge_column": "信用卡业务",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-01-15 10:30:00"
              }
            },
            {
              "retriever_from": "text_res",
              "content_no": "chunk_2095",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "score": 0.4406,
              "metadata": {
                "doc_id": "doc_2095",
                "name": "银行卡密码安全规范.pdf",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "sharing_scope": "面向员工知识",
                "department": "安全合规部",
                "knowledge_field": "安全管理",
                "knowledge_type": "规范文件",
                "knowledge_column": "密码管理",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-03-10 09:45:00"
              }
            },
            {
              "retriever_from": "text_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.4302,
              "metadata": {
                "doc_id": "doc_1187",
                "name": "手机银行使用指引.docx",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "sharing_scope": "面向客户知识",
                "department": "电子银行部",
                "knowledge_field": "操作指南",
                "knowledge_type": "使用手册",
                "knowledge_column": "手机银行",
                "type": "Word文档",
                "is_valid": "有效",
                "datetime": "2024-02-20 14:15:00"
              }
            },
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_2095",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "score": 0.419,
              "metadata": {
                "doc_id": "doc_2095",
                "name": "银行卡密码安全规范.pdf",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "sharing_scope": "面向员工知识",
                "department": "安全合规部",
                "knowledge_field": "安全管理",
                "knowledge_type": "规范文件",
                "knowledge_column": "密码管理",
                "type": "PDF文档",
                "is_valid": "有效",
                "datetime": "2024-03-10 09:45:00"
              }
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
          }
        },
        "output": {
          "data": {
            "id": "019c27497bc58e3c142788229063549b",
            "object": "chat.completion",
            "created": 1770185653,
            "model": "Qwen/Qwen3-14B",
            "choices": [
              {
                "index": 0,
                "message": {
                  "role": "assistant",
                  "content": "关于大额存单的利率优惠，目前我行提供的大额存单产品利率根据市场情况和客户资质有所不同，具体优惠信息请以手机银行或营业网点的最新公告为准。建议您登录手机银行查看当前可选的大额存单产品，或前往,
                  "reference": [
                    {
                      "retriever_from": "emb_res",
                      "content_no": "chunk_1187",
                      "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                      "score": 0.4998,
                      "metadata": {
                        "doc_id": "doc_1187",
                        "name": "手机银行使用指引.docx",
                        "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                        "sharing_scope": "面向客户知识",
                        "department": "电子银行部",
                        "knowledge_field": "操作指南",
                        "knowledge_type": "使用手册",
                        "knowledge_column": "手机银行",
                        "type": "Word文档",
                        "is_valid": "有效",
                        "datetime": "2024-02-20 14:15:00"
                      }
                    },
                    {
                      "retriever_from": "emb_res",
                      "content_no": "chunk_3421",
                      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                      "score": 0.4685,
                      "metadata": {
                        "doc_id": "doc_3421",
                        "name": "信用卡风险管理办法.pdf",
                        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                        "sharing_scope": "面向员工知识",
                        "department": "风险管理部门",
                        "knowledge_field": "风险管理",
                        "knowledge_type": "政策文件",
                        "knowledge_column": "信用卡业务",
                        "type": "PDF文档",
                        "is_valid": "有效",
                        "datetime": "2024-01-15 10:30:00"
                      }
                    },
                    {
                      "retriever_from": "text_res",
                      "content_no": "chunk_2095",
                      "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                      "score": 0.4406,
                      "metadata": {
                        "doc_id": "doc_2095",
                        "name": "银行卡密码安全规范.pdf",
                        "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                        "sharing_scope": "面向员工知识",
                        "department": "安全合规部",
                        "knowledge_field": "安全管理",
                        "knowledge_type": "规范文件",
                        "knowledge_column": "密码管理",
                        "type": "PDF文档",
                        "is_valid": "有效",
                        "datetime": "2024-03-10 09:45:00"
                      }
                    },
                    {
                      "retriever_from": "text_res",
                      "content_no": "chunk_1187",
                      "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                      "score": 0.4302,
                      "metadata": {
                        "doc_id": "doc_1187",
                        "name": "手机银行使用指引.docx",
                        "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                        "sharing_scope": "面向客户知识",
                        "department": "电子银行部",
                        "knowledge_field": "操作指南",
                        "knowledge_type": "使用手册",
                        "knowledge_column": "手机银行",
                        "type": "Word文档",
                        "is_valid": "有效",
                        "datetime": "2024-02-20 14:15:00"
                      }
                    },
                    {
                      "retriever_from": "emb_res",
                      "content_no": "chunk_2095",
                      "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                      "score": 0.419,
                      "metadata": {
                        "doc_id": "doc_2095",
                        "name": "银行卡密码安全规范.pdf",
                        "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                        "sharing_scope": "面向员工知识",
                        "department": "安全合规部",
                        "knowledge_field": "安全管理",
                        "knowledge_type": "规范文件",
                        "knowledge_column": "密码管理",
                        "type": "PDF文档",
                        "is_valid": "有效",
                        "datetime": "2024-03-10 09:45:00"
                      }
                    }
                  ]
                },
                "finish_reason": "stop"
              }
            ],
            "usage": {
              "prompt_tokens": 245,
              "completion_tokens": 79,
              "total_tokens": 324,
              "completion_tokens_details": {
                "reasoning_tokens": 0
              }
            },
            "system_fingerprint": ""
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2026-02-04 14:14:12",
        "end_time": "2026-02-04 14:14:14",
        "is_final_output": true,
        "operator_version_id": "8d98a9fa842866a161708abf91de508f",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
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
          "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9",
          "published_path": "operators/query_rewriter_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-xxx",
              "model_name": "Qwen/Qwen3-14B"
            },
            "rewrite_rounds": 2,
            "expand_size": 3
          },
          "operator_name": "重写扩展算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b701",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
        },
        {
          "id": "n2_intent_classifier",
          "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6",
          "name": "意图分类器",
          "operator_code": "intent_classifier",
          "operator_version": "1.0.0",
          "operator_version_id": "07a19001d11a426654dcc92093d15929",
          "published_path": "operators/intent_classifier_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-xxx",
              "model_name": "Qwen/Qwen3-14B"
            },
            "intents": [
              "open_domain",
              "knowledge_base"
            ]
          },
          "operator_name": "意图识别算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b702",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
        },
        {
          "id": "n3_open_domain_answer",
          "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
          "name": "开放域回答",
          "operator_code": "answer_aggregator",
          "operator_version": "1.0.0",
          "operator_version_id": "8d98a9fa842866a161708abf91de508f",
          "published_path": "operators/answer_aggregator_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": [],
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-xxx",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b703",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
        },
        {
          "id": "n4_faq_retriever",
          "operator_id": "af4693a4e007f03c1fea47cded2b64e1",
          "name": "FAQ检索器",
          "operator_code": "faq_retriever",
          "operator_version": "1.0.0",
          "operator_version_id": "92dce379327f8423fb5dc5e18c15901a",
          "published_path": "operators/faq_retriever_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "intent_label": "knowledge_base",
            "vector_store": {
              "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
              "TRS_DATABASE_DB": "xxxx",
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
                "index_name": "bank_faq_deposit",
                "top_k": 5
              },
              {
                "index_name": "bank_faq_loan",
                "top_k": 10
              },
              {
                "index_name": "bank_faq_wealth",
                "top_k": 8
              }
            ],
            "confidence_threshold": 0.85
          },
          "operator_name": "FAQ检索算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b704",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
        },
        {
          "id": "n5_faq_answer",
          "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
          "name": "FAQ回答生成",
          "operator_code": "answer_aggregator",
          "operator_version": "1.0.0",
          "operator_version_id": "8d98a9fa842866a161708abf91de508f",
          "published_path": "operators/answer_aggregator_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n4_faq_retriever.data.candidates}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-xxx",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b705",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
        },
        {
          "id": "n6_hybrid_retriever",
          "operator_id": "8cd2937b5b1df843febb93ce9cc57f30",
          "name": "混合检索器",
          "operator_code": "hybrid_retriever",
          "operator_version": "1.0.0",
          "operator_version_id": "3c634bcde8b64b1b2ad4cf7a846ed436",
          "published_path": "operators/hybrid_retriever_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "vector_store": {
              "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
              "TRS_DATABASE_DB": "xxxx",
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
                "index_name": "bank_doc_products",
                "top_k": 5
              },
              {
                "index_name": "bank_doc_policies",
                "top_k": 10
              },
              {
                "index_name": "bank_doc_operations",
                "top_k": 8
              }
            ]
          },
          "operator_name": "混合检索算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b706",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
        },
        {
          "id": "n7_reranker",
          "operator_id": "25e34d1523f7fecfd6bed66006aad381",
          "name": "文档重排器",
          "operator_code": "doc_reranker",
          "operator_version": "1.0.0",
          "operator_version_id": "6c33ff4356f746c5c3af727154392250",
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
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b707",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
        },
        {
          "id": "n8_data_filter",
          "operator_id": "6d766ed7b946ed28e52fa7301a64730c",
          "name": "数据过滤器",
          "operator_code": "data_filter",
          "operator_version": "1.0.0",
          "operator_version_id": "ec43d2e105e5f5655dab5f97e04c91c7",
          "published_path": "operators/data_filter_1_0_0.zip",
          "inputs": {
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-xxx",
              "model_name": "Qwen/Qwen3-14B"
            },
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
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b708",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
        },
        {
          "id": "n9_hybrid_answer",
          "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
          "name": "混合回答生成",
          "operator_code": "answer_aggregator",
          "operator_version": "1.0.0",
          "operator_version_id": "8d98a9fa842866a161708abf91de508f",
          "published_path": "operators/answer_aggregator_1_0_0.zip",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n8_data_filter.data.candidate_docs}",
            "llm_service": {
              "base_url": "https://api.siliconflow.cn/v1/chat/completions",
              "api_key": "sk-xxx",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b709",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200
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
        }
      ]
    },
    "template": {
      "id": "2233e0f6068da2267fd2cd03ee2ba922",
      "name": "一期知识问答编排模板",
      "description": "处理银行业务相关问题的智能问答流程，包括查询重写、意图分类、FAQ检索、混合检索和答案聚合等",
      "version": "1.0.0"
    }
  }
}
```

## 3. 模板调试-流式

### 3.1 接口请求

测试脚本：

```shell
$ curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @test_knowledge_template_v1.json > response.txt
```

其中 test_knowledge_template_v1.json 将 "stream" 改为 true 即可开启。

### 3.2 接口返回

```json
data: {"type": "flow_start", "trace_id": "trace_1763913018290_4451dda1", "run_id": "run-1775545123839-15f22b16"}

data: {"type": "node_complete", "node": "查询重写器", "node_id": "n1_query_rewriter", "operator_id": "21f919cdfb1f83655474052df2429f25", "operator_code": "query_rewriter", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 2090, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "rewrite_rounds": 2, "expand_size": 3}, "output": {"code": 200, "msg": "请求成功", "data": {"rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}]}}, "start_time": "2026-04-07 14:58:43", "end_time": "2026-04-07 14:58:45", "is_final_output": false, "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "node_complete", "node": "意图分类器", "node_id": "n2_intent_classifier", "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6", "operator_code": "intent_classifier", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 737, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "intents": ["open_domain", "knowledge_base"]}, "output": {"code": 200, "msg": "请求成功", "data": {"intent_label": "knowledge_base", "confidence": 0.95}}, "start_time": "2026-04-07 14:58:45", "end_time": "2026-04-07 14:58:46", "is_final_output": false, "operator_version_id": "07a19001d11a426654dcc92093d15929", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "node_complete", "node": "FAQ检索器", "node_id": "n4_faq_retriever", "operator_id": "af4693a4e007f03c1fea47cded2b64e1", "operator_code": "faq_retriever", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 224, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "intent_label": "knowledge_base", "vector_store": {"TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088", "TRS_DATABASE_DB": "xxxx", "TRS_DATABASE_LICENSE": "xxxx"}, "embedding_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-m3-fengxian-new"}, "index_config": [{"index_name": "bank_faq_deposit", "top_k": 5}, {"index_name": "bank_faq_loan", "top_k": 10}, {"index_name": "bank_faq_wealth", "top_k": 8}], "confidence_threshold": 0.85}, "output": {"code": 200, "msg": "请求成功", "data": {"hit": false, "faq_id": "", "faq_answer": "", "candidates": [{"retriever_from": "faq_res", "content_no": "doc_1187", "content": "问题：银行卡密码记不清了怎么办？\n答案：银行卡密码可通过手机银行安全中心进行重置。", "score": 0.8047, "metadata": {"doc_id": "doc_1187", "name": "手机银行操作手册.docx", "corpus": "若记不清银行卡密码，可通过登录手机银行APP，进入安全中心功能，按照指引完成密码重置操作。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "数字银行", "knowledge_type": "使用手册", "knowledge_column": "自助服务", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-15 14:20:00"}}, {"retriever_from": "faq_res", "content_no": "doc_2095", "content": "问题：银行卡密码忘了咋办？\n答案：忘记银行卡密码时，可前往柜台办理重置手续。", "score": 0.8015, "metadata": {"doc_id": "doc_2095", "name": "柜台服务规范.pdf", "corpus": "若忘记银行卡密码，客户可前往银行柜台，出示有效身份证件，由柜员协助办理密码重置业务。", "sharing_scope": "面向员工知识", "department": "运营管理部", "knowledge_field": "柜面服务", "knowledge_type": "服务规范", "knowledge_column": "账户服务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-05 11:10:00"}}, {"retriever_from": "faq_res", "content_no": "doc_3421", "content": "问题：银行卡密码忘了怎么办？\n答案：请携带身份证前往任意营业网点办理密码重置。", "score": 0.7974, "metadata": {"doc_id": "doc_3421", "name": "银行卡业务指南.pdf", "corpus": "若忘记银行卡密码，为保障账户安全，请携带本人有效身份证件前往任意银行营业网点办理密码重置手续。", "sharing_scope": "面向客户知识", "department": "个人银行部", "knowledge_field": "账户管理", "knowledge_type": "操作指南", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-10 09:30:00"}}]}}, "start_time": "2026-04-07 14:58:46", "end_time": "2026-04-07 14:58:46", "is_final_output": false, "operator_version_id": "92dce379327f8423fb5dc5e18c15901a", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "node_complete", "node": "混合检索器", "node_id": "n6_hybrid_retriever", "operator_id": "8cd2937b5b1df843febb93ce9cc57f30", "operator_code": "hybrid_retriever", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 39, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "vector_store": {"TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088", "TRS_DATABASE_DB": "xxxx", "TRS_DATABASE_LICENSE": "xxxx"}, "embedding_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-m3-fengxian-new"}, "index_config": [{"index_name": "bank_doc_products", "top_k": 5}, {"index_name": "bank_doc_policies", "top_k": 10}, {"index_name": "bank_doc_operations", "top_k": 8}]}, "output": {"code": 200, "msg": "请求成功", "data": {"candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.9884, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.975, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.8901, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.8414, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.7767, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}]}}, "start_time": "2026-04-07 14:58:46", "end_time": "2026-04-07 14:58:46", "is_final_output": false, "operator_version_id": "3c634bcde8b64b1b2ad4cf7a846ed436", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "node_complete", "node": "文档重排器", "node_id": "n7_reranker", "operator_id": "25e34d1523f7fecfd6bed66006aad381", "operator_code": "doc_reranker", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 43, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.9884, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.975, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.8901, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.8414, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.7767, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}], "rerank_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-rerank-fengxian-new"}, "top_k": 5}, "output": {"code": 200, "msg": "请求成功", "data": {"candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}]}}, "start_time": "2026-04-07 14:58:46", "end_time": "2026-04-07 14:58:47", "is_final_output": false, "operator_version_id": "6c33ff4356f746c5c3af727154392250", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "node_complete", "node": "数据过滤器", "node_id": "n8_data_filter", "operator_id": "6d766ed7b946ed28e52fa7301a64730c", "operator_code": "data_filter", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 30, "error": null, "inputs": {"llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}], "filter_types": ["relevance", "compliance"]}, "output": {"data": {"candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}]}, "msg": "请求成功", "code": 200}, "start_time": "2026-04-07 14:58:47", "end_time": "2026-04-07 14:58:47", "is_final_output": false, "operator_version_id": "ec43d2e105e5f5655dab5f97e04c91c7", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "node_complete", "node": "混合回答生成", "node_id": "n9_hybrid_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 1275, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}], "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}}, "output": {"data": {"id": "019d66bc92005112eddfc208c60b8edf", "object": "chat.completion", "created": 1775545127, "model": "Qwen/Qwen3-14B", "choices": [{"index": 0, "message": {"role": "assistant", "content": "根据您的问题，目前没有涉及信用卡被冻结或解冻的相关内容。关于大额存单的利率优惠，建议您咨询银行的个人理财或存款业务部门，以获取最新的利率信息和优惠政策。您也可以通过手机银行或前往营业网点了解详细情况。", "reference": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}]}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 245, "completion_tokens": 58, "total_tokens": 303, "completion_tokens_details": {"reasoning_tokens": 0}}, "system_fingerprint": ""}, "msg": "请求成功", "code": 200}, "start_time": "2026-04-07 14:58:47", "end_time": "2026-04-07 14:58:48", "is_final_output": false, "operator_version_id": "8d98a9fa842866a161708abf91de508f", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "node_complete", "node": "开放域回答", "node_id": "n3_open_domain_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null, "is_final_output": false, "operator_version_id": "8d98a9fa842866a161708abf91de508f", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "node_complete", "node": "FAQ回答生成", "node_id": "n5_faq_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null, "is_final_output": false, "operator_version_id": "8d98a9fa842866a161708abf91de508f", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}

data: {"type": "flow_end", "result": {"run_id": "run-1775545123839-15f22b16", "trace_id": "trace_1763913018290_4451dda1", "status": "success", "start_time": "2026-04-07 14:58:43", "end_time": "2026-04-07 14:58:48", "latency_ms": 4517, "messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "output": {"id": "019d66bc92005112eddfc208c60b8edf", "object": "chat.completion", "created": 1775545127, "model": "Qwen/Qwen3-14B", "choices": [{"index": 0, "message": {"role": "assistant", "content": "根据您的问题，目前没有涉及信用卡被冻结或解冻的相关内容。关于大额存单的利率优惠，建议您咨询银行的个人理财或存款业务部门，以获取最新的利率信息和优惠政策。您也可以通过手机银行或前往营业网点了解详细情况。", "reference": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}]}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 245, "completion_tokens": 58, "total_tokens": 303, "completion_tokens_details": {"reasoning_tokens": 0}}, "system_fingerprint": ""}, "logs": [{"node": "查询重写器", "node_id": "n1_query_rewriter", "operator_id": "21f919cdfb1f83655474052df2429f25", "operator_code": "query_rewriter", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 2090, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "rewrite_rounds": 2, "expand_size": 3}, "output": {"code": 200, "msg": "请求成功", "data": {"rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}]}}, "start_time": "2026-04-07 14:58:43", "end_time": "2026-04-07 14:58:45", "is_final_output": false, "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}, {"node": "意图分类器", "node_id": "n2_intent_classifier", "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6", "operator_code": "intent_classifier", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 737, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "intents": ["open_domain", "knowledge_base"]}, "output": {"code": 200, "msg": "请求成功", "data": {"intent_label": "knowledge_base", "confidence": 0.95}}, "start_time": "2026-04-07 14:58:45", "end_time": "2026-04-07 14:58:46", "is_final_output": false, "operator_version_id": "07a19001d11a426654dcc92093d15929", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}, {"node": "开放域回答", "node_id": "n3_open_domain_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null, "is_final_output": false, "operator_version_id": "8d98a9fa842866a161708abf91de508f", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}, {"node": "FAQ检索器", "node_id": "n4_faq_retriever", "operator_id": "af4693a4e007f03c1fea47cded2b64e1", "operator_code": "faq_retriever", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 224, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "intent_label": "knowledge_base", "vector_store": {"TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088", "TRS_DATABASE_DB": "xxxx", "TRS_DATABASE_LICENSE": "xxxx"}, "embedding_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-m3-fengxian-new"}, "index_config": [{"index_name": "bank_faq_deposit", "top_k": 5}, {"index_name": "bank_faq_loan", "top_k": 10}, {"index_name": "bank_faq_wealth", "top_k": 8}], "confidence_threshold": 0.85}, "output": {"code": 200, "msg": "请求成功", "data": {"hit": false, "faq_id": "", "faq_answer": "", "candidates": [{"retriever_from": "faq_res", "content_no": "doc_1187", "content": "问题：银行卡密码记不清了怎么办？\n答案：银行卡密码可通过手机银行安全中心进行重置。", "score": 0.8047, "metadata": {"doc_id": "doc_1187", "name": "手机银行操作手册.docx", "corpus": "若记不清银行卡密码，可通过登录手机银行APP，进入安全中心功能，按照指引完成密码重置操作。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "数字银行", "knowledge_type": "使用手册", "knowledge_column": "自助服务", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-15 14:20:00"}}, {"retriever_from": "faq_res", "content_no": "doc_2095", "content": "问题：银行卡密码忘了咋办？\n答案：忘记银行卡密码时，可前往柜台办理重置手续。", "score": 0.8015, "metadata": {"doc_id": "doc_2095", "name": "柜台服务规范.pdf", "corpus": "若忘记银行卡密码，客户可前往银行柜台，出示有效身份证件，由柜员协助办理密码重置业务。", "sharing_scope": "面向员工知识", "department": "运营管理部", "knowledge_field": "柜面服务", "knowledge_type": "服务规范", "knowledge_column": "账户服务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-05 11:10:00"}}, {"retriever_from": "faq_res", "content_no": "doc_3421", "content": "问题：银行卡密码忘了怎么办？\n答案：请携带身份证前往任意营业网点办理密码重置。", "score": 0.7974, "metadata": {"doc_id": "doc_3421", "name": "银行卡业务指南.pdf", "corpus": "若忘记银行卡密码，为保障账户安全，请携带本人有效身份证件前往任意银行营业网点办理密码重置手续。", "sharing_scope": "面向客户知识", "department": "个人银行部", "knowledge_field": "账户管理", "knowledge_type": "操作指南", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-10 09:30:00"}}]}}, "start_time": "2026-04-07 14:58:46", "end_time": "2026-04-07 14:58:46", "is_final_output": false, "operator_version_id": "92dce379327f8423fb5dc5e18c15901a", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}, {"node": "FAQ回答生成", "node_id": "n5_faq_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null, "is_final_output": false, "operator_version_id": "8d98a9fa842866a161708abf91de508f", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}, {"node": "混合检索器", "node_id": "n6_hybrid_retriever", "operator_id": "8cd2937b5b1df843febb93ce9cc57f30", "operator_code": "hybrid_retriever", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 39, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "vector_store": {"TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088", "TRS_DATABASE_DB": "xxxx", "TRS_DATABASE_LICENSE": "xxxx"}, "embedding_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-m3-fengxian-new"}, "index_config": [{"index_name": "bank_doc_products", "top_k": 5}, {"index_name": "bank_doc_policies", "top_k": 10}, {"index_name": "bank_doc_operations", "top_k": 8}]}, "output": {"code": 200, "msg": "请求成功", "data": {"candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.9884, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.975, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.8901, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.8414, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.7767, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}]}}, "start_time": "2026-04-07 14:58:46", "end_time": "2026-04-07 14:58:46", "is_final_output": false, "operator_version_id": "3c634bcde8b64b1b2ad4cf7a846ed436", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}, {"node": "文档重排器", "node_id": "n7_reranker", "operator_id": "25e34d1523f7fecfd6bed66006aad381", "operator_code": "doc_reranker", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 43, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.9884, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.975, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.8901, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.8414, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.7767, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}], "rerank_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-rerank-fengxian-new"}, "top_k": 5}, "output": {"code": 200, "msg": "请求成功", "data": {"candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}]}}, "start_time": "2026-04-07 14:58:46", "end_time": "2026-04-07 14:58:47", "is_final_output": false, "operator_version_id": "6c33ff4356f746c5c3af727154392250", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}, {"node": "数据过滤器", "node_id": "n8_data_filter", "operator_id": "6d766ed7b946ed28e52fa7301a64730c", "operator_code": "data_filter", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 30, "error": null, "inputs": {"llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}], "filter_types": ["relevance", "compliance"]}, "output": {"data": {"candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}]}, "msg": "请求成功", "code": 200}, "start_time": "2026-04-07 14:58:47", "end_time": "2026-04-07 14:58:47", "is_final_output": false, "operator_version_id": "ec43d2e105e5f5655dab5f97e04c91c7", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}, {"node": "混合回答生成", "node_id": "n9_hybrid_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_type": "知识问答类别", "status": "success", "latency_ms": 1275, "error": null, "inputs": {"messages": [{"role": "user", "content": "我想办理大额存单，有什么利率优惠吗？"}], "rewritten_query": "我想办理大额存单，有什么利率优惠吗？", "expanded_queries": [{"query": "大额存单目前有哪些利率优惠政策？"}, {"query": "办理大额存单能享受哪些利率好处？"}, {"query": "现在去银行办理大额存单有什么利率优势？"}], "candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}], "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}}, "output": {"data": {"id": "019d66bc92005112eddfc208c60b8edf", "object": "chat.completion", "created": 1775545127, "model": "Qwen/Qwen3-14B", "choices": [{"index": 0, "message": {"role": "assistant", "content": "根据您的问题，目前没有涉及信用卡被冻结或解冻的相关内容。关于大额存单的利率优惠，建议您咨询银行的个人理财或存款业务部门，以获取最新的利率信息和优惠政策。您也可以通过手机银行或前往营业网点了解详细情况。", "reference": [{"retriever_from": "emb_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4957, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4873, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}, {"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.467, "metadata": {"doc_id": "doc_3421", "name": "信用卡风险管理办法.pdf", "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。", "sharing_scope": "面向员工知识", "department": "风险管理部门", "knowledge_field": "风险管理", "knowledge_type": "政策文件", "knowledge_column": "信用卡业务", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-01-15 10:30:00"}}, {"retriever_from": "text_res", "content_no": "chunk_1187", "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。", "score": 0.4536, "metadata": {"doc_id": "doc_1187", "name": "手机银行使用指引.docx", "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。", "sharing_scope": "面向客户知识", "department": "电子银行部", "knowledge_field": "操作指南", "knowledge_type": "使用手册", "knowledge_column": "手机银行", "type": "Word文档", "is_valid": "有效", "datetime": "2024-02-20 14:15:00"}}, {"retriever_from": "text_res", "content_no": "chunk_2095", "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。", "score": 0.4131, "metadata": {"doc_id": "doc_2095", "name": "银行卡密码安全规范.pdf", "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。", "sharing_scope": "面向员工知识", "department": "安全合规部", "knowledge_field": "安全管理", "knowledge_type": "规范文件", "knowledge_column": "密码管理", "type": "PDF文档", "is_valid": "有效", "datetime": "2024-03-10 09:45:00"}}]}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 245, "completion_tokens": 58, "total_tokens": 303, "completion_tokens_details": {"reasoning_tokens": 0}}, "system_fingerprint": ""}, "msg": "请求成功", "code": 200}, "start_time": "2026-04-07 14:58:47", "end_time": "2026-04-07 14:58:48", "is_final_output": true, "operator_version_id": "8d98a9fa842866a161708abf91de508f", "package_file_hash": null, "max_retries": null, "timeout_ms": null, "retry_interval_ms": null, "retry_count": 0, "timeout_count": 0}], "template": {"id": "2233e0f6068da2267fd2cd03ee2ba922", "name": "一期知识问答编排模板", "description": "处理银行业务相关问题的智能问答流程，包括查询重写、意图分类、FAQ检索、混合检索和答案聚合等", "version": "1.0.0"}, "flow_json": {"nodes": [{"id": "n1_query_rewriter", "operator_id": "21f919cdfb1f83655474052df2429f25", "name": "查询重写器", "operator_code": "query_rewriter", "operator_version": "1.0.0", "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9", "published_path": "operators/query_rewriter_1_0_0.zip", "inputs": {"messages": "${messages}", "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "rewrite_rounds": 2, "expand_size": 3}, "operator_name": "重写扩展算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b701", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}, {"id": "n2_intent_classifier", "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6", "name": "意图分类器", "operator_code": "intent_classifier", "operator_version": "1.0.0", "operator_version_id": "07a19001d11a426654dcc92093d15929", "published_path": "operators/intent_classifier_1_0_0.zip", "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "intents": ["open_domain", "knowledge_base"]}, "operator_name": "意图识别算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b702", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}, {"id": "n3_open_domain_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "name": "开放域回答", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_version_id": "8d98a9fa842866a161708abf91de508f", "published_path": "operators/answer_aggregator_1_0_0.zip", "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "candidate_docs": [], "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}}, "operator_name": "答案聚合算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b703", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}, {"id": "n4_faq_retriever", "operator_id": "af4693a4e007f03c1fea47cded2b64e1", "name": "FAQ检索器", "operator_code": "faq_retriever", "operator_version": "1.0.0", "operator_version_id": "92dce379327f8423fb5dc5e18c15901a", "published_path": "operators/faq_retriever_1_0_0.zip", "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "intent_label": "knowledge_base", "vector_store": {"TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088", "TRS_DATABASE_DB": "xxxx", "TRS_DATABASE_LICENSE": "xxxx"}, "embedding_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-m3-fengxian-new"}, "index_config": [{"index_name": "bank_faq_deposit", "top_k": 5}, {"index_name": "bank_faq_loan", "top_k": 10}, {"index_name": "bank_faq_wealth", "top_k": 8}], "confidence_threshold": 0.85}, "operator_name": "FAQ检索算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b704", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}, {"id": "n5_faq_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "name": "FAQ回答生成", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_version_id": "8d98a9fa842866a161708abf91de508f", "published_path": "operators/answer_aggregator_1_0_0.zip", "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "candidate_docs": "${n4_faq_retriever.data.candidates}", "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}}, "operator_name": "答案聚合算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b705", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}, {"id": "n6_hybrid_retriever", "operator_id": "8cd2937b5b1df843febb93ce9cc57f30", "name": "混合检索器", "operator_code": "hybrid_retriever", "operator_version": "1.0.0", "operator_version_id": "3c634bcde8b64b1b2ad4cf7a846ed436", "published_path": "operators/hybrid_retriever_1_0_0.zip", "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "vector_store": {"TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088", "TRS_DATABASE_DB": "xxxx", "TRS_DATABASE_LICENSE": "xxxx"}, "embedding_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-m3-fengxian-new"}, "index_config": [{"index_name": "bank_doc_products", "top_k": 5}, {"index_name": "bank_doc_policies", "top_k": 10}, {"index_name": "bank_doc_operations", "top_k": 8}]}, "operator_name": "混合检索算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b706", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}, {"id": "n7_reranker", "operator_id": "25e34d1523f7fecfd6bed66006aad381", "name": "文档重排器", "operator_code": "doc_reranker", "operator_version": "1.0.0", "operator_version_id": "6c33ff4356f746c5c3af727154392250", "published_path": "operators/doc_reranker_1_0_0.zip", "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "candidate_docs": "${n6_hybrid_retriever.data.candidate_docs}", "rerank_service": {"ModelSDKUrl": "http://21.64.210.175/api/esf/gateway", "SourceSysId": "05600004", "ConsumerId": "10890001", "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484", "ServiceAction": "sk-xxxx", "ApiName": "bge-rerank-fengxian-new"}, "top_k": 5}, "operator_name": "重排序算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b707", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}, {"id": "n8_data_filter", "operator_id": "6d766ed7b946ed28e52fa7301a64730c", "name": "数据过滤器", "operator_code": "data_filter", "operator_version": "1.0.0", "operator_version_id": "ec43d2e105e5f5655dab5f97e04c91c7", "published_path": "operators/data_filter_1_0_0.zip", "inputs": {"llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}, "messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "candidate_docs": "${n7_reranker.data.candidate_docs}", "filter_types": ["relevance", "compliance"]}, "operator_name": "筛选过滤算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b708", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}, {"id": "n9_hybrid_answer", "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24", "name": "混合回答生成", "operator_code": "answer_aggregator", "operator_version": "1.0.0", "operator_version_id": "8d98a9fa842866a161708abf91de508f", "published_path": "operators/answer_aggregator_1_0_0.zip", "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "candidate_docs": "${n8_data_filter.data.candidate_docs}", "llm_service": {"base_url": "https://api.siliconflow.cn/v1/chat/completions", "api_key": "sk-xxx", "model_name": "Qwen/Qwen3-14B"}}, "operator_name": "答案聚合算子", "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea", "operators_type_name": "知识问答类别", "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b709", "max_retries": 0, "timeout_ms": 30000, "retry_interval_ms": 200}], "edges": [{"source": "n1_query_rewriter", "target": "n2_intent_classifier", "condition": null}, {"source": "n2_intent_classifier", "target": "n3_open_domain_answer", "condition": "data.intent_label == 'open_domain'"}, {"source": "n2_intent_classifier", "target": "n4_faq_retriever", "condition": "data.intent_label == 'knowledge_base'"}, {"source": "n4_faq_retriever", "target": "n5_faq_answer", "condition": "data.hit == True"}, {"source": "n4_faq_retriever", "target": "n6_hybrid_retriever", "condition": "data.hit == False"}, {"source": "n6_hybrid_retriever", "target": "n7_reranker", "condition": null}, {"source": "n7_reranker", "target": "n8_data_filter", "condition": null}, {"source": "n8_data_filter", "target": "n9_hybrid_answer", "condition": null}], "entry_node": [{"node_id": "n1_query_rewriter", "operator_code": "query_rewriter"}], "output_nodes": [{"node_id": "n3_open_domain_answer", "operator_code": "answer_aggregator"}, {"node_id": "n5_faq_answer", "operator_code": "answer_aggregator"}, {"node_id": "n9_hybrid_answer", "operator_code": "answer_aggregator"}]}}}

data: [DONE]
```

## 4. 模板调试-代码节点

### 4.1 接口请求

测试脚本：

```shell
$ curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @test_code_template_v5.json | jq '.'
```

test_code_template_v5.json 的内容

```json
{
    "trace_id": "test_code_node_001",
    "stream": false,
    "template": {
        "id": "code_node_test",
        "name": "代码节点测试模板",
        "description": "测试内联代码节点串联上下游",
        "version": "1.0.0"
    },
    "messages": [
        {
            "role": "user",
            "content": "hello"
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b701",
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
                "id": "n2_code_processor",
                "name": "代码处理节点",
                "node_type": "code",
                "inputs": {
                    "code": "def main(ctx):\n    import time\n    text = ctx.get('rewritten_query', '')\n    time.sleep(0.1)\n    return {'upper_query': text.upper(), 'length': len(text)}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}"
                }
            },
            {
                "id": "n3_answer_aggregator",
                "name": "答案聚合器",
                "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
                "operator_code": "answer_aggregator",
                "operator_name": "答案聚合算子",
                "operator_version_id": "8d98a9fa842866a161708abf91de508f",
                "operator_version": "1.0.0",
                "published_path": "operators/answer_aggregator_1_0_0.zip",
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b709",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
                "max_retries": 0,
                "timeout_ms": 30000,
                "retry_interval_ms": 200,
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
            }
        ],
        "edges": [
            {
                "source": "n1_query_rewriter",
                "target": "n2_code_processor"
            },
            {
                "source": "n2_code_processor",
                "target": "n3_answer_aggregator"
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
                "node_id": "n3_answer_aggregator",
                "operator_code": "answer_aggregator"
            }
        ]
    }
}
```

### 4.2 接口返回

```json
{
  "code": 200,
  "message": "ok",
  "data": {
    "run_id": "run-1776675077908-fc3a92dc",
    "trace_id": "test_code_node_001",
    "status": "success",
    "start_time": "2026-04-20 16:51:17",
    "end_time": "2026-04-20 16:51:24",
    "latency_ms": 6285,
    "messages": [
      {
        "role": "user",
        "content": "hello"
      }
    ],
    "output": {
      "id": "019daa164d876ce20c5eba20f313494c",
      "object": "chat.completion",
      "created": 1776675082,
      "model": "Qwen/Qwen3-14B",
      "choices": [
        {
          "index": 0,
          "message": {
            "role": "assistant",
            "content": "您好，欢迎致电银行服务热线！我是您的客服代表，请问您需要办理什么业务呢？",
            "reference": []
          },
          "finish_reason": "stop"
        }
      ],
      "usage": {
        "prompt_tokens": 48,
        "completion_tokens": 21,
        "total_tokens": 69,
        "completion_tokens_details": {
          "reasoning_tokens": 0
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
        "latency_ms": 3321,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "hello"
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
            "rewritten_query": "hello",
            "expanded_queries": [
              {
                "query": "你好，有什么可以帮助你的吗？"
              },
              {
                "query": "您好，请问有什么问题需要咨询？"
              },
              {
                "query": "欢迎，很高兴为你服务。"
              }
            ]
          }
        },
        "start_time": "2026-04-20 16:51:17",
        "end_time": "2026-04-20 16:51:21",
        "is_final_output": false,
        "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
      },
      {
        "node": "代码处理节点",
        "node_id": "n2_code_processor",
        "operator_id": "",
        "operator_code": "unknown",
        "operator_version": "default",
        "operator_type": "unknown",
        "status": "success",
        "latency_ms": 107,
        "error": null,
        "inputs": {
          "code": "def main(ctx):\n    import time\n    text = ctx.get('rewritten_query', '')\n    time.sleep(0.1)\n    return {'upper_query': text.upper(), 'length': len(text)}",
          "rewritten_query": "hello"
        },
        "output": {
          "upper_query": "HELLO",
          "length": 5
        },
        "start_time": "2026-04-20 16:51:21",
        "end_time": "2026-04-20 16:51:21",
        "is_final_output": false,
        "operator_version_id": null,
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
      },
      {
        "node": "答案聚合器",
        "node_id": "n3_answer_aggregator",
        "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
        "operator_code": "answer_aggregator",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 2832,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "hello"
            }
          ],
          "rewritten_query": "hello",
          "expanded_queries": [
            {
              "query": "你好，有什么可以帮助你的吗？"
            },
            {
              "query": "您好，请问有什么问题需要咨询？"
            },
            {
              "query": "欢迎，很高兴为你服务。"
            }
          ],
          "candidate_docs": null,
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          }
        },
        "output": {
          "data": {
            "id": "019daa164d876ce20c5eba20f313494c",
            "object": "chat.completion",
            "created": 1776675082,
            "model": "Qwen/Qwen3-14B",
            "choices": [
              {
                "index": 0,
                "message": {
                  "role": "assistant",
                  "content": "您好，欢迎致电银行服务热线！我是您的客服代表，请问您需要办理什么业务呢？",
                  "reference": []
                },
                "finish_reason": "stop"
              }
            ],
            "usage": {
              "prompt_tokens": 48,
              "completion_tokens": 21,
              "total_tokens": 69,
              "completion_tokens_details": {
                "reasoning_tokens": 0
              }
            },
            "system_fingerprint": ""
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2026-04-20 16:51:21",
        "end_time": "2026-04-20 16:51:24",
        "is_final_output": true,
        "operator_version_id": "8d98a9fa842866a161708abf91de508f",
        "package_file_hash": null,
        "max_retries": null,
        "timeout_ms": null,
        "retry_interval_ms": null,
        "retry_count": 0,
        "timeout_count": 0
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
          "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9",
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
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b701",
          "max_retries": null,
          "timeout_ms": null,
          "retry_interval_ms": null,
          "node_type": "operator"
        },
        {
          "id": "n2_code_processor",
          "operator_id": null,
          "name": "代码处理节点",
          "operator_code": null,
          "operator_version": null,
          "operator_version_id": null,
          "published_path": null,
          "inputs": {
            "code": "def main(ctx):\n    import time\n    text = ctx.get('rewritten_query', '')\n    time.sleep(0.1)\n    return {'upper_query': text.upper(), 'length': len(text)}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}"
          },
          "operator_name": null,
          "operators_type_id": null,
          "operators_type_name": null,
          "package_file_hash": null,
          "max_retries": null,
          "timeout_ms": null,
          "retry_interval_ms": null,
          "node_type": "code"
        },
        {
          "id": "n3_answer_aggregator",
          "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
          "name": "答案聚合器",
          "operator_code": "answer_aggregator",
          "operator_version": "1.0.0",
          "operator_version_id": "8d98a9fa842866a161708abf91de508f",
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
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b709",
          "max_retries": 0,
          "timeout_ms": 30000,
          "retry_interval_ms": 200,
          "node_type": "operator"
        }
      ],
      "edges": [
        {
          "source": "n1_query_rewriter",
          "target": "n2_code_processor",
          "condition": null
        },
        {
          "source": "n2_code_processor",
          "target": "n3_answer_aggregator",
          "condition": null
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
          "node_id": "n3_answer_aggregator",
          "operator_code": "answer_aggregator"
        }
      ]
    },
    "template": {
      "id": "code_node_test",
      "name": "代码节点测试模板",
      "description": "测试内联代码节点串联上下游",
      "version": "1.0.0"
    }
  }
}
```

## 5. 算子打包-非流式

### 5.1 接口请求

```shell
$ curl -X POST "http://127.0.0.1:8000/runtime/build/operators_wheel" \
  -H "Content-Type: application/json" \
  -H "accept: application/json" \
  -d '{
    "trace_id": "trace_1763913018290_4451dda3",
    "build_version": "1.0.0",
    "operators": [
      {
        "code": "query_rewriter",
        "version": "1.0.0",
        "published_path": "operators/query_rewriter_1_0_0.zip"
      },
      {
        "code": "intent_classifier",
        "version": "1.0.0",
        "published_path": "operators/intent_classifier_1_0_0.zip"
      }
    ]
  }'
```

### 5.2 接口返回

```json
{
    "code": 200,
    "message": "Wheel包构建成功",
    "data": {
        "build_id": "build_c3a7e4d2",
        "trace_id": "trace_1763913018290_4451dda3",
        "status": "success",
        "wheel_path": "znwd/operators_whl/znwd_operators-1.0.0-py3-none-any.whl",
        "wheel_name": "znwd_operators-1.0.0-py3-none-any.whl",
        "build_version": "1.0.0",
        "operator_count": 2,
        "duration_ms": 6293,
        "error_message": null
    }
}
```

