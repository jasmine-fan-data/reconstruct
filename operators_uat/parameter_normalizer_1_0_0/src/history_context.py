from config.all_params import chat_history_api_key, chat_history_api_url
from error_tracker import add_error
from loguru import logger
import datetime
import sys
import random
import requests
import json
import re


def chat_listjoin(alist):
    tmp = ''
    for i in alist:
        tmp += i['role'] + '：' + i['content'] + '\n'
    return tmp


def get_chat_history_esf(emp_id, channel_type, session_id, history_size, limit_time, log_prefix=''):
    """
    通过ESF接口查询历史问答记录
    
    参数：
    emp_id (str): 员工id
    channel_type (str): 渠道类型
    session_id (str): 会话id
    history_size (int): 历史对话轮数
    limit_time (int): 指定最近Hour中的历史对话
    log_prefix (str): 日志前缀

    返回：
    行内会话列表，在线会话列表
    会话列表中每条记录包含user和assistant的对话，类型：list
    [
        {'role': 'user', 'content': '问题1'}, 
        {'role': 'assistant', 'content': '答案1'},
        {'role': 'user', 'content': '问题2'}, 
        {'role': 'assistant', 'content': '答案2'}
    ]
    """
    try:
        # 生成全局流水号，格式：0365 + 6位日期YYMMDD + 16位序号
        now = datetime.datetime.now()
        date_part = now.strftime('%y%m%d')
        time_part = now.strftime('%H%M%S%f')
        random_part = str(random.randint(0, 9999)).zfill(4)
        seq_no = f"{date_part}{time_part}{random_part}"
        global_seq_no = f"0365{seq_no}"[:26]  # 总长度26位
        
        # 计算时间区间，如果limit_time > 0，则查询最近N小时的记录
        if limit_time and limit_time > 0:
            end_time = now
            start_time = end_time - datetime.timedelta(hours=limit_time)
            create_on_list = [
                start_time.strftime('%Y-%m-%dT%H:%M:%S.000Z'),
                end_time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
            ]
        else:
            create_on_list = []

        # 使用模板填充请求报文
        request_body_str = API_PARAM_CHAT_HISTORY.format(
            ggxx_token=chat_history_api_key,
            global_seq_no=global_seq_no,
            emp_id=emp_id,
            create_on_list=json.dumps(create_on_list, ensure_ascii=False),
            answer_type=0,
            history_size=n, 
            session_id=session_id
        )
        
        logger.info(f'{log_prefix}历史对话查询ESF请求开始, 请求报文：{request_body_str}')
        
        # 发送POST请求
        headers = {
            "Content-Type": "application/json"
        }
        
        response = requests.post(
            chat_history_api_url,
            headers=headers,
            data=request_body_str.encode('utf-8'),
            timeout=30
        )
        
        # 检查响应状态
        if response.status_code != 200:
            return [], []
        
        # 解析响应报文
        response_data = response.json()
        logger.info(f'{log_prefix}HTTP响应状态码: {response.status_code}')
        logger.info(f'{log_prefix}历史对话查询完成，响应内容：{response_data}')
        # 检查ESF接口返回码
        ret_code = str(response_data.get('code', ''))
        if ret_code != '200':
            msg = response_data.get('msg', '未知错误')
            logger.error(f'{log_prefix}历史对话查询失败，ESF返回码: {ret_code}, 错误信息: {msg}')
            return [], []
        
        # 检查业务接口返回码
        his_data = response_data.get('data', {})
        his_code = str(his_data.get('code', ''))
        if his_code != '200':
            msg = his_data.get('msg', '未知错误')
            logger.error(f'{log_prefix}历史对话查询失败，业务系统返回码: {his_code}, 错误信息: {msg}')
            return [], []
        
        # 提取历史记录数据
        history_data = his_data.get('data', {}).get('data', [])
        
        if not history_data:
            logger.info(f'{log_prefix}未查询到历史对话记录')
            return [], []

        # 转换为指定格式
        chat_history = []
        chat_history_web = []
        for record in history_data:
            question = record.get('content', '')
            raw_answer = record.get('answer', '')
            raw_web_answer = record.get('webAnswer', '')

            try:
                answer_json = json.loads(raw_answer)
                if isinstance(answer_json, dict):
                    answer = answer_json.get('answer', '')
                else:
                    answer = raw_answer
            except (json.JSONDecodeError, TypeError) as e:
                add_error(e)
                answer = raw_answer

            try:
                web_answer_json = json.loads(raw_web_answer)
                if isinstance(web_answer_json, dict):
                    web_answer = web_answer_json.get('webAnswer')
                    if not web_answer:
                        web_answer = web_answer_json.get('answer', '')
                else:
                    web_answer = raw_web_answer
            except (json.JSONDecodeError, TypeError) as e:
                add_error(e)
                web_answer = raw_web_answer

            # 去掉answer中的思考部分
            answer = re.sub(r'<think>.*?</think>', '', answer, flags=re.DOTALL)
            web_answer = re.sub(r'<think>.*?</think>', '', web_answer, flags=re.DOTALL)
            # 只有当问题和答案都存在时才添加到结果中
            if answer_type == 0 or answer_type == 2:
                if question and answer:
                    chat_history.append({'role': 'user', 'content': question})
                    chat_history.append({'role': 'assistant', 'content': answer})
            if answer_type == 1 or answer_type == 2:
                if question and web_answer:
                    chat_history_web.append({'role': 'user', 'content': question})
                    chat_history_web.append({'role': 'assistant', 'content': web_answer})

        logger.info(f'{log_prefix}历史对话查询成功，返回记录数: {len(history_data)}')
        
        return chat_history, chat_history_web
        
    except Exception as e:
        add_error(e)
        error_msg = f'历史对话查询失败，错误: {str(e)}'
        logger.error(f'{log_prefix}{error_msg}')
        return [], []