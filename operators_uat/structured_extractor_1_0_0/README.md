## 1. 基本信息

算子名称：结构化内容抽取算子 

算子编号：structured_extractor

## 2. 功能概述

使用 LLM 从非结构化内容（文本/文档）中按自定义 Schema 提取结构化字段。调用方通过 `schema` 自定义要提取的字段集合与类型，本算子按字段定义输出结构化结果。

支持模式：
- `strict`：严格提取，未找到返回 `null`，不猜测
- `infer`：允许合理推断，但仍需尽量依据内容证据

输出同时提供：
- `extracted_fields`：面向展示的字段列表（含 found 标记）
- `extracted_json`：面向下游算子的 JSON 字符串（key 为 `field_name`）

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `content` | string | 是 | 无 | - | 待提取的文本/文档内容（最大 12000 字符，超限返回参数错误） |
| `schema` | array | 是 | 无 | - | 字段定义列表（每项包含 field_name/field_type/field_desc/required） |
| `extraction_mode` | string | 否 | strict | strict / infer | 提取模式 |
| `custom_prompt` | string | 否 | "" | - | 自定义系统提示词，空则使用自动生成 |
| `llm_service` | object | 是 | 无 | - | LLM 服务连接信息 |

**schema 字段说明：**

| 字段名 | 类型 | 是否必填 | 说明 |
|--------|------|----------|------|
| `field_name` | string | 是 | 返回 JSON 的 key（必须唯一） |
| `field_type` | string | 是 | string / integer / float / boolean / array |
| `field_desc` | string | 否 | 提取说明（可写格式要求与示例） |
| `required` | boolean | 否 | 是否必填（未找到时标记 found=false） |

**输入示例：**
```json
{
  "content": "合同编号：A-2026-001。甲方：上海某某公司；乙方：北京某某公司。签署日期：2026-03-01。金额：123456.78 元。",
  "schema": [
    {"field_name": "contract_no", "field_type": "string", "field_desc": "合同编号", "required": true},
    {"field_name": "party_a", "field_type": "string", "field_desc": "甲方名称", "required": true},
    {"field_name": "party_b", "field_type": "string", "field_desc": "乙方名称", "required": true},
    {"field_name": "sign_date", "field_type": "string", "field_desc": "签署日期（YYYY-MM-DD）", "required": false},
    {"field_name": "amount", "field_type": "float", "field_desc": "合同金额", "required": false}
  ],
  "extraction_mode": "strict",
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "Qwen/Qwen3-14B"
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `extracted_fields` | array | 字段提取结果列表（每项含 field_name/value/found，value 为字符串化展示值） |
| `extracted_json` | string | 完整提取结果 JSON 字符串（key 为 field_name，value 为类型化后的值） |

**输出示例：**
```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "extracted_fields": [
      {"field_name": "contract_no", "value": "A-2026-001", "found": "true"},
      {"field_name": "party_a", "value": "上海某某公司", "found": "true"},
      {"field_name": "party_b", "value": "北京某某公司", "found": "true"},
      {"field_name": "sign_date", "value": "2026-03-01", "found": "true"},
      {"field_name": "amount", "value": "123456.78", "found": "true"}
    ],
    "extracted_json": "{\"contract_no\":\"A-2026-001\",\"party_a\":\"上海某某公司\",\"party_b\":\"北京某某公司\",\"sign_date\":\"2026-03-01\",\"amount\":123456.78}"
  }
}
```

## 4. 使用示例

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json


if __name__ == "__main__":
    demo_input = {
        "content": "合同编号：A-2026-001。甲方：上海某某公司；乙方：北京某某公司。签署日期：2026-03-01。金额：123456.78 元。",
        "schema": [
            {"field_name": "contract_no", "field_type": "string", "field_desc": "合同编号", "required": True},
            {"field_name": "party_a", "field_type": "string", "field_desc": "甲方名称", "required": True},
            {"field_name": "party_b", "field_type": "string", "field_desc": "乙方名称", "required": True},
            {"field_name": "sign_date", "field_type": "string", "field_desc": "签署日期", "required": False},
            {"field_name": "amount", "field_type": "float", "field_desc": "合同金额", "required": False}
        ],
        "extraction_mode": "strict",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen3-14B"
        }
    }

    out = znwd_operators.run("structured_extractor_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                # 核心逻辑（提示词构建、LLM调用、结果解析）
├── main.py                # 算子入口函数（参数校验、错误捕获）
├── operator.yml           # 算子描述文件
├── log.py                 # 日志配置
└── response.py            # 标准响应封装（错误类型定义）
```

**处理逻辑：**
1. 参数校验：验证 content、schema、llm_service 必填，校验 schema 字段定义
2. 构建提示词：根据 schema 和 extraction_mode 生成系统提示词
3. 调用 LLM：向配置的 LLM 服务发送请求，要求返回 JSON 格式结果
4. 解析响应：提取 JSON，按 schema 进行类型转换和验证
5. 输出结果：生成 extracted_fields（展示用）和 extracted_json（下游用）

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）或对应的自定义错误码
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**自定义错误码：**

| 错误码 | 说明 |
|--------|------|
| 501 | LLM 服务调用失败 |
| 502 | 提取结果解析失败 |

**标准状态码：**

| 状态码 | 说明 | 使用场景 |
|--------|------|----------|
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 算子执行过程中发生异常或业务逻辑处理失败 |

**使用场景：**
1. 合同信息抽取：从合同文本中提取编号、甲方、乙方、金额等字段
2. 文档元数据提取：从文档内容中提取标题、作者、日期等信息
3. 表单数据提取：从非结构化文本中提取结构化表单数据