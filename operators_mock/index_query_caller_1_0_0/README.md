#### 3.2.5 查询调用算子

**算子名称：** `index_query_caller`

**功能说明：** 调用指标查询接口获取数据，支持MDI和安鲸两种接口，处理接口返回码、异常、权限判断，支持降级重试机制。对返回结果进行指标反查、筛选过滤、名称标准化处理。

**输入参数：**

| 参数名             | 类型    | 是否必填 | 默认值 | 取值范围 | 说明                                   | 来源                           |
| ------------------ | ------- | -------- | ------ | -------- | -------------------------------------- | ------------------------------ |
| `api_requests`     | array   | 是       | 无     | -        | API接口请求参数列表                    | 上游传入（来自参数标准化算子） |
| `entities_mapping` | string  | 否       | {}     | -        | 实体参数字典（用于结果反查和名称映射） | 上游传入（来自参数标准化算子） |
| `emp_id`           | string  | 是       | 无     | -        | 员工ID（权限控制和日志追踪）           | 本轮配置                       |
| `mdi_service`      | object  | 是       | 无     | -        | MDI ESF API服务配置                    | 本轮配置                       |
| `ggxx_service`     | object  | 是       | 无     | -        | 安鲸 ESF API服务配置                   | 本轮配置                       |
| `call_esf_url`     | string  | 是       | 无     | -        | ESF边车服务地址                        | 本轮配置                       |
| `max_retry`        | integer | 否       | 3      | 1-5      | 最大重试次数（用于日期降级）           | 本轮配置                       |
| `enable_fallback`  | boolean | 否       | true   | -        | 是否启用降级策略（日期回退）           | 本轮配置                       |

**mdi_service 结构：**

```json
{
  "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
  "source_sys_id": "03650004",
  "consumer_id": "05600004",
  "rule_name": "get_mdi_index",
  "token": "mdi_token_xxxx"
}
```

**ggxx_service 结构：**

```json
{
  "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
  "source_sys_id": "03650005",
  "consumer_id": "05600005",
  "rule_name": "get_ggxx_index",
  "token": "ggxx_token_yyyy"
}
```

**输入示例：**

```json
{
        "api_requests": [
        {
            "function": "get_index_cwfxkq",
            "request_type": "mdi",
            "api_params": "{\"mdiId\": \"COCAZ00010013BA1001M\", \"selectWD\": \"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\", \"selectDL\": \"000\", \"whereParam\": {\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}, \"orderBy\": \"\", \"limit\": \"\"}}",
            "scene": "cwfx_index"
        },
        {
            "function": "get_index_cwfxkq",
            "request_type": "ggxx",
            "api_params": "{\"indexId\": \"NCMA_001\", \"selectFields\": \"idx_name,idx_cd,branch_name,branch_cd,idx_dt\", \"queryConditions\": {\"idx_cd\": \"NCMA_001\", \"branch_cd\": \"BR001\", \"idx_dt\": \"2023-12-31\"}, \"orderBy\": \"\", \"limit\": 100}}",
            "scene": "ncma_index"
        }
        ],
        "entities_mapping": "{\"entities_mapping\": {\"index_dict\": {\"流动资产周转率客群均值\": \"COCAZ00010013BA1001M_001\", \"某管会指标\": \"NCMA_001\"}}}",
        "emp_id": "12056243",
        "mdi_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "get_mdi_index",
            "token": "mdi_token_xxxx"
        },
        "ggxx_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
            "source_sys_id": "03650005",
            "consumer_id": "05600005",
            "rule_name": "get_ggxx_index",
            "token": "ggxx_token_yyyy"
        },
        "call_esf_url": "http://localhost:8080",
        "max_retry": 3,
        "enable_fallback": True
    }
```

**输出参数：**

| 参数名         | 类型  | 说明                                               |
| -------------- | ----- | -------------------------------------------------- |
| `query_result` | array | 经过指标反查、筛选过滤、名称标准化后的查询结果列表 |

**query_result 数组元素结构：**

| 字段名         | 类型   | 说明                                                         |
| -------------- | ------ | ------------------------------------------------------------ |
| `request_type` | string | 接口类型（mdi/ggxx）                                         |
| `scene`        | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）                        |
| `data`         | array  | 标准化后的数据列表，字段名已映射为中文（如"指标名"、"指标值"等），（因为结构不固定，因此是将object转成string） |

**说明：**

- 算子内部会根据 `entities_mapping` 参数进行指标反查，将指标ID映射回指标名称
- 根据不同场景对字段进行标准化映射（如 `idx_name` → `指标名`，`COCAZ00010013BA1001M` → `指标值`）
- 自动过滤无效数据（如指标值为 null 的记录）
- 支持 Mock 模式，通过环境变量 `USE_MOCK=true` 启用（默认启用，方便测试）

**输出示例：**

```json
{
  "code": 200,
  "msg": "success",
  "data": {
    "query_result": [
      {
        "request_type": "mdi",
        "scene": "cwfx",
        "data": "[{\"kpi_name\":\"流动资产周转率客群均值\",\"kpi_value\":\"2.35%\",\"industry_name\":\"通用设备制造业\",\"cust_scale_name\":\"中型\",\"statis_dt\":\"2024-12-31\"},{\"kpi_name\":\"流动资产周转率客群均值\",\"kpi_value\":\"2.78%\",\"industry_name\":\"通用设备制造业\",\"cust_scale_name\":\"中型\",\"statis_dt\":\"2023-12-31\"}]"
      },
      {
        "request_type": "ggxx",
        "scene": "ncma",
        "data": "[]"
      }
    ]
  }
}
```

