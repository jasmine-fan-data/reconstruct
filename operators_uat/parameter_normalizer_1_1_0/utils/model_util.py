import math
import json
from copy import deepcopy
# import xmltodict
import logging
import requests
import json

# logger = logging.get# logger(__name__)

def conf_to_json(path: str):
    result = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            # 跳过空行和注释
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip()
                # 尝试转换为数字、bool，如果失败则保持字符串
                # try:
                #     value = json.loads(value)
                # except:
                #     pass
                result[key] = value
    return result

# def soap_xml_to_dict(xml_string, process_namespaces=True):
#     """
#     将 SOAP XML 可靠解析为 dict
#     :param xml_string: XML字符串
#     :param process_namespaces: 是否移除 namespace
#     :return: Python dict
#     """
#     return xmltodict.parse(
#         xml_string,
#         process_namespaces=process_namespaces,  # 去掉 namespace 前缀
#         attr_prefix="@",
#         cdata_key="#text"
#     )

def extract_sdk_response(data: dict) -> dict:
    """
    从复杂响应 JSON 中提取 UnvslKV 的真正内容。
    自动:
    - 安全访问嵌套字段
    - 去掉外层引号
    - JSON 反序列化
    """
    # test data structure:
    #         {
        #     "Body": {
        #       "RspAIIfcCptyGtwStmSvc": {
        #         "RspSvcHeader": {
        #           "TranDate": "20251121",
        #           "TranTime": "154807999",
        #           "BackendSeqNo": "036520251121154807999",
        #           "BackendSysId": "0365",
        #           "ReturnCode": "000000000000",
        #           "ReturnMsg": "交易成功"
        #         },

        #         "SvcBody": {
        #           "ActnLevlCode": None,
        #           "TxtInfo": {
        #             "TaskExtendCd": "\"\""
        #           },
        #           "NumInfo": {
        #             "BsnExtendCd": "\"\""
        #           },
        #           "FlagInfo": {
        #             "BsnExtendCd1": "\"\""
        #           },
        #           "UnvslKVSptr": "\"\"",
        #           "UnvslVluSptr": "\"\"",
        #           "UnvslKVInfo1": {
        #             "UnvslKV": "{\"key\": \"abc\"} "
        #           },
        #           "UnvslNmbKVInfo1": {
        #             "UnvslNmbKV": "\"\""
        #           },
        #           "UnvslLstKVInfo1": {
        #             "UnvslLstKV": "\"\""
        #           },
        #           "AddItInNal19": "\"\""
        #         }
        #       }
        #     }
        #   }
    # result = {"key": "abc"}

    try:
        kv_str = (
            data.get("Body", {})
                .get("SvcBody", {})
                .get("UnvslKVInfo1", {})[0]
                .get("UnvslKV")
        )
        if not kv_str:
            return None

        # 某些系统会在内容外层加两个引号 "\"...\""
        # 去掉可能的包裹引号
        if isinstance(kv_str, str):
            kv_str = kv_str.strip()
            if kv_str.startswith('"') and kv_str.endswith('"'):
                kv_str = kv_str[1:-1]
        # 反序列化
        return json.loads(kv_str)

    except Exception as e:
        # logger.exception(f"提取sdk响应中的 UnvslKV字段 失败: {e}")
        raise e


class EsfRequests:
    def __init__(
        self,
        model_connection:dict,
        default_conf_info:dict = None
        ):
        # 初始化标准模型配置
        self.model_connection:dict = model_connection
        self.default_conf_info:dict = default_conf_info
        if default_conf_info:
            model_type = next(iter(model_connection))
            if model_type == "embedding_service":
                self.model_config = conf_to_json(self.default_conf_info["embedding_service"])
            elif model_type == "rerank_service":
                self.model_config = conf_to_json(self.default_conf_info["rerank_service"])

        else:
            model_type = next(iter(model_connection))
            self.model_config = model_connection[model_type]
            self.model_config["ModelType"] = model_type


    def openai_to_pf(self,openai_request: dict) -> dict:
        """
        将 OpenAI rerank 请求格式转换为：
        {
        "pairs": [
            [query, document1],
            [query, document2],
            ...
        ]
        }
        或将OpenAI embedding请求格式转换为：
        {"data":{"data":{"input":...}}}
        """
        if self.model_config["ModelType"] == "rerank_service":
            query = openai_request.get("query")
            documents = openai_request.get("documents", [])
            if query is None:
                raise ValueError("OpenAI rerank request 格式不合法：缺少 input.query")
            pairs = [[query, doc] for doc in documents]
            return {"pairs": pairs}
        
        elif self.model_config["ModelType"] == "embedding_service":
            input = openai_request.get("input", [])
            return {"data":{"data":{"input": input}}}


    def pf_to_openai(self, raw: dict) -> dict:
        """
        将给定格式的 rerank 响应转换为 OpenAI 标准 rerank 格式，
        并对原始 score 进行 sigmoid 归一化（0~1）。
        
        输入 raw 格式：
        {
            "result": [
            [document, score],
            ...
            ]
        }

        输出格式：
        {
            "output": {
            "rankings": [
                {
                "index": i,
                "document": "...",
                "relevance_score": sigmoid(score)
                }
            ]
            }
        }
        """
        if self.model_config["ModelType"] == "rerank_service":
            def sigmoid(x):
                return 1.0 / (1.0 + math.exp(-float(x)))

            result = raw.get("result", [])
            rankings = []

            for i, item in enumerate(result):
                if not isinstance(item, (list, tuple)) or len(item) != 2:
                    continue

                document, raw_score = item
                relevance_score =  raw_score# 是否归一化sigmoid(raw_score)

                rankings.append({
                    "index": i,
                    "document": document,
                    "relevance_score": relevance_score
                })

            return {
                "output": {
                    "rankings": rankings
                }
            }

        elif self.model_config["ModelType"] == "embedding_service":
            return raw.get("data")


    def build_sdk_request(self, pf_body: json) -> dict:
        '''
        根据模板生成最终请求体：
            - 从 config 读取各种 ID
            - 反序列化含u码的字符串 JSON
            - 将 pairs / threshold 写入 UnvslKV 字段

            config 示例：
            {
                "ModelType":"embedding_service",
                "SourceSysId": "05600004",
                "ConsumerId": "10890001",
                "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
                "ServiceAction": "sk-xxxx",
                "ApiName": "bge-m3-fengxian-new",
            }
        '''

        # ===========================
        # ① 构造 UnvslKV 部分
        # ===========================

        # 注意：业务方要求的格式是 "字符串 JSON"
        unvsl_kv_str = json.dumps(pf_body, ensure_ascii=False)

        # ===========================
        # ② 主体模板（复制，否则原模板会被修改）
        # ===========================
        body_template = {
            "Header": {
                "ReqHeader": {
                    "SourceSysId": "",
                    "ConsumerId": "",
                    "ServiceAdr": "",
                    "ServiceAction": "",
                    "ReplyAdr": "",
                    "ExtendContent": ""
                }
            },
            "Body": {
                "ReqSvcHeader": {
                    "TranTellerNo": "",
                    "TranSeqNo": "",
                    "ConsumerId": "",
                    "GlobalSeqNo": "",
                    "SourceSysId": "",
                    "BranchId": "",
                    "TerminalCode": ""
                },
                "SvcBody": {
                    "BizId": "MLP",
                    "ApiName": "",
                    "AplSroNo1": 1,
                    "BussId4": 1,
                    "CmntInfo": 1,
                    "BrwsrInfo1": 1,
                    "TaskTypeName": 1,
                    "TranTpCdSet": 1,
                    "BussType4": 1,
                    "UnvslKVSptr": 1,
                    "Vchr": 1,
                    "UnvslKVInfo": {
                        "UnvslKV": ""  # 这里填入反序列化后的字符串 JSON
                    },
                    "UnvslVluSptr": 1,
                    "UnvslNmbKVInfo3": {
                        "UnvslNmbKV": None
                    },
                    "UnvslLstKVInfo3": {
                        "UnvslLstKV": None
                    },
                    "AddItInNal19": None
                }
            }
        }

        req = deepcopy(body_template)

        # ===========================
        # ③ 从 config 注入 ID 信息
        # ===========================
        try:
            req["Header"]["ReqHeader"]["SourceSysId"] = self.model_config["SourceSysId"]
            req["Header"]["ReqHeader"]["ConsumerId"] = self.model_config["ConsumerId"]
            req["Header"]["ReqHeader"]["ServiceAdr"] = self.model_config["ServiceAdr"]
            req["Header"]["ReqHeader"]["ServiceAction"] = self.model_config["ServiceAction"]
            req["Body"]["ReqSvcHeader"]["SourceSysId"] = self.model_config["SourceSysId"]
            req["Body"]["SvcBody"]["ApiName"] = self.model_config["ApiName"]
            req["Body"]["ReqSvcHeader"]["ConsumerId"] = self.model_config["ConsumerId"]

        except:
            raise ValueError("conf文件中缺少必要参数")


        req["Body"]["ReqSvcHeader"]["TranTellerNo"] = self.model_config.get("TranTellerNo", "11001684")
        req["Body"]["ReqSvcHeader"]["TranSeqNo"] = self.model_config.get("TranSeqNo", "110136642460000011")
        req["Body"]["ReqSvcHeader"]["GlobalSeqNo"] = self.model_config.get("TranSeqNo", "110136642460000011")
        req["Body"]["ReqSvcHeader"]["BranchId"] = self.model_config.get("BranchId", "9901")


        # ===========================
        # ④ 写入 UnvslKV 字段（字符串 JSON）
        # ===========================
        req["Body"]["SvcBody"]["UnvslKVInfo"]["UnvslKV"] = unvsl_kv_str

        return req


    # 转换core
    def model_util(self, ori_body : dict, method:str) -> dict:
        """
        读取模型配置文件，返回配置字典
        """
        
        if method not in ["req", "resp"] or self.model_config["ModelType"] not in ["embedding_service", "rerank_service"]:
            raise ValueError("method 参数仅支持 'req' 或 'resp'，model 参数仅支持 'embedding_service' 或 'rerank_service'")
        
        if method == "req":
            return self.build_sdk_request(self.openai_to_pf(ori_body))

        elif method == "resp":
            sdk_resp = extract_sdk_response(ori_body)
            return self.pf_to_openai(sdk_resp)

    # main
    def post(self, body):
        # 转换sdk
        try:
            req_sdk_json = self.model_util(json.loads(body),method="req")
        except Exception as e:
            # logger.exception(f"转换openai请求为sdk请求时报错:")
            raise e 

        # 请求服务
        try:
            res = requests.post(
                url = self.model_config["ModelSDKUrl"],
                json = req_sdk_json,
                headers = {"Content-type": "application/json"}
            )
        except Exception as e:
            # logger.exception(f"请求模型时报错\n模型信息：{str(self.model_config)},请排查服务是否可用")
            raise e 

        # 获取服务返回
        try:
            res.raise_for_status()
            res_json = res.json()
        except Exception as e:
            # logger.exception(f"请求模型时报错\n模型信息：{str(self.model_config)}\n响应信息：\n\tcode:{res.status_code}\n\ttext:{res.text}")
            raise e 
            
        # 解析返回为openai结果
        try :
            resp_openai_json = self.model_util(res_json,method="resp")
        except Exception as e:
            # logger.exception(f"转换sdk响应openai响应时报错:响应信息\n{str(res_json)}")
            raise e 

        return resp_openai_json



        





# if __name__ == "__main__":
#     # ori_body = {
#     #     "input": ["你好，世界！", "你好，AI！", "你好，Python！"
#     #     ]
#     # }
#     # res = model_util(ori_body, method = "req", model="embedding_service")
#     # ori_body = {
#     #     "model": "text-embedding-3-large",
#     #     "query": "人工智能领域最新研究方向有哪些？",
#     #     "documents": [
#     #         "本文介绍了大型语言模型的发展趋势。",
#     #         "这篇文章讨论了图像识别中的卷积神经网络。",
#     #         "报告总结了多模态模型在医疗领域的应用。"
#     #     ],
#     #     "top_k": 3
#     # }
#     # res = model_util(ori_body, method = "req", model="rerank_service")
#     # with open("result.json", "w",encoding="utf-8") as f:
#     #     json.dump(res,f,indent=4,ensure_ascii=False)

#     emb_model_connection = {
#         "embedding_service":{
#             "ModelSDKUrl" : "http://21.64.210.175/api/esf/gateway",
#             "SourceSysId": "05600004",
#             "ConsumerId": "10890001",
#             "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
#             "ServiceAction" : "urn:/AIIfcCptyGtwStmSvc",
#             "ApiName": "bge-m3-fengxian-new",
#         }
#     }

#     rrk_model_connection = {
#         "rerank_service":{
#             "ModelSDKUrl":"http://21.64.210.175/api/esf/gateway",
#             "SourceSysId": "05600004",
#             "ConsumerId": "10890001",
#             "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
#             "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
#             "ApiName": "bge-rerank-fengxian-new"
#         }
#     }

#     emb_body = {
#         "input": ["你好，世界！"]
#     }

#     rrk_body = {
#         "model": "text-embedding-3-large",
#         "query": "人工智能领域最新研究方向有哪些？",
#         "documents": [
#             "本文介绍了大型语言模型的发展趋势。",
#             "这篇文章讨论了图像识别中的卷积神经网络。",
#             "报告总结了多模态模型在医疗领域的应用。"
#         ]
#     }

#     esf_requests = EsfRequests(rrk_model_connection)
#     result = esf_requests.post(body=json.dumps(rrk_body))
#     # print(result)
    