## 1. 基本信息

算子名称：Word 解析算子

算子编号：word_parser

## 2. 功能概述

将 .docx（OOXML）文档解析为第五阶段统一的 parse_info / blocks / views / ocr_pages 结构，主解析器为 python-docx。适用于 AI 阅读、文档问答前置解析。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | 文件内容，支持 Base64、可下载 URL、对象存储对象键或本地文件路径 |
| `input_format` | string | 是 | `base64` | base64 / url / storage / local_path | 输入格式 |
| `file_name` | string | 否 | `""` | - | 原始文件名，建议带 `.docx`，用于类型识别与日志 |
| `storage_service` | object | 条件 | - | - | `input_format=storage` 时必填 |
| `include_headers_footers` | boolean | 否 | `false` | - | 是否将页眉页脚内容纳入内容块 |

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
  "file_data": "UEsDBBQAAAAIAGRhZ1kAAAA...",
  "input_format": "base64",
  "file_name": "sample.docx",
  "include_headers_footers": false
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
| `file_type` | string | 固定为 `word` |
| `parser_name` | string | 固定为 `python_docx` |
| `has_ocr` | boolean | 固定为 `false`（Word 不涉及 OCR） |
| `page_count` | integer | 固定为 `0`（Word 无固定分页概念） |

`blocks` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `block_id` | string | 内容块唯一标识（UUID） |
| `block_type` | string | `heading` / `paragraph` / `list_item` / `table` |
| `text` | string | 块的主要可读内容；表格块为 Markdown 格式 |
| `order_no` | integer | 在文档中的顺序号（从 1 开始） |
| `path_text` | string | 所处章节路径，如 `第1章 总则 > 1.1 适用范围` |
| `page_no` | integer | 固定为 `0`（Word 无固定分页） |
| `sheet_name` | string | 固定为 `""`（非 Excel） |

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
      "reading_markdown": "# 第1章 总则\n本制度用于规范知识点加工流程。"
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
from word_parser_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "file_data": "UEsDBBQAAAAIAGRhZ1kAAAA...",
        "input_format": "base64",
        "file_name": "sample.docx",
        "include_headers_footers": False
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
本算子使用 python-docx 库进行 Word 文档解析，无需调用外部 LLM 服务。

**能力概要**：

1. **结构化内容**：标题（`heading`）、正文段落（`paragraph`）、列表项（`list_item`）、表格（`table`）
2. **章节路径**：通过标题层级自动维护 `path_text`（如 `第1章 总则 > 1.1 适用范围`）
3. **阅读视图**：始终生成 `plain_text` 与 `reading_markdown`
4. **页眉页脚**：`include_headers_footers=true` 时将页眉页脚文本纳入 blocks
5. **输入支持**：`base64`、`url`、`storage`（MinIO）、`local_path`

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ParamValidationError` | 400 | 参数校验失败，如缺少必填项、文件后缀非 `.docx` |
| `StorageServiceError` | 501 | 存储服务错误，如文件获取失败 |
| `WordParserError` | 502 | Word 解析失败 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |
| 501 | 文件下载失败 | 存储服务或 URL 下载失败 |
| 502 | Word 解析失败 | 文档解析过程发生异常 |

**处理逻辑说明**：

1. 根据 `input_format` 获取文件内容（Base64 解码、URL 下载、存储读取、本地文件读取）
2. 使用 python-docx 解析 .docx 文件
3. 提取标题、段落、列表项、表格等元素
4. 通过标题层级构建 `path_text` 章节路径
5. 若 `include_headers_footers=true`，将页眉页脚内容纳入 blocks
6. 生成 `plain_text` 和 `reading_markdown` 视图
7. 固定返回空的 `ocr_pages` 数组（Word 不涉及 OCR）

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| python-docx | .docx 文件解析 |
