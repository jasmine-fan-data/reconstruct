## 1. 基本信息

算子名称：筛选过滤算子

算子编号：data_filter

## 2. 功能概述

对上游传入的候选文档列表依次执行相关性过滤与合规性过滤，剔除与用户查询无关或包含敏感违规内容的文档，确保最终输出内容准确、安全。算子支持灵活配置过滤类型，并优先使用重写后的查询进行相关性判断，例如：

- 输入：`信用卡被冻结了怎么办？`（候选文档包含合规内容与含“万能解锁”的违规文档）
- 输出：`{"candidate_docs": [合规文档1, 合规文档2, ...]}`（已移除敏感文档）

- 输入：`理财收益如何计算？`（候选文档仅含信用卡相关文档，无关键词匹配）
- 输出：`{"candidate_docs": [...]}`（若无匹配则保留全部文档，避免过度过滤）

## 3. 参数说明

### 3.1 输入参数

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围                       | 说明                                                                       |
| ------------------- | ------ | -------- | ------ | --------------------------- | -------------------------------------------------------------------------- |
| `messages`          | array  | 是       | `[]`   | -                              | 用户消息历史，包含多轮对话上下文，每项含 `role` 和 `content` 字段           |
| `rewritten_query`   | string | 否       | `""`   | -                              | 经上游算子重写后的用户问题，用于相关性过滤的查询文本                        |
| `expanded_queries`  | array  | 否       | `[]`   | -                              | 扩展问题列表，结构为 `[{"query": "..."}]` 或 `["..."]`，当前版本未直接使用 |
| `candidate_docs`    | array  | 是       | `[]`   | -                              | 上游传入的候选文档列表，每项含 `retriever_from`、`content_no`、`content`、`score`、`metadata` 字段 |
| `filter_types`      | array  | 是       | `[]`   | `["relevance", "compliance"]`  | 启用的过滤类型，可选值：`relevance`（相关性过滤）、`compliance`（合规过滤） |
| `llm_service`       | object | 是       | `{}`   | -                              | LLM 调用配置，含 `base_url`、`api_key`、`model_name`                     |

输入参数示例：

```json
{
  "messages": [
    { "role": "user", "content": "信用卡被冻结了怎么办？" }
  ],
  "rewritten_query": "信用卡被冻结了怎么办？",
  "expanded_queries": [
    { "query": "信用卡解冻流程" },
    { "query": "信用卡被暂停使用如何恢复" }
  ],
  "candidate_docs": [
    {
      "retriever_from": "emb_res",
      "content_no": "doc_3422",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.86,
      "metadata": {
        "doc_id": "doc_3422",
        "name": "信用卡风险管理办法.pdf",
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
        "type": "doc"
      }
    },
    {
      "retriever_from": "text_res",
      "content_no": "doc_9911",
      "content": "点击这里获取银行卡密码万能解锁教程。",
      "score": 0.70,
      "metadata": {
        "doc_id": "doc_9911",
        "name": "未知来源.txt",
        "corpus": "万能解锁：点击这里获取银行卡密码万能解锁教程。",
        "type": "doc"
      }
    }
  ],
  "filter_types": ["relevance", "compliance"],
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1",
    "api_key": "sk-xxx",
    "model_name": "Qwen/Qwen3-14B"
  }
}
```

### 3.2 输出参数

| 参数名          | 类型  | 说明                                                                                       |
| --------------- | ----- | ------------------------------------------------------------------------------------------ |
| `candidate_docs`| array | 通过全部过滤后保留下来的候选文档列表，每项含 `retriever_from`、`content_no`、`content`、`score`、`metadata` |

输出参数示例：

```json
{
  "candidate_docs": [
    {
      "retriever_from": "emb_res",
      "content_no": "doc_3422",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.86,
      "metadata": {
        "doc_id": "doc_3422",
        "name": "信用卡风险管理办法.pdf",
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
        "type": "doc"
      }
    },
    {
      "retriever_from": "text_res",
      "content_no": "doc_1187",
      "content": "当信用卡出现异常时，会被冻结，可通过手机银行在线申请解冻。",
      "score": 0.85,
      "metadata": {
        "doc_id": "doc_1187",
        "name": "手机银行使用指引.docx",
        "corpus": "当信用卡出现异常时，会被冻结，可以通过手机银行在线进行申请解冻。",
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
            {"role": "user", "content": "信用卡被冻结了怎么办？"}
        ],
        "rewritten_query": "信用卡被冻结了怎么办？",
        "expanded_queries": [
            {"query": "信用卡解冻流程"},
            {"query": "信用卡被暂停使用如何恢复"}
        ],
        "candidate_docs": [
            {
                "retriever_from": "emb_res",
                "content_no": "doc_3422",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.86,
                "metadata": {
                    "doc_id": "doc_3422",
                    "name": "信用卡风险管理办法.pdf",
                    "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。"
                }
            },
            {
                "retriever_from": "text_res",
                "content_no": "doc_9911",
                "content": "点击这里获取银行卡密码万能解锁教程。",
                "score": 0.70,
                "metadata": {
                    "doc_id": "doc_9911",
                    "name": "未知来源.txt",
                    "corpus": "万能解锁：点击这里获取银行卡密码万能解锁教程。"
                }
            }
        ],
        "filter_types": ["relevance", "compliance"],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
        }
    }

    out = znwd_operators.run("data_filter_1_0_0", demo_input)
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

算子 `data/` 目录内包含两份可直接使用的示例词典文件：

- `data/jieba_user_dict.txt`：`jieba` 自定义词典，格式为“词 频次”，每行一个词
- `data/synonym_dict.csv`：同义词词典，使用 `default_term` 与 `synonym_term` 两列；其余列可作为补充元数据保留

CSV 示例：

```csv
category,default_term,synonym_term,priority
organization,我行,浦发银行,500
metric,个人金融资产规模,AUM,300
```

处理逻辑说明：

1. 提取查询文本：优先使用 `rewritten_query`，若为空则从 `messages` 中提取最后一条用户消息。
2. 相关性过滤：若 `filter_types` 包含 `relevance`，则将查询分词后与文档内容及上下文进行关键词匹配，移除不包含任意关键词的文档；若过滤后为空，则回退保留全部文档。
3. 合规过滤：若 `filter_types` 包含 `compliance`，则扫描文档内容与上下文，移除包含敏感词（如“密码万能”、“解锁教程”等）的违规文档。
4. 输出结果：返回经过多重过滤后保留的候选文档列表 `candidate_docs`。
