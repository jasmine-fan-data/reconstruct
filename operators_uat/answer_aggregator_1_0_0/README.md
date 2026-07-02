## 1. 基本信息

算子名称：答案聚合算子

算子编号：answer_aggregator

## 2. 功能概述

基于筛选后的候选文档和用户查询，调用大语言模型生成最终的自然语言答案。算子支持流式与非流式两种输出模式，并在回答中附带参考文档信息，确保答案可追溯、可解释，例如：

- 输入：`信用卡被冻结了怎么办？`（附带相关文档片段）
- 输出：`{"choices": [{"message": {"content": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：1）联系客服或前往网点核验身份；2）如因未激活导致冻结，可在手机银行申请解冻。", "reference": [...]}}]}`

- 输入：`理财收益如何计算？`（附带相关文档片段）
- 输出：`{"choices": [{"message": {"content": "理财收益通常根据产品类型和持有期限计算，具体请参考产品说明书或咨询客户经理。", "reference": [...]}}]}`

## 3. 参数说明

### 3.1 输入参数

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                                                     |
| ------------------- | ------ | -------- | ------ | -------- | ---------------------------------------------------------------------------------------- |
| `messages`          | array  | 是       | `[]`   | -        | 用户消息历史，包含多轮对话上下文，每项含 `role` 和 `content` 字段                         |
| `rewritten_query`   | string | 否       | `""`   | -        | 经上游算子重写后的用户问题，优先级最高                                                   |
| `expanded_queries`  | array  | 否       | `[]`   | -        | 扩展问题列表，结构为 `[{"query": "..."}]` 或 `["..."]`，当前版本未直接使用                 |
| `candidate_docs`    | array  | 是       | `[]`   | -        | 筛选后的候选文档列表，每项含 `retriever_from`、`content_no`、`content`、`score`、`metadata` 字段 |
| `llm_service`       | object | 是       | `{}`   | -        | LLM 调用配置，含 `base_url`、`api_key`、`model_name`，支持 `stream`、`temperature`、`system_prompt` 等可选参数 |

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
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。"
      }
    }
  ],
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxx",
    "model_name": "Qwen/Qwen3-14B"
  }
}
```

### 3.2 输出参数

| 参数名    | 类型   | 说明                                                                                       |
| --------- | ------ | ------------------------------------------------------------------------------------------ |
| `id`      | string | 响应唯一标识符                                                                             |
| `object`  | string | 响应对象类型，通常为 `chat.completion`                                                      |
| `model`   | string | 本次调用使用的模型名称                                                                     |
| `choices` | array  | 模型生成的回答内容列表，每项含 `index`、`message`、`finish_reason`                           |
| `usage`   | object | Token 使用统计，含 `prompt_tokens`、`completion_tokens`、`total_tokens`                     |

输出参数示例：

```json
{
  "id": "resp-3b7df8c2",
  "object": "chat.completion",
  "model": "Qwen/Qwen3-14B",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：1）联系客服或前往网点核验身份；2）如因未激活导致冻结，可在手机银行申请解冻。",
        "reference": [
          {
            "retriever_from": "emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata": {
              "doc_id": "doc_3422",
              "name": "信用卡风险管理办法.pdf"
            }
          }
        ]
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 842,
    "completion_tokens": 128,
    "total_tokens": 970
  }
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
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
        }
    }

    out = znwd_operators.run("answer_aggregator_1_0_0", demo_input)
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

1. 提取查询文本：优先使用 `rewritten_query`，若为空则从 `messages` 中提取最后一条用户消息作为用户问题。
2. 构造提示词：根据 `candidate_docs` 中的文档内容拼接待检索片段，结合预设的 `system_prompt` 和用户问题形成完整的 LLM 输入。
3. 调用大模型：通过 `llm_service` 配置连接指定模型，支持 `stream` 参数控制流式或非流式输出。
4. 注入参考文档：在模型返回的 `message` 对象中追加 `reference` 字段，包含本次使用的候选文档列表，确保答案可追溯。
5. 输出结果：非流式模式下返回完整的 OpenAI 风格响应 JSON；流式模式下返回 SSE 事件流生成器，由上层按 `text/event-stream` 格式处理。
