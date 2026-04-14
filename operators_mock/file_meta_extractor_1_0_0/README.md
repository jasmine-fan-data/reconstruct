# file_meta_extractor_1_0_0

## 功能说明

提取文件的基础元信息，用于文件分类路由、预检校验和信息展示。无需完整解析文件内容，仅读取文件头部和结构性信息，执行速度快、资源消耗低。

- 文件类型识别：优先基于文件头和结构信息识别 MIME 类型，避免仅凭后缀误判
- 文件大类判定：将文件归类为 document / image / text / unknown
- 基础属性读取：文件大小、可读大小字符串
- 文档属性读取：PDF 页数/创建时间/修改时间、Word 段落数/表格数/创建时间/修改时间、Excel Sheet 列表/创建时间/修改时间
- 图片属性读取：图片尺寸（宽x高）、色彩模式
- 文本属性读取：编码检测、行数、字符数

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `file_data` | string | 是 | - | 文件的 Base64 编码字符串 |
| `file_name` | string | 否 | `""` | 文件名（含扩展名），用于补充展示和文本类辅助识别 |

## 输出参数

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

### doc_properties 子结构

| 字段名 | 类型 | 适用类型 | 说明 |
| --- | --- | --- | --- |
| `page_count` | integer | PDF | PDF 总页数 |
| `title` | string | PDF/Word | 文档标题 |
| `author` | string | PDF/Word | 文档作者 |
| `paragraph_count` | integer | Word | Word 段落数 |
| `table_count` | integer | Word | Word 表格数 |
| `sheet_names` | array[object] | Excel | Excel 的 Sheet 名称对象列表，结构为 `[{ "name": "Sheet1" }]` |
| `sheet_count` | integer | Excel | Excel 的 Sheet 数量 |
| `creation_date` | string | PDF/Word/Excel | 文档创建时间（ISO 格式，如 `2026-02-05T23:33:22Z`） |
| `modification_date` | string | PDF/Word/Excel | 文档修改时间（ISO 格式，如 `2026-04-11T21:54:02+08:00`） |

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

## 输入示例

### PDF 文件

```json
{
  "file_data": "JVBERi0xLjQKMSAwIG9iago8PAovVHlwZSAvQ2F0YWxvZw...",
  "file_name": "policy_2024.pdf"
}
```

### Excel 文件

```json
{
  "file_data": "UEsDBBQABgAIAAAAIQD...",
  "file_name": "financial_report.xlsx"
}
```

## 输出示例

### PDF 文件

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

### Excel 文件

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

## 依赖

| 库名 | 说明 |
| --- | --- |
| `PyMuPDF` (fitz) | PDF 属性读取，仅读取页数和元数据 |
| `python-docx` | Word 属性读取，仅读取文档结构信息 |
| `openpyxl` | Excel 属性读取，只读模式获取 Sheet 列表 |
| `Pillow` | 图片属性读取，读取尺寸和色彩模式 |
| `chardet` | 文本编码检测 |

## 目录

```text
file_meta_extractor_1_0_0/
├── main.py         # 算子入口，参数校验与异常处理
├── core.py         # 文件类型识别、属性读取核心逻辑
├── response.py     # 响应结构与错误码
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```
