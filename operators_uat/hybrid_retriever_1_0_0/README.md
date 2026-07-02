## 1. 基本信息

算子名称：混合检索算子

算子编号：hybrid_retriever

## 2. 功能概述

执行向量检索与全文检索，融合两路召回结果，返回按相关性排序的候选文档列表，供下游模块进一步处理。算子综合语义相似度与关键词匹配信息，支持配置多索引库及返回数量，例如：

- 输入：`信用卡被冻结了怎么解冻？`
- 输出：`{"candidate_docs": [{"retriever_from": "emb_res", "content_no": "chunk_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。", "score": 0.92, "metadata": {...}}]}`

- 输入：`理财产品的风险等级怎么划分？`
- 输出：`{"candidate_docs": [{"retriever_from": "text_res", "content_no": "chunk_1187", "content": "根据监管要求，理财产品风险等级分为R1至R5五档，客户需完成风险评估问卷后匹配对应产品。", "score": 0.85, "metadata": {...}}]}`

## 3. 参数说明

### 3.1 输入参数

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                            |
| ------------------- | ------ | -------- | ------ | -------- | ------------------------------------------------------------ |
| `messages`          | array  | 是       | `[]`   | -        | 用户消息历史，包含多轮对话上下文，每项含 `role` 和 `content` 字段                                     |
| `rewritten_query`   | string | 否       | `""`   | -        | 经上游算子重写后的用户问题，优先级最高                                                               |
| `expanded_queries`  | array  | 否       | `[]`   | -        | 扩展问题列表，结构为 `[{"query": "..."}]` 或 `["..."]`，当无 `rewritten_query` 时取第一项作为输入       |
| `vector_store`      | object | 是       | `{}`   | -        | 向量检索库连接信息，含 `TRS_DATABASE_HOSTS`、`TRS_DATABASE_USER`、`TRS_DATABASE_PD`、`TRS_DATABASE_DB`、`TRS_DATABASE_LICENSE` |
| `embedding_service` | object | 是       | `{}`   | -        | Embedding 服务配置，含 `ModelSDKUrl`、`SourceSysId`、`ConsumerId`、`ServiceAdr`、`ServiceAction`、`ApiName` |
| `index_config`      | array  | 是       | `[]`   | -        | 文档向量库索引配置列表，每项含 `index_name` 和 `top_k`                                               |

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
  "vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_USER": "root",
    "TRS_DATABASE_PD": "xxxx",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "embedding_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "embedding_service",
    "ApiName": "bge-m3-fengxian-new"
  },
  "index_config": [
    { "index_name": "document_index1", "top_k": 5 },
    { "index_name": "document_index2", "top_k": 3 }
  ]
}
```

### 3.2 输出参数

| 参数名          | 类型  | 说明                                                                                       |
| --------------- | ----- | ------------------------------------------------------------------------------------------ |
| `candidate_docs`| array | 融合排序后的候选文档列表，每项含 `retriever_from`、`content_no`、`content`、`score`、`metadata` |

输出参数示例：

```json
{
  "candidate_docs": [
    {
      "retriever_from": "emb_res",
      "content_no": "chunk_3421",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.92,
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
        "datetime": "2024-01-15 10:30:00",
        "chunk_id": "3ef2ba26-c23b-4f39-a1ee-c989fb0c900c",
        "faq_associated_info": "",
        "file_info_path": "{\"file_path\":\"sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d2dfpgr48ci4psqnmij0/raw/基金定期定额功能介绍.pdf\",\"file_hash\":\"null\",\"file_size\":\"209870\",\"file_format\":\"null\"}",
        "knowledge_1st_lev": "投资理财",
        "knowledge_2nd_lev": "基金类理财",
        "knowledge_3rd_lev": "基金业务",
        "knowledge_4th_lev": "基金定期定额",
        "knowledge_batch": "2025-08-19",
        "knowledge_column_1st_lev": "",
        "knowledge_column_2nd_lev": "",
        "knowledge_column_3rd_lev": "",
        "knowledge_column_4th_lev": "",
        "knowledge_validity_period": "2099-12-31",
        "multimodal_info_path": "",
        "scene": "",
        "source_system": "客服知识库"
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
        "sharing_scope": "面向客户知识",
        "department": "电子银行部",
        "knowledge_field": "操作指南",
        "knowledge_type": "使用手册",
        "knowledge_column": "手机银行",
        "type": "Word文档",
        "is_valid": "有效",
        "datetime": "2024-02-20 14:15:00",
        "chunk_id": "3ef2ba26-c23b-4f39-a1ee-c989fb0c900c",
        "faq_associated_info": "",
        "file_info_path": "{\"file_path\":\"sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d2dfpgr48ci4psqnmij0/raw/基金定期定额功能介绍.pdf\",\"file_hash\":\"null\",\"file_size\":\"209870\",\"file_format\":\"null\"}",
        "knowledge_1st_lev": "投资理财",
        "knowledge_2nd_lev": "基金类理财",
        "knowledge_3rd_lev": "基金业务",
        "knowledge_4th_lev": "基金定期定额",
        "knowledge_batch": "2025-08-19",
        "knowledge_column_1st_lev": "",
        "knowledge_column_2nd_lev": "",
        "knowledge_column_3rd_lev": "",
        "knowledge_column_4th_lev": "",
        "knowledge_validity_period": "2099-12-31",
        "multimodal_info_path": "",
        "scene": "",
        "source_system": "客服知识库"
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
        "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_USER": "root",
            "TRS_DATABASE_PD": "xxxx",
            "TRS_DATABASE_DB": "index_qa_db",
            "TRS_DATABASE_LICENSE": "xxxx"
        },
        "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "embedding_service",
            "ApiName": "bge-m3-fengxian-new"
        },
        "index_config": [
            {"index_name": "document_index1", "top_k": 5},
            {"index_name": "document_index2", "top_k": 3}
        ]
    }

    out = znwd_operators.run("hybrid_retriever_1_0_0", demo_input)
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

1. 构造有效查询：优先使用 `rewritten_query`，若为空则从 `messages` 中提取最后一条用户消息。
2. 获取配置信息：从 `index_config` 中读取各索引的 `top_k` 值，取最大值作为本次检索返回数量。
3. 多路召回：分别调用向量检索和全文检索接口（本算子内为模拟实现），获取两路候选文档列表。
4. 融合排序：对两路召回结果按预设权重（向量得分权重0.7，文本得分权重0.3）加权计算综合得分，并按得分降序排列。
5. 截断输出：取融合排序后的前 `top_k` 条文档作为 `candidate_docs` 返回，每项文档包含检索来源、内容编号、内容片段、得分及完整元数据。