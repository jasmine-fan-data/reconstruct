# -*- coding: utf-8 -*-

import json
from typing import List, Dict, Any
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import apply_filters #
from utils import build_effective_query #
from error_tracker import add_error, get_errors_str, clear_errors
def run(inputs: Dict[str, Any]):
    """
    data_filter 算子入口：对候选文档执行相关性和合规性筛选。
    """
    resp = ResMsg()

    try:        
        #query: str = inputs.get("query", "")
        rewritten_query: str = inputs.get("rewritten_query", "")
        expanded_queries: List[str] = inputs.get("expanded_queries") or []
        messages: List[Dict[str, str]] = inputs.get("messages") or []
        candidate_docs = inputs.get("candidate_docs") or []
        llm_service = inputs.get("llm_service") or {}
        filter_types: List[str] = inputs.get("filter_types") or []
        #query = inputs.get("query", "")
        # 构造query：按优先级获取最佳重排用查询
        query = build_effective_query(rewritten_query, expanded_queries, messages)
        # 参数校验
        isSafeParams=True        
        if not all([candidate_docs, llm_service,filter_types]):
            logger.error("参数校验失败：candidate_docs 或 filter_types 或llm_service 为空")
            isSafeParams = False
        #校验llm_service配置
        is_valid, message = validate_llm_service(llm_service)
        if not is_valid:
            logger.error("llm_service参数校验失败："+message)
            resp.update(
                  code=ResponseCode.PARAM_FAIL,
                  msg=message,
                  data={"candidate_docs": []}
              )
            return resp.data
        # filter_types参数合规性校验
        valid_types = {"compliance", "relevance"}
        for item in filter_types:
          if item not in valid_types:
            logger.error("filter_types参数校验失败")
            isSafeParams = False
            
        if not isSafeParams:
            resp.update(
                  code=ResponseCode.PARAM_FAIL,
                  msg=ResponseMessage.PARAM_FAIL,
                  data={"candidate_docs": []}
              )
            return resp.data

        # 执行过滤逻辑
        filtered_docs = apply_filters(candidate_docs, llm_service,filter_types, query)
        if len(filtered_docs)==0:
            errors_str = get_errors_str()
            #logger.error(f"输出校验为空: {errors_str}")
            return {
                "code": ResponseCode.SUCCESS,
                "msg": f"输出校验为空: {errors_str}" if errors_str else "candidate_docs为空",
                "data": {"candidate_docs": filtered_docs}
            }
        else:    
          resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"candidate_docs": filtered_docs}
        )
        return resp.data

    except Exception as e:
        logger.exception("run() 内发生业务异常")
        add_error(e)
        errors_str = get_errors_str()
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"业务处理失败: {errors_str}" if errors_str else f"业务处理失败: {str(e)}",
            data={"candidate_docs": []}
        )
        return resp.data

def validate_llm_service(llm_service):
    """校验LLM服务配置，返回校验结果"""
    
    try:
        # 检查是否为字典类型
        if not isinstance(llm_service, dict):
            return False, "llm_service 必须是字典类型"
        
        # 检查必需的键是否存在
        required_keys = ["base_url", "api_key", "model_name"]
        for key in required_keys:
            if key not in llm_service:
                return False, f"llm_service 缺少必需字段: {key}"
        
        # 校验 base_url
        base_url = llm_service["base_url"]
        if not isinstance(base_url, str):
            return False, "base_url 必须是字符串类型"
        if base_url.strip() == "":
            return False, "base_url 不能为空"
        if not base_url.startswith(("http://", "https://")):
            return False, "base_url 必须是有效的URL格式"
        
        # 校验 api_key
        api_key = llm_service["api_key"]
        if not isinstance(api_key, str):
            return False, "api_key 必须是字符串类型"
        
        # 校验 model_name
        model_name = llm_service["model_name"]
        if not isinstance(model_name, str):
            return False, "model_name 必须是字符串类型"
        if model_name.strip() == "":
            return False, "model_name 不能为空"
        
        return True, "校验通过"
        
    except Exception as e:
        return False, f"校验过程中发生错误: {str(e)}"
        
if __name__ == "__main__":
    demo_input = {
          "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
          },
          "messages": [
            {
              "role": "user",
              "content": "我想办理大额存单，有什么利率优惠吗？"
            }
          ],
          "rewritten_query": "浦银金融〔2025〕22号通知中总行交易业务支持的具体内容有哪些？",
    "expanded_queries": [
      "浦银金融2025年第22号通知里提到的总行交易业务支持包括哪些方面？",
      "根据浦银金融22号文件，总行对于交易业务提供了哪些支持措施？",
      "浦银金融2025年22号通知中，总行在交易业务上有哪些支持政策？"
    ],
          "candidate_docs": [
      {
        "content_no": "1600015d-872e-46fa-8970-20574c65108e",
        "content": "关于开展小企业客户在线保理业务的通知_浦银办发〔2022〕358号| 的通知",
        "score": 0.5974147915840149,
        "metadata": {
          "doc_id": "75c13960-5ffb-4863-b1b0-ca72cbef2a3e",
          "name": "关于开展小企业客户在线保理业务的通知_浦银办发〔2022〕358号",
          "corpus": "关于开展小企业客户在线保理业务的通知_浦银办发〔2022〕358号|关于开展小企业客户在线保理业务\n的通知\n各境内分行，总行交易银行部(普惠金融部)、公司业务部、风险管理部、授信管理部、特殊资产管理部、运营管理部、法律合规部(案件防控办公室)：\n为适应当前小企业互联网融资的发展趋势和业务需求，提升我行保理业务竞争力，提高业务处理效率，更好服务小企业，根据《上海浦东发展银行国内保理业务管理办法》(浦银发〔2014〕949号)、《上海浦东发展银行中小微企业在线融资业务管理办法(B/0)》(浦银办发〔2021〕421号)等制度，现就小企业客户在线保理业务有关要求通知如下，请遵照执行。\n定义\n本通知所称在线保理业务，指卖方(小企业客户)转让其合法拥有的应收账款债权给我行，在核心企业承诺不会以任何理由提出商业纠纷或拒绝付款的前提下，通过网络方式(含公司网银、API、手机APP等)申请保理融资，后续由我行小企业在线融资平台(以下简称“在线融资平台”)等相关系统自动完成审核及融资发放的保理融资业务。\n本通知所称买方(核心企业)，指对基础交易产生的应收账款承担最终无条件付款责任的主体。\n本通知所称小企业客户，其认定标准按照《关于调整总行交易银行部(普惠金融部)小企业金融服务中心(科技金融中心)业务范围的通知》(浦银办发〔2021〕437号)执行。\n本通知所称买方的共同债务人，指在保理融资业务中，基于买方对我行应收账款的付款义务，向我行承担无条件的、不可撤销的共同付款责任的主体。 \n本通知所称卖方的共同债务人，指在保理融资业务中，基于卖方对我行保理融资的还款义务，向我行承担无条件的、不可撤销的共同还款责任的主体。",
          "sharing_scope": "面向员工知识",
          "department": "总行普惠金融部",
          "knowledge_field": "无",
          "knowledge_type": "制度",
          "knowledge_column": "数智普惠",
          "type": "D",
          "is_valid": "1",
          "datetime": "2025/10/21 14:15:41"
        },
        "retriever_from": "emb_res"
      },
      {
        "content_no": "b4e2d85d-f7bd-4fe1-9ce8-7a7e100f3a8f",
        "content": "关于调整《上海浦东发展银行中小微企业在线融资业务管理办法（B_0）》项下适用范围的通知_浦银办发〔2023〕472号| 各境内分行，总行公司业务部、交易银行部、普惠金融部(科创金融及乡村振兴部)、风险管理部、授信管理部、特殊资产管理部、运营管理部、信息科技部(金科中心)、法律合规部(案件防控办公室)：",
        "score": 0.5957474112510681,
        "metadata": {
          "doc_id": "b6d91871-407c-4d49-80d6-fd466f20a9d1",
          "name": "关于调整《上海浦东发展银行中小微企业在线融资业务管理办法（B_0）》项下适用范围的通知_浦银办发〔2023〕472号",
          "corpus": "关于调整《上海浦东发展银行中小微企业在线融资业务管理办法（B_0）》项下适用范围的通知_浦银办发〔2023〕472号|关于调整《上海浦东发展银行中小微企业\n在线融资业务管理办法(B/0)》项下\n适用范围的通知\n各境内分行，总行公司业务部、交易银行部、普惠金融部(科创金融及乡村振兴部)、风险管理部、授信管理部、特殊资产管理部、运营管理部、信息科技部(金科中心)、法律合规部(案件防控办公室)：\n为适应当前数字化经营发展趋势和市场需求，进一步丰富公司客户在线融资业务产品体系，总行现对《上海浦东发展银行中小微企业在线融资业务管理办法(B/0)》(浦银办发〔2021〕421号)第二条适用范围进行调整，具体如下：\n将原办法项下第二条适用范围：\n“本办法适用于通过企业在线融资平台进行自动化审批授信额度、业务额度或单笔提款，包括公司类企业客户基于线上渠道(公司网上银行、公司手机银行、API等)自助办理的表内授信业务。\n本办法适用客户范围为总行小企业金融服务中心专营范围之内的、且符合工信部划型标准的中型、小型和微型企业客户(以下简称“中小微企业”)。”\n调整为：\n“本办法适用于通过企业在线融资平台进行自动化审批授信额度、业务额度或单笔提款，包括公司类企业客户基于线上渠道(公司网上银行、公司手机银行、API等)自助办理的表内授信业务以及全额保证金质押项下的表外授信业务。全额保证金质押项下表外授信业务的账务处理、纸质文本出具(如涉及)相关职责等由相关在线业务产品制度明确。 \n本办法适用客户范围为总行小企业金融服务中心专营范围之内的、且符合工信部划型标准的中型、小型和微型企业客户(以下简称“中小微企业”)。\n同时，在办理公司客户在线融资业务时，各分行需在客户信息采集、数据维护、数据报送过程中确保相关数据信息的准确采集、及时更新维护及敏感数据保密等工作。”\n《上海浦东发展银行中小微企业在线融资业务管理办法(B/0)》(浦银办发〔2021〕421号)其他内容维持不变。\n本通知自印发之日起实施。\n执行中如遇问题，请与总行普惠金融部(科创金融及乡村振兴部)陈妍霖(021-61617942)联系。\n上海浦东发展银行办公室\n2023年11月17日",
          "sharing_scope": "面向员工知识",
          "department": "总行普惠金融部",
          "knowledge_field": "无",
          "knowledge_type": "制度",
          "knowledge_column": "数智普惠",
          "type": "D",
          "is_valid": "1",
          "datetime": "2025/10/21 14:15:13"
        },
        "retriever_from": "emb_res"
      },
      {
        "content_no": "e86e64ea-16d9-4e74-b12c-505e5901ef6a",
        "content": "全球司库业务操作提示-客户经理版|二、业务概览|附件（推文末尾可查看）附件1：浦银办发〔2023〕533号-关于印发《上海浦东发展银行全球司库业务管理办法（B_0）》等规章制度的通知附件2：浦银运营〔2024〕21号-关于印发《上海浦东发展银行全球司库业务运营操作规程（B_0）》及交易操作手册的通知附件3：全球司库业务表单(供参考)-空白附件4：关于调整服务收费项目的公示（现金管理业务）",
        "score": 0.592531144618988,
        "metadata": {
          "doc_id": "452ed278-f025-4021-ae2b-0093bb242af8",
          "name": "358-全球司库业务操作提示-客户经理版",
          "corpus": "全球司库业务操作提示-客户经理版|二、业务概览|附件（推文末尾可查看）附件1：浦银办发〔2023〕533号-关于印发《上海浦东发展银行全球司库业务管理办法（B_0）》等规章制度的通知附件2：浦银运营〔2024〕21号-关于印发《上海浦东发展银行全球司库业务运营操作规程（B_0）》及交易操作手册的通知附件3：全球司库业务表单(供参考)-空白附件4：关于调整服务收费项目的公示（现金管理业务）",
          "sharing_scope": "面向员工知识",
          "department": "总行运营管理部",
          "knowledge_field": "运营",
          "knowledge_type": "流程",
          "knowledge_column": "无",
          "type": "D",
          "is_valid": "1",
          "datetime": "2025/09/02 21:14:24"
        },
        "retriever_from": "emb_res"
      },
      {
        "content_no": "ebfb0d9a-68a1-4ae1-9cac-739ea2a6a0f4",
        "content": "附件1：上海浦东发展银行跨境业务政策审核规范（8.0版）|二、第二章 外汇业务经常项目-货物贸易（对公）|2.1 外汇业务-经常项目-货物贸易（对公）|（四）法规依据(1).国家外汇管理局关于进一步优化贸易外汇业务管理的通知（汇发〔2024〕11号）；(2).中国人民共和国海关总署 国家外汇管理局公告（2019年第93号）；(3).《国家外汇管理局关于建立外汇政策绿色通道支持新型冠状病毒感染的肺炎疫情防控工作的通知》（汇综发〔2020〕2号）；(4).国家外汇管理局关于印发《经常项目外汇业务指引（2020年版）》的通知（汇发〔2020〕14号）。2.2.4.18  期货交易所开展的期货实物交割外汇收支（一）审核材料根据展业原则进行实物交割背景审核。",
        "score": 0.5924674272537231,
        "metadata": {
          "doc_id": "7fa59b54-a5ff-4025-8af7-d753805fc5c5",
          "name": "附件1：上海浦东发展银行跨境业务政策审核规范（8.0版）",
          "corpus": "附件1：上海浦东发展银行跨境业务政策审核规范（8.0版）|二、第二章 外汇业务经常项目-货物贸易（对公）|2.1 外汇业务-经常项目-货物贸易（对公）|企业提供的进口货物报关单、进境货物备案清单或保税核注清单上的收发货人为其他机构的，还应提供付汇人与收发货人不一致原因的书面说明、可证实交易真实性及该不一致情况的商业凭证以及相关海关监管单证。经办行可按照展业原则，审核交易的真实性、合理性及收付汇与进出口主体不一致的相关材料后办理，并在涉外收支申报交易附言中注明“非报关人”。（三）其他注意事项关注2.3审核原则有关单证签注、代理进出口、提前购汇、《货物贸易外汇业务登记表》签注、电子单证审核、防疫等注意事项。（四）法规依据(1).国家外汇管理局关于进一步优化贸易外汇业务管理的通知（汇发〔2024〕11号）；(2).中国人民共和国海关总署 国家外汇管理局公告（2019年第93号）；(3).《国家外汇管理局关于建立外汇政策绿色通道支持新型冠状病毒感染的肺炎疫情防控工作的通知》（汇综发〔2020〕2号）；(4).国家外汇管理局关于印发《经常项目外汇业务指引（2020年版）》的通知（汇发〔2020〕14号）。2.2.4.17 边境贸易企业边境贸易外汇收支（一）审核材料参考企业货物贸易项下收支审核材料。（二）审核要求(1).边境贸易外汇收支，应具有真实、合法的贸易背景，且与货物进出口情况一致。(2).应对边贸企业提交的边境贸易交易单证的真实性及其与贸易外汇收支的一致性进行合理审核。(3).边贸企业边境贸易项下出口收取外币现钞，应填写《境内收入申报单》，凭商业单据（合同或发票等）和出口货物报关单办理现钞结汇或入账手续。上述现钞结汇或现钞入账金额达到规定入境申报金额的，边贸企业还应提供经海关签章的《海关申报单》正本。边贸企业边境贸易项下进口支付外币现钞，按照现行外币现钞管理规定办理。（三）其他注意事项关注2.3审核原则有关单证签注、代理进出口、提前购汇、《货物贸易外汇业务登记表》签注、电子单证审核、防疫等注意事项。（四）法规依据(1).国家外汇管理局关于进一步优化贸易外汇业务管理的通知（汇发〔2024〕11号）；(2).中国人民共和国海关总署 国家外汇管理局公告（2019年第93号）；(3).《国家外汇管理局关于建立外汇政策绿色通道支持新型冠状病毒感染的肺炎疫情防控工作的通知》（汇综发〔2020〕2号）；(4).国家外汇管理局关于印发《经常项目外汇业务指引（2020年版）》的通知（汇发〔2020〕14号）。2.2.4.18  期货交易所开展的期货实物交割外汇收支（一）审核材料根据展业原则进行实物交割背景审核。（二）审核要求(1).我行作为存管银行办理期货实物交割项下货物贸易收支业务，应按照展业原则进行真实性、合规性审核，并按规定办理实际收付数据和还原数据申报。(2).境外交易者和境外经纪机构应通过境内期货公司向期货交易所办理期货实物交割项下的货款结算。(3).办理期货实物交割项下货款结算的境内期货公司，应办理名录登记且分类等级为A 类。（三）其他注意事项参与期货实物交割业务的会员和境内外交易者不得构造交易转移资金，不得以任何方式逃避外汇监管。",
          "sharing_scope": "面向员工知识",
          "department": "总行跨境金融部（离岸业务中心）",
          "knowledge_field": "公司",
          "knowledge_type": "流程",
          "knowledge_column": "跨境政策",
          "type": "D",
          "is_valid": "1",
          "datetime": "2025/09/02 21:14:54"
        },
        "retriever_from": "emb_res"
      },
      {
        "content_no": "37ed756f-882e-4fb5-a719-fb54844ee3a6",
        "content": "关于与金网络及核心企业在线开展买断型保理业务补充事项的通知（适用于总行小企业金融服务中心专营范围的企业）_浦银办发〔2022〕200号|附件：1.在线保理业务尽职调查表(金网络模式)(参考版)|2.在线保理业务资料清单(金网络模式)(参考\n版)\n3.应收账款转让通知书(适用于航信平台航信模\n式小企业在线业务)\n上海浦东发展银行办公室\n2022年5月24日",
        "score": 0.5916787981987,
        "metadata": {
          "doc_id": "75f7a687-9cca-4670-a132-072f9489ec5a",
          "name": "关于与金网络及核心企业在线开展买断型保理业务补充事项的通知（适用于总行小企业金融服务中心专营范围的企业）_浦银办发〔2022〕200号",
          "corpus": "关于与金网络及核心企业在线开展买断型保理业务补充事项的通知（适用于总行小企业金融服务中心专营范围的企业）_浦银办发〔2022〕200号|附件：1.在线保理业务尽职调查表(金网络模式)(参考版)|2.在线保理业务资料清单(金网络模式)(参考\n版)\n3.应收账款转让通知书(适用于航信平台航信模\n式小企业在线业务)\n上海浦东发展银行办公室\n2022年5月24日\n附件1：\n在线保理业务尽职调查表(金网络模式)\n(参考版)\n分行应在本调查表要求基础上，制定分行执行的在线保理业务尽职调查表，并由分行授信审查审批部门审核通过后方可使用：\n附件2：\n在线保理业务资料清单(金网络模式)\n(参考版)\n附件3：\n编号：\n应收账款转让通知书\n(适用于航信平台航信模式小企业在线业务)\n应收账款转让通知书\n(适用于航信平台航信模式小企业在线业务)\n致：                               [核心买方名称]\n敬启者：\n1．本公司特此通知贵公司，本公司已经与上海浦东发展银行股份有限公司              行(简称“浦发银行”)于       年       月       日签订了一份《保理协议(适用于航信平台航信模式)》(合同编号：                  )(简称为“保理协议”)。\n2. 根据保理协议，本公司已向浦发银行转让如下现有的和将有的应收账款债权电子凭证即以“航信”记载的应收账款债权以及因该应收账款债权享有的全部权利，直至浦发银行书面通知终止或者表示拒绝。(请打“(”进行选择，不选的打“X”)\n□(1)本公司自____年____月____日至____年____月____日之内发生的对贵公司所享有的所有(包括现有的和将有的)以“航信”为电子凭证的应收账款债权以及因该应收账款债权享有的全部权利；\n□(2)本公司在下述合同或订单项下对贵公司所享有的所有(包括现有的和将有的)以“航信”为电子凭证的应收账款债权以及因该应收账款债权享有的全部权利。\n同时，本公司已与贵公司达成合意。贵公司确认，在上述(1)描述的应收账款项下，未来本公司享有的以“航信”为电子凭证的应收账款转让给浦发银行申请保理融资；或在(2)描述的应收账款项下，如果未来本公司拟就本通知书所列示的合同或订单之外其他合同或订单项下的以“航信”为电子凭证的应收账款转让给浦发银行申请保理融资，则：浦发银行通过系统接口将应收账款债权转让信息通过标准化接口自动传送到航信平台系统，届时应收账款债权转让的明细信息一经成功传达至航信平台，即视为相应应收账款债权转让已通知贵公司，对贵公司具有法律约束力，无需贵公司另行单笔书面确认。本公司不再向贵公司另行签署纸质版《应收账款转让通知书》(适用于航信平台航信模式小企业在线业务)，特此确认。\n3. 本公司将继续履行与贵公司签署的基础交易合同(包括购销合同及/或服务合同)项下对贵公司的供货义务及其它相应义务，并且贵公司将继续收到由本公司直接开出的发票。\n4. 相关航信为电子凭证项下所有的到期账款，如无浦发银行的其它特别通知，必须支付给浦发银行。请将款项支付至以下账号：\n5．本通知书为本公司的真实意思表示，本通知书一经本公司签署后立即生效，本通知书不可撤销。\n6．保理协议中相关用语的定义在本通知书中具有同样的含义。\n抄送：上海浦东发展银行股份有限公司                    行",
          "sharing_scope": "面向员工知识",
          "department": "总行普惠金融部",
          "knowledge_field": "无",
          "knowledge_type": "制度",
          "knowledge_column": "数智普惠",
          "type": "D",
          "is_valid": "1",
          "datetime": "2025/10/21 14:15:25"
        },
        "retriever_from": "emb_res"
      }
    ],
          "filter_types": [
            "relevance",
            "compliance"
          ]
        }
    output = run(demo_input)
    print(json.dumps(output, ensure_ascii=False, indent=2))
