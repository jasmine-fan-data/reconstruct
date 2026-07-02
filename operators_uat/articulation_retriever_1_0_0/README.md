## 勾稽关系算子

**算子名称：** `articulation_relationship`

**功能说明：** 使用指标映射算子返回的指标映射结果，然后根据指标，查询其勾稽关系（查询是否存在父类指标和子类指标，如果存在则以树状形式展示。）

**输入参数：**
| 参数名             | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                   | 来源                         |
| ------------------ | ------ | -------- | ------ | -------- | ------------------------------------------------------ | ---------------------------- |
| `rewritten_query`  | string | 否       | 无     | -        | 问题重写后的输入                                       | 上游传入（来自重写算子） |
| `expanded_queries` | array  | 否       | 无     | -        | 问题扩展后的输入                                       | 上游传入（来自重写扩展算子） |
| `messages`         | array  | 是       | 无     | -        | 用户的原始输入                                         | 上游传入（来自用户原始对话） |
| `mapped_indices`   | array  | 是       | 无     | -        | 指标映射结果（包含场景信息）                           | 上游传入（来自指标映射算子） |
| `emp_id`           | string | 是       | 无     | -        | 员工ID                                                 | 本轮配置                     |
| `llm_service`      | json   | 否        | 无     | -        | LLM服务连接信息                                        | 本轮配置                     |


**输入示例：**

```json
{
  "messages": [
    {
      "role": "user",
      "content": "营业收入的指标存在层级关系吗？"
    }
  ],
  "expanded_queries": [],
  "rewritten_query": "营业收入的指标存在层级关系吗？",
  "mapped_indices": [
    {
              "kpi_name": "营业收入",
              "kpi_id": "IRPT1610F0201",
              "scene": "rtbn_index",
              "scene_name": "rtbn_index",
              "score": 0.9999991655349731,
              "metadata": {
                "statis_dt": "20260105",
                "knowledge_type": "INDEX",
                "doc_id": "RTBN_INDEX_METADATA",
                "doc_name": "总账经营指标元数据",
                "is_valid": "1",
                "label_1_name": "总账经营指标查询",
                "label_1_id": "rtbn_index",
                "label_2_name": "经营时讯",
                "label_2_id": "RTBN",
                "label_3_name": "损益",
                "label_3_id": "PL",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "IRPT1610F0201",
                "knowledge_content": "营业收入",
                "knowledge_sup": "None",
                "knowledge_scope": "账面口径，营业收入",
                "search_method": "ESF接口",
                "data_source": "会计核算及总账系统",
                "dep_name": "总行资负",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "近两年年末、近7天及当日时点（从8：00到11：30，每10分钟一批次）数据",
                "backup_field5": "None"
      }
    }
  ],
  "emp_id": "12056243",
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  }
}
```


**输出参数：**

| 参数名       | 类型   | 说明                                                  |
| ------------ | ------ | ----------------------------------------------------- |
| `hit`        | bool   | 是否命中 FAQ（最高相似度 ≥ 置信度阈值）               |
| `articulation_relationship_id`     | string | 若命中，返回命中的 指标ID；未命中时为空字符串         |
| `articulation_relationship_answer` | string | 若命中，输出最高分 articulation_relationship 的标准答案；未命中时为空字符串 |
                          |

**输出示例：**

```json
{
  "hit": true,
  "articulation_relationship_id": "IRPT1811401",
  "articulation_relationship_answer": "各项存款的勾稽关系从上向下依次为：<br />|--各项存款(深度：0)<br /> &nbsp;&nbsp;&nbsp;&nbsp;|--基础存款(深度：1)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--对公活期(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--对公通知(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--对公定期(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--对公保证金(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--对公大额存单(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--个人活期(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--个人通知(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--个人定期(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--个人保证金(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--个人大额存单(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;|--主动负债(深度：1)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--对公结构(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--个人结构(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--协议存款(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--对公基础存款(深度：2)<br /> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|--个人基础存款(深度：2)<br />"
  }
```