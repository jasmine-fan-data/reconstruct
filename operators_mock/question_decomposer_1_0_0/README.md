## 1. 基本信息

算子名称：问题分解算子

算子编号：question_decomposer

## 2. 功能概述

将复杂问题拆解为多个可独立处理的子问题，并给出粗标签，供后续编排继续判断和分流。

该算子只负责：

1. 判断问题是否需要拆分
2. 输出可独立理解的子问题和粗标签

该算子不负责最终路由，不替代 `intent_classifier`，也不做答案聚合。

推荐放在 `query_rewriter` 之后、`intent_classifier` 之前使用。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `question` | string | 是 | 无 | - | 待拆分的问题文本 |
| `llm_service` | object | 是 | 无 | - | LLM 调用配置 |
| `max_sub_questions` | integer | 否 | 3 | 1 ~ 5 | 最大子问题数量 |
| `allowed_types` | array[string] | 否 | `["knowledge_base", "index_base", "open_domain"]` | 固定集合 | 允许输出的粗标签集合 |

`allowed_types` 未传入时，后端默认使用 `knowledge_base`、`index_base`、`open_domain` 三类。

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `need_decompose` | boolean | 是否需要拆分 |
| `sub_questions` | array | 子问题列表，每项包含 `id`、`question`、`question_type` |

输出参数示例：

```json
{
  "need_decompose": true,
  "sub_questions": [
    {
      "id": "q1",
      "question": "白金信用卡年费如何减免？",
      "question_type": "knowledge_base"
    },
    {
      "id": "q2",
      "question": "白金信用卡和普通信用卡有哪些区别？",
      "question_type": "open_domain"
    }
  ]
}
```

## 4. 状态码说明

- `200`：成功，包括拆分成功和单问题回退
- `400`：参数校验失败
- `500`：业务处理失败

## 5. 使用示例

```python
# -*- coding: utf-8 -*-

import json
import znwd_operators


if __name__ == "__main__":
    demo_input = {
        "question": "白金信用卡年费怎么减免，和普通信用卡有什么区别？",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B",
        },
        "max_sub_questions": 3,
        "allowed_types": ["knowledge_base", "index_base", "open_domain"],
    }

    out = znwd_operators.run("question_decomposer_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 6. 算子说明

当模型输出不稳定、结构不合法、子问题包含悬空指代、或拆分后信息明显丢失时，算子会回退为单问题成功输出。

回退输出示例：

```json
{
  "need_decompose": false,
  "sub_questions": [
    {
      "id": "q1",
      "question": "白金卡和普卡哪个更适合我？",
      "question_type": "open_domain"
    }
  ]
}
```
