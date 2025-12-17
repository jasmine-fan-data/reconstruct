## 算子规范

以 data_filter 算子包的开发为例，阐述基本开发要求：Python版本要求为3.10.16，依赖只能使用镜像预装提供的。

## 1. 算子目录结构

```ini
data_filter
├── core.py        // 核心实现逻辑【可以是多个文件，名称随意】
├── main.py        // 主程序，里面提供 run() 函数作为入口【文件名固定为 main.py，入口函数统一为run()】
└── operator.yml   // 算子描述文件，里面是算子基本信息以及输入输出的描述【需要与run()的实际输入输出一致】
```

## 2. 算子描述文件

```yml
operator_name: "data_filter"
operator_desc: "筛选过滤算子，对候选文档执行相关性判断和合规筛选，确保最终答案内容准确、安全"
operator_version: "v1.0.0"

input_params:
  - param_id: "candidate_docs"
    param_name: "候选文档列表"
    desc: "上游传入的候选文档列表"
    data_type: "array"
    type: "TYPE_FORM_LIST"
    default_value: null
    number_range: {}
    options: []
    multiple: false
    placeholder: "请输入候选文档列表"
    required: true
    disabled: false
    preview: true
    items:
      - param_id: "doc_id"
        param_name: "文档ID"
        desc: "文档唯一标识"
        data_type: "string"
        type: "TYPE_INPUT"
        default_value: null
        number_range: {}
        options: []
        multiple: false
        placeholder: "文档唯一标识"
        required: true
        disabled: false
        preview: true
        items: []
      - param_id: "chunk_id"
        param_name: "片段ID"
        desc: "文档片段唯一ID"
        data_type: "string"
        type: "TYPE_INPUT"
        default_value: null
        number_range: {}
        options: []
        multiple: false
        placeholder: "文档片段唯一ID"
        required: true
        disabled: false
        preview: true
        items: []
      - param_id: "content"
        param_name: "内容"
        desc: "文档片段内容"
        data_type: "string"
        type: "TYPE_TEXTAREA"
        default_value: null
        number_range: {}
        options: []
        multiple: false
        placeholder: "文档片段内容"
        required: true
        disabled: false
        preview: true
        items: []
      - param_id: "corpus"
        param_name: "上下文内容"
        desc: "文档片段带上下文的内容"
        data_type: "string"
        type: "TYPE_TEXTAREA"
        default_value: null
        number_range: {}
        options: []
        multiple: false
        placeholder: "文档片段带上下文的内容"
        required: false
        disabled: false
        preview: true
        items: []
      - param_id: "source_file"
        param_name: "来源文件"
        desc: "文档来源文件"
        data_type: "string"
        type: "TYPE_INPUT"
        default_value: null
        number_range: {}
        options: []
        multiple: false
        placeholder: "文档来源文件"
        required: false
        disabled: false
        preview: true
        items: []
  - param_id: "filter_types"
    param_name: "过滤类型"
    desc: "过滤类型（复选），用于控制过滤模式"
    data_type: "array"
    type: "TYPE_CHECKBOX"
    default_value: ["relevance", "compliance"]
    number_range: {}
    options:
      - key: "relevance"
        value: "相关性过滤"
      - key: "compliance"
        value: "合规性过滤"
    multiple: true
    placeholder: "请选择过滤类型"
    required: true
    disabled: false
    preview: true
    items: []

output_params:
  - param_id: "candidate_docs"
    param_name: "候选文档列表"
    desc: "通过全部过滤后保留下来的候选文档列表"
    data_type: "array"
    type: "TYPE_FORM_LIST"
    items:
      - param_id: "doc_id"
        param_name: "文档ID"
        desc: "文档唯一标识"
        data_type: "string"
        type: "TYPE_INPUT"
        items: []
      - param_id: "chunk_id"
        param_name: "片段ID"
        desc: "文档片段唯一ID"
        data_type: "string"
        type: "TYPE_INPUT"
        items: []
      - param_id: "content"
        param_name: "内容"
        desc: "文档片段内容"
        data_type: "string"
        type: "TYPE_TEXTAREA"
        items: []
      - param_id: "corpus"
        param_name: "上下文内容"
        desc: "文档片段带上下文的内容"
        data_type: "string"
        type: "TYPE_TEXTAREA"
        items: []
      - param_id: "source_file"
        param_name: "来源文件"
        desc: "文档来源文件"
        data_type: "string"
        type: "TYPE_INPUT"
        items: []
```

## 3. 参数含义说明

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
      "placeholder": "请输入原始查询语句",     // string类型，输入框占位文本【看看是否需要】
      "required": true,                     // boolean类型，是否必填
      "disabled": false,                    // boolean类型，是否禁止编辑【看看是否需要】
      "preview": true,                      // boolean类型，是否在前端显示（有些参数是不需要在编排时用户输入的，来自上游节点）
      "items": []                           // array类型，子项参数列表（跟外层是保持一致的，type为TYPE_FORM_LIST生效）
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
          "key": "clarification",          // string类型，选项值
          "value": "澄清重写"               // string类型，选项显示文本
        },
        {
          "key": "expansion",              // string类型，选项值
          "value": "扩展重写"               // string类型，选项显示文本
        },
        {
          "key": "simplification",         // string类型，选项值
          "value": "简化重写"               // string类型，选项显示文本
        }
      ],
      "multiple": false,                   // boolean类型，下拉框是否多选（type为TYPE_SELECT生效）
      "placeholder": "请选择重写模式",       // string类型，输入框占位文本
      "required": true,                    // boolean类型，是否必填
      "disabled": false,                   // boolean类型，是否禁止编辑
      "preview": true,                     // boolean类型，是否在前端显示（有些参数是不需要在编排时用户输入的，来自上游节点）
      "items": []                          // array类型，子项参数列表（跟外层是保持一致的，type为TYPE_FORM_LIST生效）
    }
  ],
  "output_params": [
    {
      "param_id": "rewritten_query",       // string类型，参数标识（返回值的key）
      "param_name": "重写后的查询",          // string类型，参数显示名称（前端展示）
      "desc": "经过重写处理后的查询语句",      // string类型，参数说明
      "data_type": "string",               // string类型，数据类型
      "type": "TYPE_TEXTAREA",             // string类型，前端控件类型
      "items": []                          // array类型，子项参数列表
    }
  ]
}
```

type枚举表（前端使用）：

| 序号 | 类型标识       | 显示类型 | 说明           |
| ---- | :------------- | :------- | :------------- |
| 1    | TYPE_NUMBER    | 数字     | 数值输入框     |
| 2    | TYPE_INPUT     | 文本     | 单行文本输入框 |
| 3    | TYPE_TEXTAREA  | 文本域   | 多行文本输入框 |
| 4    | TYPE_SELECT    | 下拉框   | 单选下拉选择框 |
| 5    | TYPE_RADIO     | 单选框   | 单选按钮组     |
| 6    | TYPE_CHECKBOX  | 复选框   | 多选框         |
| 7    | TYPE_FORM_LIST | 表单组合 | 动态表单列表   |

注：TYPE_FORM_LIST 类型为嵌套结构，内层与外层保持结构一致。

## 4. 公共服务接入

涉及公共服务的，必须要遵循以下格式规范，字段名不能随意变动。平台接入时，会根据平台接入的服务，将其处理成下拉框形式，往options做填充。

[1] LLM服务

```json
"llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
}
```

[2] Embedding服务

```json
"embedding_service": {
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
    "TRS_DATABASE_IP": "127.0.0.1",
    "TRS_DATABASE_PORT": 19530,
    "TRS_DATABASE_USER": "root",
    "TRS_DATABASE_PD": "xxxx",
    "TRS_DATABASE_DB": "xxxx"
    "TRS_DATABASE_LICENSE": "xxxx"
}
```

含义说明：

| 序号 | 配置项               | 说明     |
| ---- | -------------------- | -------- |
| 1    | TRS_DATABASE_IP      | IP地址   |
| 2    | TRS_DATABASE_PORT    | 端口     |
| 3    | TRS_DATABASE_USER    | 用户名   |
| 4    | TRS_DATABASE_PD      | 密码     |
| 5    | TRS_DATABASE_DB      | schema名 |
| 6    | TRS_DATABASE_LICENSE | 许可证   |

##  