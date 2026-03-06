# 数据转换算子（data_transformer）

通用数据转换算子，用于编排流程中对传入数据进行格式互转与编码转换。

## 功能边界

- **格式互转**：str/JSON/XML/CSV 之间的转换
- **编码转换**：Base64、URL 编码与解码
- **输出**：始终为字符串 `output_data`，便于下游节点使用

## 输入参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| input_data | string | 是 | 待转换的输入字符串 |
| transform_type | string | 是 | 转换类型，见下表 |
| transform_config | string (JSON) | 否 | 类型相关配置，默认 `{}` |

## 转换类型与 transform_config 说明

### 格式互转

| transform_type | 说明 | transform_config 示例 |
|----------------|------|------------------------|
| str_to_json | 解析 JSON 字符串并重新序列化（校验与规范化） | `{"indent": 2, "ensure_ascii": false, "sort_keys": false}` |
| json_to_str | 将 JSON 字符串格式化为带缩进/排序的字符串 | `{"indent": 2, "ensure_ascii": false, "sort_keys": false}` |
| json_to_xml | JSON 转 XML 字符串 | `{"root_element": "root", "item_element": "item"}` |
| xml_to_json | XML 字符串转 JSON 字符串 | `{"indent": 2, "ensure_ascii": false}` |
| json_to_csv | JSON 数组（元素为对象）转 CSV | `{"delimiter": ",", "include_header": true, "fields": ["col1", "col2"]}` |
| csv_to_json | CSV 转 JSON 数组 | `{"delimiter": ",", "has_header": true, "indent": 2}` |

### 编码转换

| transform_type | 说明 | transform_config 示例 |
|----------------|------|------------------------|
| base64_encode | 字符串 Base64 编码 | `{"encoding": "utf-8"}` |
| base64_decode | Base64 解码为字符串 | `{"encoding": "utf-8"}` |
| url_encode | URL 编码 | `{"safe": "", "encoding": "utf-8"}` |
| url_decode | URL 解码 | `{"encoding": "utf-8"}` |

### transform_config 字段说明

- **str_to_json / json_to_str / xml_to_json**
  - `indent`: int，缩进空格数，默认 2；0 或 null 表示不缩进
  - `ensure_ascii`: bool，是否转义非 ASCII，默认 false
  - `sort_keys`: bool，是否按 key 排序，默认 false

- **json_to_xml**
  - `root_element`: str，根元素标签名，默认 "root"
  - `item_element`: str，数组项元素标签名，默认 "item"

- **json_to_csv**
  - `delimiter`: str，列分隔符，默认 ","
  - `include_header`: bool，是否输出表头行，默认 true
  - `fields`: array，列顺序（字段名列表），不传则按首行对象的 key 顺序

- **csv_to_json**
  - `delimiter`: str，列分隔符，默认 ","
  - `has_header`: bool，首行是否为表头，默认 true
  - `indent`: int，输出 JSON 缩进，默认 2

- **base64_encode / base64_decode / url_encode / url_decode**
  - `encoding`: str，字符编码，默认 "utf-8"
  - **url_encode 额外**：`safe`: str，不编码的字符集合，默认 ""

## 输出参数

| 参数 | 类型 | 说明 |
|------|------|------|
| output_data | string | 转换后的字符串结果 |

## 使用示例

**JSON 格式化（带缩进、不转义中文）：**

```json
{
  "input_data": "{\"name\":\"张三\",\"age\":20}",
  "transform_type": "json_to_str",
  "transform_config": "{\"indent\": 2, \"ensure_ascii\": false}"
}
```

**Base64 编码：**

```json
{
  "input_data": "hello",
  "transform_type": "base64_encode",
  "transform_config": "{}"
}
```

**CSV 转 JSON 数组：**

```json
{
  "input_data": "name,age\nAlice,30\nBob,25",
  "transform_type": "csv_to_json",
  "transform_config": "{\"delimiter\": \",\", \"has_header\": true}"
}
```

## 本地运行

在项目根目录下执行：

```bash
uv run python operators_mock/data_transformer_1_0_0/main.py
```

或进入算子目录后（需先激活项目虚拟环境）：

```bash
cd operators_mock/data_transformer_1_0_0
uv run python main.py
```

## 返回格式

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": { "output_data": "..." }
}
```

- **code**：状态码，200 成功、400 参数校验失败、500 业务处理失败
- **msg**：响应消息，失败时包含具体错误原因便于定位
- **data**：业务数据，仅含 `output_data`

## 注意事项

- 算子不向外抛出异常，所有错误通过返回 `code`、`msg` 与默认 `data` 表示
- 输入为空或转换类型非法时返回参数错误（code=400）
- 解析/转换失败（如非法 JSON、非法 XML）时返回业务处理失败（code=500），具体原因在 `msg` 中
- 日志使用标准库 `logging`
