# file_converter_1_0_0 -- 文件转换算子

## 功能说明

将不同来源的文件统一转换为标准格式，作为文档解析类算子（pdf_parser、word_parser、excel_parser 等）的前置处理步骤。支持 URL 下载、对象存储读取、Base64 编解码等操作，并自动检测文件类型。

**核心能力：**

1. **URL 下载**：从 HTTP/HTTPS URL 下载文件并转为 Base64 编码
2. **对象存储读取**：从 MinIO/S3 等对象存储服务读取文件并转为 Base64 编码
3. **Base64 编解码**：Base64 字符串与二进制之间的转换
4. **文件类型检测**：基于文件头（magic bytes）自动识别文件 MIME 类型
5. **大小校验**：对文件大小进行校验，防止超大文件导致内存溢出

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `file_source` | string | 是 | 无 | - | 文件来源数据。根据 `source_type` 不同，可以是 URL 地址、Base64 编码字符串或对象存储路径 | 上游传入 |
| `source_type` | string | 是 | 无 | `url` / `base64` / `storage` | 文件来源类型 | 本轮配置 |
| `target_format` | string | 否 | `base64` | `base64` / `binary_info` | 目标输出格式。`base64` 输出 Base64 编码字符串；`binary_info` 仅输出文件元信息不含文件内容（用于预检） | 本轮配置 |
| `max_file_size_mb` | integer | 否 | 50 | 1-500 | 允许的最大文件大小（MB），超出则报错 | 本轮配置 |
| `storage_service` | object | 否 | 无 | - | 对象存储服务连接信息，`source_type=storage` 时必填 | 本轮配置 |
| `request_headers` | object | 否 | `{}` | - | URL 下载时附加的 HTTP 请求头，`source_type=url` 时可选 | 本轮配置 |
| `request_timeout` | integer | 否 | 30 | 5-300 | URL 下载超时时间（秒） | 本轮配置 |

### 子参数说明

#### `storage_service` 子结构

| 子参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务秘钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS，默认 false |

注：`source_type=storage` 时，`file_source` 为对象存储中的文件路径（不含 bucket），如 `documents/report.pdf`。

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `file_content` | string | 文件内容（Base64 编码字符串）。`target_format=binary_info` 时此字段为空字符串 |
| `file_type` | string | 检测到的文件 MIME 类型，如 `application/pdf`、`application/vnd.openxmlformats-officedocument.wordprocessingml.document` |
| `file_extension` | string | 推断的文件扩展名，如 `pdf`、`docx`、`xlsx`、`png` |
| `file_size` | integer | 文件大小（字节） |
| `file_name` | string | 文件名（从 URL/存储路径中提取，无法提取时为空） |
| `source_type` | string | 原始来源类型，透传输入值 |

## 处理逻辑

1. **参数校验**：验证 `source_type` 合法性；`source_type=storage` 时检查 `storage_service` 是否提供
2. **文件获取**：
   - `url`：使用 requests 下载文件，支持自定义 headers 和超时
   - `storage`：通过 MinIO SDK 从对象存储读取文件
   - `base64`：直接解码 Base64 字符串为二进制
3. **大小校验**：检查文件大小是否超过 `max_file_size_mb` 限制
4. **类型检测**：读取文件头部（前 16 字节）进行 magic bytes 匹配，识别文件 MIME 类型
5. **格式输出**：
   - `base64`：将二进制数据编码为 Base64 字符串
   - `binary_info`：仅输出元信息，不含文件内容
6. **文件名提取**：从 URL 路径或存储路径中提取文件名

### 文件类型检测支持列表

| MIME 类型 | 扩展名 | 说明 |
| --- | --- | --- |
| `application/pdf` | pdf | PDF 文档 |
| `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | docx | Word 文档 |
| `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | xlsx | Excel 文档 |
| `application/vnd.openxmlformats-officedocument.presentationml.presentation` | pptx | PowerPoint 文档 |
| `image/jpeg` | jpg | JPEG 图片 |
| `image/png` | png | PNG 图片 |
| `image/gif` | gif | GIF 图片 |
| `image/webp` | webp | WebP 图片 |
| `text/plain` | txt | 纯文本 |
| `text/csv` | csv | CSV 文件 |
| `application/json` | json | JSON 文件 |
| `application/xml` | xml | XML 文件 |

注：Office Open XML 格式（docx/xlsx/pptx）本质上是 ZIP 包，需要进一步读取内部 `[Content_Types].xml` 来区分具体类型。

## 输入示例

### 场景 1：URL 下载

```json
{
  "file_source": "https://example.com/documents/report.pdf",
  "source_type": "url",
  "target_format": "base64",
  "max_file_size_mb": 20,
  "request_timeout": 60
}
```

### 场景 2：对象存储读取

```json
{
  "file_source": "znwd/documents/policy_2024.docx",
  "source_type": "storage",
  "target_format": "base64",
  "storage_service": {
    "endpoint": "172.18.132.71:9000",
    "access_key": "minioadmin",
    "secret_key": "transwarp123",
    "bucket_name": "znwd",
    "secure": false
  }
}
```

### 场景 3：文件预检（仅获取元信息）

```json
{
  "file_source": "https://example.com/documents/large_report.xlsx",
  "source_type": "url",
  "target_format": "binary_info",
  "max_file_size_mb": 100
}
```

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_content": "JVBERi0xLjQKMSAwIG9iago8PAovVHlwZSAvQ2F0YWxvZw...",
    "file_type": "application/pdf",
    "file_extension": "pdf",
    "file_size": 1048576,
    "file_name": "report.pdf",
    "source_type": "url"
  }
}
```

## 依赖说明

| 库名 | 用途 | 说明 |
| --- | --- | --- |
| requests | HTTP 文件下载 | URL 来源的文件下载 |
| minio | 对象存储访问 | MinIO/S3 兼容存储的文件读取 |

## 使用场景

1. **文档解析前置**：在 pdf_parser / word_parser / excel_parser 之前，统一将各种来源的文件转为 Base64 格式输入
2. **AI 阅读**：用户上传文件 URL 或存储路径后，先通过 file_converter 获取文件内容和类型，再根据类型路由到对应的解析算子
3. **文件类型路由**：使用 `binary_info` 模式预检文件类型，结合模板编排的条件节点路由到不同的解析流程

## 目录结构（计划）

```text
file_converter_1_0_0/
├── main.py         # 算子入口，参数校验与异常处理
├── core.py         # 文件获取、类型检测、格式转换核心逻辑
├── response.py     # 响应结构与错误码
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```
