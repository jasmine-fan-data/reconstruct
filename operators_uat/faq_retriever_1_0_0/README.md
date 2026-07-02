## 1. 基本信息

算子名称：FAQ检索算子

算子编号：faq_retriever

## 2. 功能概述

根据用户查询在 FAQ 知识库中进行语义匹配，若最高相似度得分达到置信度阈值，则直接返回标准答案，实现快速精准的 FAQ 问答。算子内部整合了向量检索与文本相似度计算，优先使用上游重写后的问题，并支持多个向量索引库的配置，例如：

- 输入：`银行卡密码忘了怎么办？`
- 输出：`{"hit": true, "faq_id": "doc_3421", "faq_answer": "请携带身份证前往任意营业网点办理密码重置。", "candidates": [...]}`

- 输入：`理财产品的风险等级怎么划分？`
- 输出：`{"hit": false, "faq_id": "", "faq_answer": "", "candidates": [...]}`

## 3. 参数说明

### 3.1 输入参数

| 参数名                | 类型   | 是否必填 | 默认值 | 取值范围                       |     说明                                                              |
| --------------------- | ------ | -------- | ------ | ------------------------------ | ------------------------------------------------------------------ |
| `messages`            | array  | 是       | `[]`   | -                              | 用户消息历史，包含多轮对话上下文，每项含 `role` 和 `content` 字段                           |
| `rewritten_query`     | string | 否       | `""`   | -                              | 经上游算子重写后的用户问题，优先级最高                                                     |
| `expanded_queries`    | array  | 否       | `[]`   | -                              | 扩展问题列表，结构为 `[{"query": "..."}]` 或 `["..."]`，当无 `rewritten_query` 时取第一项作为输入 |
| `intent_label`        | string | 是       | `""`   | `knowledge_base` / `index_base` | 上游传入的意图类别，用于路由判断                                                           |
| `vector_store`        | object | 是       | `{}`   | -                              | 向量数据库连接信息，含 `TRS_DATABASE_HOSTS`、`TRS_DATABASE_DB`、`TRS_DATABASE_LICENSE`     |
| `embedding_service`   | object | 是       | `{}`   | -                              | Embedding 服务配置，含 `ModelSDKUrl`、`SourceSysId`、`ConsumerId`、`ServiceAdr`、`ServiceAction`、`ApiName` |
| `index_config`        | array  | 是       | `[]`   | -                              | 向量库索引配置列表，每项含 `index_name` 和 `top_k`                                         |
| `confidence_threshold`| float  | 否       | `0.9`  | `0.0～1.0`                     | 置信度阈值，最高得分低于此值则视为未命中                                                   |

输入参数示例：

```json
{
  "messages": [
    { "role": "user", "content": "我银行卡密码忘了怎么办？" }
  ],
  "rewritten_query": "银行卡密码忘了怎么办？",
  "expanded_queries": [
    { "query": "如何重置银行卡密码？" },
    { "query": "想不起来银行卡密码了" }
  ],
  "intent_label": "knowledge_base",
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
    "ServiceAction": "embedding_service",
    "ApiName": "bge-m3-fengxian-new"
  },
  "index_config": [
    { "index_name": "faq_index1", "top_k": 5 },
    { "index_name": "faq_index2", "top_k": 10 }
  ],
  "confidence_threshold": 0.9
}
```

### 3.2 输出参数

| 参数名        | 类型    | 说明                                                                                       |
| ------------- | ------- | ------------------------------------------------------------------------------------------ |
| `hit`         | boolean | 是否命中 FAQ（最高相似度 ≥ 置信度阈值）                                                     |
| `faq_id`      | string  | 命中 FAQ 的文档 ID，未命中时为空字符串                                                      |
| `faq_answer`  | string  | 命中 FAQ 的标准答案，未命中时为空字符串                                                      |
| `candidates`  | array   | 召回的所有候选 FAQ 列表，每项含 `retriever_from`、`content_no`、`content`、`score`、`metadata` |

输出参数示例：

```json
{
  "hit": true,
  "faq_id": "doc_3421",
  "faq_answer": "请携带身份证前往任意营业网点办理密码重置。",
  "candidates": [
    {
      "retriever_from": "faq_res",
      "content_no": "doc_3421",
      "content": "问题：银行卡密码忘了怎么办？\n答案：请携带身份证前往任意营业网点办理密码重置。",
      "score": 0.9532,
      "metadata": {
        "doc_id": "doc_3421",
        "name": "银行卡业务指南.pdf",
        "corpus": "若忘记银行卡密码，为保障账户安全，请携带本人有效身份证件...",
        "sharing_scope": "面向客户知识",
        "department": "个人银行部",
        "knowledge_field": "账户管理",
        "knowledge_type": "操作指南",
        "knowledge_column": "密码管理",
        "type": "PDF文档",
        "is_valid": "有效",
        "datetime": "2024-01-10 09:30:00",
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
            {"role": "user", "content": "我银行卡密码忘了怎么办？"}
        ],
        "rewritten_query": "银行卡密码忘了怎么办？",
        "expanded_queries": [
            {"query": "如何重置银行卡密码？"},
            {"query": "想不起来银行卡密码了"}
        ],
        "intent_label": "knowledge_base",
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
            "ServiceAction": "embedding_service",
            "ApiName": "bge-m3-fengxian-new"
        },
        "index_config": [
            {"index_name": "faq_index1", "top_k": 5},
            {"index_name": "faq_index2", "top_k": 10}
        ],
        "confidence_threshold": 0.9
    }

    out = znwd_operators.run("faq_retriever_1_0_0", demo_input)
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

1. 构造有效查询：优先使用 `rewritten_query`，其次为 `expanded_queries` 第一项，最后从 `messages` 中取最后一条用户消息。
2. 确定检索数量：遍历 `index_config` 中各索引配置的 `top_k`，取最大值作为本次检索返回数量。
3. 向量化与相似度计算：对有效查询文本调用 `embedding_service` 生成向量，与内置 FAQ 库中各问题的向量计算余弦相似度，并综合文本关键词重叠特征得到最终得分。
4. 候选排序与截断：按得分降序排列所有 FAQ，取前 `top_k` 条作为 `candidates` 输出。
5. 命中判断：若最高得分 ≥ `confidence_threshold`，则设置 `hit = true`，并提取对应的 `faq_id` 和 `faq_answer`；否则 `hit = false`。
