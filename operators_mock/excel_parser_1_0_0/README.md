## 1. 基本信息

算子名称：Excel 解析算子

算子编号：excel_parser

## 2. 功能概述

将 Excel 文件（.xlsx）解析为统一内容块结构，使用 openpyxl 读取 Sheet 和单元格内容，适用于 AI 阅读、报表数据分析等场景。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | 文件内容，支持 Base64 编码、可下载 URL、对象存储路径或本地文件路径 |
| `input_format` | string | 是 | `base64` | base64 / url / storage / local_path | 输入格式 |
| `file_name` | string | 否 | `""` | - | 原始文件名，用于类型识别与日志记录 |
| `storage_service` | object | 条件 | - | - | `input_format=storage` 时必填 |
| `sheet_selection` | string | 否 | `all` | - | `all` 或逗号分隔的 Sheet 名称 |
| `has_header` | boolean | 否 | `true` | - | 是否将首行作为表头 |
| `max_rows_per_sheet` | integer | 否 | `10000` | >=0 | 每个 Sheet 最大读取行数，0 表示不限制 |

`storage_service` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS，默认 false |

输入参数示例：

```json
{
  "file_data": "UEsDBBQAAAAIAGRhZ1kAAAAAAAAAAA...",
  "input_format": "base64",
  "file_name": "财务报表.xlsx",
  "sheet_selection": "all",
  "has_header": true,
  "max_rows_per_sheet": 10000
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `parse_info` | object | 解析信息 |
| `blocks` | array | 内容块列表 |
| `views` | object | 视图对象 |
| `ocr_pages` | array | OCR 页面信息（固定为空数组） |

`parse_info` 结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `file_type` | string | 固定为 `excel` |
| `parser_name` | string | 固定为 `openpyxl` |
| `has_ocr` | boolean | 固定为 `false` |
| `page_count` | integer | 固定为 `0` |

`blocks` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `block_id` | string | 内容块唯一标识（UUID） |
| `block_type` | string | 固定为 `sheet_table` |
| `text` | string | Markdown 格式表格 |
| `order_no` | integer | 顺序号，从 1 开始 |
| `path_text` | string | Sheet 名称 |
| `page_no` | integer | 固定为 `0` |
| `sheet_name` | string | Sheet 名称 |

`views` 结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `plain_text` | string | 全文纯文本，各块按顺序拼接 |
| `reading_markdown` | string | 面向阅读和总结的 Markdown 文本 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "excel",
      "parser_name": "openpyxl",
      "has_ocr": false,
      "page_count": 0
    },
    "blocks": [
      {
        "block_id": "a1b2c3d4-...",
        "block_type": "sheet_table",
        "text": "| 序号 | 指标名称 | 2024Q1 | 2024Q2 |\n| --- | --- | --- | --- |\n| 1 | 营业收入(亿元) | 120.5 | 135.2 |",
        "order_no": 1,
        "path_text": "Sheet1",
        "page_no": 0,
        "sheet_name": "Sheet1"
      }
    ],
    "views": {
      "plain_text": "序号\t指标名称\t2024Q1\t2024Q2\n1\t营业收入(亿元)\t120.5\t135.2",
      "reading_markdown": "## Sheet1\n\n| 序号 | 指标名称 | 2024Q1 | 2024Q2 |\n| --- | --- | --- | --- |\n| 1 | 营业收入(亿元) | 120.5 | 135.2 |"
    },
    "ocr_pages": []
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from excel_parser_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "file_data": "UEsDBBQAAAAIAGRhZ1kAAAA...",
        "input_format": "base64",
        "file_name": "财务报表.xlsx",
        "sheet_selection": "all",
        "has_header": True,
        "max_rows_per_sheet": 10000
    }

    out = run(demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── main.py
├── storage_service.py
├── operator.yml
└── response.py
```
**公共服务说明**：

本算子不适用 `llm_service` 等公共服务字段。
本算子使用 openpyxl 库进行 Excel 文件解析，无需调用外部 LLM 服务。

**核心能力**：

1. **多 Sheet 处理**：支持读取全部 Sheet 或指定名称的 Sheet
2. **表头识别**：支持将首行作为表头，生成带列名的结构化数据
3. **行数控制**：支持按 Sheet 限制最大读取行数
4. **统一输出**：输出统一的 parse_info、blocks、views、ocr_pages 结构

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ParamValidationError` | 400 | 参数校验失败，如缺少必填项、参数类型错误、参数值非法 |
| `StorageServiceError` | 501 | 存储服务错误，如文件获取失败 |
| `ExcelParserError` | 502 | Excel 解析失败 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |
| 501 | 文件下载失败 | 存储服务或 URL 下载失败 |
| 502 | Excel 解析失败 | 文档解析过程发生异常 |

**处理逻辑说明**：

1. 根据 `input_format` 获取文件内容（Base64 解码、URL 下载、存储读取、本地文件读取）
2. 根据 `sheet_selection` 确定要读取的 Sheet（`all` 或指定名称列表）
3. 使用 openpyxl 读取每个 Sheet 的单元格内容
4. 若 `has_header=true`，将首行作为表头，其余行作为数据
5. 将每个 Sheet 转换为一个 `sheet_table` 类型的内容块，表格格式为 Markdown
6. 生成 `plain_text` 和 `reading_markdown` 视图
7. 固定返回空的 `ocr_pages` 数组（Excel 不涉及 OCR）

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| openpyxl | .xlsx 文件解析，纯 Python 实现 |

注：仅支持 .xlsx 格式（Office Open XML）。
