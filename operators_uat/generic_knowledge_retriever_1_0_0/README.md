## 1. 基本信息

算子名称：通用知识检索算子 

算子编号：generic_knowledge_retriever

## 2. 功能概述

通用知识检索算子，支持多表配置、灵活过滤条件、多种检索策略（向量/全文/混合）、阈值控制。结果以 JSON 字符串透传，适配不同表结构。

**设计特点：**
- 多表独立配置：每张表可独立设置 top_k、threshold、retrieval_mode、vector_field、text_field、id_field
- 灵活过滤条件：filter_emb 和 filter_text 分别用于向量和全文过滤，直接透传给向量库和全文库
- 多检索策略：支持 vector、fulltext、hybrid 三种模式
- 结果透传：raw_results 为 Array[Object]，每项含 id、relevance、raw（JSON字符串）
- 部分失败容错：失败的索引不影响其他索引的检索结果

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `messages` | array | 是 | [] | - | 原始输入（支持多轮会话） |
| `rewritten_query` | string | 否 | "" | - | 问题重写后的输入 |
| `expanded_queries` | array | 否 | [] | - | 问题扩展后的输入 |
| `vector_store` | object | 是 | {} | - | 向量检索库连接信息 |
| `embedding_service` | object | 是 | {} | - | Embedding服务连接信息 |
| `index_config` | array | 是 | [] | - | 索引配置列表 |

**index_config 配置项说明：**

| 字段名 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `index_name` | string | - | 索引名称（必填） |
| `top_k` | int | 5 | 返回结果数量 |
| `threshold` | float | 0.7 | 相似度阈值 |
| `retrieval_mode` | string | vector | vector/fulltext/hybrid |
| `vector_field` | string | feature | 向量字段名（vector/hybrid时必填） |
| `text_field` | string | content | 文本字段名 |
| `id_field` | string | content_no | 主键字段名 |
| `remove_vector_field` | bool | true | 是否移除向量字段 |
| `filter_emb` | string | "" | 向量过滤条件表达式 |
| `filter_text` | string | "" | 全文过滤条件表达式 |

**参数校验规则：**
- retrieval_mode 为 vector/hybrid 时，vector_field 不能为空
- retrieval_mode 为 fulltext 时，text_field 或 filter_text 至少一项不能为空

**输入示例：**
```json
{
  "messages": [{"role": "user", "content": "信用卡被冻结了怎么办？"}],
  "rewritten_query": "信用卡冻结解除方法",
  "vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "embedding_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ApiName": "bge-m3-fengxian-new"
  },
  "index_config": [
    {
      "index_name": "knowledge_base_1",
      "top_k": 5,
      "threshold": 0.7,
      "retrieval_mode": "hybrid",
      "vector_field": "feature",
      "text_field": "content",
      "id_field": "content_no",
      "filter_emb": "is_valid='有效'"
    }
  ]
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `code` | int | 200（全部成功）/206（部分成功）/400/500 |
| `msg` | string | 响应消息 |
| `data.retrieval_results` | array | 各索引检索结果列表 |
| `data.total_count` | int | 所有索引结果总数 |

**retrieval_results 每项结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `index_name` | string | 索引名称 |
| `retrieval_mode` | string | 检索模式 |
| `count` | int | 结果数量 |
| `raw_results` | array | 每项含 id、relevance、raw（JSON字符串） |
| `error` | object | 成功时 {}，失败时含 code 和 message |

**输出示例（全部成功）：**
```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "retrieval_results": [
      {
        "index_name": "knowledge_base_1",
        "retrieval_mode": "hybrid",
        "count": 2,
        "raw_results": [
          {"id": "doc_001", "relevance": 0.92, "raw": "{\"content\":\"信用卡被冻结通常是由于风险监控触发...\"}"}
        ],
        "error": {}
      }
    ],
    "total_count": 2
  }
}
```

## 4. 使用示例

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json


if __name__ == "__main__":
    demo_input = {
        "messages": [{"role": "user", "content": "信用卡被冻结了怎么办？"}],
        "rewritten_query": "信用卡冻结解除方法",
        "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_DB": "index_qa_db",
            "TRS_DATABASE_LICENSE": "xxxx"
        },
        "embedding_service": {
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "sk-xxxx",
            "ApiName": "bge-m3-fengxian-new"
        },
        "index_config": [
            {
                "index_name": "knowledge_base_1",
                "top_k": 5,
                "threshold": 0.7,
                "retrieval_mode": "hybrid",
                "vector_field": "feature",
                "text_field": "content",
                "id_field": "content_no",
                "filter_emb": "is_valid='有效'"
            }
        ]
    }

    out = znwd_operators.run("generic_knowledge_retriever_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                # 核心检索逻辑（Mock实现）
├── main.py                # 算子入口（参数校验、多索引遍历、异常容错）
├── operator.yml           # 算子描述文件
├── log.py                 # 日志配置
└── response.py            # 响应码定义
```

**处理逻辑：**
1. 参数校验：验证 messages、vector_store、embedding_service、index_config 必填
2. 遍历 index_config 列表，对每个索引执行检索
3. 单个索引失败时捕获异常，记录错误信息，继续处理其他索引
4. 根据成功/失败情况返回对应状态码（200/206/500）
5. 结果以 raw_results 数组透传，每项包含 id、relevance 和 raw（JSON字符串）

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）或对应的自定义错误码
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**标准状态码：**

| 状态码 | 说明 | 使用场景 |
|--------|------|----------|
| 200 | 全部成功 | 所有索引都检索成功 |
| 206 | 部分成功 | 部分索引检索成功，部分失败 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 全部失败 | 所有索引检索失败或业务异常 |

**自定义错误码：**

| 错误码 | 说明 |
|--------|------|
| 510 | 索引连接错误 |
| 511 | 索引不存在 |
| 512 | 索引检索超时 |
| 513 | Embedding服务错误 |
| 514 | 向量库错误 |
| 515 | 过滤条件表达式错误 |
| 599 | 未知错误 |

**使用场景：**
1. 知识库检索：从多个知识库索引中检索相关文档
2. FAQ匹配：从FAQ索引中检索标准问答对
3. 混合检索：同时使用向量检索和全文检索提升召回率