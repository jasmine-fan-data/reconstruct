# word_parser_1_0_0 — Word 解析算子

## 功能说明

将 `.docx`（OOXML）文档解析为第五阶段统一的 **`parse_info` / `blocks` / `views` / `ocr_pages`** 结构，主解析器为 **python-docx**。适用于 AI 阅读、文档问答前置解析。

**能力概要**

1. **结构化内容**：标题（`heading`）、正文段落（`paragraph`）、列表项（`list_item`）、表格（`table`）。
2. **章节路径**：通过标题层级自动维护 `path_text`（如 `第1章 总则 > 1.1 适用范围`）。
3. **阅读视图**：始终生成 `plain_text` 与 `reading_markdown`。
4. **页眉页脚**：`include_headers_footers=true` 时将页眉页脚文本纳入内容块。
5. **输入支持**：`base64`、`url`、`storage`（MinIO）、`local_path`。

## 目录结构

```text
word_parser_1_0_0/
├── main.py            # run()、_validate()
├── core.py            # python-docx 解析核心逻辑
├── storage_service.py # Base64 / URL / MinIO / 本地文件下载
├── response.py        # ResMsg、响应码、自定义异常
├── log.py
├── operator.yml       # 算子描述（operators_spec_v5）
└── README.md
```

## 输入参数

| 参数名 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `file_data` | string | 是 | - | 文件内容，支持 Base64、可下载 URL、对象存储对象键或本地文件路径 |
| `input_format` | string | 是 | - | `base64`、`url`、`storage`、`local_path` |
| `file_name` | string | 否 | `""` | 原始文件名，建议带 `.docx`，用于类型识别与日志 |
| `storage_service` | object | 条件 | - | `input_format=storage` 时必填，见下表 |
| `include_headers_footers` | boolean | 否 | `false` | 是否将页眉页脚内容纳入内容块 |

### storage_service 字段

| 字段名 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS，默认 `false` |

## 输入示例

```json
{
  "file_data": "<Base64 或 URL 或 对象键 或 本地路径>",
  "input_format": "base64",
  "file_name": "sample.docx",
  "include_headers_footers": false
}
```

## 输出说明

统一返回结构：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {},
    "blocks": [],
    "views": {},
    "ocr_pages": []
  }
}
```

### parse_info 字段

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `file_type` | string | 固定为 `word` |
| `parser_name` | string | 固定为 `python_docx` |
| `has_ocr` | boolean | 固定为 `false`（Word 不涉及 OCR） |
| `page_count` | integer | 固定为 `0`（Word 无固定分页概念） |

### blocks 字段

`blocks` 为 `Array<Object>`，每项为一个内容块：

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `block_id` | string | 内容块唯一标识（UUID） |
| `block_type` | string | `heading`、`paragraph`、`list_item`、`table` |
| `text` | string | 块的主要可读内容；表格块为 Markdown 格式 |
| `order_no` | integer | 在文档中的顺序号（从 1 开始） |
| `path_text` | string | 所处章节路径，如 `第1章 总则 > 1.1 适用范围` |
| `page_no` | integer | 固定为 `0`（Word 无固定分页） |
| `sheet_name` | string | 固定为 `""`（非 Excel） |

### views 字段

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `plain_text` | string | 全文纯文本，各块按顺序拼接 |
| `reading_markdown` | string | 面向阅读和总结的 Markdown 文本 |

### ocr_pages 字段

固定返回空数组 `[]`，Word 解析不涉及 OCR。

## 输出示例（节选）

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "word",
      "parser_name": "python_docx",
      "has_ocr": false,
      "page_count": 0
    },
    "blocks": [
      {
        "block_id": "550e8400-e29b-41d4-a716-446655440000",
        "block_type": "heading",
        "text": "第1章 总则",
        "order_no": 1,
        "path_text": "第1章 总则",
        "page_no": 0,
        "sheet_name": ""
      },
      {
        "block_id": "550e8400-e29b-41d4-a716-446655440001",
        "block_type": "paragraph",
        "text": "本制度用于规范知识点加工流程。",
        "order_no": 2,
        "path_text": "第1章 总则",
        "page_no": 0,
        "sheet_name": ""
      }
    ],
    "views": {
      "plain_text": "第1章 总则\n本制度用于规范知识点加工流程。",
      "reading_markdown": "# 第1章 总则\n本制度用于规范知识点加工流程。\n"
    },
    "ocr_pages": []
  }
}
```

## 依赖

- `python-docx`
- 项目依赖见根目录 `pyproject.toml`

## 校验与测试

```bash
uv run python scripts/check_operators_spec.py
uv run ruff check operators_mock/word_parser_1_0_0
uv run pytest operators_test/word_parser_1_0_0 -v
```
