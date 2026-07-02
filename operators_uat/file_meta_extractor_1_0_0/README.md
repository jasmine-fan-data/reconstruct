## 1. 基本信息

算子名称：文件元信息提取算子

算子编号：file_meta_extractor

## 2. 功能概述

提取文件的基础元信息，用于文件分类路由、预检校验和信息展示。无需完整解析文件内容，仅读取文件头部和结构性信息，执行速度快、资源消耗低。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | 文件的 Base64 编码字符串 |
| `file_name` | string | 否 | `""` | 文件名（含扩展名），用于补充展示和文本类辅助识别 |

输入参数示例：

```json
{
  "file_data": "JVBERi0xLjQKMSAwIG9iago8PAovVHlwZSAvQ2F0YWxvZw...",
  "file_name": "policy_2024.pdf"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `file_name` | string | 文件名 |
| `file_extension` | string | 文件扩展名（小写），如 `pdf`、`docx`、`xlsx` |
| `mime_type` | string | MIME 类型，如 `application/pdf` |
| `file_category` | string | 文件大类：`document` / `image` / `text` / `unknown` |
| `file_size` | integer | 文件大小（字节） |
| `file_size_readable` | string | 可读的文件大小，如 `1.5 MB`、`320 KB` |
| `doc_properties` | object | 文档类型文件特有属性（PDF/Word/Excel） |
| `image_properties` | object | 图片类型文件特有属性 |
| `text_properties` | object | 文本类型文件特有属性 |

`doc_properties` 子结构如下：

| 字段名 | 类型 | 适用类型 | 说明 |
| --- | --- | --- | --- |
| `page_count` | integer | PDF | PDF 总页数 |
| `title` | string | PDF/Word | 文档标题 |
| `author` | string | PDF/Word | 文档作者 |
| `paragraph_count` | integer | Word | Word 段落数 |
| `table_count` | integer | Word | Word 表格数 |
| `sheet_names` | array (object) | Excel | Excel 的 Sheet 名称对象列表，结构为 `[{ "name": "Sheet1" }]` |
| `sheet_count` | integer | Excel | Excel 的 Sheet 数量 |
| `creation_date` | string | PDF/Word/Excel | 文档创建时间（ISO 格式） |
| `modification_date` | string | PDF/Word/Excel | 文档修改时间（ISO 格式） |

`image_properties` 子结构如下：

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `width` | integer | 图片宽度（像素） |
| `height` | integer | 图片高度（像素） |
| `color_mode` | string | 色彩模式，如 `RGB`、`RGBA`、`L`（灰度） |

`text_properties` 子结构如下：

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `encoding` | string | 检测到的文本编码，如 `utf-8`、`gbk`、`ascii` |
| `line_count` | integer | 文本行数 |
| `char_count` | integer | 字符数 |

输出参数示例（PDF 文件）：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_name": "policy_2024.pdf",
    "file_extension": "pdf",
    "mime_type": "application/pdf",
    "file_category": "document",
    "file_size": 1048576,
    "file_size_readable": "1.0 MB",
    "doc_properties": {
      "page_count": 28,
      "title": "2024年度政策汇编",
      "author": "合规部",
      "creation_date": "2026-02-05T23:33:22Z",
      "modification_date": "2026-04-11T21:54:02+08:00"
    },
    "image_properties": {},
    "text_properties": {}
  }
}
```

输出参数示例（Excel 文件）：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_name": "financial_report.xlsx",
    "file_extension": "xlsx",
    "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "file_category": "document",
    "file_size": 256000,
    "file_size_readable": "250.0 KB",
    "doc_properties": {
      "sheet_names": [
        {"name": "Summary"},
        {"name": "Revenue"},
        {"name": "Expenses"},
        {"name": "Balance"}
      ],
      "sheet_count": 4,
      "creation_date": "2026-04-14T10:30:00+00:00",
      "modification_date": "2026-04-14T10:30:00+00:00"
    },
    "image_properties": {},
    "text_properties": {}
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from file_meta_extractor_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "file_data": "JVBERi0xLjQKMSAwIG9iago8PA...",
        "file_name": "policy_2024.pdf"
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
├── operator.yml
└── response.py
```
**公共服务说明**：

本算子不适用 `llm_service` 等公共服务字段。
本算子仅提取文件元信息，不涉及大模型调用，使用专用库读取文件头部信息。

**功能特性**：

- **文件类型识别**：优先基于文件头和结构信息识别 MIME 类型，避免仅凭后缀误判
- **文件大类判定**：将文件归类为 document / image / text / unknown
- **基础属性读取**：文件大小、可读大小字符串
- **文档属性读取**：PDF 页数/创建时间/修改时间、Word 段落数/表格数/创建时间/修改时间、Excel Sheet 列表/创建时间/修改时间
- **图片属性读取**：图片尺寸（宽×高）、色彩模式
- **文本属性读取**：编码检测、行数、字符数

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `Exception` (参数校验) | 400 | 参数校验失败，如 `inputs` 非对象、`file_data` 非字符串或为空 |
| `Exception` (Base64 解码) | 400 | Base64 解码失败 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |

**处理逻辑说明**：

1. Base64 解码文件数据
2. 读取文件头部 magic bytes 和结构信息识别 MIME 类型，必要时结合 `file_name` 做文本类辅助判断
3. 判定文件大类：document / image / text / unknown
4. 按类型提取属性：
   - PDF：使用 PyMuPDF 读取页数、文档属性（标题、作者、创建时间、修改时间）
   - Word：使用 python-docx 读取段落数、表格数和文档属性（标题、作者、创建时间、修改时间）
   - Excel：使用 openpyxl 的只读模式获取 Sheet 列表和文档属性（创建时间、修改时间）
   - 图片：使用 Pillow 读取尺寸和色彩模式
   - 文本：检测编码，统计行数和字符数
5. 组装并返回结果

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| PyMuPDF (fitz) | PDF 属性读取，仅读取页数和元数据 |
| python-docx | Word 属性读取，仅读取文档结构信息 |
| openpyxl | Excel 属性读取，只读模式获取 Sheet 列表 |
| Pillow | 图片属性读取，读取尺寸和色彩模式 |
| chardet | 文本编码检测 |
