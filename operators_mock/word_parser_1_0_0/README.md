# word_parser_1_0_0 -- Word 解析算子

## 功能说明

对 Word 文档（.docx）进行内容提取，支持正文文本提取（保留标题层级结构）、表格提取、元信息读取三种解析模式。适用于 AI 阅读、文档问答、知识库入库前的文档预处理等场景。

**核心能力：**

1. **结构化文本提取**：提取文档正文，保留标题层级（Heading 1/2/3...）结构，输出带层级标记的文本
2. **表格提取**：提取文档中的所有表格，转为结构化数据（二维数组或 Markdown 格式）
3. **元信息提取**：读取文档属性（标题、作者、创建时间、修改时间、段落数、字数等）
4. **样式识别**：识别标题、正文、列表等段落样式，辅助结构化输出

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | Word 文件数据，支持 Base64 编码字符串或可访问的文件 URL | 上游传入 |
| `input_format` | string | 是 | 无 | `base64` / `url` | 输入数据的格式类型 | 本轮配置 |
| `parse_type` | array | 否 | `["text_extract"]` | - | 解析类型列表，支持多选组合 | 本轮配置 |
| `table_output_format` | string | 否 | `markdown` | `markdown` / `array` / `html` | 表格输出格式 | 本轮配置 |
| `preserve_structure` | boolean | 否 | `true` | - | 是否保留标题层级结构 | 本轮配置 |
| `storage_service` | object | 否 | 无 | - | 对象存储服务连接信息，`input_format=url` 且为对象存储路径时使用 | 本轮配置 |

### 子参数说明

#### `parse_type` 预定义类型

| 类型值 | 说明 |
| --- | --- |
| `text_extract` | 文本提取，提取文档正文（可选保留标题层级结构） |
| `table_extract` | 表格提取，提取文档中的所有表格 |
| `meta_extract` | 元信息提取，读取文档属性 |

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
| `sections` | array | 结构化文本内容，按标题层级组织（`text_extract` 模式下） |
| `sections[].heading` | string | 标题文本（无标题的正文段落此字段为空） |
| `sections[].level` | integer | 标题层级，0 表示正文，1-9 对应 Heading 1-9 |
| `sections[].content` | string | 该标题下的正文内容 |
| `full_text` | string | 纯文本内容（不含结构化标记），所有段落拼接 |
| `tables` | array | 文档中的表格列表（`table_extract` 模式下） |
| `tables[].index` | integer | 表格在文档中的序号（从 1 开始） |
| `tables[].content` | string/array | 表格内容（格式由 `table_output_format` 决定） |
| `tables[].row_count` | integer | 表格行数 |
| `tables[].col_count` | integer | 表格列数 |
| `metadata` | object | 文档元信息（`meta_extract` 模式下） |

### metadata 子结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `title` | string | 文档标题 |
| `author` | string | 作者 |
| `last_modified_by` | string | 最后修改者 |
| `created` | string | 创建时间 |
| `modified` | string | 最后修改时间 |
| `paragraph_count` | integer | 段落数 |
| `word_count` | integer | 字数（近似值） |
| `table_count` | integer | 表格数量 |
| `file_size` | integer | 文件大小（字节） |

## 处理逻辑

1. **文件获取**：根据 `input_format` 获取 Word 文件二进制数据（Base64 解码或 URL 下载）
2. **文档加载**：使用 python-docx 加载 .docx 文件
3. **文本提取**（`text_extract`）：
   - 遍历文档所有段落，读取 `paragraph.style.name` 判断是标题还是正文
   - 若 `preserve_structure=true`，按标题层级组织为 `sections` 结构
   - 同时拼接所有段落文本为 `full_text`
4. **表格提取**（`table_extract`）：
   - 遍历 `document.tables`，逐表格读取行列内容
   - 按 `table_output_format` 转为 Markdown/HTML/二维数组
5. **元信息提取**（`meta_extract`）：读取 `document.core_properties` 获取文档属性
6. **结果组装**：合并各模式的输出结果

## 输入示例

```json
{
  "file_data": "UEsDBBQAAAAIAGRhZ1kAAAAAAAAAAA...",
  "input_format": "base64",
  "parse_type": [
    {"parsetype": "text_extract"},
    {"parsetype": "table_extract"},
    {"parsetype": "meta_extract"}
  ],
  "table_output_format": "markdown",
  "preserve_structure": true
}
```

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "sections": [
      {
        "heading": "第一章 总则",
        "level": 1,
        "content": "本制度适用于信用卡业务的日常管理，旨在规范业务流程、防范风险。"
      },
      {
        "heading": "第一节 适用范围",
        "level": 2,
        "content": "本制度适用于总行及各分支行的信用卡业务部门。"
      },
      {
        "heading": "第二章 申请与审批",
        "level": 1,
        "content": "信用卡申请需提供以下材料..."
      }
    ],
    "full_text": "第一章 总则\n本制度适用于信用卡业务的日常管理...\n第一节 适用范围\n本制度适用于...",
    "tables": [
      {
        "index": 1,
        "content": "| 序号 | 材料名称 | 是否必须 |\n| --- | --- | --- |\n| 1 | 身份证复印件 | 是 |\n| 2 | 收入证明 | 是 |",
        "row_count": 3,
        "col_count": 3
      }
    ],
    "metadata": {
      "title": "信用卡业务管理制度",
      "author": "合规部",
      "last_modified_by": "张三",
      "created": "2024-06-15T10:30:00",
      "modified": "2024-12-01T14:22:00",
      "paragraph_count": 156,
      "word_count": 12800,
      "table_count": 5,
      "file_size": 524288
    }
  }
}
```

## 依赖说明

| 库名 | 用途 | 说明 |
| --- | --- | --- |
| python-docx | Word 文档解析 | 读取 .docx 格式文件的标准库 |

注：仅支持 .docx 格式（Office Open XML），不支持旧版 .doc 格式。

## 使用场景

1. **AI 阅读**：上传 Word 文档后自动提取全文和表格，供下游 LLM 进行问答
2. **知识库入库**：Word 文档结构化提取后传入 knowledge_generator 算子进行知识切分，标题层级可用于切分锚点
3. **文档解析**：提取 Word 中的表格数据用于结构化分析

## 目录结构（计划）

```text
word_parser_1_0_0/
├── main.py         # 算子入口，参数校验与异常处理
├── core.py         # Word 解析核心逻辑（文本提取、表格识别、元信息读取）
├── response.py     # 响应结构与错误码
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```
