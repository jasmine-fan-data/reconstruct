## 0. 变更说明

相较于一期，接口发生的变化如下：

- 输入、输出的结构有所调整
- 算子支持指定具体版本
- 支持了算子的单独调试（独立接口）
- 去除了模板的流式支持（暂时用不到）

相较于二期，接口发生的变化如下：

- 模板调试支持了重试相关参数
- 新增了whl算子包的打包接口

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
  -d @test_knowledge_template_v1 | jq '.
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
    "template": {
        "id": "2233e0f6068da2267fd2cd03ee2ba922",
        "name": "一期问答编排模板",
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b702",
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b704",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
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
                "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b706",
                "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
                "operators_type_name": "知识问答类别",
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
                "inputs": {
                    "llm_service": {
                        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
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
    "run_id": "run-1768517060494-dc00b88b",
    "trace_id": "trace_1763913018290_4451dda1",
    "status": "success",
    "start_time": "2026-01-16 06:44:20",
    "end_time": "2026-01-16 06:44:36",
    "latency_ms": 16448,
    "messages": [
      {
        "role": "user",
        "content": "我想办理大额存单，有什么利率优惠吗？"
      }
    ],
    "output": {
      "id": "019bc3d4de3c6fe70eaec1e37eb72d4a",
      "object": "chat.completion",
      "created": 1768517066,
      "model": "Qwen/Qwen3-14B",
      "choices": [
        {
          "index": 0,
          "message": {
            "role": "assistant",
            "content": "关于大额存单的利率优惠，目前我行根据市场情况和客户需求，定期推出不同的利率优惠活动。具体的优惠信息可能会因时间、产品类型及客户资质而有所不同。建议您通过以下方式了解最新的利率优惠：\n\n1. **手机银行**：登录我行手机银行APP，进入“存款”或“大额存单”相关页面，查看当前可选产品及其对应的利率信息。\n2. **客服热线**：拨打我行客服热线，由专业客服人员为您提供详细的利率优惠信息及办理流程。\n3. **营业网点**：前往就近的我行营业网点，咨询工作人员以获取最新的大额存单利率及优惠活动详情。\n\n如您有特定的存款金额或期限需求，也可以进一步说明，我将为您查询更具体的信息。",
            "reference": [
              {
                "retriever_from": "text_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.4864,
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
                "retriever_from": "emb_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4807,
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
                "retriever_from": "text_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4738,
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
                "score": 0.4708,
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
                "score": 0.4432,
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
              }
            ]
          },
          "finish_reason": "stop"
        }
      ],
      "usage": {
        "prompt_tokens": 247,
        "completion_tokens": 167,
        "total_tokens": 414,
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
        "latency_ms": 3708,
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
            "rewritten_query": "我想办理大额存单，有什么利率优惠吗？",
            "expanded_queries": [
              {
                "query": "大额存单目前有哪些利率优惠政策？"
              },
              {
                "query": "办理大额存单可以享受哪些特别利率？"
              },
              {
                "query": "现在银行推出的大额存单有哪些利率优惠活动？"
              }
            ]
          }
        },
        "start_time": "2026-01-16 06:44:20",
        "end_time": "2026-01-16 06:44:24",
        "is_final_output": false,
        "operator_version_id": "33975c0d40e2305a28dc164a9b1f44c9",
        "package_file_hash": null
      },
      {
        "node": "意图分类器",
        "node_id": "n2_intent_classifier",
        "operator_id": "17de3e4661a598dab6a2f1a9fae9f9a6",
        "operator_code": "intent_classifier",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 1106,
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
              "query": "办理大额存单可以享受哪些特别利率？"
            },
            {
              "query": "现在银行推出的大额存单有哪些利率优惠活动？"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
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
        "start_time": "2026-01-16 06:44:24",
        "end_time": "2026-01-16 06:44:25",
        "is_final_output": false,
        "operator_version_id": "07a19001d11a426654dcc92093d15929",
        "package_file_hash": null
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
        "package_file_hash": null
      },
      {
        "node": "FAQ检索器",
        "node_id": "n4_faq_retriever",
        "operator_id": "af4693a4e007f03c1fea47cded2b64e1",
        "operator_code": "faq_retriever",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 279,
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
              "query": "办理大额存单可以享受哪些特别利率？"
            },
            {
              "query": "现在银行推出的大额存单有哪些利率优惠活动？"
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
        "start_time": "2026-01-16 06:44:25",
        "end_time": "2026-01-16 06:44:25",
        "is_final_output": false,
        "operator_version_id": "92dce379327f8423fb5dc5e18c15901a",
        "package_file_hash": null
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
        "package_file_hash": null
      },
      {
        "node": "混合检索器",
        "node_id": "n6_hybrid_retriever",
        "operator_id": "8cd2937b5b1df843febb93ce9cc57f30",
        "operator_code": "hybrid_retriever",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 127,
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
              "query": "办理大额存单可以享受哪些特别利率？"
            },
            {
              "query": "现在银行推出的大额存单有哪些利率优惠活动？"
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
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.9543,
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
                "score": 0.8459,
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
                "retriever_from": "emb_res",
                "content_no": "chunk_2095",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "score": 0.8211,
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
                "score": 0.8176,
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
                "retriever_from": "text_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.7352,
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
              }
            ]
          }
        },
        "start_time": "2026-01-16 06:44:25",
        "end_time": "2026-01-16 06:44:25",
        "is_final_output": false,
        "operator_version_id": "3c634bcde8b64b1b2ad4cf7a846ed436",
        "package_file_hash": null
      },
      {
        "node": "文档重排器",
        "node_id": "n7_reranker",
        "operator_id": "25e34d1523f7fecfd6bed66006aad381",
        "operator_code": "doc_reranker",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 57,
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
              "query": "办理大额存单可以享受哪些特别利率？"
            },
            {
              "query": "现在银行推出的大额存单有哪些利率优惠活动？"
            }
          ],
          "candidate_docs": [
            {
              "retriever_from": "emb_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.9543,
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
              "score": 0.8459,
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
              "retriever_from": "emb_res",
              "content_no": "chunk_2095",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "score": 0.8211,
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
              "score": 0.8176,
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
              "retriever_from": "text_res",
              "content_no": "chunk_3421",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "score": 0.7352,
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
                "retriever_from": "text_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.4864,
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
                "retriever_from": "emb_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4807,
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
                "retriever_from": "text_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4738,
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
                "score": 0.4708,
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
                "score": 0.4432,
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
              }
            ]
          }
        },
        "start_time": "2026-01-16 06:44:25",
        "end_time": "2026-01-16 06:44:25",
        "is_final_output": false,
        "operator_version_id": "6c33ff4356f746c5c3af727154392250",
        "package_file_hash": null
      },
      {
        "node": "数据过滤器",
        "node_id": "n8_data_filter",
        "operator_id": "6d766ed7b946ed28e52fa7301a64730c",
        "operator_code": "data_filter",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 72,
        "error": null,
        "inputs": {
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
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
              "query": "办理大额存单可以享受哪些特别利率？"
            },
            {
              "query": "现在银行推出的大额存单有哪些利率优惠活动？"
            }
          ],
          "candidate_docs": [
            {
              "retriever_from": "text_res",
              "content_no": "chunk_3421",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "score": 0.4864,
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
              "retriever_from": "emb_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.4807,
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
              "retriever_from": "text_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.4738,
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
              "score": 0.4708,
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
              "score": 0.4432,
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
                "retriever_from": "text_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.4864,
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
                "retriever_from": "emb_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4807,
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
                "retriever_from": "text_res",
                "content_no": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "score": 0.4738,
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
                "score": 0.4708,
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
                "score": 0.4432,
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
              }
            ]
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2026-01-16 06:44:25",
        "end_time": "2026-01-16 06:44:25",
        "is_final_output": false,
        "operator_version_id": "ec43d2e105e5f5655dab5f97e04c91c7",
        "package_file_hash": null
      },
      {
        "node": "混合回答生成",
        "node_id": "n9_hybrid_answer",
        "operator_id": "b5e1b6af4b390e1a88abeb43eda02b24",
        "operator_code": "answer_aggregator",
        "operator_version": "1.0.0",
        "operator_type": "知识问答类别",
        "status": "success",
        "latency_ms": 10997,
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
              "query": "办理大额存单可以享受哪些特别利率？"
            },
            {
              "query": "现在银行推出的大额存单有哪些利率优惠活动？"
            }
          ],
          "candidate_docs": [
            {
              "retriever_from": "text_res",
              "content_no": "chunk_3421",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "score": 0.4864,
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
              "retriever_from": "emb_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.4807,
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
              "retriever_from": "text_res",
              "content_no": "chunk_1187",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "score": 0.4738,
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
              "score": 0.4708,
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
              "score": 0.4432,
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
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          }
        },
        "output": {
          "data": {
            "id": "019bc3d4de3c6fe70eaec1e37eb72d4a",
            "object": "chat.completion",
            "created": 1768517066,
            "model": "Qwen/Qwen3-14B",
            "choices": [
              {
                "index": 0,
                "message": {
                  "role": "assistant",
                  "content": "关于大额存单的利率优惠，目前我行根据市场情况和客户需求，定期推出不同的利率优惠活动。具体的优惠信息可能会因时间、产品类型及客户资质而有所不同。建议您通过以下方式了解最新的利率优惠：\n\n1. **手机银行**：登录我行手机银行APP，进入“存款”或“大额存单”相关页面，查看当前可选产品及其对应的利率信息。\n2. **客服热线**：拨打我行客服热线，由专业客服人员为您提供详细的利率优惠信息及办理流程。\n3. **营业网点**：前往就近的我行营业网点，咨询工作人员以获取最新的大额存单利率及优惠活动详情。\n\n如您有特定的存款金额或期限需求，也可以进一步说明，我将为您查询更具体的信息。",
                  "reference": [
                    {
                      "retriever_from": "text_res",
                      "content_no": "chunk_3421",
                      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                      "score": 0.4864,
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
                      "retriever_from": "emb_res",
                      "content_no": "chunk_1187",
                      "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                      "score": 0.4807,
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
                      "retriever_from": "text_res",
                      "content_no": "chunk_1187",
                      "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                      "score": 0.4738,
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
                      "score": 0.4708,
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
                      "score": 0.4432,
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
                    }
                  ]
                },
                "finish_reason": "stop"
              }
            ],
            "usage": {
              "prompt_tokens": 247,
              "completion_tokens": 167,
              "total_tokens": 414,
              "completion_tokens_details": {
                "reasoning_tokens": 0
              }
            },
            "system_fingerprint": ""
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2026-01-16 06:44:25",
        "end_time": "2026-01-16 06:44:36",
        "is_final_output": true,
        "operator_version_id": "8d98a9fa842866a161708abf91de508f",
        "package_file_hash": null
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
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b701"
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
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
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
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b702"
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
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b703"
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
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b704"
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
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b705"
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
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b706"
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
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b707"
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
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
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
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b708"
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
              "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
              "model_name": "Qwen/Qwen3-14B"
            }
          },
          "operator_name": "答案聚合算子",
          "operators_type_id": "b5318c20c54e239e5921d07d23d8ebea",
          "operators_type_name": "知识问答类别",
          "package_file_hash": "aeafb841ad29d75cd2f9a82274d9b709"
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
      "name": "一期问答编排模板",
      "description": "处理银行业务相关问题的智能问答流程，包括查询重写、意图分类、FAQ检索、混合检索和答案聚合等",
      "version": "1.0.0"
    }
  }
}
```

