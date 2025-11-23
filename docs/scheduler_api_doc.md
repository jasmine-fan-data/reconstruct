## 1. 接口请求

```shell
// 支持流式、非流式
$ curl -X POST http://127.0.0,1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @langgraph_flow.json

// 只支持非流式，会把输出的json格式化渲染
$ curl -X POST http://127.0.0,1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @langgraph_flow.json | jq '.'
```

## 2. 接口说明

### 2.1 输入参数

流式/非流式只需修改 answer_aggregator 的 stream 字段。

示例问题：

```
[1] 走开放域：介绍一下量子计算
[2] 走FAQ：银行卡密码忘了怎么办？
[3] 走混合检索：如何办理信用卡？
```

完整流程：

```json
{
    "trace_id": "trace_1763913018290_4451dda1",
    "template": {
        "id": 1,
        "name": "银行客服问答系统模板",
        "description": "处理银行相关问题的智能客服流程，包括查询重写、意图分类、FAQ检索、混合检索和答案生成",
        "version": "v1.0.0"
    },
    "inputs": {
        "messages": [
            {
                "role": "user",
                "content": "银行卡密码忘了怎么办？"
            }
        ],
        "query_rewriter": {
            "llm_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "Qwen/Qwen3-14B"
            },
            "rewrite_rounds": 2,
            "expand_size": 3
        },
        "intent_classifier": {
            "llm_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "Qwen/Qwen3-14B"
            },
            "schema": {
                "intents": [
                    "open_domain",
                    "knowledge_base"
                ]
            }
        },
        "faq_retriever": {
            "vector_store": {
                "host": "127.0.0.1",
                "port": 19530,
                "username": "root",
                "password": "xxxx",
                "token": "xxxx"
            },
            "embedding_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "BAAI/bge-m3"
            },
            "index_config": [
                {
                    "index_name": "faq_index_1",
                    "top_k": 5
                },
                {
                    "index_name": "faq_index_2",
                    "top_k": 10
                }
            ],
            "confidence_threshold": 0.8
        },
        "hybrid_retriever": {
            "vector_store": {
                "host": "127.0.0.1",
                "port": 19530,
                "username": "root",
                "password": "xxxx",
                "token": "xxxx"
            },
            "embedding_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "BAAI/bge-m3"
            },
            "index_config": [
                {
                    "index_name": "doc_index_1",
                    "top_k": 5
                },
                {
                    "index_name": "doc_index_2",
                    "top_k": 10
                }
            ]
        },
        "doc_reranker": {
            "rerank_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "BAAI/bge-reranker-v2-m3"
            },
            "top_k": 5
        },
        "data_filter": {
            "filter_types": [
                "relevance",
                "compliance"
            ]
        },
        "answer_aggregator": {
            "llm_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "Qwen/Qwen3-14B",
                "temperature": 0.3,
                "stream": false,
                "is_think": true,
                "system_prompt": "你是一名银行客服，请根据用户问题与召回内容生成准确、合规、简洁的回答。"
            }
        }
    },
    "flow_json": {
        "nodes": [
            {
                "id": "n1_query_rewriter",
                "operator_id": 1,
                "name": "Query Rewriter",
                "inputs": {
                    "messages": "${messages}",
                    "llm_service": "${query_rewriter.llm_service}",
                    "rewrite_rounds": "${query_rewriter.rewrite_rounds}",
                    "expand_size": "${query_rewriter.expand_size}"
                }
            },
            {
                "id": "n2_intent_classifier",
                "operator_id": 2,
                "name": "Intent Classifier",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "llm_service": "${intent_classifier.llm_service}",
                    "schema": "${intent_classifier.schema}"
                }
            },
            {
                "id": "n3_open_domain_answer",
                "operator_id": 7,
                "name": "Open Domain Answer",
                "inputs": {
                    "query": "${n1_query_rewriter.data.rewritten_query}",
                    "candidate_docs": [],
                    "llm_service": "${answer_aggregator.llm_service}"
                }
            },
            {
                "id": "n4_faq_retriever",
                "operator_id": 3,
                "name": "FAQ Retriever",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "vector_store": "${faq_retriever.vector_store}",
                    "embedding_service": "${faq_retriever.embedding_service}",
                    "index_config": "${faq_retriever.index_config}",
                    "confidence_threshold": "${faq_retriever.confidence_threshold}"
                }
            },
            {
                "id": "n5_faq_answer",
                "operator_id": 7,
                "name": "FAQ Answer",
                "inputs": {
                    "query": "${n1_query_rewriter.data.rewritten_query}",
                    "candidate_docs": "${n4_faq_retriever.data.candidates}",
                    "llm_service": "${answer_aggregator.llm_service}"
                }
            },
            {
                "id": "n6_hybrid_retriever",
                "operator_id": 4,
                "name": "Hybrid Retriever",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
                    "vector_store": "${hybrid_retriever.vector_store}",
                    "embedding_service": "${hybrid_retriever.embedding_service}",
                    "index_config": "${hybrid_retriever.index_config}"
                }
            },
            {
                "id": "n7_reranker",
                "operator_id": 5,
                "name": "Doc Reranker",
                "inputs": {
                    "messages": "${messages}",
                    "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
                    "candidate_docs": "${n6_hybrid_retriever.data.candidate_docs}",
                    "rerank_service": "${doc_reranker.rerank_service}",
                    "top_k": "${doc_reranker.top_k}"
                }
            },
            {
                "id": "n8_data_filter",
                "operator_id": 6,
                "name": "Data Filter",
                "inputs": {
                    "candidate_docs": "${n7_reranker.data.reranked_docs}",
                    "query": "${n1_query_rewriter.data.rewritten_query}",
                    "filter_types": "${data_filter.filter_types}"
                }
            },
            {
                "id": "n9_hybrid_answer",
                "operator_id": 7,
                "name": "Hybrid Answer",
                "inputs": {
                    "query": "${n1_query_rewriter.data.rewritten_query}",
                    "candidate_docs": "${n8_data_filter.data.candidate_docs}",
                    "llm_service": "${answer_aggregator.llm_service}"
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
        "entry_node": "n1_query_rewriter",
        "output_node": "n9_hybrid_answer"
    }
}
```

去除重写扩展的流程：

```json
{
    "template": {
        "id": 2,
        "name": "银行客服问答系统简化版",
        "description": "简化版银行客服流程，跳过查询重写扩展，直接进行意图分类和检索",
        "version": "v1.0.0"
    },
    "inputs": {
        "messages": [
            {
                "role": "user",
                "content": "银行卡密码忘了怎么办？"
            }
        ],
        "intent_classifier": {
            "llm_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "Qwen/Qwen3-14B"
            },
            "schema": {
                "intents": [
                    "open_domain",
                    "knowledge_base"
                ]
            }
        },
        "faq_retriever": {
            "vector_store": {
                "host": "127.0.0.1",
                "port": 19530,
                "username": "root",
                "password": "xxxx",
                "token": "xxxx"
            },
            "embedding_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "BAAI/bge-m3"
            },
            "index_config": [
                {
                    "index_name": "faq_index_1",
                    "top_k": 5
                },
                {
                    "index_name": "faq_index_2",
                    "top_k": 10
                }
            ],
            "confidence_threshold": 0.8
        },
        "hybrid_retriever": {
            "vector_store": {
                "host": "127.0.0.1",
                "port": 19530,
                "username": "root",
                "password": "xxxx",
                "token": "xxxx"
            },
            "embedding_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "BAAI/bge-m3"
            },
            "index_config": [
                {
                    "index_name": "doc_index_1",
                    "top_k": 5
                },
                {
                    "index_name": "doc_index_2",
                    "top_k": 10
                }
            ]
        },
        "doc_reranker": {
            "rerank_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "BAAI/bge-reranker-v2-m3"
            },
            "top_k": 5
        },
        "data_filter": {
            "filter_types": [
                "relevance",
                "compliance"
            ]
        },
        "answer_aggregator": {
            "llm_service": {
                "base_url": "https://api.siliconflow.cn/v1",
                "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                "model_name": "Qwen/Qwen3-14B",
                "temperature": 0.3,
                "stream": false,
                "is_think": true,
                "system_prompt": "你是一名银行客服，请根据用户问题与召回内容生成准确、合规、简洁的回答。"
            }
        }
    },
    "flow_json": {
        "nodes": [
            {
                "id": "n1_intent_classifier",
                "operator_id": 2,
                "name": "Intent Classifier",
                "inputs": {
                    "messages": "${messages}",
                    "llm_service": "${intent_classifier.llm_service}",
                    "schema": "${intent_classifier.schema}"
                }
            },
            {
                "id": "n2_open_domain_answer",
                "operator_id": 7,
                "name": "Open Domain Answer",
                "inputs": {
                    "query": "${messages[0].content}",
                    "candidate_docs": [],
                    "llm_service": "${answer_aggregator.llm_service}"
                }
            },
            {
                "id": "n3_faq_retriever",
                "operator_id": 3,
                "name": "FAQ Retriever",
                "inputs": {
                    "messages": "${messages}",
                    "vector_store": "${faq_retriever.vector_store}",
                    "embedding_service": "${faq_retriever.embedding_service}",
                    "index_config": "${faq_retriever.index_config}",
                    "confidence_threshold": "${faq_retriever.confidence_threshold}"
                }
            },
            {
                "id": "n4_faq_answer",
                "operator_id": 7,
                "name": "FAQ Answer",
                "inputs": {
                    "query": "${messages[0].content}",
                    "candidate_docs": "${n3_faq_retriever.data.candidates}",
                    "llm_service": "${answer_aggregator.llm_service}"
                }
            },
            {
                "id": "n5_hybrid_retriever",
                "operator_id": 4,
                "name": "Hybrid Retriever",
                "inputs": {
                    "messages": "${messages}",
                    "vector_store": "${hybrid_retriever.vector_store}",
                    "embedding_service": "${hybrid_retriever.embedding_service}",
                    "index_config": "${hybrid_retriever.index_config}"
                }
            },
            {
                "id": "n6_reranker",
                "operator_id": 5,
                "name": "Doc Reranker",
                "inputs": {
                    "messages": "${messages}",
                    "candidate_docs": "${n5_hybrid_retriever.data.candidate_docs}",
                    "rerank_service": "${doc_reranker.rerank_service}",
                    "top_k": "${doc_reranker.top_k}"
                }
            },
            {
                "id": "n7_data_filter",
                "operator_id": 6,
                "name": "Data Filter",
                "inputs": {
                    "candidate_docs": "${n6_reranker.data.reranked_docs}",
                    "query": "${messages[0].content}",
                    "filter_types": "${data_filter.filter_types}"
                }
            },
            {
                "id": "n8_hybrid_answer",
                "operator_id": 7,
                "name": "Hybrid Answer",
                "inputs": {
                    "query": "${messages[0].content}",
                    "candidate_docs": "${n7_data_filter.data.candidate_docs}",
                    "llm_service": "${answer_aggregator.llm_service}"
                }
            }
        ],
        "edges": [
            {
                "source": "n1_intent_classifier",
                "target": "n2_open_domain_answer",
                "condition": "data.intent_label == 'open_domain'"
            },
            {
                "source": "n1_intent_classifier",
                "target": "n3_faq_retriever",
                "condition": "data.intent_label == 'knowledge_base'"
            },
            {
                "source": "n3_faq_retriever",
                "target": "n4_faq_answer",
                "condition": "data.hit == True"
            },
            {
                "source": "n3_faq_retriever",
                "target": "n5_hybrid_retriever",
                "condition": "data.hit == False"
            },
            {
                "source": "n5_hybrid_retriever",
                "target": "n6_reranker"
            },
            {
                "source": "n6_reranker",
                "target": "n7_data_filter"
            },
            {
                "source": "n7_data_filter",
                "target": "n8_hybrid_answer"
            }
        ],
        "entry_node": "n1_intent_classifier",
        "output_node": "n8_hybrid_answer"
    }
}
```

### 2.2 非流式返回

```json
{
  "code": 200,
  "message": "ok",
  "data": {
    "run_id": "run-1763697725847-06088af5",
    "trace_id": "trace_1763913018290_4451dda1",
    "status": "success",
    "start_time": "2025-11-21 12:02:05",
    "end_time": "2025-11-21 12:02:31",
    "latency_ms": 25587,
    "input": {
      "messages": [
        {
          "role": "user",
          "content": "银行卡密码忘了怎么办？"
        }
      ],
      "query_rewriter": {
        "llm_service": {
          "base_url": "https://api.siliconflow.cn/v1",
          "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
          "model_name": "Qwen/Qwen3-14B"
        },
        "rewrite_rounds": 2,
        "expand_size": 3
      },
      "intent_classifier": {
        "llm_service": {
          "base_url": "https://api.siliconflow.cn/v1",
          "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
          "model_name": "Qwen/Qwen3-14B"
        },
        "schema": {
          "intents": [
            "open_domain",
            "knowledge_base"
          ]
        }
      },
      "faq_retriever": {
        "vector_store": {
          "host": "127.0.0.1",
          "port": 19530,
          "username": "root",
          "password": "xxxx",
          "token": "xxxx"
        },
        "embedding_service": {
          "base_url": "https://api.siliconflow.cn/v1",
          "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
          "model_name": "BAAI/bge-m3"
        },
        "index_config": [
          {
            "index_name": "faq_index_1",
            "top_k": 5
          },
          {
            "index_name": "faq_index_2",
            "top_k": 10
          }
        ],
        "confidence_threshold": 0.8
      },
      "hybrid_retriever": {
        "vector_store": {
          "host": "127.0.0.1",
          "port": 19530,
          "username": "root",
          "password": "xxxx",
          "token": "xxxx"
        },
        "embedding_service": {
          "base_url": "https://api.siliconflow.cn/v1",
          "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
          "model_name": "BAAI/bge-m3"
        },
        "index_config": [
          {
            "index_name": "doc_index_1",
            "top_k": 5
          },
          {
            "index_name": "doc_index_2",
            "top_k": 10
          }
        ]
      },
      "doc_reranker": {
        "rerank_service": {
          "base_url": "https://api.siliconflow.cn/v1",
          "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
          "model_name": "BAAI/bge-reranker-v2-m3"
        },
        "top_k": 5
      },
      "data_filter": {
        "filter_types": [
          "relevance",
          "compliance"
        ]
      },
      "answer_aggregator": {
        "llm_service": {
          "base_url": "https://api.siliconflow.cn/v1",
          "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
          "model_name": "Qwen/Qwen3-14B",
          "temperature": 0.3,
          "stream": false,
          "is_think": true,
          "system_prompt": "你是一名银行客服，请根据用户问题与召回内容生成准确、合规、简洁的回答。"
        }
      }
    },
    "output": {
      "data": {
        "id": "019aa493ae5a3fbb8425ccc3c11e84e7",
        "object": "chat.completion",
        "created": 1763697733,
        "model": "Qwen/Qwen3-14B",
        "choices": [
          {
            "index": 0,
            "message": {
              "role": "assistant",
              "content": "\n\n如果忘记银行卡密码，您可以通过以下两种方式办理重置：  \n1. **手机银行**：登录手机银行APP，进入“安全中心”功能，按提示操作重置密码。  \n2. **营业网点**：携带本人有效身份证件，前往任意银行营,
              "reference": [
                {
                  "doc_id": "doc_3421",
                  "chunk_id": null,
                  "index_name": "faq_index_v1",
                  "source_file": ""
                },
                {
                  "doc_id": "doc_2095",
                  "chunk_id": null,
                  "index_name": "faq_index_v1",
                  "source_file": ""
                },
                {
                  "doc_id": "doc_1187",
                  "chunk_id": null,
                  "index_name": "faq_index_v1",
                  "source_file": ""
                }
              ]
            },
            "finish_reason": "stop"
          }
        ],
        "usage": {
          "prompt_tokens": 137,
          "completion_tokens": 882,
          "total_tokens": 1019,
          "completion_tokens_details": {
            "reasoning_tokens": 798
          }
        },
        "system_fingerprint": ""
      },
      "msg": "请求成功",
      "code": 200
    },
    "logs": [
      {
        "node": "Query Rewriter",
        "node_id": "n1_query_rewriter",
        "operator_id": 1,
        "status": "success",
        "latency_ms": 3352,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "银行卡密码忘了怎么办？"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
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
            "rewritten_query": "银行卡密码忘了怎么办？",
            "expanded_queries": [
              "如何找回银行卡的密码？",
              "银行卡密码忘记后应该怎么处理？",
              "银行卡密码丢失了可以怎么解决？"
            ]
          }
        },
        "start_time": "2025-11-21 12:02:05",
        "end_time": "2025-11-21 12:02:09"
      },
      {
        "node": "Intent Classifier",
        "node_id": "n2_intent_classifier",
        "operator_id": 2,
        "status": "success",
        "latency_ms": 2016,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "银行卡密码忘了怎么办？"
            }
          ],
          "rewritten_query": "银行卡密码忘了怎么办？",
          "expanded_queries": [
            "如何找回银行卡的密码？",
            "银行卡密码忘记后应该怎么处理？",
            "银行卡密码丢失了可以怎么解决？"
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
          },
          "schema": {
            "intents": [
              "open_domain",
              "knowledge_base"
            ]
          }
        },
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "intent_label": "knowledge_base",
            "confidence": 0.99
          }
        },
        "start_time": "2025-11-21 12:02:09",
        "end_time": "2025-11-21 12:02:11"
      },
      {
        "node": "Open Domain Answer",
        "node_id": "n3_open_domain_answer",
        "operator_id": 7,
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null
      },
      {
        "node": "FAQ Retriever",
        "node_id": "n4_faq_retriever",
        "operator_id": 3,
        "status": "success",
        "latency_ms": 1717,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "银行卡密码忘了怎么办？"
            }
          ],
          "rewritten_query": "银行卡密码忘了怎么办？",
          "expanded_queries": [
            "如何找回银行卡的密码？",
            "银行卡密码忘记后应该怎么处理？",
            "银行卡密码丢失了可以怎么解决？"
          ],
          "vector_store": {
            "host": "127.0.0.1",
            "port": 19530,
            "username": "root",
            "password": "xxxx",
            "token": "xxxx"
          },
          "embedding_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "BAAI/bge-m3"
          },
          "index_config": [
            {
              "index_name": "faq_index_1",
              "top_k": 5
            },
            {
              "index_name": "faq_index_2",
              "top_k": 10
            }
          ],
          "confidence_threshold": 0.8
        },
        "output": {
          "data": {
            "hit": true,
            "faq_id": "doc_3421",
            "faq_answer": "请携带身份证前往任意营业网点办理密码重置。",
            "candidates": [
              {
                "doc_id": "doc_3421",
                "source_file": "",
                "content": "问题：银行卡密码忘了怎么办？答案：请携带身份证前往任意营业网点办理密码重置。",
                "corpus": "",
                "score": 0.9896037628914715
              },
              {
                "doc_id": "doc_2095",
                "source_file": "",
                "content": "问题：银行卡密码忘了咋办？答案：忘记银行卡密码时，可前往柜台办理重置手续。",
                "corpus": "",
                "score": 0.9874596488705892
              },
              {
                "doc_id": "doc_1187",
                "source_file": "",
                "content": "问题：银行卡密码记不清了怎么办？答案：银行卡密码可通过手机银行安全中心进行重置。",
                "corpus": "",
                "score": 0.9590925388120292
              }
            ]
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2025-11-21 12:02:11",
        "end_time": "2025-11-21 12:02:12"
      },
      {
        "node": "FAQ Answer",
        "node_id": "n5_faq_answer",
        "operator_id": 7,
        "status": "success",
        "latency_ms": 18462,
        "error": null,
        "inputs": {
          "query": "银行卡密码忘了怎么办？",
          "candidate_docs": [
            {
              "doc_id": "doc_3421",
              "source_file": "",
              "content": "问题：银行卡密码忘了怎么办？答案：请携带身份证前往任意营业网点办理密码重置。",
              "corpus": "",
              "score": 0.9896037628914715
            },
            {
              "doc_id": "doc_2095",
              "source_file": "",
              "content": "问题：银行卡密码忘了咋办？答案：忘记银行卡密码时，可前往柜台办理重置手续。",
              "corpus": "",
              "score": 0.9874596488705892
            },
            {
              "doc_id": "doc_1187",
              "source_file": "",
              "content": "问题：银行卡密码记不清了怎么办？答案：银行卡密码可通过手机银行安全中心进行重置。",
              "corpus": "",
              "score": 0.9590925388120292
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
            "temperature": 0.3,
            "stream": false,
            "is_think": true,
            "system_prompt": "你是一名银行客服，请根据用户问题与召回内容生成准确、合规、简洁的回答。"
          }
        },
        "output": {
          "data": {
            "id": "019aa493ae5a3fbb8425ccc3c11e84e7",
            "object": "chat.completion",
            "created": 1763697733,
            "model": "Qwen/Qwen3-14B",
            "choices": [
              {
                "index": 0,
                "message": {
                  "role": "assistant",
                  "content": "\n\n如果忘记银行卡密码，您可以通过以下两种方式办理重置：  \n1. **手机银行**：登录手机银行APP，进入“安全中心”功能，按提示操作重置密码。  \n2. **营业网点**：携带本人有效身份证件，前往任意银,
                  "reference": [
                    {
                      "doc_id": "doc_3421",
                      "chunk_id": null,
                      "index_name": "faq_index_v1",
                      "source_file": ""
                    },
                    {
                      "doc_id": "doc_2095",
                      "chunk_id": null,
                      "index_name": "faq_index_v1",
                      "source_file": ""
                    },
                    {
                      "doc_id": "doc_1187",
                      "chunk_id": null,
                      "index_name": "faq_index_v1",
                      "source_file": ""
                    }
                  ]
                },
                "finish_reason": "stop"
              }
            ],
            "usage": {
              "prompt_tokens": 137,
              "completion_tokens": 882,
              "total_tokens": 1019,
              "completion_tokens_details": {
                "reasoning_tokens": 798
              }
            },
            "system_fingerprint": ""
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2025-11-21 12:02:12",
        "end_time": "2025-11-21 12:02:31"
      },
      {
        "node": "Hybrid Retriever",
        "node_id": "n6_hybrid_retriever",
        "operator_id": 4,
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null
      },
      {
        "node": "Doc Reranker",
        "node_id": "n7_reranker",
        "operator_id": 5,
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null
      },
      {
        "node": "Data Filter",
        "node_id": "n8_data_filter",
        "operator_id": 6,
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null
      },
      {
        "node": "Hybrid Answer",
        "node_id": "n9_hybrid_answer",
        "operator_id": 7,
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null
      }
    ],
    "flow_json": {
      "nodes": [
        {
          "id": "n1_query_rewriter",
          "name": "Query Rewriter",
          "operator_id": 1,
          "inputs": {
            "messages": "${messages}",
            "llm_service": "${query_rewriter.llm_service}",
            "rewrite_rounds": "${query_rewriter.rewrite_rounds}",
            "expand_size": "${query_rewriter.expand_size}"
          }
        },
        {
          "id": "n2_intent_classifier",
          "name": "Intent Classifier",
          "operator_id": 2,
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "llm_service": "${intent_classifier.llm_service}",
            "schema": "${intent_classifier.schema}"
          }
        },
        {
          "id": "n3_open_domain_answer",
          "name": "Open Domain Answer",
          "operator_id": 7,
          "inputs": {
            "query": "${n1_query_rewriter.data.rewritten_query}",
            "candidate_docs": [],
            "llm_service": "${answer_aggregator.llm_service}"
          }
        },
        {
          "id": "n4_faq_retriever",
          "name": "FAQ Retriever",
          "operator_id": 3,
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "vector_store": "${faq_retriever.vector_store}",
            "embedding_service": "${faq_retriever.embedding_service}",
            "index_config": "${faq_retriever.index_config}",
            "confidence_threshold": "${faq_retriever.confidence_threshold}"
          }
        },
        {
          "id": "n5_faq_answer",
          "name": "FAQ Answer",
          "operator_id": 7,
          "inputs": {
            "query": "${n1_query_rewriter.data.rewritten_query}",
            "candidate_docs": "${n4_faq_retriever.data.candidates}",
            "llm_service": "${answer_aggregator.llm_service}"
          }
        },
        {
          "id": "n6_hybrid_retriever",
          "name": "Hybrid Retriever",
          "operator_id": 4,
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "vector_store": "${hybrid_retriever.vector_store}",
            "embedding_service": "${hybrid_retriever.embedding_service}",
            "index_config": "${hybrid_retriever.index_config}"
          }
        },
        {
          "id": "n7_reranker",
          "name": "Doc Reranker",
          "operator_id": 5,
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "candidate_docs": "${n6_hybrid_retriever.data.candidate_docs}",
            "rerank_service": "${doc_reranker.rerank_service}",
            "top_k": "${doc_reranker.top_k}"
          }
        },
        {
          "id": "n8_data_filter",
          "name": "Data Filter",
          "operator_id": 6,
          "inputs": {
            "candidate_docs": "${n7_reranker.data.reranked_docs}",
            "query": "${n1_query_rewriter.data.rewritten_query}",
            "filter_types": "${data_filter.filter_types}"
          }
        },
        {
          "id": "n9_hybrid_answer",
          "name": "Hybrid Answer",
          "operator_id": 7,
          "inputs": {
            "query": "${n1_query_rewriter.data.rewritten_query}",
            "candidate_docs": "${n8_data_filter.data.candidate_docs}",
            "llm_service": "${answer_aggregator.llm_service}"
          }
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
      "entry_node": "n1_query_rewriter",
      "output_node": "n9_hybrid_answer"
    },
    "template": {
      "id": 1,
      "name": "银行客服问答系统模板",
      "description": "处理银行相关问题的智能客服流程，包括查询重写、意图分类、FAQ检索、混合检索和答案生成",
      "version": "v1.0.0"
    }
  }
}
```

### 2.3 流式返回

```shell
data: {"type": "logs", "run_id": "run-1763697857542-8ff16ac1", "trace_id": "trace_1763913018290_4451dda1", "status": "success", "start_time": "2025-11-21 12:04:17", "end_time": "2025-11-21 12:04:54", "latency_ms": 36967, "input": {"messages": [{"role": "user", "content": "银行卡密码忘了怎么办？"}], "query_rewriter": {"llm_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "m "Qwen/Qwen3-14B"}, "rewrite_rounds": 2, "expand_size": 3}, "intent_classifier": {"llm_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "model_name": "Qwen/Qwen3-14B"}, "schema": {"intents": ["open_domain", "knowledge_base"]}}, "faq_retriever": {"vector_store": {"host": "127.0.0.1", "port": 19530, "username": "root", "password": "xxxx", "token": "xxxx"}, "embedding_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "model_name": "BAAI/bge-m3"}, "index_config": [{"index_name": "faq_index_1", "top_k": 5}, {"index_name": "faq_index_2", "top_k": 10}], "confidence_threshold": 0.8}, "hybrid_retriever": {"vector_store": {"host": "127.0.0.1", "port": 19530, "username": "root", "password": "xxxx", "token": "xxxx"}, "embedding_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "model_name": "BAAI/bge-m3"}, "index_config": [{"index_name": "doc_index_1", "top_k": 5}, {"index_name": "doc_index_2", "top_k": 10}]}, "doc_reranker": {"rerank_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "model_name": "BAAI/bge-reranker-v2-m3"}, "top_k": 5}, "data_filter": {"filter_types": ["relevance", "compliance"]}, "answer_aggregator": {"llm_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "model_name": "Qwen/Qwen3-14B", "temperature": 0.3, "stream": true, "is_think": true, "system_prompt": "你是一名银行客服，请根据用户问题与召回内容生成准确、合规、简洁的回答。"}}}, "logs": [{"nod1_query_rewriter", "operator_id": 1, "status": "success", "latency_ms": 5167, "error": null, "inputs": {"messages": [{"role": "user", "content": "银行卡密码忘了怎么办？"}], "llm_service": {"base_url": "https://api.sil/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "model_name": "Qwen/Qwen3-14B"}, "rewrite_rounds": 2, "expand_size": 3}, "output": {"code": 200, "msg": "请求成功", "data": {"rewritten_query": "码遗忘后该如何处理？", "expanded_queries": ["银行卡密码忘记怎么重置？", "如何解决银行卡密码丢失的问题？", "银行卡密码遗忘后应该怎样找回？"]}}, "start_time": "2025-11-21 12:04:17", "end_time": "2025-11-21 12:04:22"}, {lassifier", "operator_id": 2, "status": "success", "latency_ms": 29867, "error": null, "inputs": {"messages": [{"role": "user", "content": "银行卡密码忘了怎么办？"}], "rewritten_query": "银行卡密码遗忘后该如何处理？",卡密码忘记怎么重置？", "如何解决银行卡密码丢失的问题？", "银行卡密码遗忘后应该怎样找回？"], "llm_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm"ma": {"intents": ["open_domain", "knowledge_base"]}}, "output": {"code": 200, "msg": "请求成功", "data": {"intent_label": "knowledge_base", "confidence": 0.95}}, "start_time": "2025-11-21 12:04:22", "end_time": "2025-1 12:04:52"}, {"node": "Open Domain Answer", "node_id": "n3_open_domain_answer", "operator_id": 7, "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null}, {"node": "FAQ Retriever", "node_id": "n4_faq_retriever", "operator_id": 3, "status": "success", "latency_ms": 1544, "error": null, "inputs": {"messages": [{"role": "user", "content": "银行卡密码忘了怎么办？"}], query": "银行卡密码遗忘后该如何处理？", "expanded_queries": ["银行卡密码忘记怎么重置？", "如何解决银行卡密码丢失的问题？", "银行卡密码遗忘后应该怎样找回？"], "vector_store": {"host": "127.0.0.1", "port": 19530, "usernedding_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "model_name": "BAAI/bge-m3"}, "index_config": [{"index_name": "faq_index_1", "top_k": 5}, {"index_name": "faq_index_2", "top_k": 10}], "confidence_threshold": 0.8}, "output": {"data": {"hit": true, "faq_id": "doc_3421", "faq_answer": "请携带身份证前往任意营业网点办理密码重置。", "candidates": [{"doc_id":file": "", "content": "问题：银行卡密码忘了怎么办？答案：请携带身份证前往任意营业网点办理密码重置。", "corpus": "", "score": 0.9808462687777463}, {"doc_id": "doc_2095", "source_file": "", "content": "问题：银行卡密码忘score": 0.9801181878017372}, {"doc_id": "doc_1187", "source_file": "", "content": "问题：银行卡密码记不清了怎么办？答案：银行卡密码可通过手机银行安全中心进行重置。", "corpus": "", "score": 0.9530035254199132}]}, "msg"025-11-21 12:04:52", "end_time": "2025-11-21 12:04:54"}, {"node": "FAQ Answer", "node_id": "n5_faq_answer", "operator_id": 7, "status": "success", "latency_ms": 0, "error": null, "inputs": {"query": "银行卡密码遗忘后该"candidate_docs": [{"doc_id": "doc_3421", "source_file": "", "content": "问题：银行卡密码忘了怎么办？答案：请携带身份证前往任意营业网点办理密码重置。", "corpus": "", "score": 0.9808462687777463}, {"doc_id": "doc_2095"ontent": "问题：银行卡密码忘了咋办？答案：忘记银行卡密码时，可前往柜台办理重置手续。", "corpus": "", "score": 0.9801181878017372}, {"doc_id": "doc_1187", "source_file": "", "content": "问题：银行卡密码记不清了怎么办？530035254199132}], "llm_service": {"base_url": "https://api.siliconflow.cn/v1", "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm", "model_name": "Qwen/Qwen3-14B", "temperature": 0.3, "stream": true, "is_think": true, "system_prompt": "你是一名银行客服，请根据用户问题与召回内容生成准确、合规、简洁的回答。"}}, "output": {"skipped": true}, "start_time": "2025-11-21 12:04:54", "end_time": "2025-11-21 12:04:54"}, {"node"ode_id": "n6_hybrid_retriever", "operator_id": 4, "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null}, {"node": "Doc Reranker", "node_id": "n7_reranker", "operator_id": 5, "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null}, {"node": "Data Filter", "node_id": "n8_data_filter", "operator_id": 6, "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null}, {"node": "Hybrid Answer", "node_id": "n9_hybrid_answer", "operator_id": 7, "status": "skipped", "latency_ms": 0, "error": null, "inputs": null, "output": null, "start_time": null, "end_time": null}], "template": {"id": 1, "name": "银行客服问答系统模板", "description": "处理银行相关问题的智能客服流程，包括"version": "v1.0.0"}, "flow_json": {"nodes": [{"id": "n1_query_rewriter", "name": "Query Rewriter", "operator_id": 1, "inputs": {"messages": "${messages}", "llm_service": "${query_rewriter.llm_service}", "rewrite_rounds": "${query_rewriter.rewrite_rounds}", "expand_size": "${query_rewriter.expand_size}"}}, {"id": "n2_intent_classifier", "name": "Intent Classifier", "operator_id": 2, "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "llm_service": "${intent_classifier.llm_service}", "schema": "${intent_classifier.schema}"}}, {"id": "n3_open_domain_answer", "name": "Open Domain Answer", "operator_id": 7, "inputs": {"query": "${n1_query_rewriter.data.rewritten_query}", "candidate_docs": [], "llm_service": "${answer_aggregator.llm_service}"}}, {"id": "n4_faq_retriever", "name": "FAQ Retriever", "operator_id": 3, "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "vector_store": "${faq_retriever.vector_store}", "embedding_service": "${faq_retriever.embedding_service}", "index_config": "${faq_retriever.index_config}", "confidence_threshold": "${faq_retriever.confidence_threshold}"}}, {"id": "n5_faq_answer", "name": "FAQ Answer", "operator_id": 7, "inputs": {"query": "${n1_query_rewriter.data.rewritten_query}", "candidate_docs": "${n4_faq_retriever.data.candidates}", "llm_service": "${answer_aggregator.llm_service}"}}, {"id": "n6_hybrid_retriever", "name": "Hybrid Retriever", "operator_id": 4, "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "expanded_queries": "${n1_query_rewriter.data.expanded_queries}", "vector_store": "${hybrid_retriever.vector_store}", "embedding_service": "${hybrid_retriever.embedding_service}", "index_config": "${hybrid_retriever.index_config}"}}, {"id": "n7_reranker", "name": "Doc Reranker", "operator_id": 5, "inputs": {"messages": "${messages}", "rewritten_query": "${n1_query_rewriter.data.rewritten_query}", "candidate_docs": "${n6_hybrid_retriever.data.candidate_docs}", "rerank_service": "${doc_reranker.rerank_service}", "top_k": "${doc_reranker.top_k}"}}, {"id": "n8_data_filter", "name": "Data Filter", "operator_id": 6, "inputs": {"candidate_docs": "${n7_reranker.data.reranked_docs}", "query": "${n1_query_rewriter.data.rewritten_query}", "filter_types": "${data_filter.filter_types}"}}, {"id": "n9_hybrid_answer", "name": "Hybrid Answer", "operator_id": 7, "inputs": {"query": "${n1_query_rewriter.data.rewritten_query}", "candidate_docs": "${n8_data_filter.data.candidate_docs}", "llm_service": "${answer_aggregator.llm_service}"}}], "edges": [{"source": "n1_query_rewriter", "target": "n2_intent_classifier", "condition": null}, {"source": "n2_intent_classifier", "target": "n3_open_domain_answer", "condition": "data.intent_label == 'open_domain'"}, {"source": "n2_intent_classifier", "target": "n4_faq_retriever", "condition": "data.intent_label == 'knowledge_base'"}, {"source": "n4_faq_retriever", "target": "n5_faq_answer", "condition": "data.hit == True"}, {"source": "n4_faq_retriever", "target": "n6_hybrid_retriever", "condition": "data.hit == False"}, {"source": "n6_hybrid_retriever", "target": "n7_reranker", "condition": null}, {"source": "n7_reranker", "target": "n8_data_filter", "condition": null}, {"source": "n8_data_filter", "target": "n9_hybrid_answer", "condition": null}], "entry_node": "n1_query_rewriter", "output_node": "n9_hybrid_answer"}}

data: {"type": "output", "data": {"id": "019aa49623fe14c6b4147a674bc21efc", "object": "chat.completion.chunk", "created": 1763697894, "model": "Qwen/Qwen3-14B", "choices": [{"index": 0, "delta": {"content": "", "role": "assistant", "reference": [{"doc_id": "doc_3421", "chunk_id": null, "index_name": "faq_index_v1", "source_file": ""}, {"doc_id": "doc_2095", "chunk_id": null, "index_name": "faq_index_v1", "source_file": ""}, {"doc_id": "doc_1187", "chunk_id": null, "index_name": "faq_index_v1", "source_file": ""}]}, "finish_reason": null}], "system_fingerprint": "", "usage": {"prompt_tokens": 139, "completion_tokens": 0, "total_tokens": 139}}}

data: {"type": "output", "data": {"id": "019aa49623fe14c6b4147a674bc21efc", "object": "chat.completion.chunk", "created": 1763697894, "model": "Qwen/Qwen3-14B", "choices": [{"index": 0, "delta": {"content": null, "role": "assistant", "reference": []}, "finish_reason": null}], "system_fingerprint": "", "usage": {"prompt_tokens": 139, "completion_tokens": 1, "total_tokens": 140, "completion_tokens_details": {"reasoning_tokens": 1}}}}

[省略中间输出...]

data: {"type": "output", "data": {"id": "019aa49623fe14c6b4147a674bc21efc", "object": "chat.completion.chunk", "created": 1763697894, "model": "Qwen/Qwen3-14B", "choices": [{"index": 0, "delta": {"content": "。", "rol": "assistant", "reference": []}, "finish_reason": null}], "system_fingerprint": "", "usage": {"prompt_tokens": 139, "completion_tokens": 380, "total_tokens": 519, "completion_tokens_details": {"reasoning_tokens": 291}}}}

data: {"type": "output", "data": {"id": "019aa49623fe14c6b4147a674bc21efc", "object": "chat.completion.chunk", "created": 1763697894, "model": "Qwen/Qwen3-14B", "choices": [{"index": 0, "delta": {"content": "", "role": "assistant", "reference": []}, "finish_reason": "stop"}], "system_fingerprint": "", "usage": {"prompt_tokens": 139, "completion_tokens": 380, "total_tokens": 519, "completion_tokens_details": {"reasoning_tokens": 291}}}}

data: [DONE]
```

