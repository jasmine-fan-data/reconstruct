# -*- coding: utf-8 -*-

"""
ESF接口客户端封装
支持MDI和安鲸（GGXX）两种接口，包含真实接口调用和Mock实现
"""

import json
import time
import uuid
from datetime import datetime, date
from random import randint

import requests
from bs4 import BeautifulSoup

from log import logger
from response import ESFStatusCode

from param_template import API_PARAM_MDI, API_PARAM_GGXX

class ESFClient:
    """ESF接口客户端"""
    
    def __init__(self, call_esf_url):
        """
        初始化ESF客户端
        
        Args:
            call_esf_url: ESF边车地址
        """
        self.call_esf_url = call_esf_url
    
    # ==================== 真实接口实现 ====================
    

    def call_mdi_api(self, api_params, emp_id, api_url, source_sys_id, consumer_id, token, rule_name):
        """
        调用MDI接口（通过ESF）
        
        Args:
            api_params: MDI接口参数（字典或JSON字符串）
            emp_id: 员工ID
            mdi_service: MDI服务配置 {
                "source_sys_id": "03650004",
                "token": "mdi_token_xxxx",
                "rule_name": "get_mdi_index"
            }
        
        Returns:
            tuple: (response_data, status_code)
        """
        # # 如果 api_params 是字符串，解析为字典
        # if isinstance(api_params, str):
        #     try:
        #         api_params = json.loads(api_params)
        #     except json.JSONDecodeError as e:
        #         logger.error(f"[MDI] api_params 解析失败: {e}")
        #         return {"error": "参数格式错误"}, ESFStatusCode.PARSE_ERROR
        
        logger.info(f"[MDI] 调用MDI接口，mdiId: {api_params.get('mdiId')}, emp_id: {emp_id}")
        logger.debug(f"[MDI] 参数: {json.dumps(api_params, ensure_ascii=False)}")
        
        # 生成全局序列号
        current_date = date.today().strftime('%Y%m%d')
        current_time = datetime.now().time().strftime('%H%M%S')
        send_global_seq_no = current_date + datetime.now().strftime('%H%M%S%f') + str(randint(10, 99))

        # 构建请求数据（安鲸格式）
        data_send = {
            'ggxxCallType': 'http',
            'callGGXXSysId': '0365',
            'ggxxToken': token,
            'values': api_params
        }
        data_send_json = json.dumps(data_send, ensure_ascii=False)
        
        # 构建ESF XML请求体
        esf_xml = API_PARAM_MDI.format(
            current_date=current_date,
            current_time=current_time,
            send_global_seq_no=send_global_seq_no,
            token=token,
            rulename=rule_name,
            data_send_json=data_send_json,
            employeeno=emp_id,
            sys_code=source_sys_id
        )
        
        # 构建ESF请求参数
        request_body = {
            "requestId": uuid.uuid4().hex,
            "sessionId": current_date,
            "question": "",
            "empId": str(emp_id),
            "sysType": "NCMA-INDEX",
            "objectMap": {
                "serviceAdr": "S120032334",
                "serviceAction": "ClssPrctclTkTmsTrgt",
                "globalSeqNo": send_global_seq_no,
                "tranDate": current_date,
                "tranTime": current_time,
                "requestXml": esf_xml
            }
        }
        
        # 设置请求头
        headers = {'Content-Type': 'application/json;charset=utf-8'}
        
        logger.info(f"[MDI] 发送接口: {self.call_esf_url}")
        logger.info(f"[MDI] 请求体: {json.dumps(request_body, ensure_ascii=False)}")
        
        # 发送请求
        try:
            response = requests.post(
                self.call_esf_url,
                data=json.dumps(request_body, ensure_ascii=False),
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            error_msg = {
                "msg": f"[MDI] ESF接口请求异常: {e}", 
                "code": ESFStatusCode.NETWORK_ERROR, 
                "data": []
            }
            logger.error(f"[MDI] ESF接口请求异常: {e}")
            return error_msg, ESFStatusCode.NETWORK_ERROR
        
        logger.info(f"[MDI] 接口响应: {response.text}")
        
        # 解析响应
        try:
            response_json = response.json()
            response_data = response_json.get('data', '')
            
            # 使用 BeautifulSoup 解析 XML
            soup = BeautifulSoup(response_data, features="xml")
            
            # 检查 body 标签（连接失败情况）
            body_content = soup.find('body')
            if body_content:
                logger.error(f"[MDI] ESF连接失败: {body_content.text}")
                error_msg = {
                    "msg": f"[MDI] ESF连接失败: {body_content.text}",
                    "code": ESFStatusCode.ESF_CONNECTION_ERROR, 
                    "data": []
                }
                return error_msg, ESFStatusCode.ESF_CONNECTION_ERROR
            
            # 检查 ESF 返回码
            return_code_tag = soup.find('ReturnCode')
            if not return_code_tag or return_code_tag.text != '000000000000':
                return_msg = soup.find('ReturnMsg').text if soup.find('ReturnMsg') else '未知错误'
                logger.error(f"[MDI] ESF返回失败: {return_msg}")
                error_msg = {
                    "msg": f"[MDI] ESF返回失败: {return_msg}",
                    "code": ESFStatusCode.ESF_ERROR, 
                    "data": []
                }
                return return_msg, ESFStatusCode.ESF_ERROR
            
            # 检查业务返回码
            return_cd_tag = soup.find('ReturnCd')
            if not return_cd_tag or return_cd_tag.text != '1':
                rsp_msg = soup.find('RspMsg').text if soup.find('RspMsg') else '业务处理失败'
                logger.error(f"[MDI] 业务返回失败: {rsp_msg}")

                error_msg = {
                    "msg": f"[MDI] 业务返回失败: {rsp_msg}",
                    "code": ESFStatusCode.BUSINESS_ERROR, 
                    "data": []
                }
                return error_msg, ESFStatusCode.BUSINESS_ERROR
            
            # 解析业务响应数据
            rsp_msg = soup.find('RspMsg').text
            receive_msg = json.loads(rsp_msg)
            
            # 判断MDI返回码
            code = int(receive_msg.get("code", "212"))
            if code == 200:
                logger.info(f"[MDI] 查询成功，返回数据: {len(receive_msg.get('data', []))} 条")
                return receive_msg, ESFStatusCode.SUCCESS

            elif code == 201:
                msg_txt = receive_msg.get('msg', '').strip()
                if msg_txt != "success":
                    msg_txt = f"[MDI] 未查询到数据：{msg_txt}"
                else:
                    msg_txt = "[MDI] 未查询到数据"

                logger.warning(msg_txt)
                error_msg = {
                    "msg": msg_txt,
                    "code": ESFStatusCode.DATA_MISSING, 
                    "data": []
                }
                return error_msg, ESFStatusCode.DATA_MISSING
            else:
                msg_txt = receive_msg.get('msg', '').strip()
                if msg_txt != "success":
                    msg_txt = f"[MDI] MDI异常：{msg_txt}"
                else:
                    msg_txt = "[MDI] MDI异常"

                logger.warning(msg_txt)

                # 返回铺底话术
                error_msg = {
                    "msg": msg_txt,
                    "code": code, 
                    "data": []
                }
                return error_msg, code
                
        except Exception as e:
            logger.error(f'[MDI] 响应解析失败: {e}')
            error_msg = {
                "msg": f'[MDI] 响应解析失败: {e}', 
                "code": ESFStatusCode.PARSE_ERROR, 
                "data": []
            }
            return error_msg, ESFStatusCode.PARSE_ERROR

    
    def call_ggxx_api(self, api_params, emp_id, api_url, source_sys_id, consumer_id, token, rule_name):
        """
        调用安鲸（公共信息）接口
        
        Args:
            api_params: 安鲸接口参数（字典或JSON字符串）
            emp_id: 员工ID
            ggxx_service: 安鲸服务配置 
        
        Returns:
            tuple: (response_data, status_code)
        """
        logger.info(f"[GGXX] 参数: {json.dumps(api_params, ensure_ascii=False)}")

        # 生成接口必备参数
        current_date = date.today().strftime('%Y%m%d')
        send_global_seq_no = '0365' + current_date + datetime.now().strftime('%H%M%S%f') + str(randint(0, 9999)).zfill(4)

        # 构建安鲸接口请求体
        params = json.loads(API_PARAM_GGXX)
        params["Header"]["ReqHeader"]["ConsumerId"] = consumer_id
        params["Body"]["ReqSvcHeader"]["ConsumerId"] = consumer_id
        params["Body"]["ReqSvcHeader"]["ServiceAdr"] = api_url
        params["Body"]["ReqSvcHeader"]["TranSeqNo"] = f'{send_global_seq_no}'[:26]
        params["Body"]["ReqSvcHeader"]["GlobalSeqNo"] = f'{send_global_seq_no}'[:26]
        params["Body"]["SvcBody"]["Token1"] = token
        params["Body"]["SvcBody"]["RuleName"] = rule_name
        params["Body"]["SvcBody"]["Parm"] = json.dumps(api_params)

        params_str = json.dumps(params)
        
        # 设置请求头
        headers = {'Content-Type': 'application/json'}
        
        logger.info(f"登录人员:{emp_id} - [GGXX] CALL_ESF_URL: {self.call_esf_url}")
        logger.info(f"登录人员:{emp_id} - [GGXX] 发送接口: {api_url}")
        logger.info(f"登录人员:{emp_id} - [GGXX] 请求体: {params_str}")

        # 发送请求
        try:
            response = requests.post(
                self.call_esf_url,
                data=params_str,
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            logger.error(f'登录人员:{emp_id} - [GGXX] 管会接口请求异常: {e}')
            error_msg = {
                "msg": f'[GGXX] 管会接口请求异常: {e}', 
                "code": ESFStatusCode.NETWORK_ERROR, 
                "data": []
            }
            return error_msg, ESFStatusCode.NETWORK_ERROR
        else:
            logger.info(f"登录人员:{emp_id} - [GGXX] 管会接口响应:{response.text}")
            rsp_data = response.json()

            if response.status_code != 200:
                # 链接失败
                receive_code = 101
                receive_msg = rsp_data
            else:
                rsp_content = rsp_data.get('Body', {})
                if rsp_content.get('RspSvcHeader', {}).get('ReturnCode', '') == '000000000000':
                    # RtrnCd是安鲸接口返回，1代表返回正常
                    if rsp_content.get('SvcBody', {}).get('RtrnCd', '') == '1':
                        # 安鲸返回成功
                        receive_code = 200
                        receive_msg = rsp_content.get('SvcBody', {}).get('RspMsg', '')
                    else:
                        # 安鲸返回失败
                        receive_code = 103
                        receive_msg = rsp_content.get('SvcBody', {}).get('RspMsg', '')
                else:
                    # esf返回失败
                    receive_code = 102
                    receive_msg = rsp_content.get('RspSvcHeader', {}).get('ReturnMsg', '')

            # # 根据status_code判断，若连接地址不对，status_code直接反馈报错
            # if response.status_code != 200:
            #     # 链接失败
            #     receive_code = 101
            #     receive_msg = rsp_data.get('msg', '')
            # else:
            #     # ReturnCode是esf接口返回，000000000000代表返回正常
            #     rsp_content = rsp_data.get('data', {}).get('Body', {})
            #     if rsp_content.get('RspSvcHeader', {}).get('ReturnCode', '') == '000000000000':
            #         # RtrnCd是安鲸接口返回，1代表返回正常
            #         if rsp_content.get('SvcBody', {}).get('RtrnCd', '') == '1':
            #             # 安鲸返回成功
            #             receive_code = 200
            #             receive_msg = rsp_content.get('SvcBody', {}).get('RspMsg', '')
            #         else:
            #             # 安鲸返回失败
            #             receive_code = 103
            #             receive_msg = rsp_content.get('SvcBody', {}).get('RspMsg', '')
            #     else:
            #         # esf返回失败
            #         receive_code = 102
            #         receive_msg = rsp_content.get('RspSvcHeader', {}).get('ReturnMsg', '')

            # 返回状态码及esf数据结果
            if isinstance(receive_msg, str): 
                receive_msg = json.loads(receive_msg)

            logger.info(f"登录人员:{emp_id} - [GGXX] receive_msg: {receive_msg}; receive_code: {receive_code}")
            return receive_msg, receive_code

  