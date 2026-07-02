import json

from loguru import logger

from conf.all_params import llm_use
from error_tracker import add_error
from src.calculate_module.calculate_few_shot import calculate_few_shot1, calculate_few_shot2
from src.calculate_module.calculate_prompt import prompt_calculate_system, prompt_calculate_error_user, \
    prompt_calculate_user
from src.chat_model import Chat

MAX_CALCULATE_TIMES = 2
MIN_CALCULATE_WORDS_NUM = 240000


def std_python_code(python_code):
    python_code = python_code.replace(r"\\n", "\n")
    # 执行Python代码
    if python_code.startswith("```") or python_code.endswith("```"):
        python_code = python_code.replace("```", "")
    if python_code.startswith("python"):
        python_code = python_code.strip("python").strip()
    if python_code.startswith("json"):
        python_code = python_code.strip("json").strip()
    if python_code.startswith("\n    ") or python_code.startswith("    "):
        cleaned_code = python_code.strip()
        python_code = "\n".join(cleaned_code.splitlines()[:1]) + "\n" + "\n".join(
            line[4:] for line in cleaned_code.splitlines()[1:])
    return python_code


def get_exec_result(python_code: str, data, threshold_num):
    state = None
    if not python_code:
        logger.info("无法生成计算代码，使用原始查询数据")
        return None
    try:
        python_code = std_python_code(python_code)
        exec_globals = {'data': data, 'threshold_num': threshold_num}
        exec(python_code, exec_globals)
        # 假设计算结果存储在 exec_locals 中的某个变量
        python_exec_result = exec_globals.get("result", "")
        if python_exec_result:
            # 格式化并润色计算结果
            state = 1
            return python_exec_result, state
        else:
            state = 2
            return None, state
    except Exception as e:
        add_error(e)
        logger.info(f"执行过程出错信息：{e}")
        return e, state


def extract_data(data, num):
    data_total_num = 0
    new_data_dict = {}
    data_examples_dict = {}
    for sense_name in ['内部经营指标口径', '同业指标口径', '上市公司标准值口径', '行内客户标准值口径']:
        if sense_name in data:
            try:
                sub_data_dict = json.loads(data[sense_name][0])
                new_sub_data = sub_data_dict.get("data", "")
            except Exception as e:
                add_error(e)
                logger.info(f"计算过程中{sense_name}数据无法进行Json解析:{e}")
                new_sub_data = data[sense_name]
            if new_sub_data:
                new_data_dict[sense_name] = new_sub_data
                data_examples_dict[sense_name] = new_sub_data[:num]
    data_total_num += len(str(new_data_dict))
    return new_data_dict, data_examples_dict, data_total_num


def extract_json(string: str):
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
            stack.pop()
            if not stack:
                return string[start:i + 1]
        else:
            pass


def get_cal_result(user_query, data, chat_id, emp_id, chat_label):
    count = 0
    num = 20
    threshold_num = MIN_CALCULATE_WORDS_NUM
    new_data_dict, data_examples_dict, data_total_num = extract_data(data, num)
    if data_total_num < MIN_CALCULATE_WORDS_NUM:
        return None
    prompt_calculate_system_str = prompt_calculate_system.format(calculate_few_shot1=calculate_few_shot1, calculate_few_shot2=calculate_few_shot2)
    messages = [{"role": "system", "content": prompt_calculate_system_str}]
    chat_calculate_model = Chat.create_chat(chat_model_name=llm_use, session_id=chat_id, messages=messages)
    prompt_calculate_user_str = prompt_calculate_user.format(user_query=user_query, example_data=data_examples_dict, threshold_num=threshold_num)
    calculate_res = chat_calculate_model.get_llm_ans(query=prompt_calculate_user_str)
    logger.info(f"chat_id:{chat_id} 登录人员:{emp_id}- {chat_label}场景 - 需要执行计算的数据：{new_data_dict}")

    while count < MAX_CALCULATE_TIMES and calculate_res:
        chat_message = chat_calculate_model.messages
        logger.info(
            f"chat_id:{chat_id} 登录人员:{emp_id}- {chat_label}场景 - 计算模块模型输入：{chat_message}")
        logger.info(f"chat_id:{chat_id} 登录人员:{emp_id}- {chat_label}场景 - 计算模块第{count+1}次返回的代码结果：{calculate_res}")
        logger.info(f"chat_id:{chat_id} 登录人员:{emp_id}- {chat_label}场景 - 模型消耗的token：{chat_calculate_model.token_consume}")
        count += 1
        error = None
        calculate_res_dict = {}
        try:
            calculate_json = extract_json(calculate_res)
            calculate_res_dict = eval(calculate_json)
        except Exception as e:
            add_error(e)
            logger.info(f"eval执行错误：{e}")
            error = e
        if "answer" in calculate_res and error:
            return None
        calculate_answer = calculate_res_dict.get("answer", "")
        if calculate_answer:
            return None
        else:
            calculate_code = calculate_res_dict.get("python_code", "")
            new_query = calculate_res_dict.get("new_query", "")
            logger.info(f"chat_id:{chat_id} 登录人员:{emp_id}- {chat_label}场景 - 计算模块改写问题：{new_query}")
        code_result, state = get_exec_result(calculate_code, new_data_dict, threshold_num)
        logger.info(
            f"chat_id:{chat_id} 登录人员:{emp_id}- {chat_label}场景 - 计算模块计算执行结果：{code_result}")
        if state:
            return code_result
        else:
            logger.info(
                f"chat_id:{chat_id} 登录人员:{emp_id}- {chat_label}场景 - 计算模块第{count}次计算执行失败，执行第{count + 1}次计算，出错信息：{code_result}")
            prompt_calculate_error_user_str = prompt_calculate_error_user.format(error=code_result)
            calculate_res = chat_calculate_model.get_llm_ans(query=prompt_calculate_error_user_str)

    return None
