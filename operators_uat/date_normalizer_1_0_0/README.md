## 1. 基本信息

算子名称：日期格式化算子

算子编号：date_normalizer

## 2. 功能概述

对逗号分隔的 `YYYYMMDD` 日期串进行标准化处理。过滤非法日期（非 8 位纯数字、月份越界等），并将超出月末天数的日期自动修正到当月最后一天。当输入为空或全部非法时，按 `fallback_mode` 策略输出兜底日期。

兜底策略（`fallback_mode`）：
- `last_month_end`：动态取上月末日期（默认）。
- `fixed_date`：使用 `fallback_date` 指定的固定日期作为兜底。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `dates` | string | 是 | 无 | - | 逗号分隔的 YYYYMMDD 日期串，如 "20241231,20240930" |
| `fallback_mode` | string | 否 | `last_month_end` | `last_month_end` / `fixed_date` | 兜底策略枚举 |
| `fallback_date` | string | 否 | 无 | - | 固定兜底日期，格式 YYYYMMDD，仅 `fallback_mode=fixed_date` 时生效 |

输入参数示例：

```json
{
  "dates": "20240231,20241130",
  "fallback_mode": "last_month_end"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `normalized` | string | 标准化后的逗号分隔日期串 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "normalized": "20240229,20241130"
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
        "dates": "20240231,20241130",
        "fallback_mode": "last_month_end"
    }

    out = znwd_operators.run("date_normalizer", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
date_normalizer
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

### 5.1 兜底场景使用建议

不同的业务索引场景对兜底日期的要求不同，建议参考下表进行配置：

| 场景 | fallback_mode | fallback_date |
| --- | --- | --- |
| jg_index | `fixed_date` | 业务指定日期，如 `20241231` |
| tj_ty_index | `fixed_date` | 业务指定日期，如 `20241231` |
| ncma_index | `last_month_end` | 不需要 |
| cwfx_index | `last_month_end` | 不需要 |
| cwfxkq_index | `last_month_end` | 不需要 |

### 5.2 处理逻辑与异常说明

1. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`（业务处理失败）。
2. **参数校验**：`fallback_mode` 传入非法枚举值时，返回 `code=400`（参数校验失败）。
3. **非法过滤机制**：非法日期（格式错误、月份越界等）会被直接剔除，不做替换，并保持输入中各有效日期的相对顺序。
4. **兜底退化机制**：当设置 `fallback_mode=fixed_date`，但传入的 `fallback_date` 本身也是非法格式时，兜底逻辑将自动退化为 `last_month_end`（动态取上月末）。