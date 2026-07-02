# -*- coding: utf-8 -*-

import json
from log import logger
from core import get_kpi_list_by_mapped_indices, articulation_relationship_query
from response import ResponseCode, ResponseMessage


def run(inputs):
    """
    勾稽关系算子入口函数

    输入参数：
    - rewritten_query: string, 非必填, 问题重写后的输入
    - expanded_queries: array, 非必填, 问题扩展后的输入
    - messages: array, 必填, 用户的原始输入
    - mapped_indices: array, 必填, 指标映射结果（包含场景信息）
    - emp_id: string, 必填, 员工ID
    - llm_service: json, 非必填, LLM服务连接信息

    输出参数：
    - it : bool,是否命中 FAQ（最高相似度 ≥ 置信度阈值）
    - articulation_relationship_id: string ,若命中，返回命中的 指标ID；未命中时为空字符串
    - articulation_relationship_answer: string , 若命中，输出最高分 articulation_relationship 的标准答案；未命中时为空字符串
    """
    global hit
    try:
        # 参数提取
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries") or []
        messages = inputs.get("messages") or []
        mapped_indices = inputs.get("mapped_indices") or []
        emp_id = inputs.get("emp_id", "")
        llm_service = inputs.get("llm_service") or {}

        # 参数校验
        if not messages:
            logger.error("参数校验失败：messages 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：messages 不能为空",
                "data": {
                    "hit": "",
                    "articulation_relationship_id": "",
                    "articulation_relationship_answer": ""
                }
            }

        if not mapped_indices:
            logger.warning("mapped_indices 为空，无法提取函数参数")
            return {
                "code": ResponseCode.SUCCESS,
                "msg": "mapped_indices 为空，无法提取函数参数",
                "data": {
                    "hit": "",
                    "articulation_relationship_id": "",
                    "articulation_relationship_answer": ""
                }
            }

        # 确定实际使用的查询文本：优先使用 rewritten_query，否则使用 messages 中的最后一条用户消息
        query = rewritten_query
        if not query:
            # 从 messages 中提取最后一条用户消息
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    query = msg.get("content", "")
                    break

        if not query:
            logger.error("参数校验失败：无法从 rewritten_query 或 messages 中提取有效的查询内容")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：无法提取有效的查询内容",
                "data": {
                    "hit": "",
                    "articulation_relationship_id": "",
                    "articulation_relationship_answer": ""
                }
            }

        # 从指标映射结果中获取指标清单
        kpi_groups = get_kpi_list_by_mapped_indices(mapped_indices)
        if not kpi_groups:
            logger.error("无法从 mapped_indices 中检测到场景")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "无法从 mapped_indices 中检测到场景",
                "data": {
                    "hit": "",
                    "articulation_relationship_id": "",
                    "articulation_relationship_answer": ""
                }
            }
        kpi_list_name = list(kpi_groups.values())
        kpi_list_id = list(kpi_groups.keys())

        print(f"kpi_list_name的值{kpi_list_name}\nkpi_list_id的值{kpi_list_id}")
        articulation = articulation_relationship_query(emp_id, kpi_list_id)

        articulation_relationship_answer = ""
        articulation_relationship_answer_all = ""
        # 指标存在勾稽关系，则articulation_code = 100.不存在勾稽关系articulation_code = 101
        if articulation:
            articulation_result, hit = articulation
            print(f"range(len(kpi_list_id)的值{range(len(kpi_list_id))}")
            for i in range(len(kpi_list_id)):
                articulation_relationship_answer = kpi_list_name[i] + "的勾稽关系从上向下依次为：<br />" + "".join(
                        articulation_result[i])
                articulation_relationship_answer_all = articulation_relationship_answer_all + "<br />" + articulation_relationship_answer
        #print(f"articulation_relationship_answer_all的值{articulation_relationship_answer_all}")
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "hit": hit,
                "articulation_relationship_id": kpi_list_id,
                "articulation_relationship_answer": articulation_relationship_answer_all
            }
        }

    except Exception as e:
        logger.exception("articulation_relationshipr 执行异常")

        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "hit": 'False',
                "articulation_relationship_id": '',
                "articulation_relationship_answer": ''
            }
        }


if __name__ == '__main__':
    # 测试用例 -
    test_inputs_custom = {
        "messages": [
            {
                "role": "user",
                "content": "查询鄂尔多斯分行2025年7月、8月、9月的营业收入、净利润、贷款余额、存款余额"
            }
        ],
        "rewritten_query": "鄂尔多斯分行2025年7月、8月、9月的营业收入、净利润、贷款余额、存款余额",
        "expanded_queries": [
            "2025年第三季度鄂尔多斯分行的营业收入和净利润分别是多少？",
            "我想了解鄂尔多斯分行在2025年7月至9月期间的贷款余额与存款余额数据。",
            "能否提供2025年7月、8月、9月鄂尔多斯分行的财务概况，包括营业收入、净利润以及贷款和存款余额？"
        ],
        "mapped_indices": [
            {
                "kpi_name": "营业收入",
                "kpi_id": "IRPT1610F0105",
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
            },
            {
                "kpi_name": "利息净收入",
                "kpi_id": "IRPT18102",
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
                    "label_2_name": "经营晨报",
                    "label_2_id": "MMN",
                    "label_3_name": "损益",
                    "label_3_id": "PL",
                    "label_4_name": "None",
                    "label_4_id": "None",
                    "knowledge_id": "IRPT18101",
                    "knowledge_content": "营业收入",
                    "knowledge_sup": "None",
                    "knowledge_scope": "账面口径，营业收入",
                    "search_method": "ESF接口",
                    "data_source": "会计核算及总账系统",
                    "dep_name": "总行资负",
                    "backup_field1": "元",
                    "backup_field2": "None",
                    "backup_field3": "None",
                    "backup_field4": "近两年年末及近7天数据",
                    "backup_field5": "None"
                }
            }
        ],
        "emp_id": "12050308",
        "sense_list": [],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        }
    }
    result = run(test_inputs_custom)
    print(json.dumps(result, ensure_ascii=False, indent=2))
