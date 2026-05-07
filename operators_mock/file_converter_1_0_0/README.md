## 1. 基本信息

算子名称：文件格式转换算子

算子编号：file_converter

## 2. 功能概述

将不同来源的文件统一转换为 Base64 编码，作为文档解析类算子（pdf_parser、word_parser、excel_parser 等）的前置处理步骤。支持 Base64 直传、URL 下载、对象存储读取、本地文件读取等多种来源。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | 文件数据，支持 Base64 编码、可下载公网 URL、对象存储对象键或工作区内本地文件路径 |
| `input_format` | string | 是 | `base64` | base64 / url / storage / local_path | 输入格式 |
| `file_name` | string | 否 | `""` | - | 原始文件名，用于日志记录和透传到输出 |
| `storage_service` | object | 条件 | - | - | `input_format=storage` 时必填 |
| `max_file_size_mb` | integer | 否 | `50` | 1～500 | 允许的最大文件大小（MB），超出则报错 |

`storage_service` 子结构如下：

| 字段名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS，默认 false |

注：`input_format=storage` 时，`file_data` 为对象存储中的文件路径（不含 bucket），如 `documents/report.pdf`。

输入参数示例：

```json
{
  "file_data": "https://example.com/documents/report.pdf",
  "input_format": "url",
  "file_name": "report.pdf",
  "max_file_size_mb": 20
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `file_data` | string | 文件内容的 Base64 编码字符串 |
| `file_name` | string | 文件名 |
| `file_size` | integer | 文件大小（字节） |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_data": "JVBERi0xLjQKMSAwIG9iago8PAovVHlwZSAvQ2F0YWxvZw...",
    "file_name": "report.pdf",
    "file_size": 1048576
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from file_converter_1_0_0.main import run


if __name__ == "__main__":
    # 场景1：URL 下载
    demo_input = {
        "file_data": "https://example.com/documents/report.pdf",
        "input_format": "url",
        "file_name": "report.pdf",
        "max_file_size_mb": 20
    }

    # 场景2：对象存储读取
    demo_input = {
        "file_data": "znwd/documents/policy_2024.docx",
        "input_format": "storage",
        "file_name": "policy_2024.docx",
        "storage_service": {
            "endpoint": "172.18.132.71:9000",
            "access_key": "minioadmin",
            "secret_key": "transwarp123",
            "bucket_name": "znwd",
            "secure": False
        }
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
本算子负责将不同来源的文件统一转换为 Base64 编码，无需调用外部 LLM 服务。

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 处理成功 | 文件成功转换为 Base64 编码 |
| 400 | 输入不合法或文件不满足约束 | 输入参数缺失、格式错误或文件超过大小限制 |
| 500 | 下载、存储访问或其他处理异常 | 文件下载失败、存储服务异常或其他处理错误 |

**处理逻辑说明**：

1. 参数校验：验证 `input_format` 合法性；`input_format=storage` 时检查 `storage_service` 是否提供
2. 文件获取：根据 `input_format` 从不同来源获取文件（Base64 解码、URL 下载、存储读取、本地文件读取）
3. 大小校验：检查文件大小是否超过 `max_file_size_mb` 限制
4. 编码输出：将二进制数据编码为 Base64 字符串，连同文件名和大小一起返回

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| requests | URL 来源的文件下载 |
| minio | MinIO/S3 兼容存储的文件读取 |

**使用场景**：

1. **文档解析前置**：在 pdf_parser / word_parser / excel_parser 之前，统一将各种来源的文件转为 Base64 格式输入
2. **AI 阅读**：用户上传文件 URL 或存储路径后，先通过 file_converter 获取文件内容，再路由到对应的解析算子
