## 1. 基本信息

算子名称：扩展问题生成算子

算子编号：query_expander

## 2. 功能概述

根据用户输入的初始问题，结合给定的扩展方向（如横向拓宽、深度追问或多角度切入）及上下文背景，自动生成多个相关的扩展问题。可用于引导用户持续提问、丰富对话意图，或提升下游知识库检索的召回率。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `messages` | array | 是 | 无 | - | 待补全的对话消息列表（支持多轮对话上下文） |
| `llm_service` | object | 是 | 无 | - | 使用的大模型连接信息，包含 `base_url`、`api_key`、`model_name` |
| `expand_type` | string | 否 | `"broaden"` | `broaden`（横向拓宽） / `deepen`（深度追问） / `diverse_angles`（多角度视角） | 问题扩展的方向 |
| `expand_size` | integer | 否 | 3 | ≥ 1 | 期望扩展生成的问题数量 |
| `extra_context` | string | 否 | 无 | - | 问题背景或相关的上下文信息 |

输入参数示例：

```json
{
  "messages": [
    {
      "role": "user",
      "content": "我想了解一下适合老年人的理财。"
    },
    {
      "role": "assistant",
      "content": "您好！我们有大额存单和R1级别的低风险理财产品，非常适合对安全性要求较高的客户。"
    },
    {
      "role": "user",
      "content": "你们银行的理财产品有风险吗？"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "expand_type": "broaden",
  "expand_size": 3,
  "extra_context": "用户为60岁以上的退休老人，风险承受能力较低，正在咨询大额存单和R1级别理财产品。"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `expanded_queries` | array | 扩展后的问题列表 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "expanded_queries": [
      {
        "expanded_query": "哪些理财产品最适合风险承受能力较低的老年人？"
      },
      {
        "expanded_query": "R1级别的理财产品和大额存单相比，哪个保本更安全？"
      },
      {
        "expanded_query": "如果理财产品发生亏损，本金还能拿回来吗？"
      }
    ]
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
            {"role": "user", "content": "我想了解一下适合老年人的理财。"},
            {"role": "assistant", "content": "您好！我们有大额存单和R1级别的低风险理财产品，非常适合对安全性要求较高的客户。"},
            {"role": "user", "content": "你们银行的理财产品有风险吗？"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        },
        "expand_type": "broaden",
        "expand_size": 3,
        "extra_context": "用户为60岁以上的退休老人，风险承受能力较低，正在咨询大额存单和R1级别理财产品。"
    }

    out = znwd_operators.run("query_expander", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
query_expander
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与异常说明：
1. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；外部 LLM 服务调用超时或报错时，返回 `code=500`（业务处理失败），并在 `msg` 中抛出详细报错栈。
2. **LLM配置强校验**：算子强依赖 LLM 进行问题的扩展生成，若缺少 `llm_service` 参数或其内部核心字段（如 `base_url`、`api_key`、`model_name`）缺失，算子将返回 `code=400`（参数校验失败）。
3. **内容与数量校验**：
   - 若 `messages` 为空或无法解析出有效的用户最新意图，算子将返回 `code=400`。
   - 若 `expand_size` 小于 1，算子返回 `code=400` 提示扩展数量配置非法。
4. **扩展逻辑保障**：算子内部的 prompt 会强制要求大模型严格按照 `expand_size` 的数量返回 JSON 格式结果，若大模型返回的数据无法解析或数量不符，算子内部会进行容错处理（按实际解析出的有效结果返回）。