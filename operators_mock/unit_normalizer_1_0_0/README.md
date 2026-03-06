# unit_normalizer_1_0_0 — 度量单位标准化算子

## 功能说明

将原始指标数值根据 KPI 的度量类型（`meter_type`）和用户指定的展示粒度（`meter`）格式化为带单位的可读字符串，如 `1,234.56万元`、`85.30%`、`1,200.00户`。

对应原系统中 `utils/std.py` 的 `format_currency()` 函数。

### 支持的 meter_type（KPI 原生类型）

| meter_type | 说明 | 示例输出 |
|------------|------|---------|
| `元` | 货币金额类 KPI，支持自动缩放或指定单位 | `1,234.56万元` |
| `户数` | 客户户数类 KPI，输出追加"户"后缀 | `1,200.00户` |
| `百分比` | 比率类 KPI，原始值 ≤1 时自动乘以 100 | `85.30%` |
| `无` | 无单位纯数值 | `1,234.57` |

### 支持的 meter（展示粒度）

`无`（自动缩放）/ `十元` / `百元` / `千元` / `万元` / `十万元` / `百万元` / `千万元` / `亿元` / `十亿元` / `百亿元` / `千亿元` / `万亿元`

`meter=无` 时，算子自动选择最合适的数量级单位（从万亿元到十元依次匹配绝对值 ≥ 对应倍数的情况）。

## 目录结构

```
unit_normalizer_1_0_0/
├── main.py         # 算子入口，提供 run() 函数
├── core.py         # format_unit() 核心逻辑
├── operator.yml    # 算子描述文件（输入输出参数定义）
├── response.py     # 响应结构定义
├── log.py          # 日志配置
└── README.md
```

## 快速开始

### 运行测试

```bash
uv run python operators_mock/unit_normalizer_1_0_0/main.py
```

## 算子输入输出

### 输入参数

```python
inputs = {
    "index_value": "123456789",   # 必填，原始数值字符串
    "meter": "无",                # 必填，展示粒度
    "meter_type": "元",           # 必填，KPI 原生度量类型
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `index_value` | string | 是 | 原始数值字符串，可含逗号分隔符，如 `"1,234,567.89"` |
| `meter` | string | 是 | 展示粒度枚举，`无` 时自动缩放，其余值见上方列表 |
| `meter_type` | string | 是 | KPI 原生度量类型，取值：`元` / `户数` / `百分比` / `无` |

### 输出结果

```python
{
    "code": 200,
    "msg": "请求成功",
    "data": {
        "normalized": "1,234.57亿元"   # 格式化后的值字符串
    }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 状态码（200 成功，400 参数错误，500 业务失败） |
| `msg` | string | 响应消息 |
| `data.normalized` | string | 格式化后的值字符串，含单位 |

## 使用示例

```python
from main import run

# 元类型 + 自动缩放
result = run({"index_value": "123456789", "meter": "无", "meter_type": "元"})
# {"code": 200, "data": {"normalized": "1,234.57万元"}}  # 实际单位取决于数量级

# 元类型 + 固定万元
result = run({"index_value": "12345678.9", "meter": "万元", "meter_type": "元"})
# {"code": 200, "data": {"normalized": "1,234.57万元"}}

# 百分比类型（原始值 ≤1）
result = run({"index_value": "0.853", "meter": "无", "meter_type": "百分比"})
# {"code": 200, "data": {"normalized": "85.30%"}}

# 百分比类型（原始值已是百分制）
result = run({"index_value": "85.3", "meter": "无", "meter_type": "百分比"})
# {"code": 200, "data": {"normalized": "85.30%"}}

# 户数类型
result = run({"index_value": "1200", "meter": "无", "meter_type": "户数"})
# {"code": 200, "data": {"normalized": "1,200.00户"}}

# 无单位纯数值
result = run({"index_value": "9876.54", "meter": "无", "meter_type": "无"})
# {"code": 200, "data": {"normalized": "9,876.54"}}
```

## 注意事项

- 所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`
- `meter` 传入非法值（非枚举且非"无"）时返回 `code=400`
- `meter_type` 传入非法值时返回 `code=400`
- `index_value` 为空时返回 `code=400`
- `index_value` 不可解析为数值时（如纯文字），由外层 `except` 捕获返回 `code=500`
- 百分比判断逻辑：原始值绝对值 ≤ 1 时视为小数形式（自动 × 100），否则视为已是百分制；若实际业务无此规律，建议调用方在传入前统一归一化
- `meter_type=元` 时，`meter=无` 的自动缩放从最大单位（万亿元）逐级向下匹配，取第一个绝对值 ≥ 该单位的级别
