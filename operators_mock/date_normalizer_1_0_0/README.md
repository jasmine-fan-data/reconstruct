# date_normalizer_1_0_0 — 日期标准化算子

## 功能说明

对逗号分隔的 `YYYYMMDD` 日期串进行标准化处理：

- 过滤非 8 位纯数字的非法日期
- 修正月份越界（如 13 月）的非法日期
- 自动将超出月末天数的日期修正到当月最后一天（如 `20240231` → `20240229`）
- 当输入为空或全部非法时，按 `fallback_mode` 策略输出兜底日期

对应原系统中各 `*_tools.py` 的 `statis_dt_stand()` 函数，统一了 jg/tj_ty 场景（固定兜底日期）与 ncma/cwfx/cwfxkq 场景（动态上月末）的差异。

## 目录结构

```
date_normalizer_1_0_0/
├── main.py         # 算子入口，提供 run() 函数
├── core.py         # normalize_dates() 核心逻辑
├── operator.yml    # 算子描述文件（输入输出参数定义）
├── response.py     # 响应结构定义
├── log.py          # 日志配置
└── README.md
```

## 快速开始

### 运行测试

```bash
uv run python operators_mock/date_normalizer_1_0_0/main.py
```

## 算子输入输出

### 输入参数

```python
inputs = {
    "dates": "20241231,20240930",   # 必填，逗号分隔的 YYYYMMDD 日期串
    "fallback_mode": "last_month_end",  # 可选，兜底策略，默认 last_month_end
    "fallback_date": "20241231",    # 可选，仅 fallback_mode=fixed_date 时生效
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `dates` | string | 是 | 逗号分隔的 YYYYMMDD 日期串，如 `"20241231,20240930"` |
| `fallback_mode` | string | 否 | 兜底策略。`last_month_end`（默认）：动态取上月末；`fixed_date`：使用 `fallback_date` 指定的固定日期 |
| `fallback_date` | string | 否 | 固定兜底日期，格式 YYYYMMDD，仅 `fallback_mode=fixed_date` 时生效 |

### 输出结果

```python
{
    "code": 200,
    "msg": "请求成功",
    "data": {
        "normalized": "20241231,20240930"   # 标准化后的日期串
    }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 状态码（200 成功，400 参数错误，500 业务失败） |
| `msg` | string | 响应消息 |
| `data.normalized` | string | 标准化后的逗号分隔日期串 |

## 使用示例

```python
from main import run

# 场景 1：jg / tj_ty 场景，使用固定兜底日期
result = run({
    "dates": "20241231,20240930",
    "fallback_mode": "fixed_date",
    "fallback_date": "20241231",
})
# {"code": 200, "msg": "请求成功", "data": {"normalized": "20241231,20240930"}}

# 场景 2：ncma / cwfx / cwfxkq 场景，使用动态上月末兜底
result = run({
    "dates": "",
    "fallback_mode": "last_month_end",
})
# {"code": 200, "msg": "请求成功", "data": {"normalized": "20250131"}}  # 上月末

# 场景 3：含越界日期自动修正
result = run({
    "dates": "20240231,20241130",
    "fallback_mode": "last_month_end",
})
# {"code": 200, "msg": "请求成功", "data": {"normalized": "20240229,20241130"}}
```

## 各场景使用方式

| 场景 | fallback_mode | fallback_date |
|------|---------------|---------------|
| jg_index | `fixed_date` | 业务指定日期，如 `20241231` |
| tj_ty_index | `fixed_date` | 业务指定日期，如 `20241231` |
| ncma_index | `last_month_end` | 不需要 |
| cwfx_index | `last_month_end` | 不需要 |
| cwfxkq_index | `last_month_end` | 不需要 |

## 注意事项

- `fallback_mode` 仅支持 `last_month_end` 和 `fixed_date`，传入其他值返回 `code=400`
- 当 `fallback_mode=fixed_date` 但 `fallback_date` 本身也非法时，兜底逻辑退化为动态上月末
- 输出的日期串保持输入中各日期的相对顺序，非法日期被剔除而非替换
