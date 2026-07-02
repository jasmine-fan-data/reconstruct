import json

from loguru import logger

from .logger_config import log_execution_time


def extract_jsons(string: str):
    """
    json提取生成器。
    """

    stack = []
    start = 0
    for i, char in enumerate(string):
        if char == '{':
            if not stack:
                start = i
            stack.append(char)
        elif char == '}':
            if stack:
                stack.pop()
                if not stack:
                    yield string[start:i + 1]
        else:
            pass


@log_execution_time
def function_call_index(query: str, available_functions: dict, llm_model):
    """
    function call实现函数
    :param query: 问题
    :param available_functions: 可选函数列表
    :param llm_model: 模型实例
    :return:
    """

    # 步骤1：将对话和可用函数发送给模型
    res = llm_model.get_llm_ans(query)
    logger.info(f"返回内容:{res}")
    function_to_call = []
    function_args = []
    # 步骤2：提取结果中的json
    for json_str in extract_jsons(res):
        try:
            tool_call = json.loads(json_str)
            # 获取函数名
            possible_keys = ["function", "name"]  # 根据实际场景调整
            function_name_temp = next((tool_call[key] for key in possible_keys if key in tool_call), '')

            # 获取函数
            function_to_call_temp = ""
            if function_name_temp:
                function_to_call_temp = available_functions[function_name_temp]
            # 获取参数
            possible_keys = ["parameters", "arguments"]  # 根据实际场景调整
            function_args_temp = next((tool_call[key] for key in possible_keys if key in tool_call), {})
            function_to_call.append(function_to_call_temp)
            function_args.append(function_args_temp)
        except Exception as e:
            logger.warning(f"function_call:{json_str}提取失败，异常{e}")
    return function_to_call, function_args, res


def sense_call(retrieve_index, sense_name, sense_func, chat_id, emp_id, query_input, channel_type, conn, graph, if_test):
    temp_dict = [d for d in retrieve_index if d.get('label_1_id') == sense_name]
    new_dict = {}
    meter_dict = {}
    excu_result = []
    receive_code = [100]
    bi_url = None
    query_ret = []
    sense_detail = None
    if temp_dict:
        for item in temp_dict:
            new_dict[item['knowledge_content']] = item['knowledge_id']
            meter_dict[item['knowledge_id']] = item['backup_field1']
        excu_result, receive_code, bi_url, query_ret, sense_detail = sense_func(channel_type,
                                                                     sense_name,
                                                                     chat_id,
                                                                     emp_id,
                                                                     query_input,
                                                                     new_dict,
                                                                     conn, meter_dict,
                                                                     graph,
                                                                     if_test)
    return excu_result, receive_code, bi_url, query_ret, sense_detail
