import base64
import os
import socket
from datetime import datetime
from pathlib import Path

from gmssl import sm2
from log import logger

# if_debug = os.getenv('IF_DEBUG', '1')
# logger.info("IF_DEBUG = " + str(if_debug))
if_debug = '1'


def load_config(file_path):
    with open(file_path, 'r') as file:
        lines = file.readlines()
        for line in lines:
            key, value = line.strip().split('##')
            os.environ[key] = value


def decrypt_python_sm2(encrypted_data_base64, private_key, public_key):
    sm2_crypt_class = sm2.CryptSM2(private_key=private_key, public_key=public_key)
    # base64解码
    encrypted_data_base64_decode = base64.b64decode(encrypted_data_base64)
    # 解密
    encrypted_data_base64_decode_decrypted = sm2_crypt_class.decrypt(encrypted_data_base64_decode)
    # base64解码
    encrypted_data_base64_decode_decrypted_decode = base64.b64decode(encrypted_data_base64_decode_decrypted)
    # 转str
    original_message = encrypted_data_base64_decode_decrypted_decode.decode()
    return original_message


# 加载环境参数
# if_debug = os.getenv('IF_DEBUG', '1')
# scc_env = os.getenv('ENV', '')
scc_env = ''

# if_debug为1，加载文件内环境变量文件，否则按照scc_env变量加载对应的env.txt文件
# if if_debug == '1':
#     config_env_file_path = os.getcwd() + '/env/local_env.txt'
# elif scc_env == 'prod':
#     config_env_file_path = os.getcwd() + '/env/scc_prod_env.txt'
# elif scc_env and scc_env != 'prod':
#     config_env_file_path = os.getcwd() + '/env/scc_dev_env.txt'
# else:
#     config_env_file_path = os.getcwd() + '/env/local_env.txt'
#
# print("env.txt文件路径：" + config_env_file_path)
# load_config(config_env_file_path)
config_env_file_path = ''

# 静态变量

# jieba配置
dict_path = {
    "all": "data/dict_data/dict_all.txt",
    "ncma_index": "data/dict_data/dict_ncma.txt",
    "ty_index": "data/dict_data/dict_ty.txt",
    "tj_ty_index": "data/dict_data/dict_tj_ty.txt"
}
# 通过esf调用embedding、rerank插件配置
# esf_consumer_sys_id = os.getenv('ESF_CONSUMER_SYS_ID')  # esf调用方系统编号
# esf_source_sys_id = os.getenv('ESF_SOURCE_SYS_ID')  # esf提供方系统编号
# esf_api = os.getenv('ESF_API')  # 深度学习平台CX51-esf服务API
# call_esf_url = os.getenv("CALL_ESF_URL")  # 边车服务地址
# emb_api_name = os.getenv('EMB_API_NAME')
# rerank_api_name = os.getenv('RERANK_API_NAME')
esf_consumer_sys_id = ''
esf_source_sys_id = ''
esf_api = ''
call_esf_url = ''
emb_api_name = ''
rerank_api_name = ''
# 召回配置
# retrieve_score = float(os.getenv('RETRIEVE_SCORE'))
# faq_retrieve_socre = float(os.getenv('FAQ_RETRIEVE_SCORE'))
# retrieve_num = int(os.getenv('RETRIEVE_NUM'))
# faq_retrieve_num = int(os.getenv('FAQ_RETRIEVE_NUM'))
retrieve_score = 0.0
faq_retrieve_socre = 0.0
retrieve_num = 0
faq_retrieve_num = 0
# 需要做指标追问的召回分数阈值
# confirmation_retrieve_score = float(os.getenv('CONFIRMATION_RETRIEVE_SCORE'))
confirmation_retrieve_score = 0.0
## Hybase
# hybase_url = os.getenv('HYBASE_URL')
# hybase_db = os.getenv('HYBASE_DB')
# hybase_table = os.getenv('HYBASE_TABLE')
# hybase_user = os.getenv("HYBASE_USER")
# hybase_pwd = os.getenv('HYBASE_PWD')
hybase_url = ''
hybase_db = ''
hybase_table = ''
hybase_user = ''
hybase_pwd = ''
# rerank配置
# rerank_threshold = os.getenv('RERANK_THRESHOLD')
# rerank_num = int(os.getenv('RERANK_NUM'))
rerank_threshold = ''
rerank_num = 0

# LLM配置
# url_qwen2_72b_910b = os.getenv('INDEX_QA_QWEN2_72B_910B_URL')
url_qwen2_72b_910b = ''
host_qwen2_72b_token = 'msmp-llm.spdbbiz.com'
# authorization_qwen2_72b = os.getenv('AUTHORIZATION_QWEN2_72B')
authorization_qwen2_72b = ''
headers_llm = {"Content-Type": "application/json"}
# top_p_llm = float(os.getenv("TOP_P_LLM"))
# temperature_llm = float(os.getenv("TEMPERATURE_LLM"))
# talk_num_llm = int(os.getenv('TALK_NUM_LLM'))
# llm_use = os.getenv('LLM_USE')
# qwen2_72b_model_name = os.getenv('QWEN2_72B_MODEL_NAME')
# CHAT_MAX_RETRY = int(os.getenv('CHAT_MAX_RETRY'))
top_p_llm = 0.0
temperature_llm = 0.0
talk_num_llm = 0
llm_use = ''
qwen2_72b_model_name = ''
CHAT_MAX_RETRY = 0

# 历史记录查询配置
# chat_history_api_url = os.getenv('KLG_CHAT_HISTORY_API_URL')
# chat_history_api_key = os.getenv('KLG_CHAT_HISTORY_API_KEY')
chat_history_api_url = ''
chat_history_api_key = ''

# GGXX
# url_ggxx = os.getenv('INDEX_QA_URL_GGXX')
url_ggxx = ''
GGXX_TOKEN_INFO = {
    "TOKEN_GET_TOP_BRANCH": "85F44727-976D-11EF-9AC5-00505690E45A",
    "TOKEN_GET_INDEX": "1AD6F4C5-3768-11EF-9AC5-00505690E45A",
    "TOKEN_GET_SUM_INDEX": "03D850CD-54A6-11EF-9AC5-00505690E45A",
    "TOKEN_GET_BRANCH": "1EA6BC1C-54A6-11EF-9AC5-00505690E45A",
    "TOKEN_GET_INDEX_TY": "CC6DC485-5ADF-11EF-9AC5-00505690E45A",
    "TOKEN_GET_BRANCH_RANK": "0935AB8E-976E-11EF-9AC5-00505690E45A",
    "TOKEN_GET_INDEX_CWFX": "38657E11-B1E4-11EF-9AC5-00505690E45A",
    "TOKEN_GET_RATE_INCREASE_RANK": "4B216CC6-CBD2-11EF-9AC5-00505690E45A",
    "TOKEN_GET_OPERATION_MORNING_NEWS": "d0b377f9-9c7b-4445-a8e6-c06b58a49666"
}
GGXX_RULE_NAME = {
    "RULE_NAME_GET_TOP_BRANCH": "MService2410310003",
    "RULE_NAME_GET_INDEX": "MService2406190001",
    "RULE_NAME_GET_SUM_INDEX": "MService2406270002",
    "RULE_NAME_GET_BRANCH": "MService2406270001",
    "RULE_NAME_GET_INDEX_TY": "MService2408140001",
    "RULE_NAME_GET_BRANCH_RANK": "MService2410310002",
    "RULE_NAME_GET_INDEX_CWFX": "MService2012300002",
    "RULE_NAME_GET_RATE_INCREASE_RANK": "MService2412270001",
    "RULE_NAME_GET_OPERATION_MORNING_NEWS": "NCMAService2026001"
}
scc_system = os.getenv('INDEX_QA_SCC_SYSTEM')

# mdi
rule_name_get_mdi_index = 'MService2012300002'
token_get_mdi_index = '38657E11-B1E4-11EF-9AC5-00505690E45A'

# mysql
# mysql_host = os.getenv('DATABASE_IP')
# mysql_user = os.getenv('DATABASE_USER')
# mysql_db = os.getenv('DATABASE_NAME')
# mysql_port = int(os.getenv('DATABASE_PORT'))
# mysql密码
# mysql_cry_pwd = os.getenv('INDEX_QA_MYSQL_CRY_PWD')
# sm2密钥对
# mysql_pub_key = '046B0033E373E87F1E0A9BE9A4D05CDCD25D82474003E59945B83A0FE694CAA954ABC93C5ED0A75829EDB7711F7C428367891E94B2C0640EF40C63959D40DCAA9F'
# mysql_pri_key = '008C8A7E5BE48F6D61A15D5A4E188C44C0FB8A462808DF6F40495A07912D62CA05'
# 解密
# mysql_pwd = decrypt_python_sm2(mysql_cry_pwd, mysql_pri_key, mysql_pub_key)

# db_config = {
#     'host': mysql_host,
#     'port': mysql_port,
#     'user': mysql_user,
#     'password': mysql_pwd,
#     'db': mysql_db
# }


def get_ip_address():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip_address = s.getsockname()[0]
    finally:
        s.close()
    return ip_address


# 日志
if if_debug == '1':
    log_filename = f'logs/index_qa_{str(get_ip_address())}_{datetime.now().date()}_output.log'
else:
    if scc_system == 'kgam':
        # 图谱
        log_filename = f'/logs/kgam/index-qa/operation-index-qa-{str(get_ip_address())}.log.crn'
    else:
        # 安鲸
        log_filename = f'/logs/sjjc/sjjc-mir-sub/index-qa/operation-index-qa-{str(get_ip_address())}.log.crn'

# API_PARAM
API_PARAM = """<?xml version="1.0" encoding="utf-8"?>
        <soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:s="http://esb.spdbbiz.com/services/S120032334" xmlns:d="http://esb.spdbbiz.com/metadata">
            <soap:Header>
                <s:ReqHeader>
                    <d:Mac>0000000000000000</d:Mac>
                    <d:MsgId>ae4b394d-2168-4fca-a14f-c324d3a8b7df</d:MsgId>
                    <d:SourceSysId>{sys2_code}</d:SourceSysId>
                    <d:ConsumerId>{sys_code}</d:ConsumerId>
                    <d:ServiceAdr>http://esb.spdbbiz.com:7701/services/S120032334</d:ServiceAdr>
                    <d:ServiceAction>urn:/RlTrgtClssSvc</d:ServiceAction>
                </s:ReqHeader>
            </soap:Header>
            <soap:Body>
                <s:ReqRlTrgtClssSvc>
                    <s:ReqSvcHeader>
                        <s:TranDate>{current_date}</s:TranDate>
                       <s:TranTime>{current_time}</s:TranTime>
                       <s:TranTellerNo>{sys_code}{send_global_seq_no}</s:TranTellerNo>
                       <s:TranSeqNo>{sys_code}{send_global_seq_no}</s:TranSeqNo>
                       <s:ConsumerId>{sys_code}</s:ConsumerId>
                        <s:GlobalSeqNo>{sys_code}{send_global_seq_no}</s:GlobalSeqNo>
                        <s:SourceSysId>{sys2_code}</s:SourceSysId>
                   </s:ReqSvcHeader>
                   <s:SvcBody>
                       <s:Token1>{token}</s:Token1>
                       <s:EmployeeNo>{employeeno}</s:EmployeeNo>
                       <s:SrvicName1>{sys_code}</s:SrvicName1>
                       <s:RuleName>{rulename}</s:RuleName>
                       <s:Parm>{data_send_json}</s:Parm>
                       <s:IntType>ggxx</s:IntType>
                   </s:SvcBody>
               </s:ReqRlTrgtClssSvc>
           </soap:Body>
        </soap:Envelope>"""

API_PARAM_ESF = """<?xml version="1.0" encoding="utf-8"?>
        <soap:Envelope 
        xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" 
        xmlns:s="http://esb.spdbbiz.com/services/S120032334" 
        xmlns:d="http://esb.spdbbiz.com/metadata">
            <soap:Header>
                <s:ReqHeader>
                    <d:Mac>0000000000000000</d:Mac>
                    <d:MsgId>55209a60-fe8e-48dc-8862-35b54345758a</d:MsgId>
                    <d:SourceSysId>02110003</d:SourceSysId>
                    <d:ConsumerId>{sys_code}</d:ConsumerId>
                    <d:ServiceAdr>http://esb.spdbbiz.com:7701/services/S120032334</d:ServiceAdr>
                    <d:ServiceAction>urn:/ClssPrctclTkTmsTrgt</d:ServiceAction>
                </s:ReqHeader>
            </soap:Header>
            <soap:Body>
                <s:ReqClssPrctclTkTmsTrgt>
                    <s:ReqSvcHeader>
                        <s:TranDate>{current_date}</s:TranDate>
                        <s:TranTime>{current_time}</s:TranTime>
                        <s:TranTellerNo>{sys_code}{send_global_seq_no}</s:TranTellerNo>
                        <s:TranSeqNo>{sys_code}{send_global_seq_no}</s:TranSeqNo>
                        <s:ConsumerId>{sys_code}</s:ConsumerId>
                        <s:GlobalSeqNo>{sys_code}{send_global_seq_no}</s:GlobalSeqNo>
                        <s:SourceSysId>02110003</s:SourceSysId>
                    </s:ReqSvcHeader>
                    <s:SvcBody>
                        <s:Token1>{token}</s:Token1>
                        <s:EmployeeNo>{employeeno}</s:EmployeeNo>
                        <s:SrvicName1>LLMZBWD</s:SrvicName1>
                        <s:RuleName>{rulename}</s:RuleName>
                        <s:Parm>{data_send_json}</s:Parm>
                        <s:IntType>1001</s:IntType>
                    </s:SvcBody>
                </s:ReqClssPrctclTkTmsTrgt>
            </soap:Body>
        </soap:Envelope>"""

API_PARAM_RERANK = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:soapenc="http://schemas.xmlsoap.org/soap/encoding/" xmlns:x="http://www.w3.org/2001/XMLSchema" xmlns:d="http://esb.spdbbiz.com/metadata" xmlns:s="http://esb.spdbbiz.com/services/S120021484">
    <soap:Header>
        <s:ReqHeader>
            <d:Mac>123</d:Mac>
            <d:MsgId>7bfcac40-c47f-4341-9640-855e5c3n36f59</d:MsgId>
            <d:SourceSysId>{sys2_code}</d:SourceSysId>
            <d:ConsumerId>{sys_code}</d:ConsumerId>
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
                <s:TranTellerNo>{sys_code}{send_global_seq_no}</s:TranTellerNo>
                <s:TranSeqNo>{sys_code}{send_global_seq_no}</s:TranSeqNo>
                <s:ConsumerId>{sys_code}</s:ConsumerId>
                <s:GlobalSeqNo>{sys_code}{send_global_seq_no}</s:GlobalSeqNo>
                <s:SourceSysId>{sys2_code}</s:SourceSysId>
                <s:BranchId></s:BranchId>
                <s:TerminalCode></s:TerminalCode>
                <s:CityCode></s:CityCode>
                <s:AuthrTellerNo></s:AuthrTellerNo>
                <s:AuthrPwd></s:AuthrPwd>
                <s:AuthrCardFlag></s:AuthrCardFlag>
                <s:AuthrCardNo></s:AuthrCardNo>
                <s:LangCode></s:LangCode>
                <s:TranCode></s:TranCode>
                <s:PIN></s:PIN>
                <s:KeyVersionNo></s:KeyVersionNo>
                <s:SysOffset1></s:SysOffset1>
                <s:SysOffset2></s:SysOffset2>
                <s:TargetAdr></s:TargetAdr>
                <s:SourceAdr></s:SourceAdr>
                <s:MsgEndFlag></s:MsgEndFlag>
                <s:MsgSeqNo></s:MsgSeqNo>
                <s:SubTranCode></s:SubTranCode>
                <s:TranMode></s:TranMode>
                <s:TranSerialNo></s:TranSerialNo>
                <s:UserId></s:UserId>
                <s:OrgId></s:OrgId>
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
                <s:Vchr>1</s:Vchr>
                <s:UnvslKVInfo>
                <s:UnvslKV>{pairs_list}</s:UnvslKV>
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

API_PARAM_MILVUS = """<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:soapenc="http://schemas.xmlsoap.org/soap/encoding/" xmlns:x="http://www.w3.org/2001/XMLSchema" xmlns:d="http://esb.spdbbiz.com/metadata" xmlns:s="http://esb.spdbbiz.com/services/S120021484">
    <soap:Header>
        <s:ReqHeader>
            <d:Mac>123</d:Mac>
            <d:MacOrgId>123</d:MacOrgId>
            <d:MsgId>95355049-5369-4057-941b-ab11c3eb5b94</d:MsgId>
            <d:SourceSysId>05600004</d:SourceSysId>
            <d:ConsumerId>0662</d:ConsumerId>
            <d:ServiceAdr>http://esb.spdbbiz.com:7701/services/S120021484</d:ServiceAdr>
            <d:ServiceAction>urn:/AIIfcCptyGtwStmSvc</d:ServiceAction>
            <s:ReplyAdr>?</s:ReplyAdr>
            <s:ExtendContent>?</s:ExtendContent>
        </s:ReqHeader>
    </soap:Header>
    <soap:Body>
        <s:ReqAIIfcCptyGtwStmSvc>
            <s:ReqSvcHeader>
                <s:TranDate>20220421</s:TranDate>
                <s:TranTime>095211000</s:TranTime>
                <s:TranTellerNo>?</s:TranTellerNo>
                <s:TranSeqNo>?</s:TranSeqNo>
                <s:ConsumerId>0662</s:ConsumerId>
                <s:GlobalSeqNo>08342108133389865514186900</s:GlobalSeqNo>
                <s:SourceSysId>05600004</s:SourceSysId>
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
                <s:ApiName>knowledge-retrieval-index-qa</s:ApiName>
                <s:AplSroNo1>1</s:AplSroNo1>
                <s:BussId4>1</s:BussId4>
                <s:CmntInfo>1</s:CmntInfo>
                <s:BrwsrInfo1>1</s:BrwsrInfo1>
                <s:TaskTypeName>1</s:TaskTypeName>
                <s:TranTpCdSet></s:TranTpCdSet>
                <s:BussType4></s:BussType4>
                <s:Vchr></s:Vchr>
                <s:UnvslKVSptr>?</s:UnvslKVSptr>
                <s:UnvslVluSptr>?</s:UnvslVluSptr>
                <s:UnvslKVInfo>
<s:UnvslKV>{"scene": "index_knowledge_qa","question": "人民币零售非结算存款_营业收入","filter": "","metric_type": "L2","knowledge_base": "index_knowledge_qa_kb","channel": "web","n": 3,"return_content_vector": 0}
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

# 对话历史esf服务请求体
API_PARAM_CHAT_HISTORY = """
{{
    "callGGXXSysId": "0365",
    "consumerId": "0365",
    "employeeNo": "",
    "ggxxCallType": "httpspec",
    "ggxxToken": "{ggxx_token}",
    "gid": "S120032334",
    "globalSeqNo": "{global_seq_no}",
    "param": {{
        "appCode": "KNQA",
        "employeeId": "{emp_id}",
        "createdOnList": {create_on_list},
        "type": "{answer_type}",
        "size": {history_size},
        "appRequestGroupId": "{session_id}"
    }},
    "ruleName": "MService2510130001",
    "serviceAction": "RlTrgtClssSvc",
    "srvicName1": "KNQA"
}}
"""


    