# -*- coding: utf-8 -*-

from __future__ import annotations

import json
from typing import Any

from core import merge_data
from log import logger
from response import DataMergerError, ParamValidationError, ResponseCode, ResponseMessage, ResMsg


SUPPORTED_MERGE_STRATEGIES = {"concat", "union", "intersect"}
SUPPORTED_DEDUP_KEEP = {"first", "last", "highest_score"}
SUPPORTED_SORT_ORDER = {"asc", "desc"}
SUPPORTED_RECORD_FIELDS = {
    "retriever_from",
    "content_no",
    "content",
    "score",
    "metadata.doc_id",
    "metadata.name",
    "metadata.corpus",
}
FIELD_MAPPING_TARGETS = ("content_no", "content", "doc_id", "name", "corpus")


def _validate_boolean(value: Any, param_name: str, default: bool) -> bool:
    """校验布尔参数。"""
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是布尔类型")
    return value


def _validate_non_negative_integer(value: Any, param_name: str, default: int) -> int:
    """校验非负整数。"""
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是大于等于 0 的整数")
    return value


def _validate_string(value: Any, param_name: str, required: bool = False, default: str = "") -> str:
    """校验字符串参数。"""
    if value is None:
        value = default
    if not isinstance(value, str):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是字符串类型")
    normalized = value.strip()
    if required and not normalized:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="不能为空")
    return normalized


def _validate_float(value: Any, param_name: str, default: float = 0.0) -> float:
    """校验数值参数。"""
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是数值类型")
    if isinstance(value, (int, float)):
        return float(value)
    raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是数值类型")

def _validate_raw_results(value: Any, param_name: str) -> list[dict[str, Any]]:
    """校验 raw_results 数组，每项需包含 id、relevance、raw。"""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是对象数组")

    normalized = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"{param_name}[{index}]",
                detail="必须是对象类型",
            )
        normalized.append(
            {
                "id": _validate_string(item.get("id"), f"{param_name}[{index}].id", required=False),
                "relevance": _validate_float(item.get("relevance"), f"{param_name}[{index}].relevance", default=0.0),
                "raw": _validate_string(item.get("raw"), f"{param_name}[{index}].raw", required=True),
            }
        )
    return normalized


def _validate_retrieval_results(value: Any) -> list[dict[str, Any]]:
    """校验 retrieval_results，直接透传上游 generic_knowledge_retriever 输出格式。"""
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="retrieval_results", detail="必须是对象数组")
    if not value:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="retrieval_results", detail="不能为空")

    normalized = []
    seen_index_names: set[str] = set()
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"retrieval_results[{index}]",
                detail="必须是对象类型",
            )

        index_name = _validate_string(item.get("index_name"), f"retrieval_results[{index}].index_name", required=True)
        if index_name in seen_index_names:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"retrieval_results[{index}].index_name",
                detail="不能重复",
            )
        seen_index_names.add(index_name)

        normalized.append(
            {
                "index_name": index_name,
                "raw_results": _validate_raw_results(
                    item.get("raw_results"), f"retrieval_results[{index}].raw_results"
                )
            }
        )
    return normalized


def _validate_field_mappings(value: Any) -> dict[str, dict[str, str]]:
    """校验 field_mappings，支持按索引声明的可选覆盖映射。"""
    if value is None:
        return {}
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="field_mappings", detail="必须是对象数组")

    normalized: dict[str, dict[str, str]] = {}
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"field_mappings[{index}]",
                detail="必须是对象类型",
            )

        index_name = _validate_string(item.get("index_name"), f"field_mappings[{index}].index_name", required=True)
        if index_name in normalized:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"field_mappings[{index}].index_name",
                detail="不能重复",
            )

        mapping = {"index_name": index_name}
        extra_fields = set(item) - {"index_name", *FIELD_MAPPING_TARGETS}
        if extra_fields:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"field_mappings[{index}]",
                detail=f"存在不支持的字段: {', '.join(sorted(extra_fields))}",
            )

        for target_name in FIELD_MAPPING_TARGETS:
            mapping[target_name] = _validate_string(
                item.get(target_name),
                f"field_mappings[{index}].{target_name}",
                required=False,
                default="",
            )

        normalized[index_name] = mapping

    return normalized


def _validate_record_field_name(value: Any, param_name: str, *, required: bool, default: str = "") -> str:
    """校验 candidate_docs 字段引用。"""
    field_name = _validate_string(value, param_name, required=required, default=default)
    if not field_name:
        return field_name
    if field_name not in SUPPORTED_RECORD_FIELDS:
        supported = ", ".join(sorted(SUPPORTED_RECORD_FIELDS))
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name=param_name,
            detail=f"仅支持 {supported}",
        )
    return field_name


def _validate_dedup_rules(value: Any) -> list[dict[str, str]]:
    """校验去重规则。"""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="dedup_rules", detail="必须是对象数组")

    normalized = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"dedup_rules[{index}]",
                detail="必须是对象类型",
            )
        normalized.append(
            {
                "field_name": _validate_record_field_name(
                    item.get("field_name"),
                    f"dedup_rules[{index}].field_name",
                    required=True,
                ),
            }
        )
    return normalized


def _validate_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
    """对输入参数做完整校验并返回规整后的配置。"""
    retrieval_results = _validate_retrieval_results(inputs.get("retrieval_results"))
    field_mappings = _validate_field_mappings(inputs.get("field_mappings"))
    merge_strategy = _validate_string(inputs.get("merge_strategy"), "merge_strategy", default="concat")
    dedup_enabled = _validate_boolean(inputs.get("dedup_enabled"), "dedup_enabled", default=False)
    dedup_rules = _validate_dedup_rules(inputs.get("dedup_rules"))
    dedup_keep = _validate_string(inputs.get("dedup_keep"), "dedup_keep", default="first")
    score_field = _validate_record_field_name(inputs.get("score_field"), "score_field", required=False, default="score")
    sort_by = _validate_record_field_name(inputs.get("sort_by"), "sort_by", required=False, default="")
    sort_order = _validate_string(inputs.get("sort_order"), "sort_order", default="desc")
    max_results = _validate_non_negative_integer(inputs.get("max_results"), "max_results", default=0)

    if merge_strategy not in SUPPORTED_MERGE_STRATEGIES:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="merge_strategy",
            detail=f"仅支持 {sorted(SUPPORTED_MERGE_STRATEGIES)}",
        )
    if dedup_keep not in SUPPORTED_DEDUP_KEEP:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="dedup_keep",
            detail=f"仅支持 {sorted(SUPPORTED_DEDUP_KEEP)}",
        )
    if sort_order not in SUPPORTED_SORT_ORDER:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="sort_order",
            detail=f"仅支持 {sorted(SUPPORTED_SORT_ORDER)}",
        )

    requires_dedup_rules = dedup_enabled or merge_strategy in {"union", "intersect"}
    if requires_dedup_rules and not dedup_rules:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="dedup_rules", detail="当前配置下不能为空")
    if dedup_keep == "highest_score" and not score_field:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="score_field", detail="当前配置下不能为空")

    return {
        "retrieval_results": retrieval_results,
        "field_mappings": field_mappings,
        "merge_strategy": merge_strategy,
        "dedup_enabled": dedup_enabled,
        "dedup_rules": dedup_rules,
        "dedup_keep": dedup_keep,
        "score_field": score_field,
        "sort_by": sort_by,
        "sort_order": sort_order,
        "max_results": max_results,
    }


def run(inputs: dict[str, Any]) -> dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        validated_inputs = _validate_inputs(inputs)
        logger.info(
            "data_merger 开始执行: source_count=%s, merge_strategy=%s, dedup_enabled=%s, sort_by=%s, max_results=%s",
            len(validated_inputs["retrieval_results"]),
            validated_inputs["merge_strategy"],
            validated_inputs["dedup_enabled"],
            validated_inputs["sort_by"],
            validated_inputs["max_results"],
        )

        data = merge_data(**validated_inputs)
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning("data_merger 参数校验失败: %s", exc)
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except DataMergerError as exc:
        logger.error("data_merger 业务处理失败: %s", exc)
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("data_merger 发生未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    demo_input = {
    "retrieval_results": [
      {
        "index_name": "kep.merge_gp_202506185_bak",
        "retrieval_mode": "hybrid",
        "count": 5,
        "raw_results": [
          {
            "id": "d435eb08-0132-4f83-a498-91dbe46cbda8",
            "relevance": 0.5,
            "raw": "{\"doc_id\": \"1f658948-aed3-4966-bdaf-9bbdb6c0d17b\", \"doc_name\": \"关于我行官网更新安全控件、电子回单及电子印章下载路径的通知\", \"chunk_id\": \"d435eb08-0132-4f83-a498-91dbe46cbda8\", \"content\": \"Q：浦发的网址是什么？\", \"corpus\": \"A：官网地址：https://www.spdb.com.cn/\", \"type\": \"QA\", \"sharing_scope\": \"面向员工知识\", \"knowledge_column\": \"无\", \"knowledge_type\": \"流程\", \"knowledge_field\": \"公司\", \"department\": \"总行网络金融部\", \"status\": \"1\", \"source_timestamp\": \"2025/08/11 19:03:58\"}"
          },
          {
            "id": "d1bf5adb-42e0-451c-9095-f9f2a4e39bb6",
            "relevance": 0.4919354838709677,
            "raw": "{\"doc_id\": \"190acfaf-51a2-41cc-8fc1-c62b8d7d7a0e\", \"doc_name\": \"浦发灵活+现金管理服务\", \"chunk_id\": \"d1bf5adb-42e0-451c-9095-f9f2a4e39bb6\", \"content\": \"Q：浦发灵活+交易限额是多少？\", \"corpus\": \"A：浦发灵活+（理财宝）关联30个理财产品，交易限额为：\\n1）转入限额：浦发灵活+（首次转入上限为30万元。其中每个关联理财产品最高申购额度为1万元，最低申购金额为0.01元，最低追加金额为0.01元。\\n\\n2）转出限额：浦发灵活+（每日转出上限为30万元。其中每个关联理财产品的每日最高赎回额度为1万元，最低赎回金额为0.01元，最低持有金额为0.01元，若投资者申请赎回将导致其持仓低于最低持有金额时，投资者剩余持仓将被一次性全额赎回。\", \"type\": \"QA\", \"sharing_scope\": \"面向员工知识\", \"knowledge_column\": \"无\", \"knowledge_type\": \"产品\", \"knowledge_field\": \"零售\", \"department\": \"总行财富管理与私人银行部\", \"status\": \"1\", \"source_timestamp\": \"2025/09/02 21:16:39\"}"
          },
          {
            "id": "378a5855-a666-4bc3-a7b1-966ac160fa2d",
            "relevance": 0.4841269841269841,
            "raw": "{\"doc_id\": \"1f658948-aed3-4966-bdaf-9bbdb6c0d17b\", \"doc_name\": \"离岸贸易单证结算和贸易融资服务介绍\", \"chunk_id\": \"378a5855-a666-4bc3-a7b1-966ac160fa2d\", \"content\": \"Q：浦发能否办理贸易单证结算和贸易融资服务相关业务？\", \"corpus\": \"A：如果您已经是我行的离岸客户，需要办理贸易单证或贸易融资业务，则可以与我行相关分支机构联系，在签署贸易服务专属协议后即可办理。具体请客户联系客户经理或分行离岸服务专员进行解答。\", \"type\": \"QA\", \"sharing_scope\": \"面向员工知识\", \"knowledge_column\": \"无\", \"knowledge_type\": \"流程\", \"knowledge_field\": \"公司\", \"department\": \"总行网络金融部\", \"status\": \"1\", \"source_timestamp\": \"2025/08/11 19:02:31\"}"
          },
          {
            "id": "f4749f2e-7528-4363-b32e-2e172f4565f2",
            "relevance": 0.4765625,
            "raw": "{\"doc_id\": \"190acfaf-51a2-41cc-8fc1-c62b8d7d7a0e\", \"doc_name\": \"浦发灵活+现金管理服务\", \"chunk_id\": \"f4749f2e-7528-4363-b32e-2e172f4565f2\", \"content\": \"Q：浦发灵活+是什么？\", \"corpus\": \"A：浦发灵活+（理财宝）是我行与浦银理财有限责任公司合作，为投资者提供的现金管理服务。\\n\\n本服务目前关联了浦银理财公司发行的30个现金管理类理财产品，准7*24小时可交易。通过一键转入和一键转出的功能，可实现关联理财产品的一次性组合交易。\\n\\n浦发灵活+支持快速赎回，可实现转出资金实时到账，并通过系统联动，可即时满足投资者在POS消费（含境内外POS消费，不含预授权）、网上支付（指所有的线上支付，包括快捷支付例如支付宝、微信支付、银联无卡支付例如云闪付等）、银行账号实时转账、ATM有卡取现（不支持跨行ATM取现）、生活缴费（不含委托扣费）、信用卡还款、部分理财投资等支付场景的用款需求。\\n\\n温馨提示：\\n1）灵活+自动转出的场景不包括还贷、ETC扣款，且自动转出功能暂不支持小浦支付。您可以通过主动转出或其他支持场景自动转出，将灵活+份额转为活期余额再使用。\\n\\n2）我行目前免费向投资者提供浦发灵活+服务，关联理财产品涉及的费用，以各理财产品销售文件为准，与我行无关。\", \"type\": \"QA\", \"sharing_scope\": \"面向员工知识\", \"knowledge_column\": \"无\", \"knowledge_type\": \"产品\", \"knowledge_field\": \"零售\", \"department\": \"总行财富管理与私人银行部\", \"status\": \"1\", \"source_timestamp\": \"2025/09/02 21:16:39\"}"
          },
          {
            "id": "5f662429-96e9-44af-89e3-afa64c1c82a8",
            "relevance": 0.46923076923076923,
            "raw": "{\"doc_id\": \"582cd4b7-8eb9-493a-a4d1-479336736404\", \"doc_name\": \"个贷常见问题解答\", \"chunk_id\": \"5f662429-96e9-44af-89e3-afa64c1c82a8\", \"content\": \"Q：个人申请贷款时，浦发银行是否收取费用？\", \"corpus\": \"A：网络贷和房贷业务申请办理环节不收取任何费用。可能涉及的费用类型包括保险费、评估费、律师费或公证费、抵押登记费、公积金贷款担保费，具体费率需咨询各分行相关个贷部门。\", \"type\": \"QA\", \"sharing_scope\": \"面向员工知识\", \"knowledge_column\": \"数智普惠\", \"knowledge_type\": \"流程\", \"knowledge_field\": \"公司\", \"department\": \"总行普惠金融部\", \"status\": \"1\", \"source_timestamp\": \"2025/08/11 19:23:44\"}"
          }
        ],
        "error": {}
      },
      {
        "index_name": "exjj.llm_c05e2b35bc0f4623ab8d39a47d33e303",
        "retrieval_mode": "vector",
        "count": 5,
        "raw_results": [
          {
            "id": "d5a127b7-f512-4159-87fe-497d8709cc2a",
            "relevance": 0.7485048770904541,
            "raw": "{\"type\": \"AUGMENTED_CHUNK_TYPE_USER_CUSTOMIZE_1\", \"extra\": \"浦发银行全球司库定制版用户说明手册-账户管理|三、第3章.涉及产品|新一代全球司库\", \"chunk_id\": \"d5a127b7-f512-4159-87fe-497d8709cc2a\", \"ori_id\": \"41dcfbc3-5d53-4b74-a77f-baa5988886ec\", \"text\": \"浦发银行全球司库定制版用户说明手册-账户管理|三、第3章.涉及产品|新一代全球司库\", \"priority\": \"0\", \"doc_id\": \"77c7966e-4e47-412e-94aa-99a65be741d6\", \"short_id\": \"31d48\", \"meta.更新类型\": \"\", \"meta.来源\": \"local\", \"meta.资产名称\": \"浦发银行全球司库定制版用户说明手册-账户管理\", \"meta.部门\": \"\", \"meta.创建者\": \"12055086\", \"meta.文件名称\": \"浦发银行全球司库定制版用户说明手册-账户管理.docx\", \"meta.文件类型\": \".docx\", \"meta.文件大小\": \"4042540\", \"meta.关联文件\": \"\", \"meta.描述\": \"\", \"meta.启用\": \"true\", \"meta.字数\": \"0\", \"meta.创建日期\": \"1758274173000\", \"meta.标签\": \"\", \"meta.编目\": \"\", \"meta.资产ID\": \"d36i4vb48ci4quabc1kg\", \"meta\": \"{\\\"label共享范围\\\":\\\"面向客户知识\\\",\\\"label批次\\\":\\\"09-19-25\\\",\\\"label是否属于知识专栏\\\":\\\"否\\\",\\\"label是否来源于系统归集\\\":\\\"否\\\",\\\"label来源渠道\\\":\\\"浦发内部知识\\\",\\\"label来源系统\\\":\\\"无\\\",\\\"label知识专栏\\\":\\\"无\\\",\\\"label知识专栏类别\\\":\\\"无\\\",\\\"label知识类型\\\":\\\"产品\\\",\\\"label知识领域\\\":\\\"公司\\\",\\\"label部门\\\":\\\"总行科技发展部\\\",\\\"关联文件\\\":\\\"\\\",\\\"创建日期\\\":\\\"1758274173000\\\",\\\"创建者\\\":\\\"12055086\\\",\\\"启用\\\":\\\"true\\\",\\\"字数\\\":\\\"0\\\",\\\"描述\\\":\\\"\\\",\\\"文件名称\\\":\\\"浦发银行全球司库定制版用户说明手册-账户管理.docx\\\",\\\"文件大小\\\":\\\"4042540\\\",\\\"文件类型\\\":\\\".docx\\\",\\\"更新类型\\\":\\\"\\\",\\\"来源\\\":\\\"local\\\",\\\"编目\\\":\\\"\\\",\\\"资产ID\\\":\\\"d36i4vb48ci4quabc1kg\\\",\\\"资产名称\\\":\\\"浦发银行全球司库定制版用户说明手册-账户管理\\\",\\\"部门\\\":\\\"\\\"}\"}"
          },
          {
            "id": "03861a1c-5056-48c5-b1d8-3b6d379eb134",
            "relevance": 0.7481151819229126,
            "raw": "{\"type\": \"AUGMENTED_CHUNK_TYPE_USER_CUSTOMIZE_1\", \"extra\": \"浦发银行全球司库定制版用户说明手册-收付中心|三、第3章.涉及产品|新一代全球司库\", \"chunk_id\": \"03861a1c-5056-48c5-b1d8-3b6d379eb134\", \"ori_id\": \"35f9b28f-457d-4c45-8eb1-b3e93d51492f\", \"text\": \"浦发银行全球司库定制版用户说明手册-收付中心|三、第3章.涉及产品|新一代全球司库\", \"priority\": \"0\", \"doc_id\": \"4ea1b5cc-7b40-46c7-a454-054b8aeb9ab2\", \"short_id\": \"31d3b\", \"meta.更新类型\": \"\", \"meta.来源\": \"local\", \"meta.资产名称\": \"浦发银行全球司库定制版用户说明手册-收付中心\", \"meta.部门\": \"\", \"meta.创建者\": \"12055086\", \"meta.文件名称\": \"浦发银行全球司库定制版用户说明手册-收付中心.docx\", \"meta.文件类型\": \".docx\", \"meta.文件大小\": \"1271951\", \"meta.关联文件\": \"\", \"meta.描述\": \"\", \"meta.启用\": \"true\", \"meta.字数\": \"0\", \"meta.创建日期\": \"1758274173000\", \"meta.标签\": \"\", \"meta.编目\": \"\", \"meta.资产ID\": \"d36i4vb48ci4quabc1e0\", \"meta\": \"{\\\"label共享范围\\\":\\\"面向客户知识\\\",\\\"label批次\\\":\\\"09-19-25\\\",\\\"label是否属于知识专栏\\\":\\\"否\\\",\\\"label是否来源于系统归集\\\":\\\"否\\\",\\\"label来源渠道\\\":\\\"浦发内部知识\\\",\\\"label来源系统\\\":\\\"无\\\",\\\"label知识专栏\\\":\\\"无\\\",\\\"label知识专栏类别\\\":\\\"无\\\",\\\"label知识类型\\\":\\\"产品\\\",\\\"label知识领域\\\":\\\"公司\\\",\\\"label部门\\\":\\\"总行科技发展部\\\",\\\"关联文件\\\":\\\"\\\",\\\"创建日期\\\":\\\"1758274173000\\\",\\\"创建者\\\":\\\"12055086\\\",\\\"启用\\\":\\\"true\\\",\\\"字数\\\":\\\"0\\\",\\\"描述\\\":\\\"\\\",\\\"文件名称\\\":\\\"浦发银行全球司库定制版用户说明手册-收付中心.docx\\\",\\\"文件大小\\\":\\\"1271951\\\",\\\"文件类型\\\":\\\".docx\\\",\\\"更新类型\\\":\\\"\\\",\\\"来源\\\":\\\"local\\\",\\\"编目\\\":\\\"\\\",\\\"资产ID\\\":\\\"d36i4vb48ci4quabc1e0\\\",\\\"资产名称\\\":\\\"浦发银行全球司库定制版用户说明手册-收付中心\\\",\\\"部门\\\":\\\"\\\"}\"}"
          },
          {
            "id": "8a224f86-ce4a-4bee-8c49-243b8915f1e2",
            "relevance": 0.7480535507202148,
            "raw": "{\"type\": \"AUGMENTED_CHUNK_TYPE_USER_CUSTOMIZE_1\", \"extra\": \"浦发银行全球司库定制版用户说明手册-司库标准数据|三、第3章.涉及产品|新一代全球司库。\", \"chunk_id\": \"8a224f86-ce4a-4bee-8c49-243b8915f1e2\", \"ori_id\": \"cfa90d52-473f-4859-a784-a0bdf877d28f\", \"text\": \"浦发银行全球司库定制版用户说明手册-司库标准数据|三、第3章.涉及产品|新一代全球司库。\", \"priority\": \"0\", \"doc_id\": \"b63e0194-e1b5-41a2-9cc8-085a897c53ac\", \"short_id\": \"31d3d\", \"meta.更新类型\": \"\", \"meta.来源\": \"local\", \"meta.资产名称\": \"浦发银行全球司库定制版用户说明手册-司库标准数据\", \"meta.部门\": \"\", \"meta.创建者\": \"12055086\", \"meta.文件名称\": \"浦发银行全球司库定制版用户说明手册-司库标准数据.docx\", \"meta.文件类型\": \".docx\", \"meta.文件大小\": \"1617080\", \"meta.关联文件\": \"\", \"meta.描述\": \"\", \"meta.启用\": \"true\", \"meta.字数\": \"0\", \"meta.创建日期\": \"1758274173000\", \"meta.标签\": \"\", \"meta.编目\": \"\", \"meta.资产ID\": \"d36i4vb48ci4quabc1f0\", \"meta\": \"{\\\"label共享范围\\\":\\\"面向客户知识\\\",\\\"label批次\\\":\\\"09-19-25\\\",\\\"label是否属于知识专栏\\\":\\\"否\\\",\\\"label是否来源于系统归集\\\":\\\"否\\\",\\\"label来源渠道\\\":\\\"浦发内部知识\\\",\\\"label来源系统\\\":\\\"无\\\",\\\"label知识专栏\\\":\\\"无\\\",\\\"label知识专栏类别\\\":\\\"无\\\",\\\"label知识类型\\\":\\\"产品\\\",\\\"label知识领域\\\":\\\"公司\\\",\\\"label部门\\\":\\\"总行科技发展部\\\",\\\"关联文件\\\":\\\"\\\",\\\"创建日期\\\":\\\"1758274173000\\\",\\\"创建者\\\":\\\"12055086\\\",\\\"启用\\\":\\\"true\\\",\\\"字数\\\":\\\"0\\\",\\\"描述\\\":\\\"\\\",\\\"文件名称\\\":\\\"浦发银行全球司库定制版用户说明手册-司库标准数据.docx\\\",\\\"文件大小\\\":\\\"1617080\\\",\\\"文件类型\\\":\\\".docx\\\",\\\"更新类型\\\":\\\"\\\",\\\"来源\\\":\\\"local\\\",\\\"编目\\\":\\\"\\\",\\\"资产ID\\\":\\\"d36i4vb48ci4quabc1f0\\\",\\\"资产名称\\\":\\\"浦发银行全球司库定制版用户说明手册-司库标准数据\\\",\\\"部门\\\":\\\"\\\"}\"}"
          },
          {
            "id": "19f72596-2609-427a-904f-2cf011f9332d",
            "relevance": 0.7460956573486328,
            "raw": "{\"type\": \"AUGMENTED_CHUNK_TYPE_USER_CUSTOMIZE_1\", \"extra\": \"浦发银行全球司库定制版用户说明手册-授信管理|三、第3章.涉及产品|新一代全球司库\", \"chunk_id\": \"19f72596-2609-427a-904f-2cf011f9332d\", \"ori_id\": \"e3491e19-89ce-4928-87bf-3b91dd84ffe3\", \"text\": \"浦发银行全球司库定制版用户说明手册-授信管理|三、第3章.涉及产品|新一代全球司库\", \"priority\": \"0\", \"doc_id\": \"b08f54ae-f316-4ca1-bf45-549caee18428\", \"short_id\": \"31d3c\", \"meta.更新类型\": \"\", \"meta.来源\": \"local\", \"meta.资产名称\": \"浦发银行全球司库定制版用户说明手册-授信管理\", \"meta.部门\": \"\", \"meta.创建者\": \"12055086\", \"meta.文件名称\": \"浦发银行全球司库定制版用户说明手册-授信管理.docx\", \"meta.文件类型\": \".docx\", \"meta.文件大小\": \"3701336\", \"meta.关联文件\": \"\", \"meta.描述\": \"\", \"meta.启用\": \"true\", \"meta.字数\": \"0\", \"meta.创建日期\": \"1758274173000\", \"meta.标签\": \"\", \"meta.编目\": \"\", \"meta.资产ID\": \"d36i4vb48ci4quabc1eg\", \"meta\": \"{\\\"label共享范围\\\":\\\"面向客户知识\\\",\\\"label批次\\\":\\\"09-19-25\\\",\\\"label是否属于知识专栏\\\":\\\"否\\\",\\\"label是否来源于系统归集\\\":\\\"否\\\",\\\"label来源渠道\\\":\\\"浦发内部知识\\\",\\\"label来源系统\\\":\\\"无\\\",\\\"label知识专栏\\\":\\\"无\\\",\\\"label知识专栏类别\\\":\\\"无\\\",\\\"label知识类型\\\":\\\"产品\\\",\\\"label知识领域\\\":\\\"公司\\\",\\\"label部门\\\":\\\"总行科技发展部\\\",\\\"关联文件\\\":\\\"\\\",\\\"创建日期\\\":\\\"1758274173000\\\",\\\"创建者\\\":\\\"12055086\\\",\\\"启用\\\":\\\"true\\\",\\\"字数\\\":\\\"0\\\",\\\"描述\\\":\\\"\\\",\\\"文件名称\\\":\\\"浦发银行全球司库定制版用户说明手册-授信管理.docx\\\",\\\"文件大小\\\":\\\"3701336\\\",\\\"文件类型\\\":\\\".docx\\\",\\\"更新类型\\\":\\\"\\\",\\\"来源\\\":\\\"local\\\",\\\"编目\\\":\\\"\\\",\\\"资产ID\\\":\\\"d36i4vb48ci4quabc1eg\\\",\\\"资产名称\\\":\\\"浦发银行全球司库定制版用户说明手册-授信管理\\\",\\\"部门\\\":\\\"\\\"}\"}"
          },
          {
            "id": "a1679418-34c8-4ddc-84c0-692309773ec7",
            "relevance": 0.745882511138916,
            "raw": "{\"type\": \"AUGMENTED_CHUNK_TYPE_USER_CUSTOMIZE_1\", \"extra\": \"浦发银行全球司库定制版用户说明手册-票据管理|三、第3章.涉及产品|新一代全球司库\", \"chunk_id\": \"a1679418-34c8-4ddc-84c0-692309773ec7\", \"ori_id\": \"f3d0945e-7873-40b4-b9b3-70d286f11215\", \"text\": \"浦发银行全球司库定制版用户说明手册-票据管理|三、第3章.涉及产品|新一代全球司库\", \"priority\": \"0\", \"doc_id\": \"309e308f-362c-427c-934e-ca8b18ad0e99\", \"short_id\": \"31d3a\", \"meta.更新类型\": \"\", \"meta.来源\": \"local\", \"meta.资产名称\": \"浦发银行全球司库定制版用户说明手册-票据管理\", \"meta.部门\": \"\", \"meta.创建者\": \"12055086\", \"meta.文件名称\": \"浦发银行全球司库定制版用户说明手册-票据管理.docx\", \"meta.文件类型\": \".docx\", \"meta.文件大小\": \"8688929\", \"meta.关联文件\": \"\", \"meta.描述\": \"\", \"meta.启用\": \"true\", \"meta.字数\": \"0\", \"meta.创建日期\": \"1758274173000\", \"meta.标签\": \"\", \"meta.编目\": \"\", \"meta.资产ID\": \"d36i4vb48ci4quabc1dg\", \"meta\": \"{\\\"label共享范围\\\":\\\"面向客户知识\\\",\\\"label批次\\\":\\\"09-19-25\\\",\\\"label是否属于知识专栏\\\":\\\"否\\\",\\\"label是否来源于系统归集\\\":\\\"否\\\",\\\"label来源渠道\\\":\\\"浦发内部知识\\\",\\\"label来源系统\\\":\\\"无\\\",\\\"label知识专栏\\\":\\\"无\\\",\\\"label知识专栏类别\\\":\\\"无\\\",\\\"label知识类型\\\":\\\"产品\\\",\\\"label知识领域\\\":\\\"公司\\\",\\\"label部门\\\":\\\"总行科技发展部\\\",\\\"关联文件\\\":\\\"\\\",\\\"创建日期\\\":\\\"1758274173000\\\",\\\"创建者\\\":\\\"12055086\\\",\\\"启用\\\":\\\"true\\\",\\\"字数\\\":\\\"0\\\",\\\"描述\\\":\\\"\\\",\\\"文件名称\\\":\\\"浦发银行全球司库定制版用户说明手册-票据管理.docx\\\",\\\"文件大小\\\":\\\"8688929\\\",\\\"文件类型\\\":\\\".docx\\\",\\\"更新类型\\\":\\\"\\\",\\\"来源\\\":\\\"local\\\",\\\"编目\\\":\\\"\\\",\\\"资产ID\\\":\\\"d36i4vb48ci4quabc1dg\\\",\\\"资产名称\\\":\\\"浦发银行全球司库定制版用户说明手册-票据管理\\\",\\\"部门\\\":\\\"\\\"}\"}"
          }
        ],
        "error": {}
      }
    ],
        "field_mappings": [
            {
                "index_name": "kep.merge_gp_202506185_bak",
                "name": "doc_name",
                "content": "chunk",
                "content_no": "chunk_id"
            },
            {
                "index_name": "exjj.llm_c05e2b35bc0f4623ab8d39a47d33e303",
                "name": "meta.资产名称",
                "content": "text",
                "content_no": "chunk_id"
            },
        ],
        "merge_strategy": "concat",
        "sort_by": "score",
        "sort_order": "desc",
    }

    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
