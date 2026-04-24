## 1. 基本信息

算子名称：答案模板渲染算子

算子编号：template_renderer

## 2. 功能概述

将结构化数据填入预设模板，生成格式化的最终文本输出。模板使用 `{{field_name}}` 单层占位符语法，通过正则替换实现，无 LLM 依赖。

该算子适用于追问引导、指标播报、状态通知等固定文案场景。支持三种缺失字段处理策略：保留占位符、替换为空字符串、返回失败。

## 3. 参数说明

### 3.1 输入参数

| 参数名                  | 类型    | 是否必填 | 默认值           | 取值范围                                      | 说明                                                         |
| ----------------------- | ------- | -------- | ---------------- | --------------------------------------------- | ------------------------------------------------------------ |
| `template_text`         | string  | 是       | 无               | -                                             | 包含 `{{field_name}}` 占位符的模板文本                       |
| `template_data`         | string  | 否       | `{}`             | JSON 对象字符串                              | 用于填充模板的 JSON 对象字符串，key 对应模板中的占位符名。值建议为 string/number/boolean |
| `missing_field_strategy`| string  | 否       | `keep_placeholder`| `keep_placeholder` / `empty_string` / `fail` | 模板中有占位符但 `template_data` 中无对应值时的处理方式       |

`missing_field_strategy` 取值说明：

- `keep_placeholder`：保留占位符原样不变
- `empty_string`：将占位符替换为空字符串
- `fail`：返回 `code: 400` 参数失败响应

输入参数示例：

```json
{
  "template_text": "您好 {{name}}，您关注的 {{indicator}} 当前值为 {{value}}，较上月 {{trend}}。",
  "template_data": "{\"name\":\"张三\",\"indicator\":\"信用卡逾期率\",\"value\":\"1.2%\",\"trend\":\"下降 0.3%\"}",
  "missing_field_strategy": "keep_placeholder"
}
```

### 3.2 输出参数

| 参数名            | 类型    | 说明                                                    |
| ----------------- | ------- | ------------------------------------------------------- |
| `rendered_text`   | string  | 渲染后的最终文本                                         |
| `matched_fields`  | array   | 成功匹配并替换的字段名列表                               |
| `missing_fields`  | array   | 模板中存在但 `template_data` JSON 中未提供的字段名列表    |

输出参数示例：

```json
{
  "rendered_text": "您好 张三，您关注的 信用卡逾期率 当前值为 1.2%，较上月 下降 0.3%。",
  "matched_fields": ["name", "indicator", "value", "trend"],
  "missing_fields": []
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
        "template_text": "您好 {{name}}，您关注的 {{indicator}} 当前值为 {{value}}，较上月 {{trend}}。",
        "template_data": json.dumps(
            {
                "name": "张三",
                "indicator": "信用卡逾期率",
                "value": "1.2%",
                "trend": "下降 0.3%",
            },
            ensure_ascii=False,
        ),
        "missing_field_strategy": "keep_placeholder",
    }

    out = znwd_operators.run("template_renderer_1_0_0", demo_input)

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

1. 接收模板字符串、模板数据 JSON 字符串和缺失字段处理策略
2. 将 `template_data` 解析为 JSON 对象
3. 使用正则提取模板中所有 `{{field_name}}` 占位符
4. 遍历占位符，在 `template_data` 中查找对应值
5. 命中则替换为字符串值，记录到 `matched_fields`
6. 未命中则根据策略处理：保留 / 置空 / 返回失败，记录到 `missing_fields`
7. 返回标准响应格式的渲染结果

模板语法说明：

- 仅支持 `{{field_name}}` 单层占位符
- 占位符名称规则：以字母或下划线开头，后续可跟字母、数字、下划线
- 不支持嵌套引用、条件判断、循环遍历等高级语法

注意事项：

- 该算子为纯文本替换，无 LLM 依赖，执行速度快
- 不支持 Jinja2 等模板引擎的高级特性
- 模板中无占位符时，原样返回文本，`matched_fields` 和 `missing_fields` 均为空列表
- 该算子仅返回 200（成功）、400（参数失败）、500（业务失败）三种状态码
