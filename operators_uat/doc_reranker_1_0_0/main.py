# -*- coding: utf-8 -*-

import json
import copy

from typing import List, Dict, Any
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage, RerankerException
from core import bge_rerank_esf  #
from xml.sax.saxutils import escape
from utils import build_effective_query

# 增强参数验证
def validate_inputs(inputs):
    """增强参数验证"""
    # 基础必填项验证
    required_fields = ["candidate_docs", "rerank_service", "messages"]
    for field in required_fields:
        if not inputs.get(field):
            return False, f"{field}不能为空"
    
    # candidate_docs格式验证
    candidate_docs = inputs.get("candidate_docs", [])
    if not isinstance(candidate_docs, list):
        return False, "candidate_docs必须是列表"
    
    if len(candidate_docs) == 0:
        return False, "candidate_docs列表不能为空"
    
    # 验证每个文档的基本字段
    for i, doc in enumerate(candidate_docs):
        if not isinstance(doc, dict):
            return False, f"candidate_docs[{i}]不是字典类型"
        if 'content_no' not in doc:
            return False, f"candidate_docs[{i}]缺少content_no字段"
    
    # top_k验证
    top_k = inputs.get("top_k", 5)
    if top_k is not None and (not isinstance(top_k, int) or top_k <= 0):
        return False, "top_k必须是大于0的整数"
    
    return True, "参数验证通过"

def run(inputs: Dict[str, Any]):
    """
    重排序算子入口，对候选文档执行rerank处理。
    """
    resp = ResMsg()

    try:
        rewritten_query: str = inputs.get("rewritten_query", "")
        expanded_queries: List[str] = inputs.get("expanded_queries") or []
        messages: List[Dict[str, str]] = inputs.get("messages") or []
        candidate_docs: List[Dict[str, Any]] = inputs.get("candidate_docs") or []

        rerank_service: Dict[str, str] = inputs.get("rerank_service") or {}
        top_k: int = inputs.get("top_k", 5)
        
        # 参数校验
        is_valid, errmsg = validate_inputs(inputs)
        if not is_valid:
            logger.error("参数校验失败："+errmsg)
            resp.update(
                  code=ResponseCode.PARAM_FAIL,
                  msg=errmsg,
                  data={"candidate_docs": []}
              )
            return resp.data

        rerank_service_new = copy.deepcopy(rerank_service)    
        rerank_service_new["ModelType"] = "rerank_service"

        # 构造query：按优先级获取最佳重排用查询
        query = build_effective_query(rewritten_query, expanded_queries, messages)

        # 调用Rerank服务获取评分
        rerank_TH = 0
        k = top_k
        log_prefix = '【doc_reranker精排】'
        new_query_emb = [item for item in candidate_docs if item["retriever_from"]=="emb_res"]
        new_query_text = [item for item in candidate_docs if item["retriever_from"]=="text_res"]
        bge_res = bge_rerank_esf(
          query,
          rerank_service_new, 
          candidate_docs, 
          k, 
          rerank_TH, 
          log_prefix
        )

        candidate_docs = bge_res
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"candidate_docs": candidate_docs}
        )
        return resp.data

    except RerankerException as e:
        resp.update(
            code=e.code,
            msg=e.message,
            data={}
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL + f": {str(e)}",
            data={"candidate_docs": []}
        )
        return resp.data

#待确定candidate_docs格式，调整rerank的返回数据
if __name__ == "__main__":
    demo_input =  {"messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "大额存单的利率优惠有哪些",
          "expanded_queries": [
            "目前哪家银行的大额存单利率最高？",
            "大额存单的起存金额和对应利率分别是多少？",
            "定期存款与大额存单相比，哪个利率更优惠？"
          ],
          "candidate_docs": [
            {
              "content_no": "d50da34e-5372-4396-b865-608e9d0b2210",
              "content": "个人大额存单业务介绍|十、宣传方式|短信2024-06-27至2024-07-20短信：安心投资之选，保本保息，可转让！3年期大额存单年利率2.6%，2年期大额存单年利率2.15%，20万起，支取灵活，实时到账，提前支取按活期计息，详情点击http://t.spdb.com.cn/7h7W6wh3s （b6），拒收回复R",
              "score": 0.6589672565460205,
              "metadata": {
                "doc_id": "375f0736-8ffc-48e3-90af-6428c27ec99a",
                "name": "个人大额存单业务介绍",
                "corpus": "个人大额存单业务介绍|十、宣传方式|短信2024-06-27至2024-07-20短信：安心投资之选，保本保息，可转让！3年期大额存单年利率2.6%，2年期大额存单年利率2.15%，20万起，支取灵活，实时到账，提前支取按活期计息，详情点击http://t.spdb.com.cn/7h7W6wh3s （b6），拒收回复R",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:12"
              },
              "retriever_from": "emb_res"
            },
            {
              "content_no": "dac80de0-553a-4435-b057-912df594a68d",
              "content": "公司单位大额存单业务介绍|五、常见问题|5.6、问：大额存单和传统定期存款比较，优点或者说不同点有哪些？|答：我行大额存单发行利率相较我行定期存款挂牌利率较高，且根据不同产品公告的约定，可能会支持更有利的提前支取利率等。",
              "score": 0.6542009115219116,
              "metadata": {
                "doc_id": "d920b15d-0d15-461d-b8b2-6d115f966aef",
                "name": "公司单位大额存单业务介绍",
                "corpus": "公司单位大额存单业务介绍|五、常见问题|5.6、问：大额存单和传统定期存款比较，优点或者说不同点有哪些？|答：我行大额存单发行利率相较我行定期存款挂牌利率较高，且根据不同产品公告的约定，可能会支持更有利的提前支取利率等。",
                "sharing_scope": "面向员工知识",
                "department": "总行网络金融部",
                "knowledge_field": "公司",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:15:44"
              },
              "retriever_from": "emb_res"
            },
            {
              "content_no": "c6ab07cc-c48a-46fb-ae7f-31a03882339d",
              "content": "个人大额存单业务介绍|五、业务规则|5.7 提前支取|该提前支取利率可以是一个利率值，也可以是客户提前支取日我行挂牌活期利率。目前发行的个人大额存单产品：",
              "score": 0.6392731070518494,
              "metadata": {
                "doc_id": "375f0736-8ffc-48e3-90af-6428c27ec99a",
                "name": "个人大额存单业务介绍",
                "corpus": "个人大额存单业务介绍|五、业务规则|5.7 提前支取|按月付息的大额存单产品和到期一次性还本付息的大额存单产品，均支持提前支取。注：原大额存单按月付息无法提前支取，2018年4月24日提前支取上线后对于存量和新增均开放提前支取。个人大额存单可以在到期前办理全额提前支取，但是不支持部分提前支取。个人大额存单允许客户在到期前办理一次提前支取。个人大额存单支持客户提前支取，提前支取不能撤销。客户提前支取大额存单的资金，交易完毕是立即连本带息一起转到客户的备用金账户。提前支取目前仅支持固定利率方式，即客户办理提前支取时，其支取部分资金将根据客户持有时间以及大额存单发行时约定的提前支取利率计算利率所得。该提前支取利率可以是一个利率值，也可以是客户提前支取日我行挂牌活期利率。目前发行的个人大额存单产品：（1）到期一次还本付息的产品若无特别说明，提前支取利率均为支取日我行挂牌活期利率。（2）到期一次还本付息的个别产品提前支取时采取靠档计息规则，当期产品提前支取是否采取靠档计息，请参考《个人大额存单产品汇总表》各期产品说明。若采取靠档计息，则遵循以下规则：客户提前支取是根据该笔个人大额存单的实际续存时间，确定采用该笔个人大额存单起息日我行对应的各档整存整取挂牌利率来计算其整个续存期的利息。若提前支取时实际已存时间，低于整存整取最低档次期限，则按支取日活期利率计息。（例如：1 年期大额存单，在续存7 个月后办理提前支取，则我行将按照起息日6个月的整存整取利率为客户计算这7个月的利息。若1年期大额存单，在续存2个月后办理提前支取，则按支取日活期利率计息。）备注：自2021年1月1日起，我行对于提前支取靠档计息的人民币个人大额存单、安享赢、浦惠存存款产品，调整提前支取时适用的计息规则，详见《关于2021年1月1日起调整靠档计息存款产品服务内容》（3）按月付息大额存单提前支取规则：提前支取时，应付利息按照提前支取日我行挂牌活期利率计算，存期内已付利息超过应付利息，提前支取时扣回超出部分。实付金额为“本金+应付利息(活期利率) -已付利息”",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:12"
              },
              "retriever_from": "emb_res"
            },
            {
              "content_no": "da559e74-8901-4d06-9729-b27b144bf633",
              "content": "个人大额存单业务介绍|五、业务规则|5.3 付息方式|付息摘要为“按月付息大额存单利息”。本行会在每月21日凌晨将当期利息转入客户持有的借记卡活期账户中。大额存单的按月付息利率适用固定利率，在大额存单发行前确定并在发行条款中明确，在大额存单存续期内不调整。一般，该固定利率采用存单票面年化利率固定值的形式。采用逐笔计息法计息。按月付息首月和末月利息：以本金为基数，按零头天数及日利率计息；计算零头天数时，按当期起息日(上一付息日)至付（到）息日实际日历天数计算；利息公式＝本金×零头天数×日利率。非按月付息首月和末月利息：以本金为基数，按月利率计息；利息公式=本金×1(月)×月利率。",
              "score": 0.6345795392990112,
              "metadata": {
                "doc_id": "375f0736-8ffc-48e3-90af-6428c27ec99a",
                "name": "个人大额存单业务介绍",
                "corpus": "个人大额存单业务介绍|五、业务规则|5.3 付息方式|在大额存单发行前确定并通过参数设置方式指定该期存单的付息方式，到期付息和按月付息两种方式二选一。按月付息大额存单自客户成功购买大额存单之日起，在每月指定付息日自动将当期利息给付客户。以存单形式开立的纸质大额存单不支持按月付息，仅支持卡下购买按月付息大额存单。（纸质大额存单目前仅支持到期付息，卡下大额存单两种付息方式均可。）按月付息大额存单产品业务办理渠道支持网点柜面、网上银行和手机银行。一般地，付息日为每月20日。到期当月，如到期日早于20日，以到期日为最后一次付息日；若到期日晚于20日，除了到期当月20日正常给付利息外，到期当日还会按前一付息日至到期日天数结付利息。付息摘要为“按月付息大额存单利息”。本行会在每月21日凌晨将当期利息转入客户持有的借记卡活期账户中。大额存单的按月付息利率适用固定利率，在大额存单发行前确定并在发行条款中明确，在大额存单存续期内不调整。一般，该固定利率采用存单票面年化利率固定值的形式。采用逐笔计息法计息。按月付息首月和末月利息：以本金为基数，按零头天数及日利率计息；计算零头天数时，按当期起息日(上一付息日)至付（到）息日实际日历天数计算；利息公式＝本金×零头天数×日利率。非按月付息首月和末月利息：以本金为基数，按月利率计息；利息公式=本金×1(月)×月利率。其中：日利率（‰）=年利率（%）÷360 , 月利率（‰）=年利率（%）÷12。",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:12"
              },
              "retriever_from": "emb_res"
            },
            {
              "content_no": "487c3d64-2d6d-4e20-945d-b139bfd4ae0c",
              "content": "个人大额存单业务介绍|五、业务规则|5.7 提前支取|（3）按月付息大额存单提前支取规则：提前支取时，应付利息按照提前支取日我行挂牌活期利率计算，存期内已付利息超过应付利息，提前支取时扣回超出部分。实付金额为“本金+应付利息(活期利率) -已付利息”",
              "score": 0.6331070065498352,
              "metadata": {
                "doc_id": "375f0736-8ffc-48e3-90af-6428c27ec99a",
                "name": "个人大额存单业务介绍",
                "corpus": "个人大额存单业务介绍|五、业务规则|5.7 提前支取|按月付息的大额存单产品和到期一次性还本付息的大额存单产品，均支持提前支取。注：原大额存单按月付息无法提前支取，2018年4月24日提前支取上线后对于存量和新增均开放提前支取。个人大额存单可以在到期前办理全额提前支取，但是不支持部分提前支取。个人大额存单允许客户在到期前办理一次提前支取。个人大额存单支持客户提前支取，提前支取不能撤销。客户提前支取大额存单的资金，交易完毕是立即连本带息一起转到客户的备用金账户。提前支取目前仅支持固定利率方式，即客户办理提前支取时，其支取部分资金将根据客户持有时间以及大额存单发行时约定的提前支取利率计算利率所得。该提前支取利率可以是一个利率值，也可以是客户提前支取日我行挂牌活期利率。目前发行的个人大额存单产品：（1）到期一次还本付息的产品若无特别说明，提前支取利率均为支取日我行挂牌活期利率。（2）到期一次还本付息的个别产品提前支取时采取靠档计息规则，当期产品提前支取是否采取靠档计息，请参考《个人大额存单产品汇总表》各期产品说明。若采取靠档计息，则遵循以下规则：客户提前支取是根据该笔个人大额存单的实际续存时间，确定采用该笔个人大额存单起息日我行对应的各档整存整取挂牌利率来计算其整个续存期的利息。若提前支取时实际已存时间，低于整存整取最低档次期限，则按支取日活期利率计息。（例如：1 年期大额存单，在续存7 个月后办理提前支取，则我行将按照起息日6个月的整存整取利率为客户计算这7个月的利息。若1年期大额存单，在续存2个月后办理提前支取，则按支取日活期利率计息。）备注：自2021年1月1日起，我行对于提前支取靠档计息的人民币个人大额存单、安享赢、浦惠存存款产品，调整提前支取时适用的计息规则，详见《关于2021年1月1日起调整靠档计息存款产品服务内容》（3）按月付息大额存单提前支取规则：提前支取时，应付利息按照提前支取日我行挂牌活期利率计算，存期内已付利息超过应付利息，提前支取时扣回超出部分。实付金额为“本金+应付利息(活期利率) -已付利息”",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:12"
              },
              "retriever_from": "emb_res"
            },
            {
              "content_no": "fc238460-5dc6-4b13-a2b0-c689aeb29f23",
              "content": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|三、涉及产品|浦浦发发借记卡、浦浦发发熊猫卡",
              "score": 3.5547523498535156,
              "metadata": {
                "doc_id": "219d7d2e-adcd-428b-be98-edd6a45606a0",
                "name": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010",
                "corpus": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|三、涉及产品|浦浦发发借记卡、浦浦发发熊猫卡",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:20"
              },
              "retriever_from": "text_res"
            },
            {
              "content_no": "8c84335d-e44e-4bba-a20e-05a850f0174b",
              "content": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|十一、常见问题|11.1我申请了浦浦发发借记卡或浦浦发发熊猫卡，是否就可以享受“爱E存”服务了？|1）父母（18周岁及以上成年人）在手机银行“爱E存专区”开立浦浦发发借记卡Ⅱ类户，或在手机银行“办卡专区”开立浦浦发发借记卡或浦浦发发熊猫卡Ⅱ类户。2）16周岁以下未成年人，在监护人的陪同下，以本人名义通过柜面开立浦浦发发借记卡或浦浦发发熊猫卡。详见三、发卡对象",
              "score": 3.5273563861846924,
              "metadata": {
                "doc_id": "219d7d2e-adcd-428b-be98-edd6a45606a0",
                "name": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010",
                "corpus": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|十一、常见问题|11.1我申请了浦浦发发借记卡或浦浦发发熊猫卡，是否就可以享受“爱E存”服务了？|答：不是。该卡支持全部符合办卡条件的客户申请，但仅通过以下方式申领的浦浦发发借记卡或浦浦发发熊猫卡能同步开通“爱E存”产品服务：1）父母（18周岁及以上成年人）在手机银行“爱E存专区”开立浦浦发发借记卡Ⅱ类户，或在手机银行“办卡专区”开立浦浦发发借记卡或浦浦发发熊猫卡Ⅱ类户。2）16周岁以下未成年人，在监护人的陪同下，以本人名义通过柜面开立浦浦发发借记卡或浦浦发发熊猫卡。详见三、发卡对象",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:20"
              },
              "retriever_from": "text_res"
            },
            {
              "content_no": "bd0315ce-8a87-42ae-a152-899def17411f",
              "content": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|六、发卡对象|所有符合办卡条件的客户均可在网点或线上渠道申领浦浦发发借记卡或浦浦发发熊猫卡。但仅通过以下方式申领的浦浦发发借记卡或浦浦发发熊猫能同步开通“爱E存”产品服务：",
              "score": 3.486825942993164,
              "metadata": {
                "doc_id": "219d7d2e-adcd-428b-be98-edd6a45606a0",
                "name": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010",
                "corpus": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|六、发卡对象|所有符合办卡条件的客户均可在网点或线上渠道申领浦浦发发借记卡或浦浦发发熊猫卡。但仅通过以下方式申领的浦浦发发借记卡或浦浦发发熊猫能同步开通“爱E存”产品服务：1）父母（18周岁及以上成年人）在手机银行“爱E存专区”开立浦浦发发借记卡Ⅱ类户，或在手机银行“办卡专区”开立浦浦发发借记卡或浦浦发发熊猫卡Ⅱ类户。2）16周岁以下未成年人，在监护人的陪同下，以本人名义通过柜面开立浦浦发发借记卡或浦浦发发熊猫卡。对于居住在中国境内16周岁以下的未成年人，应由监护人携带本人有效身份证件、申请人有效身份证件以及监护关系证明（户口簿、出生证明等），通过我行任意网点办理浦浦发发借记卡或浦浦发发熊猫卡（相关证件要求建议与网点确认）。",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:20"
              },
              "retriever_from": "text_res"
            },
            {
              "content_no": "7daeea70-7175-4736-af70-0bd06be285a1",
              "content": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|十一、常见问题|11.3浦浦发发借记卡或浦浦发发熊猫卡换卡后，是否还能使用“爱E存”服务？|答：若客户原来的浦浦发发借记卡或浦浦发发熊猫卡从特定场景开立（具体场景详见常见问题1），则换卡后仍可享受对应服务。",
              "score": 3.47634220123291,
              "metadata": {
                "doc_id": "219d7d2e-adcd-428b-be98-edd6a45606a0",
                "name": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010",
                "corpus": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|十一、常见问题|11.3浦浦发发借记卡或浦浦发发熊猫卡换卡后，是否还能使用“爱E存”服务？|答：若客户原来的浦浦发发借记卡或浦浦发发熊猫卡从特定场景开立（具体场景详见常见问题1），则换卡后仍可享受对应服务。",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:20"
              },
              "retriever_from": "text_res"
            },
            {
              "content_no": "be436187-1cfc-464a-8e0e-9074b681a1ab",
              "content": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|五、卡片名称及性质|5.1卡片名称|浦浦发发借记卡、浦浦发发熊猫卡",
              "score": 3.459643840789795,
              "metadata": {
                "doc_id": "219d7d2e-adcd-428b-be98-edd6a45606a0",
                "name": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010",
                "corpus": "浦浦发发借记卡和浦浦发发熊猫卡介绍1010|五、卡片名称及性质|5.1卡片名称|浦浦发发借记卡、浦浦发发熊猫卡",
                "sharing_scope": "面向员工知识",
                "department": "总行零售业务部（消费者权益保护部）",
                "knowledge_field": "零售",
                "knowledge_type": "产品",
                "knowledge_column": "无",
                "type": "D",
                "is_valid": "1",
                "datetime": "2025/09/02 21:16:20"
              },
              "retriever_from": "text_res"
            }
          ],
            "rerank_service":  {
                        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
                        "SourceSysId": "05600004",
                        "ConsumerId": "10890001",
                        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
                        "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
                        "ApiName": "bge-rerank-fengxian-new"
                    }
          ,
          "top_k": 5
        }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))


