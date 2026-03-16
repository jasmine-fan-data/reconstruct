## 算子开发规范

## 1. 算子开发要求

1、Python版本要求为3.10.16，依赖只能使用镜像预装提供的，见 pyproject.toml，如要调整依赖，请联系管理员。

2、算子开发遵循高内聚、低耦合的设计理念，每个算子包都是可以独立运行的，不要将公共方法或配置放到外面。

3、算子开发时不要有硬编码，要适配各环境的运行，引用路径时不要写绝对路径，要以如下这种方式写相对路径。

```python
current_dir = os.path.dirname(os.path.abspath(__file__))   # 当前代码文件的所在目录（与程序在哪一级运行无关）
print(os.path.join(current_dir, '../config/config.py'))    # 基于当前代码文件的所在目录来写相对路径（./当前级 ../上级）
```

4、算子的引包方式，应当采用相对路径的方式，不要使用绝对路径。算子的返回值带一层code、data、msg封装。

```python
from log import logger
from core import _call_llm
from response import ResponseCode, ResponseMessage
```

注：对于异常情况，建议在msg将用于定位问题的具体报错抛出来，不要笼统，平台运行编排时会将其可视化展现出来。

5、接入的模型服务、知识库等信息，不要写死在代码里，应该暴露为输入传参，按统一规定，动态获取连接信息。

6、输入参数如果是数组类型，需要用 [{"key":"value"},{"key":"value"}] 格式来写，不要直接用 ["value","value"] 形式。

7、"llm_service", "embedding_service", "rerank_service", "vector_store"作为公共服务保留字段，其他含义请勿使用。

8、一定要有符合格式规范的算子描述文件 operator.yml，它将用于平台页面上的参数动态渲染、参数格式校验判断。

9、一定要在根目录有main.py（名不能变），里面用run()函数作为入口，否则执行器找不到运行入口，无法运行算子。

10、在根目录撰写 README.md，这个主要包含“功能说明、输入参数、输入示例、输出参数、输出示例”等内容。

11、使用 logger 来打印日志，而不要使用 print 方法，算子通过执行器执行时，前者可以获取到而后者偶去不到。

12、算子包的编码（例如query_rewriter），需要遵循 Python 库的命名规范，不要出现空格、大写字母、“-”符号。

## 2. 算子目录结构

```ini
query_rewriter
├── core.py        // 核心实现逻辑【可以是多个文件，名称随意】
├── main.py        // 主程序，里面提供 run() 函数作为入口【文件名固定为 main.py，入口函数统一为run()】
├── operator.yml   // 算子描述文件，里面是算子基本信息以及输入输出的描述【需要与run()的实际输入输出一致】
└── README.md      // 算子说明文档
```

## 3. 算子描述文件

**描述文件示例：**

```yml
operator_name: "重写扩展算子"
operator_code: "query_rewriter"
operator_desc: "对多轮对话进行查询改写和扩展，提升检索效果"
operator_version: "1.0.0"

input_params:
  - param_id: "messages"
    param_name: "多轮对话消息"
    desc: "用户输入消息历史，含上下文对话"
    data_type: "array"
    type: "TYPE_FORM_LIST"
    default_value: []
    number_range: {}
    options: []
    multiple: false
    placeholder: "请输入对话消息列表"
    required: true
    disabled: false
    preview: false
    items:
      - param_id: "role"
        param_name: "角色"
        desc: "消息发送者角色"
        data_type: "string"
        type: "TYPE_SELECT"
        default_value: "user"
        number_range: {}
        options: [
          {"name": "system", "value": "system"},
          {"name": "user", "value": "user"},
          {"name": "assistant", "value": "assistant"}
        ]
        multiple: false
        placeholder: "请选择角色"
        required: true
        disabled: false
        preview: false
        items: []
      - param_id: "content"
        param_name: "内容"
        desc: "消息内容"
        data_type: "string"
        type: "TYPE_TEXTAREA"
        default_value: ""
        number_range: {}
        options: []
        multiple: false
        placeholder: "消息内容"
        required: true
        disabled: false
        preview: false
        items: []

  - param_id: "llm_service"
    param_name: "LLM服务配置"
    desc: "使用的大模型连接信息"
    data_type: "object"
    type: "TYPE_SELECT"
    default_value: {}
    number_range: {}
    options: []
    multiple: false
    placeholder: "请输入LLM服务配置"
    required: true
    disabled: false
    preview: true
    items:
      - param_id: "base_url"
        param_name: "服务地址"
        desc: "LLM服务地址"
        data_type: "string"
        type: "TYPE_INPUT"
        default_value: ""
        number_range: {}
        options: []
        multiple: false
        placeholder: "LLM服务地址"
        required: true
        disabled: false
        preview: true
        items: []
      - param_id: "api_key"
        param_name: "API密钥"
        desc: "API密钥"
        data_type: "string"
        type: "TYPE_INPUT"
        default_value: ""
        number_range: {}
        options: []
        multiple: false
        placeholder: "API密钥"
        required: true
        disabled: false
        preview: true
        items: []
      - param_id: "model_name"
        param_name: "模型名称"
        desc: "模型名称"
        data_type: "string"
        type: "TYPE_INPUT"
        default_value: ""
        number_range: {}
        options: []
        multiple: false
        placeholder: "模型名称"
        required: true
        disabled: false
        preview: true
        items: []

  - param_id: "rewrite_rounds"
    param_name: "重写轮次"
    desc: "问题重写使用的消息轮数"
    data_type: "integer"
    type: "TYPE_NUMBER"
    default_value: 1
    number_range:
      min: 1
      max: 5
    options: []
    multiple: false
    placeholder: "请输入重写轮次"
    required: false
    disabled: false
    preview: true
    items: []

  - param_id: "expand_size"
    param_name: "扩展查询数量"
    desc: "生成的扩展查询数量"
    data_type: "integer"
    type: "TYPE_NUMBER"
    default_value: 3
    number_range:
      min: 1
      max: 10
    options: []
    multiple: false
    placeholder: "请输入扩展查询数量"
    required: false
    disabled: false
    preview: true
    items: []

output_params:
  - param_id: "rewritten_query"
    param_name: "改写后的主查询"
    desc: "改写后的主查询"
    data_type: "string"
    type: "TYPE_INPUT"
    options: []
    items: []

  - param_id: "expanded_queries"
    param_name: "扩展查询列表"
    desc: "LLM生成的扩展查询列表"
    data_type: "array"
    type: "TYPE_FORM_LIST"
    options: []
    items:
      - param_id: "query"
        param_name: "扩展查询"
        desc: "生成的扩展查询内容"
        data_type: "string"
        type: "TYPE_INPUT"
        options: []
        items: []
```

**参数含义说明：**

```json
{
  "input_params": [
    {
      "param_id": "original_query",        // string类型，参数标识（传参key）
      "param_name": "原始查询",             // string类型，参数显示名称（前端展示）
      "desc": "用户输入的原始查询语句",        // string类型，参数说明
      "data_type": "string",               // string类型，数据类型
      "type": "TYPE_TEXTAREA",             // string类型，前端控件类型
      "default_value": "",                 // string类型，参数默认值（与data_type匹配）
      "number_range": {                    // object类型，数值范围（type为TYPE_NUMBER类型生效）
        "min": 1,                              // number类型，最小值
        "max": 99                              // number类型，最大值
      },
      "options": [],                        // array类型，下拉框选项列表（type为TYPE_SELECT生效，里面是{key,value})
      "multiple": false,                    // boolean类型，下拉框是否多选（type为TYPE_SELECT生效）
      "placeholder": "请输入原始查询语句",     // string类型，输入框占位文本
      "required": true,                     // boolean类型，是否必填
      "disabled": false,                    // boolean类型，是否禁止编辑
      "preview": true,                      // boolean类型，是否在前端显示（有些参数是不需要在编排时用户输入的，来自上游节点）
      "items": []                           // array类型，子项参数列表（跟外层是保持一致的，type为TYPE_FORM_LIST、TYPE_FORM_OBJECT生效）
    },
    {
      "param_id": "rewrite_mode",          // string类型，参数标识（传参key）
      "param_name": "重写模式",             // string类型，参数显示名称（前端展示）
      "desc": "选择问题重写的模式",           // string类型，参数说明
      "data_type": "string",               // string类型，数据类型
      "type": "TYPE_SELECT",               // string类型，前端控件类型
      "default_value": "clarification",    // string类型，参数默认值（与data_type匹配）
      "number_range": {                    // object类型，数值范围（type为TYPE_NUMBER类型生效）
        "min": 1,                              // number类型，最小值
        "max": 99                              // number类型，最大值
      },
      "options": [                         // array类型，下拉框选项列表（type为TYPE_SELECT生效，里面是{key,value})
        {
          "name": "clarification",          // string类型，选项值
          "value": "澄清重写"               // string类型，选项显示文本
        },
        {
          "name": "expansion",              // string类型，选项值
          "value": "扩展重写"               // string类型，选项显示文本
        },
        {
          "name": "simplification",         // string类型，选项值
          "value": "简化重写"               // string类型，选项显示文本
        }
      ],
      "multiple": false,                   // boolean类型，下拉框是否多选（type为TYPE_SELECT生效）
      "placeholder": "请选择重写模式",       // string类型，输入框占位文本
      "required": true,                    // boolean类型，是否必填
      "disabled": false,                   // boolean类型，是否禁止编辑
      "preview": true,                     // boolean类型，是否在前端显示（有些参数是不需要在编排时用户输入的，来自上游节点）
      "items": []                          // array类型，子项参数列表（跟外层是保持一致的，type为TYPE_FORM_LIST、TYPE_FORM_OBJECT生效）
    }
  ],
  "output_params": [
    {
      "param_id": "rewritten_query",       // string类型，参数标识（返回值的key）
      "param_name": "重写后的查询",          // string类型，参数显示名称（前端展示）
      "desc": "经过重写处理后的查询语句",      // string类型，参数说明
      "data_type": "string",               // string类型，数据类型
      "type": "TYPE_TEXTAREA",             // string类型，前端控件类型
      "options": [],                       // array类型，下拉框选项列表（type为TYPE_SELECT生效，里面是{key,value})
      "items": []                          // array类型，子项参数列表
    }
  ]
}
```

type枚举表（前端渲染使用）：

| 序号 | 类型标识         | 显示类型 | 说明           |
| ---- | :--------------- | :------- | :------------- |
| 1    | TYPE_NUMBER      | 数字     | 数值输入框     |
| 2    | TYPE_INPUT       | 文本     | 单行文本输入框 |
| 3    | TYPE_TEXTAREA    | 文本域   | 多行文本输入框 |
| 4    | TYPE_SELECT      | 下拉框   | 单选下拉选择框 |
| 5    | TYPE_RADIO       | 单选框   | 单选按钮组     |
| 6    | TYPE_CHECKBOX    | 复选框   | 多选框         |
| 7    | TYPE_FORM_LIST   | 表单列表 | 动态表单列表   |
| 8    | TYPE_FORM_OBJECT | 表单对象 | 动态表单对象   |

注：TYPE_FORM_LIST、TYPE_FORM_OBJECT 类型为嵌套结构，内层与外层保持结构一致。

data_type枚举表（实际数据类型）：

| 序号 | data_type 值 | 说明       | 示例字段           |
| :--- | :----------- | :--------- | :----------------- |
| 1    | `string`     | 字符串类型 | `rewritten_query`  |
| 2    | `float`      | 浮点数类型 | `score`            |
| 3    | `integer`    | 整数类型   | `rewrite_rounds`   |
| 4    | `array`      | 数组类型   | `expanded_queries` |
| 5    | `object`     | 对象类型   | `llm_service`      |
| 6    | `boolean`    | 布尔值类型 | `hit`              |

## 4. 公共服务接入

涉及公共服务的，必须要遵循以下格式规范，字段名不能随意变动。平台接入时，会根据平台接入的服务，将其处理成下拉框形式，往options做填充。

[1] LLM服务

```json
"llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
}
```

[2] Embedding服务

```json
"embedding_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "sk-xxxx",
    "ApiName": "bge-m3-fengxian-new",
}
```

[3] Rerank服务

```json
"rerank_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "sk-xxxx",
    "ApiName": "bge-rerank-fengxian-new",
}
```

[4] 向量检索库

```json
"vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
}
```

含义说明：

| 序号 | 配置项               | 说明     |
| ---- | -------------------- | -------- |
| 1    | TRS_DATABASE_HOSTS   | 连接地址 |
| 2    | TRS_DATABASE_DB      | schema名 |
| 3    | TRS_DATABASE_LICENSE | 许可证   |

## 5. 结果格式返回

所有算子必须遵循统一的返回结构规范，确保算子之间的数据交互一致性和可预测性。

**[1] 返回结构格式**

所有算子的 `run()` 函数必须返回包含以下三个字段的字典：

```python
{
    "code": 200,              # 状态码（int）
    "msg": "请求成功",         # 响应消息（str）
    "data": {...}             # 业务数据（dict/list/any）
}
```

字段说明：

- code：状态码，用于标识请求处理结果的状态
- msg：响应消息，提供状态码对应的文字说明或详细错误信息
- data：业务数据，包含算子的实际输出结果，字段结构应与 `operator.yml` 中定义的 `output_params` 一致

**[2] 标准状态码**

定义了以下标准状态码，其中200、206会用于编排里判断算子执行状态。所有算子应优先使用如下定义，可按需扩展。

| 状态码 | 说明         | 使用场景                                                     |
| ------ | ------------ | ------------------------------------------------------------ |
| 200    | 请求成功     | 算子执行成功，返回完整的预期结果                             |
| 206    | 请求部分成功 | 算子部分执行成功，代表着执行存在风险，如多索引检索时部分索引失败 |
| 400    | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则                       |
| 500    | 业务处理失败 | 算子执行过程中发生异常或业务逻辑处理失败                     |

**[3] 标准返回实现**

每个算子目录应包含 `response.py` 文件，定义标准的响应代码和消息常量：

```python
# -*- coding: utf-8 -*-

class ResponseCode(object):
    """响应状态码常量"""
    SUCCESS = 200           # 请求成功
    PARTIAL_SUCCESS = 206   # 请求部分成功
    PARAM_FAIL = 400        # 参数校验失败
    BUSINESS_FAIL = 500     # 业务处理失败


class ResponseMessage(object):
    """响应消息常量"""
    SUCCESS = "请求成功"
    PARTIAL_SUCCESS = "请求部分成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


class ResMsg(object):
    """
    标准响应结构封装（可选使用）
    返回结构格式:
    {
        "code": 200,
        "msg": "请求成功",
        "data": {...},
        ...  # 可扩展字段
    }
    """
```

**[4] 自定义错误代码**

对于需要更细粒度错误分类的算子，可以在 `response.py` 中定义自定义错误代码：

```python
class ResponseCode(object):
    # 标准状态码
    SUCCESS = 200
    PARTIAL_SUCCESS = 206
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500
    
    # 自定义错误代码（建议从 501 开始，避免与标准代码冲突）
    INDEX_CONNECTION_ERROR = 510     # 索引连接错误
    INDEX_NOT_FOUND = 511            # 索引不存在
    INDEX_TIMEOUT = 512              # 索引检索超时
    EMBEDDING_SERVICE_ERROR = 513    # Embedding服务错误
    VECTOR_STORE_ERROR = 514         # 向量库错误
    FILTER_EXPRESSION_ERROR = 515    # 过滤条件表达式错误
    UNKNOWN_ERROR = 599              # 未知错误
```

自定义错误代码规范：

- 自定义的要避免与标准代码（200/206/400/500）冲突
- 4xx 系列的用于客户端错的细分，比如参数校验失败
- 5xx 系列用于服务端错误的细分，如外部服务调用失败、超时等
- 每个自定义错误代码应有清晰的注释说明其含义
- 在 `ResponseMessage` 中同步定义对应的错误消息

**[5] 异常处理要求**

所有算子必须遵循以下异常处理规范：

- 禁止向外抛出异常：算子的 `run()` 函数不得向外部抛出任何异常
- 最外层捕获所有异常：使用 `try-except Exception:` 包裹整个函数逻辑
- 使用 logger 记录异常：使用 `logger.exception()` 记录完整异常堆栈
- 返回标准错误格式：异常时返回 `ResponseCode.BUSINESS_FAIL` 和合适的默认数据
- 提供详细错误信息：在 `msg` 字段中包含具体错误原因，便于问题定位
