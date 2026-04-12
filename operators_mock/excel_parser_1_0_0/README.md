# excel_parser_1_0_0 -- Excel 解析算子

## 功能说明

将 Excel 文件（.xlsx）解析为统一内容块结构，使用 openpyxl 读取 Sheet 和单元格内容，适用于 AI 阅读、报表数据分析等场景。

**核心能力：**

1. **多 Sheet 处理**：支持读取全部 Sheet 或指定名称的 Sheet
2. **表头识别**：支持将首行作为表头，生成带列名的结构化数据
3. **行数控制**：支持按 Sheet 限制最大读取行数
4. **统一输出**：输出统一的 parse_info、blocks、views、ocr_pages 结构

## 目录结构

```text
excel_parser_1_0_0/
├── main.py             # 算子入口，参数校验与异常处理
├── core.py             # Excel 解析核心逻辑
├── storage_service.py  # 文件获取（Base64/URL/存储/本地路径）
├── response.py         # 响应结构与错误码
├── log.py              # 日志配置
├── operator.yml        # 算子定义文件
└── README.md
```

## 输入参数

| 参数名 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `file_data` | string | 是 | - | 文件内容，支持 Base64 编码、可下载 URL、对象存储路径或本地文件路径 |
| `input_format` | string | 是 | - | `base64`、`url`、`storage`、`local_path` |
| `file_name` | string | 否 | `""` | 原始文件名，用于类型识别与日志记录 |
| `storage_service` | object | 条件 | - | 对象存储连接配置，`input_format=storage` 时必填 |
| `sheet_selection` | string | 否 | `all` | `all` 或逗号分隔的 Sheet 名称 |
| `has_header` | boolean | 否 | `true` | 是否将首行作为表头 |
| `max_rows_per_sheet` | integer | 否 | `10000` | 每个 Sheet 最大读取行数，`0` 表示不限制 |

### storage_service 子结构

| 子参数名 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS，默认 false |

## 输出参数

输出统一的 `data` 结构，包含 `parse_info`、`blocks`、`views`、`ocr_pages`。

### parse_info

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `file_type` | string | 固定为 `excel` |
| `parser_name` | string | 固定为 `openpyxl` |
| `has_ocr` | boolean | 固定为 `false` |
| `page_count` | integer | 固定为 `0` |

### blocks

每项为 `sheet_table` 类型的内容块：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `block_id` | string | 内容块唯一标识（UUID） |
| `block_type` | string | 固定为 `sheet_table` |
| `text` | string | Markdown 格式表格 |
| `order_no` | integer | 顺序号，从 1 开始 |
| `path_text` | string | Sheet 名称 |
| `page_no` | integer | 固定为 `0` |
| `sheet_name` | string | Sheet 名称 |

### views

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `plain_text` | string | 全文纯文本，各块按顺序拼接 |
| `reading_markdown` | string | 面向阅读和总结的 Markdown 文本 |

### ocr_pages

固定为空数组 `[]`，Excel 解析不涉及 OCR。

## 输入示例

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

## 输出示例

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
        "text": "| 序号 | 指标名称 | 2024Q1 | 2024Q2 |\n| --- | --- | --- | --- |\n| 1 | 营业收入(亿元) | 120.5 | 135.2 |\n| 2 | 净利润(亿元) | 25.3 | 28.7 |",
        "order_no": 1,
        "path_text": "Sheet1",
        "page_no": 0,
        "sheet_name": "Sheet1"
      }
    ],
    "views": {
      "plain_text": "序号\t指标名称\t2024Q1\t2024Q2\n1\t营业收入(亿元)\t120.5\t135.2\n2\t净利润(亿元)\t25.3\t28.7",
      "reading_markdown": "## Sheet1\n\n| 序号 | 指标名称 | 2024Q1 | 2024Q2 |\n| --- | --- | --- | --- |\n| 1 | 营业收入(亿元) | 120.5 | 135.2 |\n| 2 | 净利润(亿元) | 25.3 | 28.7 |"
    },
    "ocr_pages": []
  }
}
```

## 依赖说明

| 库名 | 用途 | 说明 |
| --- | --- | --- |
| openpyxl | .xlsx 文件解析 | 纯 Python 实现，直接读取 Sheet 和单元格内容 |

注：仅支持 .xlsx 格式（Office Open XML）。

## 本地运行

```bash
uv run python operators_mock/excel_parser_1_0_0/main.py
```
