API_PARAM_GGXX = """
{
  "Header": {
    "ReqHeader": {
      "SourceSysId": "04250001",
      "ConsumerId": "",
      "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120022382",
      "ServiceAction": "urn:/RlSvcSysWndMsclNstrma",
      "ReplyAdr": "",
      "ExtendContent": ""
    }
  },
  "Body": {
    "ReqSvcHeader": {
      "TranTellerNo": "11001684",
      "TranSeqNo": "110136642460000011",
      "ConsumerId": "",
      "GlobalSeqNo": "110136642460000011",
      "SourceSysId": "04250001",
      "BranchId": "9901",
      "TerminalCode": ""
    },
    "SvcBody": {
      "Token1": "",
      "SvcNm": "03650001",
      "RuleName": "",
      "Parm": ""
    }
  }
}
"""

API_PARAM_GGXX_COMPASS = """
{
    "callGGXXSysId": "0365",
    "consumerId": "0365",
    "employeeNo": "",
    "ggxxCallType": "esf",
    "ggxxToken": "4EA47DC4-BE8B-4F03-A4F0-38DF20876A27",
    "gid": "S120022382",
    "globalSeqNo": "",
    "param": {
        "Body": {
            "ReqSvcHeader": {
                "BranchId": "9801",
                "ConsumerId": "03650001",
                "GlobalSeqNo": "",
                "SourceSysId": "04250001",
                "TranDate": "",
                "TranSeqNo": "",
                "TranTellerNo": "",
                "TranTime": ""
            },
            "SvcBody": {
					"Token1": "",
					"SvcNm": "03650001",
					"RuleName": "",
					"Parm":""
            }
        },
        "Header": {
            "ReqHeader": {
                "ConsumerId": "03650001",
                "Mac": "0000000000000000",
                "MacOrgId":  "",
                "MsgId": "",
                "ReplyAdr":  "",
                "ServiceAction": "urn:/RlSvcSysWndMsclNstrma",
                "ServiceAdr": "http://esb.spdbbiz.com:7701/services/S120022382",
                "SourceSysId": "04250001",
				"extendContent": ""
            }
        }
    },
    "ruleName": "MService2511130001",
	"serviceAction": "RlSvcSysWndMsclNstrma",
    "srvicName1": "INDEXQA"
}
"""

API_PARAM_MDI = """<?xml version="1.0" encoding="utf-8"?>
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