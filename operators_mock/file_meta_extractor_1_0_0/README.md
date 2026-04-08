# file_meta_extractor_1_0_0 -- 文件元信息提取算子

## 功能说明

提取文件的基础元信息，用于文件分类路由、预检校验和信息展示。无需完整解析文件内容，仅读取文件头部和结构性信息，执行速度快、资源消耗低。

**核心能力：**

1. **文件类型识别**：基于文件头（magic bytes）自动识别 MIME 类型和扩展名
2. **基础属性读取**：文件大小、编码检测（文本文件）、文件名解析
3. **文档属性读取**：PDF 页数、Word 段落数/表格数、Excel Sheet 列表等，无需完整解析内容
4. **图片属性读取**：图片尺寸（宽x高）、色彩模式
5. **安全预检**：文件大小检查、文件类型白名单校验

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | 文件数据，支持 Base64 编码字符串或文件 URL | 上游传入 |
| `input_format` | string | 是 | 无 | `base64` / `url` / `storage` | 输入数据的格式类型 | 本轮配置 |
| `file_name` | string | 否 | 无 | - | 文件名（含扩展名），可辅助类型识别。不传时从 URL/存储路径中提取或标记为未知 | 上游传入 |
| `allowed_types` | array | 否 | `[]` | - | 允许的文件类型白名单（扩展名列表），为空则不限制，如 `["pdf", "docx", "xlsx"]` | 本轮配置 |
| `storage_service` | object | 否 | 无 | - | 对象存储服务连接信息，`input_format=storage` 时必填 | 本轮配置 |

### 子参数说明

#### `storage_service` 子结构

| 子参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 存储服务访问密钥 |
| `secret_key` | string | 是 | 存储服务秘钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS，默认 false |

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `file_name` | string | 文件名 |
| `file_extension` | string | 文件扩展名（小写），如 `pdf`、`docx`、`xlsx` |
| `mime_type` | string | MIME 类型，如 `application/pdf` |
| `file_size` | integer | 文件大小（字节） |
| `file_size_readable` | string | 可读的文件大小，如 `1.5 MB`、`320 KB` |
| `is_allowed` | boolean | 是否在允许的文件类型白名单中（未设置白名单时始终为 true） |
| `doc_properties` | object | 文档特有属性（仅对 PDF/Word/Excel 类型有值） |
| `image_properties` | object | 图片特有属性（仅对图片类型有值） |
| `text_properties` | object | 文本文件特有属性（仅对文本类型有值） |

### doc_properties 子结构

| 字段名 | 类型 | 适用类型 | 说明 |
| --- | --- | --- | --- |
| `page_count` | integer | PDF | PDF 总页数 |
| `paragraph_count` | integer | Word | Word 段落数 |
| `table_count` | integer | Word | Word 表格数 |
| `sheet_names` | array[string] | Excel | Excel 的 Sheet 名称列表 |
| `sheet_count` | integer | Excel | Excel 的 Sheet 数量 |
| `title` | string | PDF/Word | 文档标题 |
| `author` | string | PDF/Word | 文档作者 |

### image_properties 子结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `width` | integer | 图片宽度（像素） |
| `height` | integer | 图片高度（像素） |
| `color_mode` | string | 色彩模式，如 `RGB`、`RGBA`、`L`（灰度） |

### text_properties 子结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `encoding` | string | 检测到的文本编码，如 `utf-8`、`gbk`、`ascii` |
| `line_count` | integer | 文本行数 |
| `char_count` | integer | 字符数 |

## 处理逻辑

1. **文件获取**：根据 `input_format` 获取文件二进制数据（仅需读取头部和结构信息，对于 URL 来源可使用 Range 请求优化）
2. **类型识别**：读取文件头部 magic bytes 识别 MIME 类型，结合 `file_name` 扩展名交叉验证
3. **白名单校验**：若 `allowed_types` 非空，检查文件扩展名是否在白名单中
4. **文档属性读取**（按类型分支）：
   - PDF：使用 PyMuPDF 读取页数和文档属性
   - Word：使用 python-docx 读取段落数、表格数和文档属性
   - Excel：使用 openpyxl 的只读模式获取 Sheet 列表
   - 图片：使用 Pillow 读取尺寸和色彩模式
   - 文本：检测编码，统计行数和字符数
5. **结果组装**：合并基础信息和类型特有属性

## 输入示例

```json
{
  "file_data": "JVBERi0xLjQKMSAwIG9iago8PAovVHlwZSAvQ2F0YWxvZw...",
  "input_format": "base64",
  "file_name": "policy_2024.pdf",
  "allowed_types": ["pdf", "docx", "xlsx"]
}
```

## 输出示例

### 场景 1：PDF 文件

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_name": "policy_2024.pdf",
    "file_extension": "pdf",
    "mime_type": "application/pdf",
    "file_size": 1048576,
    "file_size_readable": "1.0 MB",
    "is_allowed": true,
    "doc_properties": {
      "page_count": 28,
      "title": "2024年度政策汇编",
      "author": "合规部"
    },
    "image_properties": {},
    "text_properties": {}
  }
}
```

### 场景 2：Excel 文件

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_name": "financial_report.xlsx",
    "file_extension": "xlsx",
    "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "file_size": 256000,
    "file_size_readable": "250.0 KB",
    "is_allowed": true,
    "doc_properties": {
      "sheet_names": ["Summary", "Revenue", "Expenses", "Balance"],
      "sheet_count": 4
    },
    "image_properties": {},
    "text_properties": {}
  }
}
```

### 场景 3：文件类型不在白名单中

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_name": "presentation.pptx",
    "file_extension": "pptx",
    "mime_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "file_size": 5242880,
    "file_size_readable": "5.0 MB",
    "is_allowed": false,
    "doc_properties": {},
    "image_properties": {},
    "text_properties": {}
  }
}
```

## 依赖说明

| 库名 | 用途 | 说明 |
| --- | --- | --- |
| PyMuPDF (fitz) | PDF 属性读取 | 仅读取页数和元数据，不做全文解析 |
| python-docx | Word 属性读取 | 仅读取文档结构信息 |
| openpyxl | Excel 属性读取 | 只读模式获取 Sheet 列表 |
| Pillow | 图片属性读取 | 读取图片尺寸和色彩模式 |

## 使用场景

1. **文件路由预判**：在文档解析流程开始前，先通过 file_meta_extractor 识别文件类型，然后在模板编排中用条件节点路由到 pdf_parser / word_parser / excel_parser
2. **文件上传校验**：检查用户上传文件的类型和大小是否符合要求，不合规时提前拦截
3. **AI 阅读入口**：展示文件基本信息（类型、页数、Sheet 列表等），供用户确认后再进行详细解析

## 目录结构（计划）

```text
file_meta_extractor_1_0_0/
├── main.py         # 算子入口，参数校验与异常处理
├── core.py         # 文件类型识别、属性读取核心逻辑
├── response.py     # 响应结构与错误码
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```
