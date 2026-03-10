#### 3.2.2 指标映射算子

**算子名称：** `index_mapper`

**功能说明：** 将用户提到的指标名称映射到标准指标ID，支持向量召回+Rerank精排，判断所属场景。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                       | 来源                         |
| ------------------- | ------ | -------- | ------ | -------- | -------------------------- | ---------------------------- |
| `kpi_name`          | array  | 是       | 无     | -        | 提取的指标名称列表         | 上游传入（来自实体抽取算子） |
| `emp_id`            | string | 是       | 无     | -        | 员工ID（用于权限控制）     | 本轮配置                     |
| `vector_store`      | json   | 是       | 无     | -        | 向量检索库连接信息         | 本轮配置                     |
| `embedding_service` | json   | 是       | 无     | -        | Embedding服务连接信息      | 本轮配置                     |
| `rerank_service`    | json   | 是       | 无     | -        | Rerank服务连接信息         | 本轮配置                     |
| `index_config`      | json   | 是       | 无     | -        | 向量库索引（含名称和配置） | 本轮配置                     |
| `rerank_num`        | int    | 否       | 5      | ≥1       | Rerank后取前N条            | 本轮配置                     |
| `retrieval_score`   | float  | 否       | 0.7    | 0-1      | 召回相似度阈值             | 本轮配置                     |

**输入示例：**

```json
{
  "kpi_name": [{"item": "营业利润"}, {"item": "营业收入"}],
  "emp_id": "12056243",
  "vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "embedding_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
  },
  "rerank_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-rerank-fengxian-new"
  },
  "index_config": [
    {
      "index_name": "index1",
      "top_k": 5
    },
    {
      "index_name": "index2",
      "top_k": 10
    }
  ],
  "rerank_num": 5,
  "retrieval_score": 0.7
}
```

**输出参数：**

| 参数名           | 类型  | 说明               |
| ---------------- | ----- | ------------------ |
| `mapped_indices` | array | 成功映射的指标列表 |

**mapped_indices 数组元素字段说明：**

| 字段名       | 类型   | 说明                                             |
| ------------ | ------ | ------------------------------------------------ |
| `kpi_name`   | string | 标准指标名称（从metadata.knowledge_content获取） |
| `kpi_id`     | string | 标准指标ID（从metadata.knowledge_id获取）        |
| `scene`      | string | 场景标识（从metadata.label_1_id获取）            |
| `scene_name` | string | 场景名称（从metadata.label_1_name获取）          |
| `score`      | number | 匹配相似度分数（Rerank后的分数，范围0-1）        |
| `metadata`   | object | 完整的元数据信息（来自向量库）                   |

**mapped_indices 结构：**

```json
[
  {
    "kpi_name": "营业利润行业均值",
    "kpi_id": "gd0200101",
    "scene": "cwfx_index",
    "scene_name": "财务分析指标查询",
    "score": 0.98,
    "metadata": {
      "statis_dt": "20250711",
      "knowledge_type": "INDEX",
      "doc_id": "CWFX_INDEX_METADATA",
      "doc_name": "财务分析指标元数据",
      "is_valid": "1",
      "label_1_name": "财务分析指标查询",
      "label_1_id": "cwfx_index",
      "label_2_name": "行业均值",
      "label_2_id": "HYJZ",
      "knowledge_id": "gd0200101",
      "knowledge_content": "营业利润行业均值",
      "knowledge_sup": "营业利润行业均值",
      "search_method": "MDI",
      "data_source": "财报分析",
      "dep_name": "总行数管",
      "backup_field1": "万元",
      "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
    }
  }
]
```

**输出示例：**

```json
{
  "mapped_indices": [
    {
      "kpi_name": "营业利润行业均值",
      "kpi_id": "gd0200101",
      "scene": "cwfx_index",
      "scene_name": "财务分析指标查询",
      "score": 0.98,
      "metadata": {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": "CWFX_INDEX_METADATA",
        "doc_name": "财务分析指标元数据",
        "is_valid": "1",
        "label_1_name": "财务分析指标查询",
        "label_1_id": "cwfx_index",
        "label_2_name": "行业均值",
        "label_2_id": "HYJZ",
        "knowledge_id": "gd0200101",
        "knowledge_content": "营业利润行业均值",
        "knowledge_sup": "营业利润行业均值",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": "万元",
        "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
      }
    },
    {
      "kpi_name": "营业收入行业均值",
      "kpi_id": "gd0200102",
      "scene": "cwfx_index",
      "scene_name": "财务分析指标查询",
      "score": 0.95,
      "metadata": {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": "CWFX_INDEX_METADATA",
        "doc_name": "财务分析指标元数据",
        "is_valid": "1",
        "label_1_name": "财务分析指标查询",
        "label_1_id": "cwfx_index",
        "label_2_name": "行业均值",
        "label_2_id": "HYJZ",
        "knowledge_id": "gd0200102",
        "knowledge_content": "营业收入行业均值",
        "knowledge_sup": "营业收入行业均值",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": "万元",
        "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
      }
    }
  ]
}
```

