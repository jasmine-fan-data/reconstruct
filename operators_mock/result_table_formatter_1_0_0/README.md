## 1. 基本信息

算子名称：结果表格格式化算子

算子编号：result_table_formatter

## 2. 功能概述

将指标查询结果转换为表格格式，支持 Markdown 和 HTML 两种输出格式。每个场景的查询结果独立生成一个表格，并自动添加场景中文描述。同时生成原始文本输出（raw_output），可直接传递给下游算子（如 answer_aggregator）用于 LLM 生成自然语言回答。系统会自动将英文字段名转换为中文，处理日期格式、百分比格式化、金额换算等数据格式转换。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `query_result` | array | 是 | 无 | - | 指标查询结果列表，来自上游查询算子 |
| `output_format` | string | 是 | markdown | markdown / html | 表格输出格式 |

**query_result 数组元素结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `request_type` | string | 接口类型（mdi / ggxx） |
| `scene` | string | 场景标识（见下方场景说明） |
| `data` | string | 标准化后的数据（JSON 字符串格式） |

**场景标识说明：**

| scene 值 | 场景名称 |
|----------|----------|
| `ncma_index` | 内部经营指标口径，来源于管理会计系统 |
| `cwfx_index` | 上市公司标准值口径，来源于财务分析组件 |
| `cwfxkq_index` | 行内客户标准值口径，来源于财务分析组件 |
| `jg_index` | 监管指标口径，来源于金融监管统计报送系统 |
| `tj_ty_index` | 同业指标口径，来源于金融监管统计报送系统 |

**输入示例（Markdown格式）：**

```json
{
  "query_result": [
    {
      "request_type": "mdi",
      "scene": "cwfx_index",
      "data": "[{\"idx_name\":\"资产收益率\",\"idy_name\":\"零售业\",\"COCAZ00010013BA1001M\":12.5,\"idx_dt\":\"2023-12-31\",\"RANK\":1}]"
    },
    {
      "request_type": "mdi",
      "scene": "ncma_index",
      "data": "[{\"kpi_id\":\"营业收入\",\"org_name\":\"上海分行\",\"kpi_value\":1000000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1}]"
    }
  ],
  "output_format": "markdown"
}
```

**输入示例（HTML格式）：**

```json
{
  "query_result": [
    {
      "request_type": "mdi",
      "scene": "jg_index",
      "data": "[{\"BRANCH\":\"浦发银行\",\"DATE_DT\":\"2023-12-31\",\"kpi_id\":\"资本充足率\",\"kpi_value\":0.00158}]"
    }
  ],
  "output_format": "html"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `formatted_output` | object | 结构化的表格输出 |
| `raw_output` | string | 各场景原始文本拼接，可直接用于 LLM 生成回答 |

**formatted_output 结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `tables` | array | 各场景表格内容列表 |
| `format` | string | 实际使用的输出格式（markdown / html） |

**tables 数组元素结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `scene` | string | 场景标识 |
| `scene_name` | string | 场景的中文描述 |
| `content` | string | Markdown 或 HTML 格式的表格字符串 |

**输出示例（Markdown格式）：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "formatted_output": {
      "tables": [
        {
          "scene": "cwfx_index",
          "scene_name": "上市公司标准值口径，来源于财务分析组件",
          "content": "| 指标名 | 行业名 | 指标值 | 数据日期 | 排名 |\n| --- | --- | --- | --- | --- |\n| 资产收益率 | 零售业 | 12.5 | 2023-12-31 | 1 |"
        },
        {
          "scene": "ncma_index",
          "scene_name": "内部经营指标口径，来源于管理会计系统",
          "content": "| 指标名 | 机构名 | 指标值 | 数据日期 | 排名 |\n| --- | --- | --- | --- | --- |\n| 营业收入 | 上海分行 | 1000000.0 | 2023-12-31 | 1 |"
        }
      ],
      "format": "markdown"
    },
    "raw_output": "**上市公司标准值口径，来源于财务分析组件**\n\n   指标名 行业名  指标值       数据日期  排名\n 资产收益率 零售业  12.5 2023-12-31   1\n\n**内部经营指标口径，来源于管理会计系统**\n\n   指标名    机构名      指标值       数据日期  排名\n 营业收入 上海分行 1000000.0 2023-12-31   1"
  }
}
```

**输出示例（HTML格式）：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "formatted_output": {
      "tables": [
        {
          "scene": "jg_index",
          "scene_name": "监管指标口径，来源于金融监管统计报送系统",
          "content": "<table border=\"1\" cellpadding=\"5\" cellspacing=\"0\">\n  <thead>\n    <tr>\n      <th>分行</th>\n      <th>统计日期</th>\n      <th>指标名</th>\n      <th>指标值</th>\n    </tr>\n  </thead>\n  <tbody>\n    <tr>\n      <td>浦发银行</td>\n      <td>2023-12-31</td>\n      <td>资本充足率</td>\n      <td>15.80</td>\n    </tr>\n  </tbody>\n</table>"
        }
      ],
      "format": "html"
    },
    "raw_output": "**监管指标口径，来源于金融监管统计报送系统**\n\n    分行       统计日期    指标名    指标值\n 浦发银行 2023-12-31 资本充足率 15.80"
  }
}
```

## 4. 使用示例

```python
# -*- coding: utf-8 -*-

import json


if __name__ == "__main__":
    # 机构场景输入示例
    demo_input = {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "ncma_index",
                "data": "[{\"kpi_id\":\"营业收入\",\"org_name\":\"上海分行\",\"kpi_value\":1000000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1}]"
            },
            {
                "request_type": "mdi",
                "scene": "cwfx_index",
                "data": "[{\"idx_name\":\"资产收益率\",\"idy_name\":\"零售业\",\"COCAZ00010013BA1001M\":12.5,\"idx_dt\":\"2023-12-31\",\"RANK\":1}]"
            }
        ],
        "output_format": "markdown"
    }

    # 调用算子
    # out = znwd_operators.run("result_table_formatter_1_0_0", demo_input)
    # print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**

```
.
├── README.md                      # 使用文档
├── core.py                        # 核心逻辑（字段映射/表格转换/数据格式化）
├── main.py                        # 算子入口（参数校验/错误捕获）
├── operator.yml                   # 算子描述文件
├── log.py                         # 日志配置
└── response.py                    # 标准响应封装
```

**核心文件说明：**

| 文件 | 用途 | 关键功能 |
|------|------|----------|
| `core.py` | 核心逻辑实现 | 字段中文映射、Markdown/HTML表格转换、日期/百分比/金额格式化 |
| `main.py` | 算子入口 | 参数校验、调用核心逻辑、异常处理、标准响应封装 |
| `operator.yml` | 算子描述 | 定义输入输出参数结构、数据类型、枚举值 |
| `response.py` | 响应封装 | 定义标准状态码和响应结构 |
| `log.py` | 日志配置 | 统一日志格式输出 |

**字段映射说明：**

| 场景 | 英文字段 | 中文字段 | 特殊处理 |
|------|----------|----------|----------|
| cwfx_index | idx_name/kpi_name | 指标名 | - |
| cwfx_index | COCAZ00010013BA1001M | 指标值 | - |
| cwfxkq_index | index_name/kpi_name | 指标名 | - |
| cwfxkq_index | COCAZ00010856BA1001D | 指标值 | - |
| cwfxkq_index | cust_scale_name | 客群规模 | 空值显示为 `/` |
| jg_index | kpi_value | 指标值 | 金额自动 ×10000 并格式化 |
| jg_index | BRANCH/branch | 分行 | - |
| tj_ty_index | ORG/org_name | 机构名称 | - |
| ncma_index | increase/rate_increase | 指标增幅/增长率 | 自动转换为百分比格式 |
| 通用 | DATE_DT/DATA_DT/statis_dt | 统计日期/数据日期 | 自动截取前10位 |
| 通用 | RANK/rank | 排名 | - |

**处理逻辑：**

1. 参数校验：验证 query_result 为数组类型，output_format 为 markdown 或 html
2. 数据解析：将每个场景的 data 字段（JSON 字符串）解析为 Python 对象
3. 字段映射：
   - 根据场景标识获取对应的字段映射配置
   - 自动跳过忽略字段（如 idx_cd、idy_cd）
   - 将英文字段名转换为中文字段名
4. 数据格式化：
   - 日期字段：截取前 10 位
   - 增长率字段：转换为百分比格式（如 0.158 → 15.80%）
   - 监管指标金额：乘以 10000 并格式化为千分位
   - 空客群规模：显示为 `/`
5. 表格生成：
   - 根据 output_format 生成 Markdown 或 HTML 表格
   - 同时生成原始文本格式用于 LLM 消费
6. 结果聚合：将所有场景的表格和原始文本聚合为最终输出

**异常处理规范：**

- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**标准状态码：**

| 状态码 | 说明 | 使用场景 |
|--------|------|----------|
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 算子执行过程中发生异常或业务逻辑处理失败 |

**使用场景：**

1. 指标报表展示：将指标查询结果转换为 Markdown 或 HTML 表格，便于前端渲染或文档生成
2. LLM 增强问答：通过 raw_output 提供结构化上下文，帮助 LLM 生成准确的自然语言回答
3. 多场景数据聚合：同时处理多个指标查询场景（内部经营指标、监管指标、同业指标等），统一输出格式
4. 数据格式标准化：统一处理日期格式、百分比、金额单位等，确保数据展示一致性
