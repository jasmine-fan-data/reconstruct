# generic_filter_1_0_0 — 通用过滤算子

## 功能说明

对输入的 JSON 对象数组执行条件过滤。算子通过一组原子条件和一个布尔表达式组合过滤规则，输出命中和未命中的两组数据。

本算子适用于字段不固定的结构化 JSON 数据场景。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- |
| `input_docs` | string | 是 | 无 | JSON 字符串，内容必须是对象数组 | 本轮配置 |
| `filter_config` | json | 是 | 无 | 过滤配置，包含 `conditions` 和 `expression` | 本轮配置 |

## filter_config 结构

### conditions

每个条件包含以下字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `condition_id` | string | 条件唯一 ID，在 `expression` 中引用 |
| `field` | string | 字段路径，支持 `a.b` 和 `items[0].name` |
| `operator` | string | 比较操作符 |
| `value_type` | string | `value` 的解析类型 |
| `value` | string | 字符串形式的比较值 |

### expression

使用条件 ID 组合布尔表达式。

支持：

- `AND`
- `OR`
- `NOT`
- `()`

示例：

```text
c1 AND (c2 OR NOT c3)
```

## 操作符说明

| 操作符 | 说明 |
| --- | --- |
| `==` `!=` | 常规相等比较 |
| `>` `>=` `<` `<=` | 数值或可直接比较的值 |
| `in` `not_in` | 文档字段值是否属于配置数组 |
| `contains` `not_contains` | 字符串子串判断，或数组成员判断 |
| `exists` `not_exists` | 字段路径是否存在 |

## value_type 说明

支持以下类型：

- `string`
- `integer`
- `float`
- `boolean`
- `array`

说明：

- `value` 在配置中始终填写为字符串。
- `boolean` 仅接受 `true` 或 `false`。
- `array` 必须填写合法 JSON 数组字符串，例如 `["finance","weather"]`。
- `exists` / `not_exists` 下 `value` 不参与比较。

## 输入示例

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

## 输出格式

返回包含 `filtered_docs` 和 `unfiltered_docs` 的 JSON 结果，两者都是对象数组 JSON 字符串。

```json
{
  "filtered_docs": "[{\"doc_id\":\"doc_001\",\"category\":\"finance\",\"word_count\":1500,\"metadata\":{\"score\":0.92}},{\"doc_id\":\"doc_003\",\"category\":\"finance\",\"word_count\":800,\"metadata\":{\"score\":0.68}}]",
  "unfiltered_docs": "[{\"doc_id\":\"doc_002\",\"category\":\"weather\",\"word_count\":300}]"
}
```

## 能力边界

本算子当前不支持以下能力：

- 不支持 `object` 作为 `value_type`
- 不支持 `regex`、`starts_with`、`ends_with` 等扩展操作符
- 不支持在 `expression` 中直接书写字段比较，只能引用 `condition_id`