## 1. 对外交付

### 1.1 对外交付目标

- 算子、编排模板都可在外部创设平台单独运行。 

### 1.2 尝试平台局限

- 外部智能体平台存在限制：1）不支持配镜像与虚拟环境  2）只能走函数调用，起不了服务  3）没有测试环境，只有生产环境

### 1.3 对外交付形式

3个wheel包（公共依赖1个、所有算子1个、编排执行器1个），配套说明文档，编排模板

- 算子交付：2个wheel包（公共依赖+所有算子），在创设平台拖Python代码组件，根据说明文档直接调用。
- 编排交付：3个wheel包（公共依赖+所有算子），在创设平台拖Python代码组件，根据说明文档写main函数，里面引用编排模板JSON，调用。

## 2. 打包过程

### 2.1 依赖安装

打包需要安装的依赖，没有加到 pyproject.toml 里。

```shell
$ uv pip install build hatchling
```

### 2.2 wheel打包

执行 ./build_wheel/build_wheels.py 即可，配置文件在 ./build_wheel/wheel_builder/config.py

目录结构：

```INI
.
├── build_wheel_doc.md
├── build_wheels.py
├── templates
│   ├── znwd_dependencies
│   │   └── znwd_dependencies.toml
│   ├── znwd_operators
│   │   ├── vendor_init.py
│   │   ├── vendor_sitecustomize.py
│   │   ├── znwd_operators.toml
│   │   └── znwd_operators_init.py
│   └── znwd_scheduler
│       └── znwd_scheduler.toml
└── wheel_builder
    ├── __init__.py
    ├── build_backend.py
    ├── builders
    │   ├── __init__.py
    │   ├── dependencies_wheel.py
    │   ├── operators_wheel.py
    │   └── scheduler_wheel.py
    ├── config.py
    ├── deps_reader.py
    ├── operators.py
    ├── pyproject_writer.py
    ├── templates.py
    ├── utils.py
    └── validator.py
```

## 3. 验证过程

### 3.1 wheel安装

建议另开一个项目，单独创建 uv 虚拟环境，安装whl。

```shell
$ uv venv --python 3.10 .venv
$ source .venv/bin/activate

$ uv pip install \
  --no-index \
  --no-cache-dir \
  --find-links /your_path/dist_wheels \
  znwd_dependencies==1.0.0 \
  znwd_operators==1.0.0 \
  znwd_scheduler==1.0.0
```

### 3.2 使用方式

使用方式非常简单，只要在开头引包时加上这个，不需要逐个修改依赖，即可使用 whl 里的包。

```python
import znwd_dependencies
import znwd_operators       
import znwd_scheduler
```

#### 3.2.1 测试公共依赖

test_dependencies.py

```python
# -*- coding: utf-8 -*-

import znwd_dependencies
import jieba

print("jieba version:", jieba.__version__)
print("jieba module file:", jieba.__file__)

text = "基于大模型的算子编排执行器需要支持离线部署"
words = jieba.lcut(text)

print("input :", text)
print("output:", "/".join(words))
```

输出结果：

```
input : 基于大模型的算子编排执行器需要支持离线部署
output: 基于/大/模型/的/算子/编排/执行器/需要/支持/离线/部署
```

#### 3.2.2 测试算子调用

test_operators.py

```python
# -*- coding: utf-8 -*-

import json
import os
import znwd_operators


if __name__ == "__main__":    
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡额度提升需要满足哪些条件？"},
            {"role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件"},
            {"role": "user", "content": "那这个要怎么申请？"},
        ],
        "llm_service": {
            "base_url": os.getenv("LLM_BASE_URL", "https://api.siliconflow.cn/v1"),
            "api_key": os.getenv("LLM_API_KEY", "sk-xxx"),
            "model_name": os.getenv("LLM_MODEL_NAME", "Qwen/Qwen3-14B"),
        },
        "rewrite_rounds": 2,
        "expand_size": 3,
    }

    out = znwd_operators.run("query_rewriter", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

输出结果：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "rewritten_query": "如何申请该金融服务？",
    "expanded_queries": [
      "申请该金融服务需要准备哪些资料？",
      "办理该金融服务的具体步骤有哪些？",
      "如何在线申请该金融服务？"
    ]
  }
}
```

#### 3.2.3 测试编排调用

test_scheduler.py

```python
# -*- coding: utf-8 -*-

import asyncio
import json
from pathlib import Path
import znwd_operators
from znwd_scheduler.main import run


if __name__ == "__main__":
    # 1. 读取配置文件
    config_file = Path("scheduler_tests/langgraph_flow.json")
    with open(config_file, 'r', encoding='utf-8') as f:
        config_data = json.load(f)

    # 2. 直接调用run函数
    result = asyncio.run(run(config_data, "."))

    # 3. 输出结果
    print(json.dumps(result, ensure_ascii=False, indent=2))
```

注意事项：

- 使用编排时，要把 znwd_operators 包也引用上，不然会出错。
- 正式在外部智能体平台使用时，调用时直接把 langgraph_flow.json 的内容粘到代码里使用即可。

输出结果：

```json
{
  "code": 200,
  "message": "ok",
  "data": {
    "run_id": "run-1765849529840-0ddeeef8",
    "trace_id": "direct-1765849529839-7f4009de",
    "status": "success",
    "start_time": "2025-12-16 09:45:29",
    "end_time": "2025-12-16 09:45:45",
    "latency_ms": 15454,
    "input": {
      "messages": [
        {
          "role": "user",
          "content": "如何办理信用卡？"
        }
      ],
      "query_rewriter": {
        "llm_service": {
          "base_url": "https://api.siliconflow.cn/v1",
          "api_key": "sk-xxx",
          "model_name": "Qwen/Qwen3-14B"
        },
        "rewrite_rounds": 2,
        "expand_size": 3
      },
      "intent_classifier": {
        "llm_service": {
          "base_url": "https://api.siliconflow.cn/v1",
          "api_key": "sk-xxx",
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
          "api_key": "sk-xxx",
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
          "api_key": "sk-xxx",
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
          "api_key": "sk-xxx",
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
          "api_key": "sk-xxx",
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
        "id": "019b24d5a27dc750107f7b74f06cd0e4",
        "object": "chat.completion",
        "created": 1765849539,
        "model": "Qwen/Qwen3-14B",
        "choices": [
          {
            "index": 0,
            "message": {
              "role": "assistant",
              "content": "\n\n您的信用卡可能因以下原因被冻结及对应处理方式：  \n1. **异常交易或长期未激活**：可通过手机银行在线申请解冻。  \n2. **连续输错密码**：需携带本人身份证前往营业网点办理解锁手续。  \n3. **风险监控触发**：可拨打客服热线或前往网点进行身份核验后解除冻结。  \n\n建议根据具体冻结原因选择对应渠道处理，如不确定原因，可联系银行客服核实。",
              "reference": [
                {
                  "doc_id": "doc_1187",
                  "chunk_id": "chunk_1187",
                  "index_name": "faq_index_v1",
                  "source_file": "手机银行使用指引.docx"
                },
                {
                  "doc_id": "doc_2095",
                  "chunk_id": "chunk_2095",
                  "index_name": "faq_index_v1",
                  "source_file": "银行卡密码安全规范.pdf"
                },
                {
                  "doc_id": "doc_3421",
                  "chunk_id": "chunk_3421",
                  "index_name": "faq_index_v1",
                  "source_file": "信用卡风险管理办法.pdf"
                }
              ]
            },
            "finish_reason": "stop"
          }
        ],
        "usage": {
          "prompt_tokens": 151,
          "completion_tokens": 456,
          "total_tokens": 607,
          "completion_tokens_details": {
            "reasoning_tokens": 355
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
        "operator_id": "9ad84edda20f7205fe0f44cabced68f9",
        "operator_type": "query_rewriter",
        "status": "success",
        "latency_ms": 5048,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "如何办理信用卡？"
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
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
            "rewritten_query": "如何办理信用卡？",
            "expanded_queries": [
              "申请信用卡的具体流程是怎样的？",
              "办理信用卡需要满足哪些条件？",
              "如何在线申请并成功办理信用卡？"
            ]
          }
        },
        "start_time": "2025-12-16 09:45:29",
        "end_time": "2025-12-16 09:45:34"
      },
      {
        "node": "Intent Classifier",
        "node_id": "n2_intent_classifier",
        "operator_id": "5524e524ed9b8762411d6af13a5900cb",
        "operator_type": "intent_classifier",
        "status": "success",
        "latency_ms": 1239,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "如何办理信用卡？"
            }
          ],
          "rewritten_query": "如何办理信用卡？",
          "expanded_queries": [
            "申请信用卡的具体流程是怎样的？",
            "办理信用卡需要满足哪些条件？",
            "如何在线申请并成功办理信用卡？"
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-xxx",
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
            "confidence": 0.95
          }
        },
        "start_time": "2025-12-16 09:45:34",
        "end_time": "2025-12-16 09:45:36"
      },
      {
        "node": "Open Domain Answer",
        "node_id": "n3_open_domain_answer",
        "operator_id": "c719e4e3a5e9e310e8433608da4aeef6",
        "operator_type": "answer_aggregator",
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
        "operator_id": "45c7b45fefa8a5ab4db9856628ba55ee",
        "operator_type": "faq_retriever",
        "status": "success",
        "latency_ms": 2153,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "如何办理信用卡？"
            }
          ],
          "rewritten_query": "如何办理信用卡？",
          "expanded_queries": [
            "申请信用卡的具体流程是怎样的？",
            "办理信用卡需要满足哪些条件？",
            "如何在线申请并成功办理信用卡？"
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
            "api_key": "sk-xxx",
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
            "hit": false,
            "faq_id": "",
            "faq_answer": "",
            "candidates": [
              {
                "doc_id": "doc_2095",
                "source_file": "",
                "content": "问题：银行卡密码忘了咋办？答案：忘记银行卡密码时，可前往柜台办理重置手续。",
                "corpus": "",
                "score": 0.6577275780082195
              },
              {
                "doc_id": "doc_3421",
                "source_file": "",
                "content": "问题：银行卡密码忘了怎么办？答案：请携带身份证前往任意营业网点办理密码重置。",
                "corpus": "",
                "score": 0.6527201137130684
              },
              {
                "doc_id": "doc_1187",
                "source_file": "",
                "content": "问题：银行卡密码记不清了怎么办？答案：银行卡密码可通过手机银行安全中心进行重置。",
                "corpus": "",
                "score": 0.6378573561787501
              }
            ]
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2025-12-16 09:45:36",
        "end_time": "2025-12-16 09:45:38"
      },
      {
        "node": "FAQ Answer",
        "node_id": "n5_faq_answer",
        "operator_id": "c719e4e3a5e9e310e8433608da4aeef6",
        "operator_type": "answer_aggregator",
        "status": "skipped",
        "latency_ms": 0,
        "error": null,
        "inputs": null,
        "output": null,
        "start_time": null,
        "end_time": null
      },
      {
        "node": "Hybrid Retriever",
        "node_id": "n6_hybrid_retriever",
        "operator_id": "9d645f5f46801fb77af56f55b4b4c37a",
        "operator_type": "hybrid_retriever",
        "status": "success",
        "latency_ms": 5,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "如何办理信用卡？"
            }
          ],
          "rewritten_query": "如何办理信用卡？",
          "expanded_queries": [
            "申请信用卡的具体流程是怎样的？",
            "办理信用卡需要满足哪些条件？",
            "如何在线申请并成功办理信用卡？"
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
            "api_key": "sk-xxx",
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
        "output": {
          "code": 200,
          "msg": "请求成功",
          "data": {
            "candidate_docs": [
              {
                "doc_id": "doc_1187",
                "chunk_id": "chunk_1187",
                "source_file": "手机银行使用指引.docx",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "score": {
                  "combined_score": 0.8839,
                  "vector_score": 0.9551,
                  "bm25_score": 0.8127
                },
                "rerank_score": 0.0095
              },
              {
                "doc_id": "doc_3421",
                "chunk_id": "chunk_3421",
                "source_file": "信用卡风险管理办法.pdf",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                "score": {
                  "combined_score": 0.8367,
                  "vector_score": 0.962,
                  "bm25_score": 0.7114
                },
                "rerank_score": 0.00085
              },
              {
                "doc_id": "doc_2095",
                "chunk_id": "chunk_2095",
                "source_file": "银行卡密码安全规范.pdf",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "score": {
                  "combined_score": 0.711,
                  "vector_score": 0.7347,
                  "bm25_score": 0.6873
                },
                "rerank_score": 0.00721
              }
            ]
          }
        },
        "start_time": "2025-12-16 09:45:38",
        "end_time": "2025-12-16 09:45:38"
      },
      {
        "node": "Doc Reranker",
        "node_id": "n7_reranker",
        "operator_id": "f90d366c228d269c99e1a20ea27f42e4",
        "operator_type": "doc_reranker",
        "status": "success",
        "latency_ms": 316,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "如何办理信用卡？"
            }
          ],
          "rewritten_query": "如何办理信用卡？",
          "expanded_queries": [
            "申请信用卡的具体流程是怎样的？",
            "办理信用卡需要满足哪些条件？",
            "如何在线申请并成功办理信用卡？"
          ],
          "candidate_docs": [
            {
              "doc_id": "doc_1187",
              "chunk_id": "chunk_1187",
              "source_file": "手机银行使用指引.docx",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
              "score": {
                "combined_score": 0.8839,
                "vector_score": 0.9551,
                "bm25_score": 0.8127
              },
              "rerank_score": 0.0095
            },
            {
              "doc_id": "doc_3421",
              "chunk_id": "chunk_3421",
              "source_file": "信用卡风险管理办法.pdf",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
              "score": {
                "combined_score": 0.8367,
                "vector_score": 0.962,
                "bm25_score": 0.7114
              },
              "rerank_score": 0.00085
            },
            {
              "doc_id": "doc_2095",
              "chunk_id": "chunk_2095",
              "source_file": "银行卡密码安全规范.pdf",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
              "score": {
                "combined_score": 0.711,
                "vector_score": 0.7347,
                "bm25_score": 0.6873
              },
              "rerank_score": 0.00721
            }
          ],
          "rerank_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-xxx",
            "model_name": "BAAI/bge-reranker-v2-m3"
          },
          "top_k": 5
        },
        "output": {
          "data": {
            "reranked_docs": [
              {
                "doc_id": "doc_1187",
                "chunk_id": "chunk_1187",
                "source_file": "手机银行使用指引.docx",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "score": {
                  "combined_score": 0.8839,
                  "vector_score": 0.9551,
                  "bm25_score": 0.8127
                },
                "rerank_score": 0.0095
              },
              {
                "doc_id": "doc_2095",
                "chunk_id": "chunk_2095",
                "source_file": "银行卡密码安全规范.pdf",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "score": {
                  "combined_score": 0.711,
                  "vector_score": 0.7347,
                  "bm25_score": 0.6873
                },
                "rerank_score": 0.00721
              },
              {
                "doc_id": "doc_3421",
                "chunk_id": "chunk_3421",
                "source_file": "信用卡风险管理办法.pdf",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                "score": {
                  "combined_score": 0.8367,
                  "vector_score": 0.962,
                  "bm25_score": 0.7114
                },
                "rerank_score": 0.00085
              }
            ]
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2025-12-16 09:45:38",
        "end_time": "2025-12-16 09:45:38"
      },
      {
        "node": "Data Filter",
        "node_id": "n8_data_filter",
        "operator_id": "cc6e56d4df7c6727f3b8dfca21811f64",
        "operator_type": "data_filter",
        "status": "success",
        "latency_ms": 4,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "如何办理信用卡？"
            }
          ],
          "rewritten_query": "如何办理信用卡？",
          "expanded_queries": [
            "申请信用卡的具体流程是怎样的？",
            "办理信用卡需要满足哪些条件？",
            "如何在线申请并成功办理信用卡？"
          ],
          "candidate_docs": [
            {
              "doc_id": "doc_1187",
              "chunk_id": "chunk_1187",
              "source_file": "手机银行使用指引.docx",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
              "score": {
                "combined_score": 0.8839,
                "vector_score": 0.9551,
                "bm25_score": 0.8127
              },
              "rerank_score": 0.0095
            },
            {
              "doc_id": "doc_2095",
              "chunk_id": "chunk_2095",
              "source_file": "银行卡密码安全规范.pdf",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
              "score": {
                "combined_score": 0.711,
                "vector_score": 0.7347,
                "bm25_score": 0.6873
              },
              "rerank_score": 0.00721
            },
            {
              "doc_id": "doc_3421",
              "chunk_id": "chunk_3421",
              "source_file": "信用卡风险管理办法.pdf",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
              "score": {
                "combined_score": 0.8367,
                "vector_score": 0.962,
                "bm25_score": 0.7114
              },
              "rerank_score": 0.00085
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
                "doc_id": "doc_1187",
                "chunk_id": "chunk_1187",
                "source_file": "手机银行使用指引.docx",
                "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
                "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "score": {
                  "combined_score": 0.8839,
                  "vector_score": 0.9551,
                  "bm25_score": 0.8127
                },
                "rerank_score": 0.0095
              },
              {
                "doc_id": "doc_2095",
                "chunk_id": "chunk_2095",
                "source_file": "银行卡密码安全规范.pdf",
                "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
                "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
                "score": {
                  "combined_score": 0.711,
                  "vector_score": 0.7347,
                  "bm25_score": 0.6873
                },
                "rerank_score": 0.00721
              },
              {
                "doc_id": "doc_3421",
                "chunk_id": "chunk_3421",
                "source_file": "信用卡风险管理办法.pdf",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                "score": {
                  "combined_score": 0.8367,
                  "vector_score": 0.962,
                  "bm25_score": 0.7114
                },
                "rerank_score": 0.00085
              }
            ]
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2025-12-16 09:45:38",
        "end_time": "2025-12-16 09:45:38"
      },
      {
        "node": "Hybrid Answer",
        "node_id": "n9_hybrid_answer",
        "operator_id": "c719e4e3a5e9e310e8433608da4aeef6",
        "operator_type": "answer_aggregator",
        "status": "success",
        "latency_ms": 6635,
        "error": null,
        "inputs": {
          "messages": [
            {
              "role": "user",
              "content": "如何办理信用卡？"
            }
          ],
          "rewritten_query": "如何办理信用卡？",
          "expanded_queries": [
            "申请信用卡的具体流程是怎样的？",
            "办理信用卡需要满足哪些条件？",
            "如何在线申请并成功办理信用卡？"
          ],
          "candidate_docs": [
            {
              "doc_id": "doc_1187",
              "chunk_id": "chunk_1187",
              "source_file": "手机银行使用指引.docx",
              "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
              "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
              "score": {
                "combined_score": 0.8839,
                "vector_score": 0.9551,
                "bm25_score": 0.8127
              },
              "rerank_score": 0.0095
            },
            {
              "doc_id": "doc_2095",
              "chunk_id": "chunk_2095",
              "source_file": "银行卡密码安全规范.pdf",
              "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
              "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
              "score": {
                "combined_score": 0.711,
                "vector_score": 0.7347,
                "bm25_score": 0.6873
              },
              "rerank_score": 0.00721
            },
            {
              "doc_id": "doc_3421",
              "chunk_id": "chunk_3421",
              "source_file": "信用卡风险管理办法.pdf",
              "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
              "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
              "score": {
                "combined_score": 0.8367,
                "vector_score": 0.962,
                "bm25_score": 0.7114
              },
              "rerank_score": 0.00085
            }
          ],
          "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B",
            "temperature": 0.3,
            "stream": false,
            "is_think": true,
            "system_prompt": "你是一名银行客服，请根据用户问题与召回内容生成准确、合规、简洁的回答。"
          }
        },
        "output": {
          "data": {
            "id": "019b24d5a27dc750107f7b74f06cd0e4",
            "object": "chat.completion",
            "created": 1765849539,
            "model": "Qwen/Qwen3-14B",
            "choices": [
              {
                "index": 0,
                "message": {
                  "role": "assistant",
                  "content": "\n\n您的信用卡可能因以下原因被冻结及对应处理方式：  \n1. **异常交易或长期未激活**：可通过手机银行在线申请解冻。  \n2. **连续输错密码**：需携带本人身份证前往营业网点办理解锁手续。  \n3. **风险监控触发**：可拨打客服热线或前往网点进行身份核验后解除冻结。  \n\n建议根据具体冻结原因选择对应渠道处理，如不确定原因，可联系银行客服核实。",
                  "reference": [
                    {
                      "doc_id": "doc_1187",
                      "chunk_id": "chunk_1187",
                      "index_name": "faq_index_v1",
                      "source_file": "手机银行使用指引.docx"
                    },
                    {
                      "doc_id": "doc_2095",
                      "chunk_id": "chunk_2095",
                      "index_name": "faq_index_v1",
                      "source_file": "银行卡密码安全规范.pdf"
                    },
                    {
                      "doc_id": "doc_3421",
                      "chunk_id": "chunk_3421",
                      "index_name": "faq_index_v1",
                      "source_file": "信用卡风险管理办法.pdf"
                    }
                  ]
                },
                "finish_reason": "stop"
              }
            ],
            "usage": {
              "prompt_tokens": 151,
              "completion_tokens": 456,
              "total_tokens": 607,
              "completion_tokens_details": {
                "reasoning_tokens": 355
              }
            },
            "system_fingerprint": ""
          },
          "msg": "请求成功",
          "code": 200
        },
        "start_time": "2025-12-16 09:45:38",
        "end_time": "2025-12-16 09:45:45"
      }
    ],
    "flow_json": {
      "nodes": [
        {
          "id": "n1_query_rewriter",
          "name": "Query Rewriter",
          "operator_id": "9ad84edda20f7205fe0f44cabced68f9",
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
          "operator_id": "5524e524ed9b8762411d6af13a5900cb",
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
          "operator_id": "c719e4e3a5e9e310e8433608da4aeef6",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": [],
            "llm_service": "${answer_aggregator.llm_service}"
          }
        },
        {
          "id": "n4_faq_retriever",
          "name": "FAQ Retriever",
          "operator_id": "45c7b45fefa8a5ab4db9856628ba55ee",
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
          "operator_id": "c719e4e3a5e9e310e8433608da4aeef6",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n4_faq_retriever.data.candidates}",
            "llm_service": "${answer_aggregator.llm_service}"
          }
        },
        {
          "id": "n6_hybrid_retriever",
          "name": "Hybrid Retriever",
          "operator_id": "9d645f5f46801fb77af56f55b4b4c37a",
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
          "operator_id": "f90d366c228d269c99e1a20ea27f42e4",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n6_hybrid_retriever.data.candidate_docs}",
            "rerank_service": "${doc_reranker.rerank_service}",
            "top_k": "${doc_reranker.top_k}"
          }
        },
        {
          "id": "n8_data_filter",
          "name": "Data Filter",
          "operator_id": "cc6e56d4df7c6727f3b8dfca21811f64",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
            "candidate_docs": "${n7_reranker.data.reranked_docs}",
            "filter_types": "${data_filter.filter_types}"
          }
        },
        {
          "id": "n9_hybrid_answer",
          "name": "Hybrid Answer",
          "operator_id": "c719e4e3a5e9e310e8433608da4aeef6",
          "inputs": {
            "messages": "${messages}",
            "rewritten_query": "${n1_query_rewriter.data.rewritten_query}",
            "expanded_queries": "${n1_query_rewriter.data.expanded_queries}",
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
      "id": "1d55e0f6068da2267fd2cd03ee2ba9d9",
      "name": "银行客服问答系统模板",
      "description": "处理银行相关问题的智能客服流程，包括查询重写、意图分类、FAQ检索、混合检索和答案生成",
      "version": "v1.0.0"
    }
  }
}
```

## 4. 经验总结

| 序号 | 主要困难                                   | 解决方式                                                     |
| :--- | :----------------------------------------- | :----------------------------------------------------------- |
| 1    | 打包后存在第三方依赖包或模块引用不到的问题 | 1）在打包脚本里加了些补充文件与处理逻辑。<br>2）引用包时，使用相对引用代替绝对引用。<br> |
| 2    | 打包后的算子和编排都要用whl里的，更换引用  | 1）在开头统一引用打包后的。，下面的算子引用自动更换。        |
| 3    | 模板编排在第三方创设平台的执行，便捷性     | 1）提供编排的函数调用入口，放入编排 JSON 直接调用。          |
| 4    | 存在Mac、Win、Linux跨平台调试、交付问题    | 1）不同平台会存在不兼容问题，分别打Wheel包进行使用。         |



