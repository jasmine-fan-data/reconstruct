## 1. 基本信息

算子名称：图片解析算子

算子编号：image_parser

## 2. 功能概述

对文档型图片、扫描图、截图等输入调用内部视觉模型（VL）进行 OCR 和结构化解析，输出统一内容块结构（parse_info / blocks / views / ocr_pages），适用于 AI 阅读和文档问答场景。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | 图片内容，支持 Base64 编码、可下载 URL、对象存储对象键或本地文件路径 |
| `input_format` | string | 是 | `base64` | base64 / url / storage / local_path | 输入格式 |
| `file_name` | string | 否 | `""` | - | 原始文件名，用于类型识别与日志记录 |
| `storage_service` | object | 条件 | - | - | `input_format=storage` 时必填 |
| `llm_service` | object | 是 | 无 | - | 视觉模型服务配置 |
| `image_mode` | string | 否 | `auto` | auto / document / general | 图片解析模式 |

`image_mode` 取值说明：

| 值 | 含义 |
| --- | --- |
| `auto` | 自动判断图片类型，选择合适的解析策略 |
| `document` | 按文档型图片处理，侧重文字提取和表格识别 |
| `general` | 按通用图片处理，侧重内容理解和描述生成 |

`llm_service` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | 模型服务接口地址 |
| `api_key` | string | 是 | 模型调用密钥 |
| `model_name` | string | 是 | 多模态模型名称，如 `Qwen/Qwen2.5-VL-32B-Instruct` |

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
  "file_data": "images/sample.png",
  "input_format": "storage",
  "file_name": "sample.png",
  "storage_service": {
    "endpoint": "http://172.18.132.71:9000",
    "access_key": "minioadmin",
    "secret_key": "transwarp123",
    "bucket_name": "znwd",
    "secure": false
  },
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen2.5-VL-32B-Instruct"
  },
  "image_mode": "document"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `parse_info` | object | 解析信息 |
| `blocks` | array | 内容块数组，按阅读顺序排列 |
| `views` | object | 视图对象 |
| `ocr_pages` | array | OCR 页面信息 |

`parse_info` 结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `file_type` | string | 固定为 `image` |
| `parser_name` | string | 固定为 `vl` |
| `has_ocr` | boolean | 是否执行了 OCR |
| `page_count` | integer | 固定为 `0` |
| `detected_mode` | string | 检测到的图片类型：`document` 或 `general` |

`blocks` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `block_id` | string | 唯一标识（UUID） |
| `block_type` | string | 内容类型：`ocr_text`（文字）或 `table`（表格） |
| `text` | string | 文本内容，表格为 Markdown 格式 |
| `order_no` | integer | 排序序号（从 1 开始） |
| `path_text` | string | 固定为空字符串 |
| `page_no` | integer | 固定为 `0` |
| `sheet_name` | string | 固定为空字符串 |

`views` 结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `plain_text` | string | 纯文本视图，表格转为制表符分隔格式 |
| `reading_markdown` | string | Markdown 视图，表格保留原始 Markdown 格式 |
| `content_summary` | string | 内容摘要，一句话概括图片主题 |
| `layout_description` | string | 布局描述，详细描述图片视觉布局和版式特征 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "image",
      "parser_name": "vl",
      "has_ocr": true,
      "page_count": 0,
      "detected_mode": "document"
    },
    "blocks": [
      {
        "block_id": "uuid-xxx",
        "block_type": "ocr_text",
        "text": "提取的文字内容...",
        "order_no": 1,
        "path_text": "",
        "page_no": 0,
        "sheet_name": ""
      },
      {
        "block_id": "uuid-yyy",
        "block_type": "table",
        "text": "| 列1 | 列2 |\n| --- | --- |\n| 值1 | 值2 |",
        "order_no": 2,
        "path_text": "",
        "page_no": 0,
        "sheet_name": ""
      }
    ],
    "views": {
      "plain_text": "提取的文字内容...\n| 列1 | 列2 |...",
      "reading_markdown": "提取的文字内容...\n| 列1 | 列2 |...",
      "content_summary": "这是一张制度说明文档首页",
      "layout_description": "图片为纵向A4文档布局，顶部为红色标题栏..."
    },
    "ocr_pages": [
      {"page_no": 1, "reason": "vl_ocr"}
    ]
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from image_parser_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "file_data": "images/sample.png",
        "input_format": "storage",
        "file_name": "sample.png",
        "storage_service": {
            "endpoint": "http://172.18.132.71:9000",
            "access_key": "minioadmin",
            "secret_key": "transwarp123",
            "bucket_name": "znwd",
            "secure": False
        },
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen2.5-VL-32B-Instruct"
        },
        "image_mode": "document"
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

本算子使用 `llm_service` 公共服务字段，遵循平台统一规范：

```json
{
  "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
  "api_key": "sk-xxxx",
  "model_name": "Qwen-VL"
}
```

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ParamValidationError` | 400 | 参数校验失败，如缺少必填项、参数类型错误、参数值非法 |
| `StorageServiceError` | 501 | 存储服务错误，如文件获取失败 |
| `ImageParserError` | 502 | 图片解析失败 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |
| 501 | 文件下载失败 | 存储服务或 URL 下载失败 |
| 502 | 图片解析失败 | 视觉模型调用或解析结果处理失败 |

**处理逻辑说明**：

1. 根据 `input_format` 获取图片数据（Base64 解码、URL 下载、存储读取、本地文件读取）
2. 调用视觉模型（VL）进行内容解析
3. 识别图片类型（文档型 / 通用图片），执行相应解析策略
4. 提取文字内容和表格，转换为统一的 blocks 结构
5. 生成多种视图：plain_text、reading_markdown、content_summary、layout_description
6. 记录 OCR 页面信息，组装返回结果

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| `requests` | HTTP 请求库，用于调用视觉模型服务接口 |
