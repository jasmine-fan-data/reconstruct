# image_parser — 图片解析算子

## 功能说明
对输入的图像数据进行多模态解析，支持图片内容理解（生成描述）、纯文本提取以及结构化表格提取，以便下游大模型或业务流程进一步处理与分析图像信息。

## 输入参数

| 参数名               | 类型   | 是否必填 | 默认值           | 取值范围                                                          | 说明                                                         | 来源              |
|---------------------| ------ | -------- | ---------------- | ----------------------------------------------------------------- | ------------------------------------------------------------ | ----------------- |
| `image_data`        | string | 是       | 无               | -                                                                 | 图像数据，支持多种格式（如 Base64 编码字符串或可访问的 URL 等） | 上游传入          |
| `parse_type`        | array  | 否       | `["text_extract"]` | `general_summary`（内容理解）, `text_extract`（文字提取）, `table_extract`（表格提取） | 解析类型（支持多选配置）                                     | 本轮配置          |
| `input_format`      | string | 是       | 无               | -                                                                 | 输入数据的格式配置（如指定数据源类型：url/base64 等）        | 本轮配置          |
| `image_service`     | json   | 是       | 无               | -                                                                 | 多模态/视觉模型服务连接信息                                   | 本轮配置          |
| `storage_service`   | json   | 是       | 无               | -                                                                 | 对象存储服务连接信息（用于保存或读取图像文件）                | 本轮配置          |

### 子参数说明
#### `parse_type` 预定义类型
| 类型值             | 说明                                                                 |
|--------------------| -------------------------------------------------------------------- |
| `general_summary`  | 图片内容理解，生成对图像整体内容的自然语言描述摘要                   |
| `text_extract`     | 纯文本提取，识别并提取出图片中的所有文字内容                         |
| `table_extract`    | 结构化表格提取，识别图片中的表格结构，并转化为 Markdown/HTML 格式    |

#### `image_service` 子结构
| 子参数名   | 类型   | 是否必填 | 说明                     |
|------------| ------ | -------- | ------------------------ |
| `base_url` | string | 是       | 多模态模型服务接口地址   |
| `api_key`  | string | 是       | 模型调用密钥             |
| `model_name`| string| 是       | 调用的多模态模型名称     |

#### `storage_service` 子结构
| 子参数名    | 类型    | 是否必填 | 说明                     |
|-------------| ------- | -------- | ------------------------ |
| `endpoint`  | string  | 是       | 存储服务端点地址         |
| `access_key`| string  | 是       | 存储服务访问密钥         |
| `secret_key`| string  | 是       | 存储服务秘钥             |
| `bucket_name`| string | 是       | 存储桶名称               |
| `image_path`| string  | 是       | 图片文件存储路径         |
| `secure`    | boolean | 是       | 是否启用 HTTPS 安全连接  |

## 输入示例
```json
{
  "image_data": "znwd1/image_sample.jpg",
  "parse_type":[
    {"parsetype":"general_summary"},
    {"parsetype":"text_extract"},
    {"parsetype":"table_extract"}
  ],
  "input_format": "url",
  "image_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "gpt-4o"
  },
  "storage_service": {
    "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
    "access_key": "your-access-key",
    "secret_key": "your-secret-key",
    "bucket_name": "znwd-images",
    "image_path": "completion/images/image_sample.jpg",
    "secure": true
  }
}
```
## 输出格式

返回包含 parser_info（解析结果集合）字段的 JSON 结果：

```json
{
  "parser_info": {
    "parser_summary": "这是一张餐饮行业的增值税普通发票扫描件，主要包含了商户名称、开票日期、消费明细以及总金额等信息。",
    "parser_text": "发票代码：011002300111\n发票号码：12345678\n开票日期：2023年10月24日\n价税合计（大写）：壹佰贰拾捌元伍角整\n（小写）：128.50",
    "parser_table":[
     {"parser_tab":"| 货物或应税劳务、服务名称 | 规格型号 | 单位 | 数量 | 单价 | 金额 |\n| --- | --- | --- | --- | --- | --- |\n| 餐饮服务*餐费 | 无 | 份 | 1 | 128.50 | 128.50 |"}
    ]
  }
}
```
