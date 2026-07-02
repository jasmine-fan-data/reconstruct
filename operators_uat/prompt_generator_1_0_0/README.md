## 1. 基本信息

算子名称：Prompt生成算子

算子编号：prompt_generator

## 2. 功能概述

根据用户输入的任务描述内容，自动生成高质量的提示词；或者对用户现有的基础提示词进行专业优化，以提升大模型在特定任务上的输出效果与意图理解能力。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `input_prompt` | string | 是 | 无 | - | 原始的任务描述信息或待优化的旧提示词 |
| `generate_type` | string | 是 | `generate` | `generate`（新生成）, `optimize`（优化现有） | 任务类型（二选一：新生成或优化） |
| `llm_service` | object | 是 | 无 | - | 使用的大模型连接信息，包含 `base_url`、`api_key`、`model_name` |
| `extra_info` | string | 否 | 无 | - | prompt生成的补充信息 |

输入参数示例：

```json
{
  "input_prompt": "写一个银行智能客服的prompt，能解答信用卡相关的常规问题。",
  "generate_type": "generate",
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "extra_info": "要求语气要温柔"
}
```
*注：如果 `generate_type` 选择为 `optimize`，则 `input_prompt` 字段中应填入需要被改写优化的原始提示词草稿。*

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `generate_prompt` | string | 最终生成或优化后的高质量提示词 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "generate_prompt": "# 角色\n你是一位专业、温柔的银行智能客服专家。\n\n# 任务\n负责为客户解答关于信用卡申请、额度调整、账单查询及积分兑换等常规业务问题。\n\n# 要求\n1. 语气亲切温柔，多使用敬语（如“您好”、“请问”、“非常抱歉让您久等了”）。\n2. 回答准确简明，业务逻辑清晰。\n3. 遇到超出权限或无法解答的问题，温和地引导客户转接人工客服。"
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
        "input_prompt": "写一个银行智能客服的prompt，能解答信用卡相关的常规问题。",
        "generate_type": "generate",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        },
        "extra_info": "要求语气要温柔"
    }

    out = znwd_operators.run("prompt_generator", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
prompt_generator
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与异常说明：
1. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；外部 LLM 服务调用超时或报错时，返回 `code=500`（业务处理失败），并在 `msg` 中抛出详细报错信息。
2. **LLM配置强校验**：算子强依赖 LLM 进行提示词的生成或优化，若缺少 `llm_service` 参数或其内部核心字段（如 `base_url`、`api_key`、`model_name`）缺失，算子将返回 `code=400`（参数校验失败）。
3. **内容缺省处理**：若 `input_prompt` 为空，算子将返回 `code=400`，提示输入的任务描述或待优化提示词不能为空。
4. **枚举值校验**：若 `generate_type` 传入了除 `generate` 和 `optimize` 之外的非法值，算子将返回 `code=400`。