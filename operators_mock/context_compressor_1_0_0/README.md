## 1. 基本信息

算子名称：上下文压缩算子

算子编号：context_compressor

## 2. 功能概述

对兼容 OpenAI 文本消息子集的 `messages` 数组进行上下文长度压缩，防止多轮对话超出 LLM 上下文窗口限制。支持三种压缩策略：

- **truncate（规则截断）**：优先保留 system 消息，从末尾向前保留最近对话，无需调用 LLM。
- **summarize（语义摘要）**：保留最近 N 轮对话，将更早历史通过 LLM 生成摘要后合并为 system 消息。
- **extract_key（关键信息提取）**：保留最近 N 轮对话，将更早历史通过 LLM 提取关键信息后合并为 system 消息。

Token 近似估算规则：中文字符约 1 token，英文/数字连续串约 1 token，其他非空白字符约 1 token。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| ------ | ---- | -------- | ------ | -------- | ---- |
| `messages` | array | 是 | 无 | - | 兼容 OpenAI 文本消息子集的消息列表，每项包含 `role` 和 `content` |
| `strategy` | string | 是 | 无 | `truncate` / `summarize` / `extract_key` | 压缩策略 |
| `max_tokens` | integer | 否 | `4000` | 1～100000 | 压缩后的最大目标 token 数 |
| `llm_service` | json | 否 | 无 | - | LLM 服务连接配置；`summarize` 和 `extract_key` 策略必填 |
| `reserve_turns` | integer | 否 | `1` | 0～100 | 语义压缩策略下保留的最近对话轮次数 |

`messages` 数组元素结构：

```json
{
  "role": "user",
  "content": "消息内容"
}
```

`llm_service` 结构如下：

```json
{
  "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
  "api_key": "sk-xxxx",
  "model_name": "qwen2.5-7b"
}
```

输入参数示例（规则截断）：

```json
{
  "messages": [
    {"role": "system", "content": "你是一个客服助手。"},
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好！有什么可以帮您？"},
    {"role": "user", "content": "信用卡额度怎么提升？"},
    {"role": "assistant", "content": "信用卡额度提升可以通过手机银行申请。"}
  ],
  "strategy": "truncate",
  "max_tokens": 4000
}
```

输入参数示例（语义摘要）：

```json
{
  "messages": [
    {"role": "system", "content": "你是一个银行客服助手。"},
    {"role": "user", "content": "我想了解一下你们的信用卡产品"},
    {"role": "assistant", "content": "我们有多种信用卡产品，包括标准白金卡、精英卡和商务卡。"},
    {"role": "user", "content": "白金卡的年费是多少？有什么权益？"},
    {"role": "assistant", "content": "白金卡主卡年费为680元/年，主要权益包括机场贵宾厅、酒店优惠等。"},
    {"role": "user", "content": "那怎么申请白金卡呢？需要什么条件？"}
  ],
  "strategy": "summarize",
  "max_tokens": 4000,
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "reserve_turns": 1
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `messages` | array | 压缩后的 OpenAI 标准格式消息列表 |
| `strategy` | string | 实际使用的压缩策略；语义策略无可压缩历史时会回退为 `truncate` |
| `original_tokens` | integer | 原始 messages 的近似 token 数 |
| `compressed_tokens` | integer | 压缩后 messages 的近似 token 数 |

输出参数示例：

```json
{
  "messages": [
    {"role": "system", "content": "你是一个客服助手。"},
    {"role": "user", "content": "信用卡额度怎么提升？"},
    {"role": "assistant", "content": "信用卡额度提升可以通过手机银行申请。"}
  ],
  "strategy": "truncate",
  "original_tokens": 42,
  "compressed_tokens": 25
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
            {"role": "system", "content": "你是一个银行客服助手。"},
            {"role": "user", "content": "我想了解一下你们的信用卡产品"},
            {"role": "assistant", "content": "我们有多种信用卡产品，包括标准白金卡、精英卡和商务卡。"},
            {"role": "user", "content": "白金卡的年费是多少？"},
            {"role": "assistant", "content": "白金卡主卡年费为680元/年。"},
            {"role": "user", "content": "那怎么申请白金卡呢？"},
        ],
        "strategy": "summarize",
        "max_tokens": 4000,
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B",
        },
        "reserve_turns": 1,
    }

    out = znwd_operators.run("context_compressor_1_0_0", demo_input)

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
├── prompts.py
└── response.py
```

处理逻辑说明：

1. 对输入参数执行统一校验，包括 `messages` 是否为列表、每项是否包含 `role` 和 `content`、`strategy` 枚举值、`max_tokens` 范围等
2. 若 `strategy=truncate`：分离开头 system 消息与非 system 消息，优先保留 system 消息，从非 system 消息末尾向前保留直至达到 `max_tokens` 上限
3. 若 `strategy=summarize`：将 messages 拆分为保留部分（最近 `reserve_turns` 轮）和历史部分；历史过长时先裁剪到受控规模，再通过 LLM 生成摘要，合并为 system 消息，最终以 `truncate` 兜底
4. 若 `strategy=extract_key`：将 messages 拆分为保留部分（最近 `reserve_turns` 轮）和历史部分；历史过长时先裁剪到受控规模，再通过 LLM 提取关键信息，合并为 system 消息，最终以 `truncate` 兜底
5. 统计压缩前后近似 token 数，连同压缩后 messages 一起返回
