# context_compressor 上下文压缩算子

## 功能说明

对 OpenAI 标准格式的 `messages` 数组进行上下文长度压缩，防止多轮对话+检索文档拼接后超出 LLM 上下文窗口限制。

支持三种压缩策略：
- **truncate（规则截断）**：按 token/字符滑动窗口保留最近内容，无需 LLM。
- **summarize（语义摘要）**：调用 LLM 对历史消息进行语义摘要，生成一条 `system` message。
- **extract_key（关键信息提取）**：调用 LLM 提取历史对话中的关键信息点，整理为一条 `system` message。

## 输入参数

| 参数名 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `messages` | array | 是 | - | OpenAI 标准格式消息列表 |
| `strategy` | string | 是 | - | `truncate` / `summarize` / `extract_key` |
| `max_tokens` | integer | 否 | `4000` | 压缩后的最大目标 token 数 |
| `llm_service` | object | 条件必填 | `{}` | `summarize`/`extract_key` 必填 |
| `reserve_turns` | integer | 否 | `1` | 语义压缩策略下保留的最近对话轮次 |

### `llm_service` 子结构

| 子参数名 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | LLM API 地址 |
| `api_key` | string | 是 | API 密钥 |
| `model_name` | string | 是 | 模型名称 |

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `messages` | array | 压缩后的消息列表 |
| `strategy` | string | 实际使用的压缩策略 |
| `original_tokens` | integer | 原始估算 token 数 |
| `compressed_tokens` | integer | 压缩后估算 token 数 |

## 输入示例

```json
{
  "messages": [
    {"role": "system", "content": "你是一个客服助手。"},
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好！有什么可以帮您？"},
    {"role": "user", "content": "信用卡额度怎么提升？"}
  ],
  "strategy": "truncate",
  "max_tokens": 10
}
```

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "messages": [
      {"role": "system", "content": "你是一个客服助手。"},
      {"role": "user", "content": "信用卡额度怎么提升？"}
    ],
    "strategy": "truncate",
    "original_tokens": 18,
    "compressed_tokens": 10
  }
}
```
