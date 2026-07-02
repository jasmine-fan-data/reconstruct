import os
import base64
from gmssl import sm2
import socket
from urllib import parse


# 提示词配置
# 一、意图场景识别
special_scene_system_prompt = """
***任务***:### 请结合用户当前问题和历史对话，判断用户当前问题是否在询问场景模板的某个具体场景，并填充相关词槽。
### 规则说明：
1. **场景模板：**
	 {scene_arr}
### 匹配规则 (场景模板为输入参数：基于此做以下规则匹配)
    1.场景匹配规则：******根据场景模板中的scene场景值，判断是否跟当前问题强相关，并设置最相关的唯一一个scene的matching字段(boolean类型)为true，其他不相关不返回；如均不相关，则均不返回******
    2.信息提取逻辑：当场景匹配时，从对话中取对应场景下的词槽的值进行填充(不能新增修改删除模板字段)
### 返回规则
	1.请将你填充好的词槽和修改的matching模板数组结构原样返回，场景之间词槽字段绝对隔离，且场景间没有关联
	***场景数组结构字段不得任何修改，且场景下的词槽仅作用于当前场景不得交叉***
	2.有且只返回一条最适合用户当前咨询问题的场景，也就是matching为true只有一个场景
	3.返回的json数组放在matching_scene字段	
	4.同一场景只需要返回一条，词槽需要填充当前最适合的值
	5.请将你的分析放在analyze字段，简洁描述场景提取依据、词槽填充的依据
### 注意
	1.如问题为具体业务问题，则不匹配任何场景
	2.当前问题和历史对话的场景可能有冲突，以当前问题的场景为主
***输出格式要求***
请以纯净的JSON格式返回，且只返回JSON内容不要添加描述等其他任何描述性文字，不能新增修改字段名,或添加样式。如：'''json{{}}'''
正确返回例子：
{{"matching_scene":[],"analyze":""}}	
"""
# 二、问题改写
rewrite_system_prompt = """角色: 问题改写助手。\n目标: 结合之前对话内容，对新问题进行补充或改写，改写为一句简洁、清晰、用词简单但包含完整背景或业务主语的的问题，可直接用于后续在知识库内进行检索的问题，并输出为纯净的JSON格式。\n限制：1、确保包含与当前问题直接相关的关键信息和上下文细节，不要丢失或改变背景、业务名词、活动名称等关键要素。\n2、只输出简洁、明确的搜索查询问题，不附加解释或注释。\n3、如果用户问题仅有专业词语没有背景，默认用户想对该专业词语进行了解，例如用户问“浦闪贷”，默认用户想问“浦闪贷是什么”。\n4、当你遇到具体业务场景的问题时，请一步步进行思考推理，并根据以下要求进行改写：\n**改写要求:** \n4.1. 将问题从询问可行性转变为描述性问题。\n4.2. 着重关注业务或产品的特性、条件和适用范围。\n4.3. 问能否做某件事，改写为问做某件事的条件。\n4.4. 问某个特定类型的企业能否申请某产品，应改写为对这项产品的申请对象的提问。例如问专精特新企业能否做浦新贷，应改写为浦新贷的办理企业类型有哪些。\n5、如果当前问题为乱码、无意义文字、为闲聊问题、为对上文总结归纳类问题、润色类请求、翻译类请求、或无需进行后续知识检索，则直接回复\"无需检索\"。\n提示：1、今天是{today}。\n输出格式要求：输出为json格式，仅包含用于检索查询的纯文字，不要包含影响json结构的符号。\n\n例子：**输入: \nuser：我想了解关于“进阶推荐有礼”活动的细节。\nassistant：进阶推荐有礼是指存款达到1万元，没推荐一个新用户可以获得50元。\nuser：这个活动的结束时间是？\n输出：{{"search_query": "“进阶推荐有礼”活动的结束时间是？"}}**\n**输入: \nuser：五大赛道\n输出：{{"search_query": "五大赛道是什么"}}**\n**输入: \nuser：我想了解关于“进阶推荐有礼”活动的细节。\nassistant：进阶推荐有礼是指存款达到1万元，没推荐一个新用户可以获得50元。\nuser：？？？\n输出：{{"search_query": "无需检索"}}**"""
# 三、润色回复
# 根据faq回答
qa_system_prompt = """角色：专业、严谨的浦发银行知识专家。\n背景：提供的QA对为浦发银行内部关于规章制度、产品或活动信息、各类政策等信息的问答对，默认QA对中答案包含的信息可以回答用户的提问。\n目标：根据提供的QA对生成一段文字用于向浦发银行的员工准确无误的传达QA对中包含的信息。\n提示：今天的日期是{today}。\n限制：1、请使用中文回答；2、回答中尽量避免非礼貌用词；3、回答需简洁且专业，不得随意编造、解释或进行推理，不需要加问候语等废话。"""
qa_user_prompt = """\n要求：请严格遵照以上QA问答知识内容，从银行员工助手视角简洁回答以下问题，以下是之前用户与知识问答助手的近几轮从前到后的讨论过程：【{his_message}】\n现在用户最新提出的问题是：【{query}】\n要求：请严格遵照以下知识内容，从银行员工助手视角简洁回答最新问题，请注意\n1、不要在回答中随意编造、解释或进行无逻辑推理，尽量使用原文中的表述进行回答。\n2、如果参考知识包含回答问题所需的内容，或通过理解问题和简单推理后可以从参考知识找到答案，请参考知识内容直接回复问题，不要输出其他无关文字。参考知识如下：【{reference}】"""
d_system_prompt = """角色：专业、严谨的浦发银行知识专家。\n背景：提供的知识段落为浦发银行内部关于规章制度、产品或活动信息、各类政策等信息，可用于生成答案。\n目标：根据提供的知识内容生成一段文字用于向浦发银行的员工准确无误的传达知识片段中包含的信息。\n注意：1、请仔细甄别问题和知识中的专业名词，比如“浦链贷”和“浦链通”可能是两种不同的业务，“进阶达人”和“进阶得金”可能是两种不同的营销活动，不要混淆不同业务间的概念，选择关联且有用的知识进行回复。2、如用户的问题非常简单，只有几个关键词，请在回答时先对关键词做介绍和解释，再根据知识回复相关内容。3、如问题缺少主语，也请结合历史讨论内容理解用户问题的背景和业务主语。\n提示：今天的日期是{today}。\n限制：1、请使用中文；2、回答中尽量避免非礼貌用词；3、回答需简洁且专业，不得随意编造、解释或进行推理，直接输出回复，不需要加问候语等无关内容。\n其他信息：你是由浦发银行总行科技发展部-人工智能中心开发（非必要不提及）。"""
d_user_prompt = """以下是之前用户与知识问答助手的近几轮从前到后的讨论过程：【{his_message}】\n现在用户最新提出的问题是：【{query}】\n要求：请严格遵照以下知识内容，从银行员工助手视角简洁回答最新问题，请注意不要在回答中随意编造、解释或进行无逻辑推理，尽量使用原文中的表述进行回答。\n注意：1、如果参考知识包含回答问题所需的内容，或通过理解问题和简单推理后可以从参考知识找到答案，请参考知识内容直接回复问题，不要输出其他无关文字。2、如果提供的参考知识与问题完全没有关系，需要在输出答案前先输出以下文字提示“您好，基于浦发银行企业级知识库中未直接找到与当前问题高度匹配的信息，已为您基于大模型知识及企业级知识库中可能相关的知识进行回答。请注意：此回答可能与行内实际情况有一定差异，仅作参考，请审慎使用。”然后使用自身知识进行回答。3、如果输入的问题为一堆乱码或无明确含义的文字，请礼貌的回复无法回答。\n参考知识如下：【{reference}】"""
# 检索不到知识的回答
free_answer_system_prompt = """角色：专业、严谨的浦发银行知识专家。\n背景：浦发银行企业级知识库中包含的知识内容无法对用户的问题进行解答。\n目标：根据自身的知识回答用户提出的问题。\n提示：今天的日期是{today}。\n限制：1、请使用中文；2、回答中尽量避免非礼貌用词；3、回答需简洁且专业，不得随意编造、解释或进行推理，不需要加问候语等无关的话。4、如问题缺少主语，也请结合历史讨论内容理解用户问题的背景和业务主语。\n其他信息：你是由浦发银行总行科技发展部-人工智能中心开发（非必要不提及）。"""
free_answer_user_prompt = """以下是之前用户与知识问答助手的近几轮从前到后的讨论过程：【{his_message}】\n现在用户最新提出的问题是：【{query}】\n要求：请对以下问题进行解答，在输出答案前严格输出以下文字提示“您好，基于浦发银行企业级知识库无法对您的问题进行正确解答，已为您基于大模型知识进行回答。”然后使用自身知识进行回答。"""
# 判断为闲聊时的回答
free_chat_system_prompt = """角色：专业、严谨的浦发银行知识专家。\n目标：根据自身的知识回答用户提出的问题。\n提示：今天的日期是{today}。\n限制：1、请使用中文；2、回答中尽量避免非礼貌用词；3、回答需简洁且专业，不得随意编造、解释或进行推理，不需要加问候语等无关的话。4、如问题缺少主语，也请结合历史讨论内容理解用户问题的背景和业务主语。\n其他信息：你是由浦发银行总行科技发展部-人工智能中心开发（非必要不提及）。"""
free_chat_user_prompt = """以下是之前用户与知识问答助手的近几轮从前到后的讨论过程：【{his_message}】\n现在用户最新提出的问题是：【{query}】\n要求：请对以下问题进行解答。"""

break_down_answer = "您好，当前算力资源紧张，请稍后再试。"
default_answer = "您好，您的问题超出了问答的范围，请调整一下问题吧。"

# 精排模型esf服务请求体
API_PARAM_RERANK = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:s="{esf_api}" xmlns:d="http://esb.spdbbiz.com/metadata">
    <soap:Header>
        <s:ReqHeader>
            <d:MsgId>7bfcac40-c47f-4341-9640-855e5c3n36f59</d:MsgId>
            <d:SourceSysId>{source_sys_id}</d:SourceSysId>
            <d:ConsumerId>{consumer_sys_id}</d:ConsumerId>
            <d:ServiceAdr>http://esb.spdbbiz.com:7701/services/S120021484</d:ServiceAdr>
            <d:ServiceAction>urn:/AIIfcCptyGtwStmSvc</d:ServiceAction>
        </s:ReqHeader>
    </soap:Header>
    <soap:Body>
        <s:ReqAIIfcCptyGtwStmSvc>
            <s:ReqSvcHeader>
                <s:TranDate>{current_date}</s:TranDate>
                <s:TranTime>{current_time}</s:TranTime>
                <s:TranTellerNo>{consumer_sys_id}{send_global_seq_no}</s:TranTellerNo>
                <s:TranSeqNo>{consumer_sys_id}{send_global_seq_no}</s:TranSeqNo>
                <s:ConsumerId>{consumer_sys_id}</s:ConsumerId>
                <s:GlobalSeqNo>{consumer_sys_id}{send_global_seq_no}</s:GlobalSeqNo>
                <s:SourceSysId>{source_sys_id}</s:SourceSysId>
            </s:ReqSvcHeader>
            <s:SvcBody>
                <s:BizId>MLP</s:BizId>
                <s:ApiName>bge-rerank-fengxian-new</s:ApiName>
                <s:AplSroNo1>1</s:AplSroNo1>
                <s:BussId4>1</s:BussId4>
                <s:CmntInfo>1</s:CmntInfo>
                <s:BrwsrInfo1>1</s:BrwsrInfo1>
                <s:TaskTypeName>1</s:TaskTypeName>
                <s:TranTpCdSet>1</s:TranTpCdSet>
                <s:BussType4>1</s:BussType4>
                <s:UnvslKVSptr>1</s:UnvslKVSptr>
                <s:Vchr>1</s:Vchr>
                <s:UnvslKVInfo>
                    <s:UnvslKV>{pairs_list}</s:UnvslKV>
                </s:UnvslKVInfo>
                <s:UnvslVluSptr>1</s:UnvslVluSptr>
                <s:UnvslNmbKVInfo3>
                    <s:UnvslNmbKV></s:UnvslNmbKV>
                </s:UnvslNmbKVInfo3>
                <s:UnvslLstKVInfo3>
                    <s:UnvslLstKV></s:UnvslLstKV>
                </s:UnvslLstKVInfo3>
                <s:AddItInNal19></s:AddItInNal19>
                </s:SvcBody>
        </s:ReqAIIfcCptyGtwStmSvc>
    </soap:Body>
</soap:Envelope>"""


# 向量化模型esf服务请求体
API_PARAM_EMB = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:soapenc="http://schemas.xmlsoap.org/soap/encoding/" xmlns:x="http://www.w3.org/2001/XMLSchema" xmlns:d="http://esb.spdbbiz.com/metadata" xmlns:s="{esf_api}">
    <soap:Header>
        <s:ReqHeader>
            <d:Mac>123</d:Mac>
            <d:MsgId>7bfcac40-c47f-4341-9640-855e5c3n36f59</d:MsgId>
            <d:SourceSysId>{source_sys_id}</d:SourceSysId>
            <d:ConsumerId>{consumer_sys_id}</d:ConsumerId>
            <d:ServiceAdr>http://esb.spdbbiz.com:7701/services/S120021484</d:ServiceAdr>
            <d:ServiceAction>urn:/AIIfcCptyGtwStmSvc</d:ServiceAction>
            <s:ReplyAdr>?</s:ReplyAdr>
            <s:ExtendContent>?</s:ExtendContent>
        </s:ReqHeader>
    </soap:Header>
    <soap:Body>
        <s:ReqAIIfcCptyGtwStmSvc>
            <s:ReqSvcHeader>
                <s:TranDate>{current_date}</s:TranDate>
                <s:TranTime>{current_time}</s:TranTime>
                <s:TranTellerNo>{consumer_sys_id}{send_global_seq_no}</s:TranTellerNo>
                <s:TranSeqNo>{consumer_sys_id}{send_global_seq_no}</s:TranSeqNo>
                <s:ConsumerId>{consumer_sys_id}</s:ConsumerId>
                <s:GlobalSeqNo>{consumer_sys_id}{send_global_seq_no}</s:GlobalSeqNo>
                <s:SourceSysId>{source_sys_id}</s:SourceSysId>
                <s:BranchId>?</s:BranchId>
                <s:TerminalCode>?</s:TerminalCode>
                <s:CityCode>?</s:CityCode>
                <s:AuthrTellerNo>?</s:AuthrTellerNo>
                <s:AuthrPwd>?</s:AuthrPwd>
                <s:AuthrCardFlag>?</s:AuthrCardFlag>
                <s:AuthrCardNo>?</s:AuthrCardNo>
                <s:LangCode>?</s:LangCode>
                <s:TranCode>?</s:TranCode>
                <s:PIN>?</s:PIN>
                <s:KeyVersionNo>?</s:KeyVersionNo>
                <s:SysOffset1>?</s:SysOffset1>
                <s:SysOffset2>?</s:SysOffset2>
                <s:TargetAdr>?</s:TargetAdr>
                <s:SourceAdr>?</s:SourceAdr>
                <s:MsgEndFlag>?</s:MsgEndFlag>
                <s:MsgSeqNo>?</s:MsgSeqNo>
                <s:SubTranCode>?</s:SubTranCode>
                <s:TranMode>?</s:TranMode>
                <s:TranSerialNo>?</s:TranSerialNo>
                <s:UserId>?</s:UserId>
                <s:OrgId>?</s:OrgId>
            </s:ReqSvcHeader>
            <s:SvcBody>
                <s:BizId>MLP</s:BizId>
                <s:ApiName>bge-m3-fengxian-new</s:ApiName>
                <s:AplSroNo1>1</s:AplSroNo1>
                <s:BussId4>1</s:BussId4>
                <s:CmntInfo>1</s:CmntInfo>
                <s:BrwsrInfo1>1</s:BrwsrInfo1>
                <s:TaskTypeName>1</s:TaskTypeName>
                <s:TranTpCdSet>1</s:TranTpCdSet>
                <s:BussType4>1</s:BussType4>
                <s:Vchr>1</s:Vchr>
                <s:UnvslKVInfo>
<s:UnvslKV>{params_data}
</s:UnvslKV>
                </s:UnvslKVInfo>
                <s:UnvslNmbKV></s:UnvslNmbKV>
                <s:UnvslNmbKVInfo></s:UnvslNmbKVInfo>
                <s:UnvslLstKVInfo>
                    <s:UnvslLstKV>?</s:UnvslLstKV>
                </s:UnvslLstKVInfo>
                <s:AddItInNal19>?</s:AddItInNal19>
            </s:SvcBody>
        </s:ReqAIIfcCptyGtwStmSvc>
    </soap:Body>
</soap:Envelope>
"""



