## 1. 基本信息

算子名称：文本纠错算子

算子编号：text_corrector

## 2. 功能概述

对用户输入的文本进行语法检查与纠正（包含错别字、标点符号、语句不通顺等问题），提高文本的准确性与可读性。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| ----- | ---- | -------- | ----- | ------- | ---- |
| `messages` | array | 否 | 无 | - | 原始输入（支持多轮会话消息列表） |
| `llm_service` | object | 是 | 无 | - | 使用的大模型连接信息，包含 `base_url`、`api_key`、`model_name` |
| `correct_prompt` | string | 否 | 预设纠错提示词 | - | 提示词，有默认设置，用户可自定义修改 |

输入参数示例：

```json
{
  "messages": [
    {
      "role": "user",
      "content": "帮我修改一下这句话里面的错别字。"
    },
    {
      "role": "assistant",
      "content": "好的，请发送您需要纠错的文本。"
    },
    {
      "role": "user",
      "content": "今天的天气真的很不错，我们去打蓝球把。"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "correct_prompt": "你是一个专业的文本润色与纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `corrected_text` | string | 纠错后的文本 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "corrected_text": "今天的天气真的很不错，我们去打篮球吧。"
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
            {"role": "user", "content": "今天的天气真的很不错，我们去打蓝球把。"}
        ],
        "llm_service": {
            "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        },
        "correct_prompt": "你是一个专业的文本润色与纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。"
    }

    out = znwd_operators.run("text_corrector", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
text_corrector
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与异常说明：
1. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；外部 LLM 服务调用超时或报错时，返回 `code=500`（业务处理失败），并在 `msg` 中抛出详细报错信息。
2. **参数强校验**：算子强依赖 LLM 进行纠错，若缺少 `llm_service` 参数或其内部核心字段（如 `base_url`、`api_key`、`model_name`）缺失，算子将返回 `code=400`（参数校验失败）。
3. **内容缺省处理**：若 `messages` 为空或解析不到有效的待纠错文本，算子将返回 `code=400` 提示输入消息不能为空。
4. **提示词兜底**：当用户未传入 `correct_prompt` 时，算子会使用系统内置的默认纠错提示词来约束大模型仅输出纠错结果而不附加额外解释。