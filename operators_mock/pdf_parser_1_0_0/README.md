## 1. 基本信息

算子名称：PDF 解析算子

算子编号：pdf_parser

## 2. 功能概述

将 PDF 文档解析为第五阶段统一结构（parse_info / blocks / views / ocr_pages）。底层采用 PyMuPDF + pdfplumber + 内部视觉模型的混合方案，适用于 AI 阅读、文档总结和文档问答场景。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | 文件内容，支持 Base64、URL、对象存储路径或本地文件路径 |
| `input_format` | string | 是 | `base64` | base64 / url / storage / local_path | 输入格式 |
| `file_name` | string | 否 | `""` | - | 原始文件名，用于日志和类型识别 |
| `storage_service` | object | 条件 | - | - | `input_format=storage` 时必填 |
| `ocr_mode` | string | 否 | `auto` | off / auto / force | OCR 模式 |
| `llm_service` | object | 条件 | - | - | `ocr_mode` 不为 `off` 时必填 |
| `page_range` | string | 否 | `all` | - | 页码范围，如 `1-5`、`1,3,5-8` |
| `render_dpi` | integer | 否 | `200` | 50～600 | 页面渲染 DPI |
| `vl_max_pages` | integer | 否 | `0` | >=0 | 最多允许调用视觉模型的页数，0 表示不限制 |

`storage_service` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS |

`llm_service` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | 模型服务地址 |
| `api_key` | string | 是 | 模型服务密钥 |
| `model_name` | string | 是 | 视觉模型名称 |

输入参数示例：

```json
{
  "file_data": "JVBERi0xLjQKJ...",
  "input_format": "base64",
  "file_name": "example.pdf",
  "ocr_mode": "auto",
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen2.5-VL-32B-Instruct"
  },
  "page_range": "1-5",
  "render_dpi": 200,
  "vl_max_pages": 2
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `parse_info` | object | 解析信息 |
| `blocks` | array | 内容块列表 |
| `views` | object | 视图对象 |
| `ocr_pages` | array | OCR 页面信息 |

`parse_info` 结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `file_type` | string | 固定为 `pdf` |
| `parser_name` | string | 解析器名称 |
| `has_ocr` | boolean | 本次解析是否实际调用了 OCR |
| `page_count` | integer | PDF 总页数 |

`blocks` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `block_id` | string | 内容块唯一标识 |
| `block_type` | string | `heading` / `paragraph` / `list_item` / `table` / `ocr_text` |
| `text` | string | 该块的主要可读内容 |
| `order_no` | integer | 在整份文档中的顺序号 |
| `path_text` | string | 当前章节路径 |
| `page_no` | integer | 所在页码 |
| `sheet_name` | string | PDF 固定为空字符串 |

`views` 结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `plain_text` | string | 全文纯文本 |
| `reading_markdown` | string | 面向阅读和总结的 Markdown 文本 |

`ocr_pages` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `page_no` | integer | 实际调用 OCR 的页码 |
| `reason` | string | 触发 OCR 的原因，如 `scan_page`、`low_text_coverage`、`force` |

输出参数示例：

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
      }
    ],
    "views": {
      "plain_text": "第一章 总则\n\n本制度适用于信用卡业务的日常管理。",
      "reading_markdown": "# 第一章 总则\n\n本制度适用于信用卡业务的日常管理。"
    },
    "ocr_pages": [
      {"page_no": 3, "reason": "scan_page"}
    ]
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from pdf_parser_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "file_data": "JVBERi0xLjQKJ...",
        "input_format": "base64",
        "file_name": "example.pdf",
        "ocr_mode": "off",
        "page_range": "1-2",
        "render_dpi": 200,
        "vl_max_pages": 0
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
├── parser.py
├── main.py
├── response.py
├── storage_service.py
└── operator.yml
```

**OCR 模式说明**：

| 模式 | 说明 |
| --- | --- |
| `off` | 只使用原生文本和表格解析，不调用视觉模型 |
| `auto` | 满足以下情况之一时调用 OCR：页面没有可用原生文本、原生文本极少、页面像扫描页且文本覆盖明显偏低 |
| `force` | 对目标页全部调用 OCR |

`vl_max_pages` 可限制最多调用多少页 OCR，超过上限的页不会继续调用视觉模型。

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ValueError` | 400 | 参数校验失败，如页码范围格式错误 |
| `Exception` (文件下载) | 501 | 文件下载失败 |
| `Exception` (PDF解析) | 503 | PDF 解析失败 |
| `Exception` (OCR服务) | 504 | OCR 服务调用失败 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 206 | 请求部分成功 | 部分页码解析成功但存在页失败 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |
| 501 | 文件下载失败 | 文件获取失败 |
| 503 | PDF 解析失败 | PDF 解析过程发生异常 |
| 504 | OCR 服务调用失败 | 视觉模型调用失败 |

**处理逻辑说明**：

1. 根据 `input_format` 获取 PDF 文件内容
2. 解析 `page_range`，确定目标页
3. 使用 PyMuPDF 提取原生文本，并按行恢复阅读顺序
4. 使用 pdfplumber 提取表格
5. 按表格区域对文本块去重，避免表格内文字重复输出
6. 按 `ocr_mode` 判断是否对页面调用视觉模型
7. 统一整理为 `blocks`、`views` 和 `ocr_pages`

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| PyMuPDF (fitz) | PDF 文本和页面渲染提取 |
| pdfplumber | PDF 表格提取 |
| Pillow | 图片处理，用于 OCR 前置渲染 |
| `requests` | HTTP 请求库，用于调用 OCR 服务 |
