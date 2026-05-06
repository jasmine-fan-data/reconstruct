## 1. 基本信息

算子名称：文本润色算子

算子编号：text_polisher

## 2. 功能概述

对输入的文本进行润色加工，提升语言表达的流畅度、专业性或将其转换为特定的文风格式，改善文本的整体可读性和表达效果。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `messages` | array | 否 | 无 | - | 原始输入（支持多轮会话消息列表） |
| `llm_service` | object | 是 | 无 | - | 使用的大模型连接信息，包含 `base_url`、`api_key`、`model_name` |
| `polish_prompt` | string | 否 | 预设润色提示词 | - | 提示词，有默认设置，用户可自定义修改 |

输入参数示例：

```json
{
  "messages": [
    {
      "role": "user",
      "content": "帮我把这段工作反馈写得更正式、商务一点。"
    },
    {
      "role": "assistant",
      "content": "没问题，请发送您需要润色的文本内容。"
    },
    {
      "role": "user",
      "content": "这个方案还行，就是有些细节没讲清楚，还需要再改改。"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "polish_prompt": "你是一个专业的文本润色助手。请将输入的文本润色得更加正式、商务，适合用于公司内部的工作汇报，不改变原意直接输出结果。"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `polished_text` | string | 润色后的文本 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "polished_text": "该方案总体具备可行性，但部分细节仍有待进一步明确与完善。"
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
            {"role": "user", "content": "这个方案还行，就是有些细节没讲清楚，还需要再改改。"}
        ],
        "llm_service": {
            "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        },
        "polish_prompt": "你是一个专业的文本润色助手。请将输入的文本润色得更加正式、商务，适合用于公司内部的工作汇报，不改变原意直接输出结果。"
    }

    out = znwd_operators.run("text_polisher", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
text_polisher
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与异常说明：
1. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；外部 LLM 服务调用超时或报错时，返回 `code=500`（业务处理失败），并在 `msg` 中抛出详细报错信息。
2. **参数强校验**：算子强依赖 LLM 进行润色，若缺少 `llm_service` 参数或其内部核心字段（如 `base_url`、`api_key`、`model_name`）缺失，算子将返回 `code=400`（参数校验失败）。
3. **内容缺省处理**：若 `messages` 为空或解析不到有效的待润色文本，算子将返回 `code=400` 提示输入消息不能为空。
4. **提示词兜底**：当用户未传入 `polish_prompt` 时，算子会使用系统内置的默认润色提示词来约束大模型按设定要求完成文本润色，并仅输出润色结果。