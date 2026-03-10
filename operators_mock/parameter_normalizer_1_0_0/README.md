#### 3.2.4 参数标准化算子

**算子名称：** `parameter_normalizer`

**功能说明：** 对提取的函数参数进行标准化处理，同时收集实体ID-名称映射关系并构建API请求参数。功能包括：日期格式标准化、行业/机构/客群ID映射、单位转换、实体映射收集、API请求构建（支持MDI和安鲸两种接口）。支持处理多场景的函数参数列表。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                     | 来源                         |
| ------------------- | ------ | -------- | ------ | -------- | -------------------------------------------------------- | ---------------------------- |
| `function_params`   | array  | 是       | 无     | -        | 函数参数列表（每个函数对象包含scene属性）                | 上游传入（来自函数调用算子） |
| `mapped_indices`    | array  | 是       | 无     | -        | 指标映射结果（包含kpi_name到kpi_id的映射，避免重复检索） | 上游传入（来自指标映射算子） |
| `emp_id`            | string | 是       | 无     | -        | 员工ID（用于权限控制）                                   | 本轮配置                     |
| `vector_store`      | json   | 否       | null   | -        | 向量检索库连接信息（可选，用于其他实体ID映射）           | 本轮配置                     |
| `index_config`      | json   | 是       | 无     | -        | 向量库索引（含名称和配置）                               | 本轮配置                     |
| `embedding_service` | json   | 否       | null   | -        | Embedding服务连接信息（可选，用于其他实体ID映射）        | 本轮配置                     |

**function_params 数组元素结构：**

| 字段名      | 类型   | 说明                                                 |
| ----------- | ------ | ---------------------------------------------------- |
| `function`  | string | 函数名称                                             |
| `arguments` | string | 函数参数（因为结构不固定，因此是将object转成string） |
| `scene`     | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）                |

**mapped_indices 数组元素结构：**

| 字段名     | 类型   | 说明                         |
| ---------- | ------ | ---------------------------- |
| `kpi_name` | string | 标准指标名称                 |
| `kpi_id`   | string | 标准指标ID                   |
| `scene`    | string | 场景标识（可选）             |
| `metadata` | object | 指标元数据（包含单位等信息） |

**输入示例：**

```json
{
    "function_params": [
        {
            "function": "get_index_cwfxkq",
            "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
            "scene": "cwfxkq_index"
        }
    ],
    "mapped_indices": [
        {
            "kpi_name": "流动资产周转率客群均值",
            "kpi_id": "gd3c1762d0",
            "scene": "cwfxkq_index",
            "scene_name": "行内客户标准值口径",
            "score": 0.98,
            "metadata": {
                "statis_dt": "20250711",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群指标",
                "label_2_id": "KQZB",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "gd3c1762d0",
                "knowledge_content": "流动资产周转率客群均值",
                "knowledge_sup": "流动资产周转率客群均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
            }
        }
    ],
    "emp_id": "12056243",
    "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "index_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx"
    },
    "index_config": [
        {
            "index_name": "entity_mapping",
            "top_k": 5
        }
    ],
    "embedding_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "AIIfcCptyGtwStmSvc",
        "ApiName": "bge-m3-fengxian-new"
    }
}
```

**输出参数：**

| 参数名             | 类型   | 说明                                                         |
| ------------------ | ------ | ------------------------------------------------------------ |
| `api_requests`     | array  | API请求参数列表（每个请求包含函数名称，便于追踪和调试）      |
| `entities_mapping` | string | 分类的ID-名称映射关系（按实体类型组织，用于结果反查。因为结构不固定，因此是将object转成string） |

**api_requests 数组元素结构：**

| 字段名         | 类型   | 说明                                                    |
| -------------- | ------ | ------------------------------------------------------- |
| `function`     | string | 函数名称（如 get_index_cwfx）                           |
| `request_type` | string | 接口类型（mdi 或 ggxx）                                 |
| `api_params`   | string | API接口参数（因为结构不固定，因此是将object转成string） |
| `scene`        | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）                   |

**entities_mapping 结构：**

按实体类型分类的ID到名称的映射字典

**输出示例：**

`api_requests` 中每个元素的 `api_params` 字段为 JSON 字符串（与下游 index_query_caller 约定一致）。

```json
{
    "api_requests": [
      {
        "function": "get_index_cwfxkq",
        "request_type": "mdi",
        "api_params": "{\"mdiId\":\"COCAZ00010013BA1001M\",\"selectWD\":\"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\",\"selectDL\":\"000\",\"whereParam\":\"{\\\"idx_cd\\\":[\\\"gd3c1762d0\\\"],\\\"idx_dt\\\":[\\\"2023-12-31\\\"],\\\"idx_cd\\\":[\\\"HY001\\\"],\\\"cust_scale_name\\\":[\\\"中型\\\"]}\",\"orderBy\":\"\",\"limit\":\"\"}",
        "scene": "cwfxkq"
      }
    ],
    "entities_mapping": "{\"kpi\": {\"gd3c1762d0\": \"流动资产周转率客群均值\"}, \"industry\": {\"HY001\": \"通用设备制造业\"}, \"organization\": {}, \"customer_group\": {\"KQ001\": \"中型\"}, \"bank\": {}, \"department\": {}}"
  }
```

