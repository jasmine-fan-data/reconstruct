## 1. 基本信息

算子名称：重排序算子

算子编号：doc_reranker

## 2. 功能概述

通过 Rerank 模型对上游传入的候选文档列表进行精确的相关性重新打分与排序，提升最终返回文档的准确率。算子结合用户查询与文档内容逐对计算相关性得分，支持灵活配置返回数量，例如：

- 输入：`信用卡被冻结后怎么解除？`
- 输出：`{"candidate_docs": [{"retriever_from": "emb_res", "content_no": "doc_3422", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.91, "metadata": {...}}]}`

- 输入：`理财产品的风险等级怎么划分？`
- 输出：`{"candidate_docs": [{"retriever_from": "text_res", "content_no": "doc_1187", "content": "根据监管要求，理财产品风险等级分为R1至R5五档，客户需完成风险评估问卷后匹配对应产品。", "score": 0.88, "metadata": {...}}]}`

## 3. 参数说明

### 3.1 输入参数

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围   |     说明                                                                                      |
| ------------------- | ------ | -------- | ------ | ---------- | ------------------------------------------------------------------------------------------ |
| `messages`          | array  | 是       | `[]`   | -          | 用户消息历史，包含多轮对话上下文，每项含 `role` 和 `content` 字段                               |
| `rewritten_query`   | string | 否       | `""`   | -          | 经上游算子重写后的用户问题，优先级最高                                                         |
| `expanded_queries`  | array  | 否       | `[]`   | -          | 扩展问题列表，结构为 `[{"query": "..."}]` 或 `["..."]`，当无 `rewritten_query` 时取第一项作为输入|
| `candidate_docs`    | array  | 是       | `[]`   | -          | 上游传入的候选文档列表，每项含 `retriever_from`、`content_no`、`content`、`score`、`metadata` 字段      |
| `rerank_service`    | object | 是       | `{}`   | -          | Rerank 服务配置，含 `ModelSDKUrl`、`SourceSysId`、`ConsumerId`、`ServiceAdr`、`ServiceAction`、`ApiName` |
| `top_k`             | int    | 否       | `5`    | `1～100`   | 重排序后返回的最终文档数量                                                                    |

输入参数示例：

```json
{
  "messages": [
    { "role": "user", "content": "信用卡被冻结了怎么解冻？" }
  ],
  "rewritten_query": "信用卡被冻结如何解冻",
  "expanded_queries": [
    { "query": "信用卡解冻流程" },
    { "query": "信用卡被暂停使用怎么办" }
  ],
  "candidate_docs": [
    {
      "retriever_from": "emb_res",
      "content_no": "chunk_3421",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.86,
      "metadata": {
        "doc_id": "doc_3421",
        "name": "信用卡风险管理办法.pdf",
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
        "type": "doc"
      }
    }
  ],
  "rerank_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "rerank_service",
    "ApiName": "bge-rerank-fengxian-new"
  },
  "top_k": 5
}
```

### 3.2 输出参数

| 参数名          | 类型  | 说明                                                                                       |
| --------------- | ----- | ------------------------------------------------------------------------------------------ |
| `candidate_docs`| array | 精排后的候选文档列表，每项含 `retriever_from`、`content_no`、`content`、`score`、`metadata` |

输出参数示例：

```json
{
  "candidate_docs": [
    {
      "retriever_from": "emb_res",
      "content_no": "chunk_3421",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.91,
      "metadata": {
        "doc_id": "doc_3421",
        "name": "信用卡风险管理办法.pdf",
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
        "type": "doc"
      }
    },
    {
      "retriever_from": "text_res",
      "content_no": "chunk_1187",
      "content": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻。",
      "score": 0.85,
      "metadata": {
        "doc_id": "doc_1187",
        "name": "手机银行使用指引.docx",
        "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
        "type": "faq"
      }
    }
  ]
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json

if __name__ == "__main__":
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡被冻结了怎么解冻？"}
        ],
        "rewritten_query": "信用卡被冻结如何解冻",
        "expanded_queries": [
            {"query": "信用卡解冻流程"},
            {"query": "信用卡被暂停使用怎么办"}
        ],
        "candidate_docs": [
            {
                "retriever_from": "emb_res",
                "content_no": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.86,
                "metadata": {
                    "doc_id": "doc_3421",
                    "name": "信用卡风险管理办法.pdf",
                    "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
                    "type": "doc"
                }
            }
        ],
        "rerank_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "rerank_service",
            "ApiName": "bge-rerank-fengxian-new"
        },
        "top_k": 5
    }

    out = znwd_operators.run("doc_reranker_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑说明：

1. 构造有效查询：优先使用 `rewritten_query`，其次为 `expanded_queries` 第一项，最后从 `messages` 中取最后一条 `user` 消息。
2. 获取候选文档：接收上游传入的 `candidate_docs` 列表，提取每篇文档的内容及元数据。
3. 调用 Rerank 模型：对查询与每篇文档内容逐对计算相关性得分，综合关键词匹配、文档类型、内容长度等因素（实际部署时替换为真实 Rerank 服务调用）。
4. 重排序与截断：按 Rerank 得分降序排列所有文档，取前 `top_k` 条作为精排结果。
5. 输出结果：返回重新排序后的 `candidate_docs` 列表，每项包含检索来源、内容编号、文档内容、重排得分及完整元数据。