# pdf_parser_1_0_0 -- PDF 解析算子

## 功能说明

对 PDF 文件进行内容提取，支持文本提取、表格识别、元信息读取三种解析模式，可单独使用也可组合使用。适用于 AI 阅读、文档问答、知识库入库前的文档预处理等场景。

**核心能力：**

1. **文本提取**：逐页提取 PDF 文本内容，保留段落结构和基本排版
2. **表格识别**：识别 PDF 中的表格并转为结构化数据（二维数组或 Markdown 格式）
3. **元信息提取**：读取 PDF 文件的元数据（标题、作者、页数、创建时间等）
4. **页码范围控制**：支持指定页码范围解析，避免解析超大文件时的资源消耗
5. **OCR 支持（可选）**：对扫描件类 PDF，通过外部 OCR 服务或多模态模型进行文字识别

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | PDF 文件数据，支持 Base64 编码字符串或可访问的文件 URL | 上游传入 |
| `input_format` | string | 是 | 无 | `base64` / `url` | 输入数据的格式类型 | 本轮配置 |
| `parse_type` | array | 否 | `["text_extract"]` | - | 解析类型列表，支持多选组合 | 本轮配置 |
| `page_range` | string | 否 | `all` | - | 页码范围，如 `all`、`1-5`、`1,3,5-8` | 本轮配置 |
| `table_output_format` | string | 否 | `markdown` | `markdown` / `array` / `html` | 表格输出格式 | 本轮配置 |
| `ocr_enabled` | boolean | 否 | `false` | - | 是否启用 OCR（针对扫描件） | 本轮配置 |
| `llm_service` | object | 否 | 无 | - | 多模态/视觉模型服务连接信息，OCR 启用时必填 | 本轮配置 |
| `storage_service` | object | 否 | 无 | - | 对象存储服务连接信息，`input_format=url` 且为对象存储路径时使用 | 本轮配置 |

### 子参数说明

#### `parse_type` 预定义类型

| 类型值 | 说明 |
| --- | --- |
| `text_extract` | 文本提取，逐页提取文本内容 |
| `table_extract` | 表格识别，提取页面中的表格并结构化输出 |
| `meta_extract` | 元信息提取，读取 PDF 文件的元数据 |

#### `llm_service` 子结构（OCR 场景使用）

| 子参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | 多模态模型服务接口地址 |
| `api_key` | string | 是 | 模型调用密钥 |
| `model_name` | string | 是 | 调用的多模态模型名称 |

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
| `pages` | array | 逐页解析结果列表 |
| `pages[].page_number` | integer | 页码（从 1 开始） |
| `pages[].text` | string | 该页提取的文本内容（`text_extract` 模式下） |
| `pages[].tables` | array | 该页识别的表格列表（`table_extract` 模式下） |
| `metadata` | object | PDF 元信息（`meta_extract` 模式下） |
| `total_pages` | integer | PDF 总页数 |
| `parsed_pages` | integer | 实际解析的页数 |

### metadata 子结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `title` | string | 文档标题 |
| `author` | string | 作者 |
| `subject` | string | 主题 |
| `creator` | string | 创建工具 |
| `producer` | string | PDF 生成工具 |
| `creation_date` | string | 创建时间 |
| `modification_date` | string | 最后修改时间 |
| `page_count` | integer | 总页数 |
| `file_size` | integer | 文件大小（字节） |

## 处理逻辑

1. **文件获取**：根据 `input_format` 获取 PDF 文件二进制数据（Base64 解码或 URL 下载）
2. **页码解析**：解析 `page_range` 参数，确定需要处理的页码列表
3. **逐页处理**：对每一页按 `parse_type` 依次执行：
   - `text_extract`：使用 PyMuPDF(fitz) 提取文本块，按阅读顺序拼接
   - `table_extract`：使用 pdfplumber 识别表格区域，提取为结构化数据
   - `meta_extract`：在首页处理时读取 PDF 元数据
4. **OCR 处理**（可选）：若 `ocr_enabled=true`，对文本提取结果为空的页面，将页面渲染为图片并调用多模态模型识别文字
5. **结果组装**：按页码组织输出，附加元信息和统计数据

## 输入示例

```json
{
  "file_data": "JVBERi0xLjQKMSAwIG9iago8PAovVHlwZSAvQ2F0YWxvZw...",
  "input_format": "base64",
  "parse_type": [
    {"parsetype": "text_extract"},
    {"parsetype": "table_extract"},
    {"parsetype": "meta_extract"}
  ],
  "page_range": "1-5",
  "table_output_format": "markdown",
  "ocr_enabled": false
}
```

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "pages": [
      {
        "page_number": 1,
        "text": "第一章 总则\n\n本制度适用于信用卡业务的日常管理...",
        "tables": []
      },
      {
        "page_number": 2,
        "text": "第二章 申请与审批\n\n第一条 信用卡申请需提供以下材料...",
        "tables": [
          "| 序号 | 材料名称 | 是否必须 |\n| --- | --- | --- |\n| 1 | 身份证复印件 | 是 |\n| 2 | 收入证明 | 是 |\n| 3 | 房产证明 | 否 |"
        ]
      }
    ],
    "metadata": {
      "title": "信用卡业务管理制度",
      "author": "合规部",
      "subject": "",
      "creator": "Microsoft Word",
      "producer": "Microsoft PDF",
      "creation_date": "2024-06-15T10:30:00",
      "modification_date": "2024-12-01T14:22:00",
      "page_count": 28,
      "file_size": 1048576
    },
    "total_pages": 28,
    "parsed_pages": 5
  }
}
```

## 依赖说明

| 库名 | 用途 | 说明 |
| --- | --- | --- |
| PyMuPDF (fitz) | 文本提取、页面渲染 | PDF 文本提取主力库，性能好 |
| pdfplumber | 表格识别 | 表格提取效果优于 PyMuPDF |

注：OCR 场景通过 `llm_service` 调用外部多模态模型，不引入本地 OCR 依赖。

## 使用场景

1. **AI 阅读**：上传 PDF 文档后自动提取全文和表格，供下游 LLM 进行问答
2. **知识库入库**：PDF 文档内容提取后传入 knowledge_generator 算子进行知识切分
3. **文档解析**：提取 PDF 中的表格数据用于结构化分析

## 目录结构（计划）

```text
pdf_parser_1_0_0/
├── main.py         # 算子入口，参数校验与异常处理
├── core.py         # PDF 解析核心逻辑（文本提取、表格识别、元信息读取）
├── ocr_handler.py  # OCR 处理逻辑（调用多模态模型）
├── response.py     # 响应结构与错误码
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```
