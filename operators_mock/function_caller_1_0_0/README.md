#### 3.2.3 函数调用算子

**算子名称：** `function_caller`

**功能说明：** 使用LLM的Function Call能力，根据用户问题和指标映射结果，自动识别所有涉及的场景，为每个场景规划API调用方案并提取函数参数。支持5个场景（财务分析、财务客群、同业、管会、监管）的自动处理，每个场景选择最合适的一个函数。支持通过 `sense_list` 参数进行用户权限控制，过滤不允许查询的口径。

**输入参数：**

| 参数名             | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                   | 来源                         |
| ------------------ | ------ | -------- | ------ | -------- | ------------------------------------------------------ | ---------------------------- |
| `rewritten_query`  | string | 否       | 无     | -        | 问题重写后的输入                                       | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array  | 否       | 无     | -        | 问题扩展后的输入                                       | 上游传入（来自重写扩展算子） |
| `messages`         | array  | 是       | 无     | -        | 用户的原始输入                                         | 上游传入（来自用户原始对话） |
| `mapped_indices`   | array  | 是       | 无     | -        | 指标映射结果（包含场景信息）                           | 上游传入（来自指标映射算子） |
| `emp_id`           | string | 是       | 无     | -        | 员工ID                                                 | 本轮配置                     |
| `sense_list`       | array  | 否       | []     | -        | 允许查询的口径列表，为空或不传参时代表可以查询所有口径 | 本轮配置                     |
| `custom_scenes`    | array  | 否       | []     | -        | 自定义场景函数识别配置列表，支持用户扩展新的业务场景   | 本轮配置                     |
| `llm_service`      | json   | 是       | 无     | -        | LLM服务连接信息                                        | 本轮配置                     |

**输入示例：**

```json
{
  "messages": [
    {
      "role": "user",
      "content": "今年零售业的营业利润和通用设备制造业的营业收入"
    }
  ],
  "expanded_queries": [],
  "rewritten_query": "2023年零售业的营业利润和通用设备制造业的营业收入怎么样？",
  "mapped_indices": [
    {
      "kpi_name": "营业利润行业均值",
      "kpi_id": "COCAZ00010013BA1001M_001",
      "scene": "cwfx_index",
      "scene_name": "上市公司标准值口径",
      "metadata": {
        "knowledge_content": "营业利润行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_001",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元"
      }
    },
    {
      "kpi_name": "营业收入行业均值",
      "kpi_id": "COCAZ00010013BA1001M_002",
      "scene": "cwfx_index",
      "scene_name": "上市公司标准值口径",
      "metadata": {
        "knowledge_content": "营业收入行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_002",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元"
      }
    }
  ],
  "emp_id": "12056243",
  "sense_list": [
    {"sense": "cwfx_index"},
    {"sense": "ncma_index"}
  ],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  }
}
```

**sense_list 参数说明：**

- **不设置或设置为空列表** `[]`：允许查询所有口径（cwfx、cwfxkq、tj_ty、ncma、jg）
- **设置具体口径**：只允许查询指定口径，其他口径的指标会被过滤
  - 示例：`[{"sense": "cwfx_index"}, {"sense": "ncma_index"}]` - 只允许查询财务分析和管会口径
  - 示例：`[{"sense": "cwfx_index"}]` - 只允许查询财务分析口径
- **口径格式**：支持 `cwfx_index` 或 `cwfx` 两种格式（算子内部会自动标准化）

**custom_scenes 参数说明：**

支持传入自定义场景配置列表，每个元素包含以下字段：

| 字段名          | 类型   | 是否必填 | 说明                                                                      |
| --------------- | ------ | -------- | ------------------------------------------------------------------------- |
| `scene_id`      | string | 是       | 场景唯一标识（英文），用于匹配 mapped_indices 中的 scene 字段，如 `my_scene` |
| `scene_name`    | string | 是       | 场景显示名称                                                              |
| `functions`     | string | 是       | OpenAI Function Calling 格式的函数定义JSON字符串（key=函数名）              |
| `few_shots`     | string | 否       | 示例问答对JSON字符串（key=函数名）                                          |
| `system_prompt` | string | 是       | 系统提示词模板，支持变量 `{function_list}`, `{few_shots}` 等                |
| `user_prompt`   | string | 否       | 用户提示词模板，默认：用户问题：`{query_input}`\n参考指标：`{index_list}`\n回答： |

**custom_scenes 示例：**

```json
[
  {
    "scene_id": "my_custom_scene",
    "scene_name": "自定义场景",
    "functions": "{\"get_custom_data\": {\"type\": \"function\", \"function\": {\"name\": \"get_custom_data\", \"description\": \"自定义查询函数\", \"parameters\": {\"type\": \"object\", \"properties\": {\"param1\": {\"type\": \"string\", \"description\": \"参数1\"}, \"param2\": {\"type\": \"string\", \"description\": \"参数2\"}}, \"required\": [\"param1\"]}}}}",
    "few_shots": "{\"get_custom_data\": [{\"用户问题\": \"查询示例\", \"参考指标\": [\"指标A\"], \"回答\": {\"function\": \"get_custom_data\", \"parameters\": {\"param1\": \"value\"}}}]}",
    "system_prompt": "你是自定义场景专家。\n\n## 函数列表:\n{function_list}\n\n## 样例:\n{few_shots}"
  }
]
```

**输出参数：**

| 参数名            | 类型  | 说明                                       |
| ----------------- | ----- | ------------------------------------------ |
| `function_params` | array | 提取的函数参数列表，包含所有场景的函数调用 |

**function_params 结构说明：**

每个元素包含：

- `function`: 函数名称（如 get_index_cwfx）
- `arguments`: 函数参数字典（结构不固定，转字符串）
- `scene`: 该函数所属的场景标识（如 cwfx、cwfxkq等）

**function_params 结构（财务分析场景示例）：**

```json
[
  {
    "function": "get_index_cwfx",
    "arguments": "{\"kpi_name\": \"营业利润行业均值\", \"statis_dt\": \"20231231\", \"hy_name\": \"零售业\", \"cust_scale_name\": \"\", \"idx_val\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"万元\"}",
    "scene": "cwfx_index"
  }
]
```

**输出示例（多场景）：**

```json
{
  "function_params": [
    {
      "function": "get_index_cwfx",
      "arguments": "{\"kpi_name\": \"营业利润行业均值\", \"statis_dt\": \"20231231\", \"hy_name\": \"零售业\", \"cust_scale_name\": \"\", \"idx_val\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"万元\"}",
      "scene": "cwfx_index"
    }
  ]
}
```

