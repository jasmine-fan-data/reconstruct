import base64
import os
import socket
from datetime import datetime
from pathlib import Path

from gmssl import sm2
from loguru import logger


def load_config(file_path):
    with open(file_path, 'r') as file:
        lines = file.readlines()
        for line in lines:
            key, value = line.strip().split('##')
            os.environ[key] = value
config_env_file_path = "D:/Users/c-chenzn/Desktop/问答组件/wenda_proc/znwd-engine/znwd-engine/operators/index_mapper_1_0_0/local_env.txt"
print("env.txt文件路径：" + config_env_file_path)
load_config(config_env_file_path)
esf_consumer_sys_id = os.getenv('ESF_CONSUMER_SYS_ID')  # esf调用方系统编号
esf_source_sys_id = os.getenv('ESF_SOURCE_SYS_ID')  # esf提供方系统编号
esf_api = os.getenv('ESF_API')  # 深度学习平台CX51-esf服务API
call_esf_url = os.getenv("CALL_ESF_URL")  # 边车服务地址
emb_api_name = os.getenv('EMB_API_NAME')
rerank_api_name = os.getenv('RERANK_API_NAME')
# 召回配置
retrieve_score = float(os.getenv('RETRIEVE_SCORE'))
faq_retrieve_socre = float(os.getenv('FAQ_RETRIEVE_SCORE'))
retrieve_num = int(os.getenv('RETRIEVE_NUM'))
faq_retrieve_num = int(os.getenv('FAQ_RETRIEVE_NUM'))
# 需要做指标追问的召回分数阈值
confirmation_retrieve_score = float(os.getenv('CONFIRMATION_RETRIEVE_SCORE'))
## Hybase
hybase_url = os.getenv('HYBASE_URL')
hybase_db = os.getenv('HYBASE_DB')
hybase_table = os.getenv('HYBASE_TABLE')
hybase_user = os.getenv("HYBASE_USER")
hybase_pwd = os.getenv('HYBASE_PWD')
# rerank配置
rerank_threshold = os.getenv('RERANK_THRESHOLD')
rerank_num = int(os.getenv('RERANK_NUM'))

#scc_system = "kgam"

# mdi
rule_name_get_mdi_index = 'MService2012300002'
token_get_mdi_index = '38657E11-B1E4-11EF-9AC5-00505690E45A'



API_PARAM_EMB = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:soapenc="http://schemas.xmlsoap.org/soap/encoding/" xmlns:x="http://www.w3.org/2001/XMLSchema" xmlns:d="http://esb.spdbbiz.com/metadata" xmlns:s="{esf_api}">
    <soap:Header>
        <s:ReqHeader>
            <d:Mac>123</d:Mac>
            <d:MsgId>7bfcac40-c47f-4341-9640-855e5c3n36f59</d:MsgId>
            <d:SourceSysId>{source_sys_id}</d:SourceSysId>
            <d:ConsumerId>{consumer_sys_id}</d:ConsumerId>
            <d:ServiceAdr>{esf_api}</d:ServiceAdr>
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
                <s:ApiName>{emb_api_name}</s:ApiName>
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
</soap:Envelope>"""

API_PARAM_RERANK_NEW = """<?xml version="1.0" encoding="UTF-8"?>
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
                            <s:ApiName>{api_name}</s:ApiName>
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

