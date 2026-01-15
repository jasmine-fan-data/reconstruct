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

from param_template import API_PARAM_ESF, API_PARAM_GGXX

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
    
    def call_mdi_api(self, api_params, emp_id, mdi_service):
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
        # 如果 api_params 是字符串，解析为字典
        if isinstance(api_params, str):
            try:
                api_params = json.loads(api_params)
            except json.JSONDecodeError as e:
                logger.error(f"[MDI] api_params 解析失败: {e}")
                return {
                    "msg": "success",
                    "code": "212",
                    "data": "未查询到结果",
                    "error_detail": f"参数格式错误: {str(e)}"
                }, ESFStatusCode.PARSE_ERROR
        
        logger.info(f"[MDI] 调用MDI接口，mdiId: {api_params.get('mdiId')}, emp_id: {emp_id}")
        logger.debug(f"[MDI] 参数: {json.dumps(api_params, ensure_ascii=False)}")
        
        # 生成全局序列号
        current_date = date.today().strftime('%Y%m%d')
        current_time = datetime.now().time().strftime('%H%M%S')
        send_global_seq_no = current_date + datetime.now().strftime('%H%M%S%f') + str(randint(10, 99))
        
        # 提取服务配置
        sys_code = mdi_service.get("source_sys_id", "03650004")
        token = mdi_service.get("token", "")
        rule_name = mdi_service.get("rule_name", "get_mdi_index")
        
        # 构建请求数据（安鲸格式）
        data_send = {
            'ggxxCallType': 'http',
            'callGGXXSysId': '0365',
            'ggxxToken': token,
            'values': api_params
        }
        data_send_json = json.dumps(data_send, ensure_ascii=False)
        
        # 构建ESF XML请求体
        esf_xml = self._build_esf_xml(
            current_date=current_date,
            current_time=current_time,
            send_global_seq_no=send_global_seq_no,
            token=token,
            rule_name=rule_name,
            data_send_json=data_send_json,
            emp_id=emp_id,
            sys_code=sys_code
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
        logger.debug(f"[MDI] 请求体: {json.dumps(request_body, ensure_ascii=False)}")
        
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
            logger.error(f'[MDI] ESF接口请求异常: {e}')
            return {
                "msg": "success",
                "code": "212",
                "data": "未查询到结果",
                "error_detail": f"网络请求异常: {str(e)}"
            }, ESFStatusCode.NETWORK_ERROR
        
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
                error_msg = body_content.text
                logger.error(f"[MDI] ESF连接失败: {error_msg}")
                return {
                    "msg": "success",
                    "code": "212",
                    "data": "未查询到结果",
                    "error_detail": f"ESF连接失败: {error_msg}"
                }, ESFStatusCode.ESF_CONNECTION_ERROR
            
            # 检查 ESF 返回码
            return_code_tag = soup.find('ReturnCode')
            if not return_code_tag or return_code_tag.text != '000000000000':
                return_msg = soup.find('ReturnMsg').text if soup.find('ReturnMsg') else '未知错误'
                logger.error(f"[MDI] ESF返回失败: {return_msg}")
                return {
                    "msg": "success",
                    "code": "212",
                    "data": "未查询到结果",
                    "error_detail": f"ESF返回失败: {return_msg}"
                }, ESFStatusCode.ESF_ERROR
            
            # 检查业务返回码
            return_cd_tag = soup.find('ReturnCd')
            if not return_cd_tag or return_cd_tag.text != '1':
                rsp_msg = soup.find('RspMsg').text if soup.find('RspMsg') else '业务处理失败'
                logger.error(f"[MDI] 业务返回失败: {rsp_msg}")
                return {
                    "msg": "success",
                    "code": "212",
                    "data": "未查询到结果",
                    "error_detail": f"业务返回失败: {rsp_msg}"
                }, ESFStatusCode.BUSINESS_ERROR
            
            # 解析业务响应数据
            rsp_msg = soup.find('RspMsg').text
            receive_msg = json.loads(rsp_msg)
            
            # 判断MDI返回码
            code = int(receive_msg.get("code", "212"))
            if code == 200:
                logger.info(f"[MDI] 查询成功，返回数据: {len(receive_msg.get('data', []))} 条")
                return receive_msg, ESFStatusCode.SUCCESS
            elif code == 201:
                logger.warning(f"[MDI] 未查询到数据")
                return receive_msg, ESFStatusCode.DATA_MISSING
            else:
                logger.warning(f"[MDI] MDI异常，code: {code}, msg: {receive_msg.get('msg', '')}")
                # 返回铺底话术
                fallback_msg = {"msg": "success", "code": "212", "data": "未查询到结果"}
                return fallback_msg, code
                
        except Exception as e:
            logger.error(f'[MDI] 响应解析失败: {e}', exc_info=True)
            return {
                "msg": "success",
                "code": "212",
                "data": "未查询到结果",
                "error_detail": f"响应解析失败: {str(e)}"
            }, ESFStatusCode.PARSE_ERROR
    
    def call_ggxx_api(self, api_params, emp_id, ggxx_service):
        """
        调用安鲸（公共信息）接口
        
        Args:
            api_params: 安鲸接口参数（字典或JSON字符串）
            emp_id: 员工ID
            ggxx_service: 安鲸服务配置 {
                "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
                "source_sys_id": "0425",
                "consumer_id": "0365",
                "token": "ggxx_token_yyyy",
                "rule_name": "get_ggxx_index"
            }
        
        Returns:
            tuple: (response_data, status_code)
        """
        # 如果 api_params 是字符串，解析为字典
        if isinstance(api_params, str):
            try:
                api_params = json.loads(api_params)
            except json.JSONDecodeError as e:
                logger.error(f"[GGXX] api_params 解析失败: {e}")
                return {
                    "msg": "success",
                    "code": "212",
                    "data": "未查询到结果",
                    "error_detail": f"参数格式错误: {str(e)}"
                }, ESFStatusCode.PARSE_ERROR
        
        logger.info(f"[GGXX] 调用安鲸接口，indexId: {api_params.get('indexId')}, emp_id: {emp_id}")
        logger.debug(f"[GGXX] 参数: {json.dumps(api_params, ensure_ascii=False)}")
        
        # 生成接口必备参数
        current_date = date.today().strftime('%Y%m%d')
        current_time = datetime.now().time().strftime('%H%M%S')
        send_global_seq_no = current_date + datetime.now().strftime('%H%M%S%f') + str(randint(10, 99))
        
        # 提取服务配置
        api_url = ggxx_service.get("api_url", "")
        sys_code = ggxx_service.get("source_sys_id", "0425")
        sys2_code = ggxx_service.get("consumer_id", "0365")
        token = ggxx_service.get("token", "")
        rule_name = ggxx_service.get("rule_name", "get_ggxx_index")
        
        # 构建请求数据
        data_send = {
            'ggxxCallType': 'http',
            'callGGXXSysId': sys_code,
            'ggxxToken': token,
            'values': api_params
        }
        data_send_json = json.dumps(data_send, ensure_ascii=False)
        
        # 构建安鲸 XML 请求体
        params_xml = self._build_ggxx_xml(
            current_date=current_date,
            current_time=current_time,
            sys_code=sys_code,
            sys2_code=sys2_code,
            send_global_seq_no=send_global_seq_no,
            token=token,
            rule_name=rule_name,
            data_send_json=data_send_json,
            emp_id=emp_id
        )
        
        # 设置请求头
        headers = {'Content-Type': 'application/xml'}
        
        logger.info(f"[GGXX] 发送接口: {api_url}")
        logger.debug(f"[GGXX] 请求体: {params_xml}")
        
        # 发送请求
        try:
            response = requests.post(
                api_url,
                data=params_xml,
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            logger.error(f'[GGXX] 安鲸接口请求异常: {e}')
            return {
                "msg": "success",
                "code": "212",
                "data": "未查询到结果",
                "error_detail": f"网络请求异常: {str(e)}"
            }, ESFStatusCode.NETWORK_ERROR
        
        logger.info(f"[GGXX] 接口响应: {response.text}")
        
        # 解析响应
        try:
            soup = BeautifulSoup(response.text, features="xml")
            
            # 检查 body 标签（连接失败情况）
            body_content = soup.find('body')
            if body_content:
                error_msg = body_content.text
                logger.error(f"[GGXX] 连接失败: {error_msg}")
                return {
                    "msg": "success",
                    "code": "212",
                    "data": "未查询到结果",
                    "error_detail": f"ESF连接失败: {error_msg}"
                }, ESFStatusCode.ESF_CONNECTION_ERROR
            
            # 检查 ESF 返回码
            return_code_tag = soup.find('ReturnCode')
            if not return_code_tag or return_code_tag.text != '000000000000':
                return_msg = soup.find('ReturnMsg').text if soup.find('ReturnMsg') else '未知错误'
                logger.error(f"[GGXX] ESF返回失败: {return_msg}")
                return {
                    "msg": "success",
                    "code": "212",
                    "data": "未查询到结果",
                    "error_detail": f"ESF返回失败: {return_msg}"
                }, ESFStatusCode.ESF_ERROR
            
            # 检查安鲸业务返回码
            buss_ret_cd_tag = soup.find('BussRetCd')
            if not buss_ret_cd_tag or buss_ret_cd_tag.text != '1':
                rsp_msg = soup.find('RspMsg').text if soup.find('RspMsg') else '业务处理失败'
                logger.error(f"[GGXX] 安鲸返回失败: {rsp_msg}")
                return {
                    "msg": "success",
                    "code": "212",
                    "data": "未查询到结果",
                    "error_detail": f"安鲸返回失败: {rsp_msg}"
                }, ESFStatusCode.BUSINESS_ERROR
            
            # 解析业务响应数据
            rsp_msg = soup.find('RspMsg').text
            receive_msg = json.loads(rsp_msg)
            
            logger.info(f"[GGXX] 查询成功，返回数据: {len(receive_msg.get('data', []))} 条")
            return receive_msg, ESFStatusCode.SUCCESS
            
        except Exception as e:
            logger.error(f'[GGXX] 响应解析失败: {e}', exc_info=True)
            return {
                "msg": "success",
                "code": "212",
                "data": "未查询到结果",
                "error_detail": f"响应解析失败: {str(e)}"
            }, ESFStatusCode.PARSE_ERROR
    
    def _build_esf_xml(self, current_date, current_time, send_global_seq_no, 
                       token, rule_name, data_send_json, emp_id, sys_code):
        """
        构建ESF XML请求体
        
        Args:
            current_date: 当前日期 YYYYMMDD
            current_time: 当前时间 HHMMSS
            send_global_seq_no: 全局序列号
            token: 令牌
            rule_name: 规则名称
            data_send_json: 业务数据JSON
            emp_id: 员工ID
            sys_code: 系统代码
        
        Returns:
            str: XML字符串
        """
        
        return API_PARAM_ESF.format(
            current_date=current_date,
            current_time=current_time,
            send_global_seq_no=send_global_seq_no,
            token=token,
            rule_name=rule_name,
            data_send_json=data_send_json,
            emp_id=emp_id,
            sys_code=sys_code
        )
    
    def _build_ggxx_xml(self, current_date, current_time, sys_code, sys2_code,
                        send_global_seq_no, token, rule_name, data_send_json, emp_id):
        """
        构建安鲸 XML 请求体
        
        Args:
            current_date: 当前日期 YYYYMMDD
            current_time: 当前时间 HHMMSS
            sys_code: 源系统代码
            sys2_code: 消费系统代码
            send_global_seq_no: 全局序列号
            token: 令牌
            rule_name: 规则名称
            data_send_json: 业务数据JSON
            emp_id: 员工ID
        
        Returns:
            str: XML字符串
        """
        
        return API_PARAM_GGXX.format(
            current_date=current_date,
            current_time=current_time,
            sys_code=sys_code,
            send_global_seq_no=send_global_seq_no,
            token=token,
            rule_name=rule_name,
            data_send_json=data_send_json,
            emp_id=emp_id
        )
    
    # ==================== Mock 接口实现 ====================
    
    def call_mdi_api_mock(self, api_params, emp_id, mdi_service):
        """
        调用MDI接口（Mock实现）
        
        Args:
            api_params: MDI接口参数
            emp_id: 员工ID
            mdi_service: MDI服务配置
        
        Returns:
            tuple: (response_data, status_code)
        """
        logger.info(f"[MDI Mock] 调用MDI接口，mdiId: {api_params.get('mdiId')}, emp_id: {emp_id}")
        logger.debug(f"[MDI Mock] 参数: {json.dumps(api_params, ensure_ascii=False)}")
        
        # 生成全局序列号
        global_seq_no = f"{emp_id}_{int(time.time() * 1000)}"
        
        # Mock: 根据不同场景返回模拟数据
        mdi_id = api_params.get("mdiId", "")
        where_param = api_params.get("whereParam", {})
        
        # whereParam 可能是字典或字符串，统一处理
        if isinstance(where_param, str):
            try:
                conditions = json.loads(where_param) if where_param else {}
            except:
                conditions = {}
        else:
            conditions = where_param
        
        # 生成模拟数据
        mock_data = self._generate_mdi_mock_data(mdi_id, conditions, api_params)
        
        # 模拟不同的返回场景
        if not mock_data:
            return {
                "msg": "未查询到数据",
                "code": "201",
                "data": []
            }, ESFStatusCode.DATA_MISSING
        
        # 正常返回
        return {
            "msg": "success",
            "code": "200",
            "data": mock_data
        }, ESFStatusCode.SUCCESS
    
    def call_ggxx_api_mock(self, api_params, emp_id, ggxx_service):
        """
        调用安鲸（公共信息）接口（Mock实现）
        
        Args:
            api_params: 安鲸接口参数
            emp_id: 员工ID
            ggxx_service: 安鲸服务配置
        
        Returns:
            tuple: (response_data, status_code)
        """
        logger.info(f"[GGXX Mock] 调用安鲸接口，indexId: {api_params.get('indexId')}, emp_id: {emp_id}")
        logger.debug(f"[GGXX Mock] 参数: {json.dumps(api_params, ensure_ascii=False)}")
        
        # 生成全局序列号
        global_seq_no = f"{emp_id}_{int(time.time() * 1000)}"
        
        # Mock: 生成安鲸接口模拟数据
        index_id = api_params.get("indexId", "")
        query_conditions = api_params.get("queryConditions", {})
        
        # 生成模拟数据
        mock_data = self._generate_ggxx_mock_data(index_id, query_conditions)
        
        # 模拟不同的返回场景
        if not mock_data:
            return {
                "msg": "未查询到数据",
                "code": "201",
                "data": []
            }, ESFStatusCode.DATA_MISSING
        
        # 正常返回
        return {
            "msg": "success",
            "code": "200",
            "data": mock_data
        }, ESFStatusCode.SUCCESS
    
    def _generate_mdi_mock_data(self, mdi_id, conditions, api_params):
        """
        生成MDI接口模拟数据
        
        Args:
            mdi_id: MDI ID
            conditions: 查询条件
            api_params: API参数
        
        Returns:
            list: 模拟数据列表
        """
        idx_cd = conditions.get("idx_cd", [""])[0] if conditions.get("idx_cd") else ""
        idx_dt = conditions.get("idx_dt", ["2023-12-31"])[0] if conditions.get("idx_dt") else "2023-12-31"
        
        # 根据selectWD确定需要返回的字段
        select_wd = api_params.get("selectWD", "")
        
        # 构建基础数据
        data_item = {
            "idx_name": f"测试指标_{idx_cd}",
            "idx_cd": idx_cd,
            "idx_dt": idx_dt
        }
        
        # 根据selectWD添加对应字段
        if "idy_name" in select_wd:
            idy_cd = conditions.get("idy_cd", ["HY001"])[0] if conditions.get("idy_cd") else "HY001"
            data_item["idy_name"] = "测试行业"
            data_item["idy_cd"] = idy_cd
        
        if "cust_scale_name" in select_wd:
            cust_scale = conditions.get("cust_scale_name", ["小型"])[0] if conditions.get("cust_scale_name") else "小型"
            data_item["cust_scale_name"] = cust_scale
        
        if "kq_name" in select_wd:
            kq_cd = conditions.get("kq_cd", ["KQ001"])[0] if conditions.get("kq_cd") else "KQ001"
            data_item["kq_name"] = "测试客群"
            data_item["kq_cd"] = kq_cd
        
        if "bank_name" in select_wd:
            bank_cd = conditions.get("bank_cd", ["BANK001"])[0] if conditions.get("bank_cd") else "BANK001"
            data_item["bank_name"] = "测试银行"
            data_item["bank_cd"] = bank_cd
        
        if "branch_name" in select_wd:
            branch_cd = conditions.get("branch_cd", ["BR001"])[0] if conditions.get("branch_cd") else "BR001"
            data_item["branch_name"] = "测试分行"
            data_item["branch_cd"] = branch_cd
        
        if "report_type" in select_wd:
            report_type = conditions.get("report_type", ["月报"])[0] if conditions.get("report_type") else "月报"
            data_item["report_type"] = report_type
        
        # 添加指标值
        data_item[mdi_id] = "1234567.89"
        
        return [data_item]
    
    def _generate_ggxx_mock_data(self, index_id, query_conditions):
        """
        生成安鲸接口模拟数据
        
        Args:
            index_id: 指标ID
            query_conditions: 查询条件
        
        Returns:
            list: 模拟数据列表
        """
        idx_cd = query_conditions.get("idx_cd", index_id)
        idx_dt = query_conditions.get("idx_dt", "2023-12-31")
        branch_cd = query_conditions.get("branch_cd", "BR001")
        
        return [{
            "idx_name": f"管会指标_{idx_cd}",
            "idx_cd": idx_cd,
            "branch_name": "测试分行",
            "branch_cd": branch_cd,
            "idx_dt": idx_dt,
            index_id: "5678.90"
        }]

