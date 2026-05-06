## 1. 基本信息

算子名称：内容补全算子

算子编号：text_completer

## 2. 功能概述

根据对话上下文语境，对用户输入的简短、片段化或未说完的 Query 进行自动补全与扩写，将其转化为意图清晰、结构完整的句子，以便下游更好地理解和检索。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `messages` | array | 是 | 无 | - | 待补全的对话消息列表（支持多轮对话上下文） |
| `llm_service` | object | 是 | 无 | - | 使用的大模型连接信息，包含 `base_url`、`api_key`、`model_name` |
| `complete_prompt` | string | 否 | 预设补全提示词 | - | 提示词，有默认设置，用户可自定义修改 |

输入参数示例：

```json
{
  "messages": [
    {
      "role": "assistant",
      "content": "您好，这里是智能客服。请问有什么可以帮您？"
    },
    {
      "role": "user",
      "content": "我卡丢了，想补"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "complete_prompt": "你是一个用户意图理解与补全助手。请结合对话上下文，将用户最新输入的简短、口语化或未说完的句子，补全为一个逻辑连贯、意图清晰的完整问题或诉求，直接输出补全后的文本即可。"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `completed_text` | string | 补全后的文本 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "completed_text": "我的银行卡丢失了，想要申请补办一张新卡，请问需要如何操作？"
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
            {"role": "assistant", "content": "您好，这里是智能客服。请问有什么可以帮您？"},
            {"role": "user", "content": "我卡丢了，想补"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        },
        "complete_prompt": "你是一个用户意图理解与补全助手。请结合对话上下文，将用户最新输入的简短、口语化或未说完的句子，补全为一个逻辑连贯、意图清晰的完整问题或诉求，直接输出补全后的文本即可。"
    }

    out = znwd_operators.run("text_completer", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
text_completer
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与异常说明：
1. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；外部 LLM 服务调用超时或报错时，返回 `code=500`（业务处理失败），并在 `msg` 中抛出详细报错信息。
2. **参数强校验**：算子强依赖 LLM 进行意图补全，若缺少 `llm_service` 参数或其内部核心字段（如 `base_url`、`api_key`、`model_name`）缺失，算子将返回 `code=400`（参数校验失败）。
3. **内容缺省处理**：若 `messages` 为空或解析不到有效的最新用户提问，算子将返回 `code=400` 提示输入消息不能为空。
4. **提示词兜底**：当用户未传入 `complete_prompt` 时，算子会使用系统内置的默认补全提示词来约束大模型结合上下文完成语义扩充，并仅输出补全结果。