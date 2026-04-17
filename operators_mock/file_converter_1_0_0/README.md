# file_converter_1_0_0

## 功能说明

将不同来源的文件统一转换为 Base64 编码，作为文档解析类算子（pdf_parser、word_parser、excel_parser 等）的前置处理步骤。

**核心能力：**

1. **Base64 编解码**：Base64 字符串直接透传，并做合法性校验
2. **URL 下载**：从公网 HTTP/HTTPS URL 下载文件并转为 Base64 编码
3. **对象存储读取**：从 MinIO/S3 等对象存储服务读取文件并转为 Base64 编码
4. **本地文件读取**：从工作区内本地文件路径读取文件并转为 Base64 编码
5. **大小校验**：对文件大小进行上限校验

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `file_data` | string | 是 | - | 文件数据，支持 Base64 编码、可下载公网 URL、对象存储对象键或工作区内本地文件路径 |
| `input_format` | string | 是 | `storage` | `base64`、`url`、`storage`、`local_path` |
| `file_name` | string | 否 | `""` | 原始文件名，用于日志记录和透传到输出 |
| `storage_service` | object | 条件 | - | `input_format=storage` 时必填 |
| `max_file_size_mb` | integer | 否 | `50` | 允许的最大文件大小（MB），超出则报错，范围 1-500 |

### `storage_service`

| 字段名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS，默认 false |

注：`input_format=storage` 时，`file_data` 为对象存储中的文件路径（不含 bucket），如 `documents/report.pdf`。

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `file_data` | string | 文件内容的 Base64 编码字符串 |
| `file_name` | string | 文件名 |
| `file_size` | integer | 文件大小（字节） |

## 返回规则

| 状态码 | 含义 |
| --- | --- |
| `200` | 处理成功 |
| `400` | 输入不合法或文件不满足约束，`msg` 中追加具体原因 |
| `500` | 下载、存储访问或其他处理异常，`msg` 中追加具体原因 |

## 处理逻辑

1. **参数校验**：验证 `input_format` 合法性；`input_format=storage` 时检查 `storage_service` 是否提供
2. **文件获取**：
   - `base64`：直接解码 Base64 字符串为二进制
   - `url`：使用 requests 从公网下载文件
   - `storage`：通过 MinIO SDK 从对象存储读取文件
   - `local_path`：从工作区内本地文件路径读取文件
3. **大小校验**：检查文件大小是否超过 `max_file_size_mb` 限制
4. **编码输出**：将二进制数据编码为 Base64 字符串，连同文件名和大小一起返回

## 输入示例

### 场景 1：Base64 编码

```json
{
  "file_data": "SGVsbG8gV29ybGQ=",
  "input_format": "base64",
  "file_name": "test.txt"
}
```

### 场景 2：URL 下载

```json
{
  "file_data": "https://example.com/documents/report.pdf",
  "input_format": "url",
  "file_name": "report.pdf",
  "max_file_size_mb": 20
}
```

### 场景 3：对象存储读取

```json
{
  "file_data": "znwd/documents/policy_2024.docx",
  "input_format": "storage",
  "file_name": "policy_2024.docx",
  "storage_service": {
    "endpoint": "172.18.132.71:9000",
    "access_key": "minioadmin",
    "secret_key": "transwarp123",
    "bucket_name": "znwd",
    "secure": false
  }
}
```

### 场景 4：本地文件路径

```json
{
  "file_data": "/workspace/files/report.pdf",
  "input_format": "local_path",
  "file_name": "report.pdf"
}
```

## 输出示例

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

## 依赖

| 库名 | 说明 |
| --- | --- |
| `requests` | URL 来源的文件下载 |
| `minio` | MinIO/S3 兼容存储的文件读取 |

## 使用场景

1. **文档解析前置**：在 pdf_parser / word_parser / excel_parser 之前，统一将各种来源的文件转为 Base64 格式输入
2. **AI 阅读**：用户上传文件 URL 或存储路径后，先通过 file_converter 获取文件内容，再路由到对应的解析算子

## 目录

```text
file_converter_1_0_0/
├── main.py
├── core.py
├── response.py
├── storage_service.py
├── log.py
├── operator.yml
└── README.md
```
