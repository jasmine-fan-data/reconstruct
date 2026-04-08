# excel_parser_1_0_0 -- Excel 解析算子

## 功能说明

对 Excel 文件（.xlsx/.xls）进行数据提取，支持多 Sheet 处理、表头识别、数据类型保留、指定区域读取。适用于 AI 阅读、报表数据分析、知识库入库前的结构化数据提取等场景。

**核心能力：**

1. **多 Sheet 处理**：支持读取指定 Sheet 或全部 Sheet，输出各 Sheet 的独立数据
2. **表头识别**：自动识别或手动指定表头行，输出带列名的结构化数据
3. **区域读取**：支持指定行列范围（如 `A1:D20`），避免读取无关数据
4. **数据类型保留**：保留数值、日期、布尔值等原始数据类型，不做全量字符串化
5. **公式结果读取**：读取公式计算后的缓存值（非公式本身），无需执行公式引擎
6. **空行空列过滤**：自动跳过全空行和全空列，输出有效数据区域

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `file_data` | string | 是 | 无 | - | Excel 文件数据，支持 Base64 编码字符串或可访问的文件 URL | 上游传入 |
| `input_format` | string | 是 | 无 | `base64` / `url` | 输入数据的格式类型 | 本轮配置 |
| `sheet_selection` | string | 否 | `all` | - | Sheet 选择，`all` 读取全部；指定名称如 `Sheet1`；多个用逗号分隔如 `Sheet1,Sheet3`；支持索引如 `0,2`（从 0 开始） | 本轮配置 |
| `cell_range` | string | 否 | 无 | - | 单元格读取范围，如 `A1:D20`。为空时读取有效数据区域全部内容 | 本轮配置 |
| `has_header` | boolean | 否 | `true` | - | 首行是否为表头。为 true 时首行作为列名，为 false 时自动生成列名（col_1, col_2...） | 本轮配置 |
| `skip_empty_rows` | boolean | 否 | `true` | - | 是否跳过全空行 | 本轮配置 |
| `output_format` | string | 否 | `records` | `records` / `markdown` / `array` | 数据输出格式 | 本轮配置 |
| `max_rows` | integer | 否 | 0 | >=0 | 每个 Sheet 最大读取行数（不含表头），0 表示不限制 | 本轮配置 |
| `storage_service` | object | 否 | 无 | - | 对象存储服务连接信息，`input_format=url` 且为对象存储路径时使用 | 本轮配置 |

### 子参数说明

#### `output_format` 格式说明

| 格式值 | 说明 | 输出示例 |
| --- | --- | --- |
| `records` | 每行为一个 JSON 对象，key 为列名 | `[{"姓名": "张三", "年龄": 28}, ...]` |
| `markdown` | Markdown 表格字符串 | `"| 姓名 | 年龄 |\n| --- | --- |\n| 张三 | 28 |"` |
| `array` | 二维数组，首行为列名 | `[["姓名", "年龄"], ["张三", 28], ...]` |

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
| `sheets` | array | 各 Sheet 的解析结果列表 |
| `sheets[].sheet_name` | string | Sheet 名称 |
| `sheets[].sheet_index` | integer | Sheet 索引（从 0 开始） |
| `sheets[].columns` | array[string] | 列名列表 |
| `sheets[].row_count` | integer | 数据行数（不含表头） |
| `sheets[].col_count` | integer | 列数 |
| `sheets[].data` | array/string | 数据内容，格式由 `output_format` 决定 |
| `sheet_names` | array[string] | 文件中所有 Sheet 名称列表 |
| `total_sheets` | integer | 文件中 Sheet 总数 |
| `parsed_sheets` | integer | 实际解析的 Sheet 数 |

## 处理逻辑

1. **文件获取**：根据 `input_format` 获取 Excel 文件二进制数据（Base64 解码或 URL 下载）
2. **文件加载**：使用 openpyxl 加载 .xlsx 文件（`data_only=True` 以读取公式缓存值）
3. **Sheet 选择**：解析 `sheet_selection` 参数，确定需要处理的 Sheet 列表
4. **逐 Sheet 处理**：
   - 确定有效数据区域（若指定 `cell_range` 则用指定范围）
   - 读取表头行（若 `has_header=true`）
   - 逐行读取数据，保留原始数据类型
   - 按 `skip_empty_rows` 过滤空行
   - 按 `max_rows` 截断
5. **格式输出**：按 `output_format` 将数据转为目标格式
6. **结果组装**：组织各 Sheet 结果，附加 Sheet 名称列表和统计信息

## 输入示例

```json
{
  "file_data": "UEsDBBQAAAAIAGRhZ1kAAAAAAAAAAA...",
  "input_format": "base64",
  "sheet_selection": "Sheet1,Sheet3",
  "cell_range": "",
  "has_header": true,
  "skip_empty_rows": true,
  "output_format": "records",
  "max_rows": 100
}
```

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "sheets": [
      {
        "sheet_name": "Sheet1",
        "sheet_index": 0,
        "columns": ["序号", "指标名称", "2024Q1", "2024Q2", "2024Q3", "2024Q4"],
        "row_count": 5,
        "col_count": 6,
        "data": [
          {"序号": 1, "指标名称": "营业收入(亿元)", "2024Q1": 120.5, "2024Q2": 135.2, "2024Q3": 128.8, "2024Q4": 142.1},
          {"序号": 2, "指标名称": "净利润(亿元)", "2024Q1": 25.3, "2024Q2": 28.7, "2024Q3": 26.1, "2024Q4": 31.5},
          {"序号": 3, "指标名称": "不良率(%)", "2024Q1": 1.02, "2024Q2": 0.98, "2024Q3": 1.05, "2024Q4": 0.95},
          {"序号": 4, "指标名称": "拨备覆盖率(%)", "2024Q1": 280.5, "2024Q2": 285.3, "2024Q3": 278.2, "2024Q4": 290.1},
          {"序号": 5, "指标名称": "资本充足率(%)", "2024Q1": 14.2, "2024Q2": 14.5, "2024Q3": 14.1, "2024Q4": 14.8}
        ]
      },
      {
        "sheet_name": "Sheet3",
        "sheet_index": 2,
        "columns": ["分行", "客户数", "存款余额(亿元)"],
        "row_count": 3,
        "col_count": 3,
        "data": [
          {"分行": "上海分行", "客户数": 52000, "存款余额(亿元)": 850.2},
          {"分行": "北京分行", "客户数": 48000, "存款余额(亿元)": 780.5},
          {"分行": "深圳分行", "客户数": 35000, "存款余额(亿元)": 620.8}
        ]
      }
    ],
    "sheet_names": ["Sheet1", "Sheet2", "Sheet3"],
    "total_sheets": 3,
    "parsed_sheets": 2
  }
}
```

## 依赖说明

| 库名 | 用途 | 说明 |
| --- | --- | --- |
| openpyxl | .xlsx 文件解析 | 支持读取 .xlsx 格式，含公式缓存值读取 |

注：仅支持 .xlsx 格式（Office Open XML）。若需支持旧版 .xls 格式，可后续引入 xlrd 库扩展。

## 使用场景

1. **AI 阅读**：上传 Excel 文件后自动提取结构化数据，供下游 LLM 进行数据分析问答
2. **报表分析**：提取 Excel 报表数据，传入后续算子进行指标计算或可视化
3. **数据入库**：Excel 数据提取后用于知识库或数据库的批量导入预处理

## 目录结构（计划）

```text
excel_parser_1_0_0/
├── main.py         # 算子入口，参数校验与异常处理
├── core.py         # Excel 解析核心逻辑（Sheet 读取、数据提取、格式转换）
├── response.py     # 响应结构与错误码
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```
