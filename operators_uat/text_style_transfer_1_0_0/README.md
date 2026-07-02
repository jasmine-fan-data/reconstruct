## 1. 基本信息

算子名称：文本风格转换算子

算子编号：text_style_transfer

## 2. 功能概述

将上游模型生成的原始回答文本转换为指定的目标风格（如正式商务、休闲亲切、学术严谨、通俗易懂或自定义风格），以满足不同业务场景下对用户回复的语气和表达要求。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `messages` | array | 是 | 无 | - | 待转换的对话消息列表（支持多轮对话上下文） |
| `llm_service` | object | 是 | 无 | - | 使用的大模型连接信息，包含 `base_url`、`api_key`、`model_name` |
| `style_config` | string | 是 | `formal` | `formal`, `casual`, `academic`, `simple`, `other` | 目标风格选项（正式、休闲、学术、通俗、其他，选一） |
| `extra_prompt` | string | 否 | 无 | - | 其他提示词（选填，但当 `style_config` 选为 `other` 时，则必须填写该参数作为自定义提示词） |

输入参数示例：

```json
{
  "messages": [
    {
      "role": "user",
      "content": "帮我把这段话转换成温柔、亲切的客服语气。"
    },
    {
      "role": "assistant",
      "content": "没问题，请发送您需要转换风格的文本。"
    },
    {
      "role": "user",
      "content": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "style_config": "other",
  "extra_prompt": "温柔、亲切、带有安抚情绪的客服语气，多用敬语和语气词"
}
```
*注：本示例中展示了将模型原本冷冰冰的机械回复，通过选择 `other` 并配合 `extra_prompt` 转化为亲切的客服风格。*

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `transfered_text` | string | 风格转换后的文本 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "transfered_text": "实在抱歉给您带来困扰了，尊敬的客户。这边查看到您的信用卡目前逾期了90天，所以暂时被系统冻结了哦。为了避免对您宝贵的个人征信产生不良影响，建议您尽快结清一下欠款呢，非常感谢您的理解与配合~"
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
            {"role": "user", "content": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        },
        "style_config": "other",
        "extra_prompt": "温柔、亲切、带有安抚情绪的客服语气，多用敬语和语气词"
    }

    out = znwd_operators.run("text_style_transfer", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
text_style_transfer
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与异常说明：
1. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；外部 LLM 服务调用超时或报错时，返回 `code=500`（业务处理失败），并在 `msg` 中抛出详细报错栈。
2. **LLM配置强校验**：算子强依赖 LLM 进行风格转换，若缺少 `llm_service` 参数或其内部核心字段（如 `base_url`、`api_key`、`model_name`）缺失，算子将返回 `code=400`（参数校验失败）。
3. **自定义风格校验**：当 `style_config` 参数值为 `other` 时，强制校验 `extra_prompt` 参数是否为空。若为空，算子将返回 `code=400`，提示“选择自定义风格时必须提供自定义提示词”。
4. **内容缺省处理**：若 `messages` 数组为空或未能解析出有效的待转换文本，算子将返回 `code=400`，提示输入消息不能为空。