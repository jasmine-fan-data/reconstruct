## 1. 基本信息

算子名称：通用过滤算子

算子编号：generic_filter

## 2. 功能概述

对输入的 JSON 对象数组执行条件过滤。算子通过一组原子条件和一个布尔表达式组合过滤规则，分别输出命中和未命中的两组数据。本算子适用于字段不固定的结构化 JSON 数据场景。

**过滤配置规则说明：**
- **conditions（原子条件）**：由 `condition_id`、`field`（支持 `a.b` 或 `items[0].name` 嵌套路径）、`operator`、`value_type`、`value` 组成。
- **expression（逻辑表达式）**：使用条件 ID 组合布尔表达式，支持 `AND`、`OR`、`NOT` 以及括号 `()` 改变优先级。例如：`c1 AND (c2 OR NOT c3)`。

**支持的操作符（operator）：**
- `==` / `!=`：常规相等/不等比较
- `>` / `>=` / `<` / `<=`：数值或可直接比较的值
- `in` / `not_in`：文档字段值是否属于配置数组
- `contains` / `not_contains`：字符串子串判断，或数组成员判断
- `exists` / `not_exists`：字段路径是否存在（此时 `value` 字段不参与比较）

**支持的解析类型（value_type）：**
- `string` / `integer` / `float` / `boolean` / `array`
- *注：`value` 在配置中始终填写为字符串格式。`boolean` 仅接受 "true" 或 "false"；`array` 必须为合法 JSON 数组字符串（如 `["finance","weather"]`）。*

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `input_docs` | string | 是 | 无 | - | 待过滤的 JSON 字符串，内容必须是对象数组 |
| `filter_config` | object | 是 | 无 | - | 过滤配置，包含 `conditions` 和 `expression` |

输入参数示例：

```json
{
  "input_docs": "[{\"doc_id\":\"doc_001\",\"category\":\"finance\",\"word_count\":1500,\"metadata\":{\"score\":0.92}},{\"doc_id\":\"doc_002\",\"category\":\"weather\",\"word_count\":300},{\"doc_id\":\"doc_003\",\"category\":\"finance\",\"word_count\":800,\"metadata\":{\"score\":0.68}}]",
  "filter_config": {
    "conditions": [
      {
        "condition_id": "c1",
        "field": "category",
        "operator": "==",
        "value_type": "string",
        "value": "finance"
      },
      {
        "condition_id": "c2",
        "field": "word_count",
        "operator": ">=",
        "value_type": "integer",
        "value": "500"
      },
      {
        "condition_id": "c3",
        "field": "metadata.score",
        "operator": ">=",
        "value_type": "float",
        "value": "0.8"
      }
    ],
    "expression": "c1 AND (c2 OR c3)"
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `filtered_docs` | string | 命中过滤规则的对象数组（JSON 字符串格式） |
| `unfiltered_docs` | string | 未命中过滤规则的对象数组（JSON 字符串格式） |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "filtered_docs": "[{\"doc_id\":\"doc_001\",\"category\":\"finance\",\"word_count\":1500,\"metadata\":{\"score\":0.92}},{\"doc_id\":\"doc_003\",\"category\":\"finance\",\"word_count\":800,\"metadata\":{\"score\":0.68}}]",
    "unfiltered_docs": "[{\"doc_id\":\"doc_002\",\"category\":\"weather\",\"word_count\":300}]"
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
        "input_docs": "[{\"doc_id\":\"doc_001\",\"category\":\"finance\",\"word_count\":1500},{\"doc_id\":\"doc_002\",\"category\":\"weather\",\"word_count\":300}]",
        "filter_config": {
            "conditions": [
                {
                    "condition_id": "c1",
                    "field": "category",
                    "operator": "==",
                    "value_type": "string",
                    "value": "finance"
                }
            ],
            "expression": "c1"
        }
    }

    out = znwd_operators.run("generic_filter", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
generic_filter
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与能力边界说明：
1. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`（业务处理失败）。
2. **输入格式强校验**：`input_docs` 必须为合法的 JSON 对象数组字符串格式，若解析失败或非数组结构，算子将返回 `code=400`（参数校验失败）。
3. **表达式与条件校验**：`filter_config` 中的 `expression` 若存在语法错误、或引用了未在 `conditions` 中定义的 `condition_id`，算子将返回 `code=400`。
4. **能力边界限制**：
   - 当前不支持 `object` 作为 `value_type`。
   - 不支持 `regex`、`starts_with`、`ends_with` 等扩展正则/字符串操作符。
   - 不支持在 `expression` 中直接书写字段比较（如 `category == 'finance'`），所有条件必须在 `conditions` 列表中声明原子条件，并通过 `condition_id` 引用。