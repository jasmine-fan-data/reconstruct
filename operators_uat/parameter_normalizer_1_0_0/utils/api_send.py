import json
from datetime import datetime, date
from random import randint
import uuid
import requests
from bs4 import BeautifulSoup
from log import logger

from conf.all_params import API_PARAM, url_ggxx, API_PARAM_ESF, call_esf_url


def api_send_ggxx(arg_value, token, rule_name, emp_id):
    """
    安鲸接口查询调用
    :param arg_value: 参数
    :param token: 接口token
    :param rule_name: 接口名称
    :param emp_id: 员工号
    :return:
    """
    # 接口传输必备参数
    current_date = date.today().strftime('%Y%m%d')
    current_time = datetime.now().time().strftime('%H%M%S')
    send_global_seq_no = current_date + datetime.now().strftime('%H%M%S%f') + str(randint(10, 99))
    sys_code = '0425'
    sys2_code = '0365'
    data_send = {'ggxxCallType': 'http', 'callGGXXSysId': sys_code, 'ggxxToken': token, 'values': arg_value}
    data_send_json = json.dumps(data_send)
    # 接口入参拼接
    params = API_PARAM.format(current_date=current_date,
                              current_time=current_time,
                              sys_code=sys_code,
                              sys2_code=sys2_code,
                              send_global_seq_no=send_global_seq_no,
                              token=token,
                              rulename=rule_name,
                              data_send_json=data_send_json,
                              employeeno=emp_id
                              )
    # 设置请求头
    headers = {'Content-Type': 'application/xml'}
    # 发送get请求
    logger.info(f"登录人员:{emp_id} - 发送接口：{url_ggxx} \t {params.encode('utf-8').decode('unicode_escape')}")
    try:
        response = requests.post(url_ggxx, data=params, headers=headers)
    except Exception as e:
        logger.info(f'管会接口查询出错:{e}')
        return '', 400
    else:
        logger.info(f"登录人员:{emp_id} - api接口收到的信息：{response.text}")
        soup = BeautifulSoup(response.text, features="xml")
        # 提取<body>标签的内容，若连接地址不对，body内直接反馈报错
        body_content = soup.find('body')
        if body_content:
            # 链接失败
            receive_code = 101
            receive_msg = body_content.text
        else:
            # ReturnCode是esf接口返回，000000000000代表返回正常
            if soup.find('ReturnCode').text == '000000000000':
                # BussRetCd是安鲸接口返回，1代表返回正常
                if soup.find('BussRetCd').text == '1':
                    # 安鲸返回成功
                    receive_code = 200
                    receive_msg = soup.find('RspMsg').text
                else:
                    # 安鲸返回失败
                    receive_code = 103
                    receive_msg = soup.find('RspMsg').text
            else:
                # esf返回失败
                receive_code = 102
                receive_msg = soup.find('ReturnMsg').text
        # 返回状态码及esf数据结果
        return receive_msg, receive_code


def api_send_esf(arg_value, token, rule_name, emp_id, send_global_seq_no):
    # 接口传输必备参数
    current_date = date.today().strftime('%Y%m%d')
    current_time = datetime.now().time().strftime('%H%M%S')
    sys_code = '03650004'
    data_send = {'ggxxCallType': 'http', 'callGGXXSysId': '0365', 'ggxxToken': token, 'values': arg_value}
    data_send_json = json.dumps(data_send)
    # 接口入参拼接
    esf_xml = API_PARAM_ESF.format(current_date=current_date,
                                   current_time=current_time,
                                   send_global_seq_no=send_global_seq_no,
                                   token=token,
                                   rulename=rule_name,
                                   data_send_json=data_send_json,
                                   employeeno=emp_id,
                                   sys_code=sys_code
                                   )
    # 设置请求头
    headers = {'Content-Type': 'application/json;charset=utf-8'}
    params = {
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
            "requestXml": esf_xml.encode('utf-8').decode('unicode_escape')
        }
    }
    # 发送请求
    logger.info(f"登录人员:{emp_id} - 发送接口：{call_esf_url} \t {json.dumps(params, ensure_ascii=False)}")
    try:
        response = requests.post(call_esf_url, data=json.dumps(params),
                                 headers=headers)
    except Exception as e:
        logger.info(f'ESF接口查询出错:{e}')
        return '', 400
    else:
        logger.info(f"登录人员:{emp_id} - api接口收到的信息：{response.text}")
        soup = BeautifulSoup(response.json()['data'], features="xml")
        # 提取<body>标签的内容，若连接地址不对，body内直接反馈报错
        body_content = soup.find('body')
        if body_content:
            # 链接失败
            receive_code = 101
            receive_msg = body_content.text
        else:
            # ReturnCode是esf接口返回，000000000000代表返回正常
            if soup.find('ReturnCode').text == '000000000000':
                if soup.find('ReturnCd').text == '1':
                    receive_msg = soup.find('RspMsg').text
                    code = int(json.loads(receive_msg).get("code", "212"))
                    if code in (200, 201):
                        receive_code = 200
                    else:
                        receive_code = code

                else:
                    receive_code = 103
                    receive_msg = soup.find('RspMsg').text
                # 当mdi返回不为200时，默认返回铺底话术
                if receive_code != 200:
                    logger.warning(f'mdi异常：receive_code:{receive_code},receive_msg:{receive_msg}')
                    receive_msg = '''{"msg": "success", "code": "212", "data": "未查询到结果"}'''
            else:
                # esf返回失败
                receive_code = 102
                receive_msg = soup.find('ReturnMsg').text

        # 返回状态码及esf数据结果
        return receive_msg, receive_code
