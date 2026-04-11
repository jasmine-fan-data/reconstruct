# pdf_parser_1_0_0

## 功能说明

将 PDF 文档解析为第五阶段统一结构：

- `parse_info`
- `blocks`
- `views`
- `ocr_pages`

底层采用 `PyMuPDF + pdfplumber + 内部 VL` 的混合方案：

- `PyMuPDF` 负责原生文本提取、页面渲染和基础版面信息
- `pdfplumber` 负责表格识别
- 内部视觉模型负责扫描页或低文本覆盖页的 OCR 补充

第一版重点满足 AI 阅读、文档总结和文档问答场景，不追求复杂版面的极致还原。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `file_data` | string | 是 | - | 文件内容，支持 Base64、URL、对象存储路径或本地文件路径 |
| `input_format` | string | 是 | `base64` | `base64`、`url`、`storage`、`local_path` |
| `file_name` | string | 否 | `""` | 原始文件名，用于日志和类型识别 |
| `storage_service` | object | 条件 | - | `input_format=storage` 时必填 |
| `ocr_mode` | string | 否 | `auto` | `off`、`auto`、`force` |
| `llm_service` | object | 条件 | - | `ocr_mode` 不为 `off` 时必填 |
| `page_range` | string | 否 | `all` | 页码范围，如 `1-5`、`1,3,5-8` |
| `render_dpi` | integer | 否 | `200` | 页面渲染 DPI |
| `vl_max_pages` | integer | 否 | `0` | 最多允许调用视觉模型的页数，`0` 表示不限制 |

### `storage_service`

| 字段名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS |

### `llm_service`

| 字段名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | 模型服务地址 |
| `api_key` | string | 是 | 模型服务密钥 |
| `model_name` | string | 是 | 视觉模型名称 |

## 输出结构

### `parse_info`

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `file_type` | string | 固定为 `pdf` |
| `parser_name` | string | 固定为 `pymupdf_pdfplumber` |
| `has_ocr` | boolean | 本次解析是否实际调用了 OCR |
| `page_count` | integer | PDF 总页数 |

### `blocks`

`blocks` 为统一内容块列表，每一项包含：

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `block_id` | string | 内容块唯一标识 |
| `block_type` | string | `heading`、`paragraph`、`list_item`、`table`、`ocr_text` |
| `text` | string | 该块的主要可读内容 |
| `order_no` | integer | 在整份文档中的顺序号 |
| `path_text` | string | 当前章节路径，缺失时回落为页级上下文 |
| `page_no` | integer | 所在页码 |
| `sheet_name` | string | PDF 固定为空字符串 |

### `views`

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `plain_text` | string | 全文纯文本 |
| `reading_markdown` | string | 面向阅读和总结的 Markdown 文本 |

### `ocr_pages`

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `page_no` | integer | 实际调用 OCR 的页码 |
| `reason` | string | 触发 OCR 的原因，如 `scan_page`、`low_text_coverage`、`force` |

## 处理逻辑

1. 根据 `input_format` 获取 PDF 文件内容。
2. 解析 `page_range`，确定目标页。
3. 使用 `PyMuPDF` 提取原生文本，并按行恢复阅读顺序。
4. 使用 `pdfplumber` 提取表格。
5. 按表格区域对文本块去重，避免表格内文字重复输出。
6. 按 `ocr_mode` 判断是否对页面调用视觉模型。
7. 统一整理为 `blocks`、`views` 和 `ocr_pages`。

## OCR 行为

### `off`

只使用原生文本和表格解析，不调用视觉模型。

### `auto`

满足以下情况之一时调用 OCR：

- 页面没有可用原生文本
- 原生文本极少
- 页面像扫描页，文本覆盖明显偏低

### `force`

对目标页全部调用 OCR。

`vl_max_pages` 可限制最多调用多少页 OCR，超过上限的页不会继续调用视觉模型。

## 输入示例

```json
{
  "file_data": "JVBERi0xLjQKJ...",
  "input_format": "base64",
  "file_name": "example.pdf",
  "ocr_mode": "auto",
  "llm_service": {
    "base_url": "https://example.com/v1/chat/completions",
    "api_key": "sk-demo",
    "model_name": "Qwen-VL"
  },
  "page_range": "1-5",
  "render_dpi": 200,
  "vl_max_pages": 2
}
```

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "pdf",
      "parser_name": "pymupdf_pdfplumber",
      "has_ocr": true,
      "page_count": 12
    },
    "blocks": [
      {
        "block_id": "block_0001",
        "block_type": "heading",
        "text": "第一章 总则",
        "order_no": 1,
        "path_text": "第一章 总则",
        "page_no": 1,
        "sheet_name": ""
      },
      {
        "block_id": "block_0002",
        "block_type": "paragraph",
        "text": "本制度适用于信用卡业务的日常管理。",
        "order_no": 2,
        "path_text": "第一章 总则",
        "page_no": 1,
        "sheet_name": ""
      },
      {
        "block_id": "block_0003",
        "block_type": "table",
        "text": "| 序号 | 材料名称 |\n| --- | --- |\n| 1 | 身份证复印件 |",
        "order_no": 3,
        "path_text": "第一章 总则",
        "page_no": 2,
        "sheet_name": ""
      },
      {
        "block_id": "block_0004",
        "block_type": "ocr_text",
        "text": "扫描页补充识别内容",
        "order_no": 4,
        "path_text": "第一章 总则",
        "page_no": 3,
        "sheet_name": ""
      }
    ],
    "views": {
      "plain_text": "第一章 总则\n\n本制度适用于信用卡业务的日常管理。",
      "reading_markdown": "# 第一章 总则\n\n本制度适用于信用卡业务的日常管理。"
    },
    "ocr_pages": [
      {
        "page_no": 3,
        "reason": "scan_page"
      }
    ]
  }
}
```

## 依赖

| 库名 | 说明 |
| --- | --- |
| `PyMuPDF` | 原生文本提取、页面渲染 |
| `pdfplumber` | 表格识别 |
| `Pillow` | 图片渲染支持 |
| `requests` | 调用视觉模型服务 |

## 目录

```text
pdf_parser_1_0_0/
├── main.py
├── core.py
├── parser.py
├── response.py
├── storage_service.py
├── operator.yml
└── README.md
```
