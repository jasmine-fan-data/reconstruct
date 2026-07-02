import json
import time
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any, Generator

import pandas as pd
import pymysql
from loguru import logger

from conf.all_params import *
from conf.prompt_template import prompt_change_role, prompt_index_confirmation_rewrite_role
from error_tracker import add_error
from models.test_model import TestMode
from src.calculate_module.calculate_func import get_cal_result
from src.chat_model import Chat
from src.cwfx_index.cwfx_index import cwfx_search
from src.cwfxkq_index.cwfxkq_index import cwfxkq_search
from src.eval import res_eval
from src.mysql_conn import delete_chat_history, get_chat_history, get_chat_id, insert_chat_history, get_sys_conf
from src.ncma_index.ncma_index import ncma_search
from src.question_optimization.recommendation_question_generator import RecommendationQuestionGenerator
from src.Hybase_retrieve_func import retrieve_index_all, retrieve_faq
from src.tj_ty_index.tj_ty_index import tj_ty_search
from src.jg_index.jg_index import jg_search
from utils import extract_jsons, sense_call, res2df, TimeParam, flatten_dict


def get_sense_list(user_sense):
    # 创建场景列表映射字典
    sense_mapping = {
        'ncma_index': ncma_search,
        'tj_ty_index': tj_ty_search,
        'cwfx_index': cwfx_search,
        'cwfxkq_index': cwfxkq_search,
        'jg_index': jg_search
    }
    sense_list = {key: sense_mapping[key] for key in user_sense if key in sense_mapping}
    logger.info(f"sense_list:{sense_list}")
    return sense_list


def get_sense_name_list(user_sense):
    sense_name_mapping = {
        'ncma_index': '内部经营指标口径，来源于管理会计系统',
        'cwfx_index': '上市公司标准值口径，来源于财务分析组件',
        'cwfxkq_index': '行内客户标准值口径，来源于财务分析组件',
        'tj_ty_index': '同业指标口径，来源于人行金融统计监测管理信息系统',
        'jg_index': '监管指标口径,来源于金融监管统计报送系统'
    }
    sense_name_list = {key: sense_name_mapping[key] for key in user_sense if key in sense_name_mapping}
    logger.info(f"sense_name_list:{sense_name_list}")
    return sense_name_list


sense_eng_list = ['ncma_index', 'cwfx_index', 'cwfxkq_index', 'tj_ty_index', 'jg_index']

MAX_INPUT_MESSAGE_LENGTH = 25000


def index_qa_func(channel_type, chat_label, chat_id, query, emp_id, logger_prefix, user_sense, if_test=False,
                  status_code=""):
    start_time = time.time()

    # ======================1. 初始化=========================
    # 初始化测试
    if_test_res = TestMode(sense_eng_list)
    if if_test:
        if_test_res.chat_id = chat_id
        if_test_res.query = query

    # 初始化变量
    llm_part_name = ['change']
    llm_error_return = "当前算力资源紧张，请稍后重试\n"
    # 101：模型报错，102：直接返回用户；103：提取参数并执行function；104：指标追问；105：FAQ
    return_code = '101'
    delimit_result = "\n<b>最终结果：</b>\n"
    query_retrieve_res = {}
    bi_urls = {}
    graph = "柱状图"

    # 构建系统提示词
    time_param = TimeParam(current_date=datetime.now().date())
    prompt_change_role_str = prompt_change_role.format(
        tx_dt=time_param.today, pd_dt=time_param.yesterday,
        pd_month=time_param.last_month, pd_2month=time_param.last_2month,
        last_year=time_param.last_year, last_2year=time_param.last_2year,
        pd_quarter=time_param.last_quarter, pd_2quarter=time_param.last_2quarter
    )
    history_change = [{"role": "system", "content": prompt_change_role_str}]

    # 初始化追问相关变量
    confirm_indices = []
    mod_kpi_name_list = ""
    faq_answer = None
    change_res = ""

    # 创建数据库连接
    conn = initialize_db_conn(emp_id, logger_prefix)

    # 记录历史开始时间
    start_time_history = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # ======================2. 加载历史和处理追问=========================
    # 加载对话历史
    history_change, usage_change_before, has_chat_history = load_and_merge_chat_history(
        conn, chat_id, chat_label, emp_id, llm_part_name,
        history_change, logger_prefix, if_test, if_test_res
    )
    logger.info(f"是否有历史对话：{has_chat_history}")
    # 判断当前对话是否为追问状态
    if has_chat_history:
        confirm_status = True if status_code == "104" else False
    else:
        confirm_status = False

    # 如果当前对话为追问状态，跳过FAQ和意图识别，进入指标召回逻辑
    if confirm_status:
        logger.info(logger_prefix + "指标追问状态：跳过FAQ召回以及意图识别")

        # 追问状态时，传入的用户问题应为指标的组合（以竖线分隔）。对传入的指标进行召回
        original_query, rec_retrieve_res, graph = process_confirmation(
            conn, chat_id, emp_id, chat_label, query, retrieve_num, logger_prefix
        )

        # 测试模式
        if if_test and if_test_res:
            if_test_res.llm_query_std = original_query
            if_test_res.llm_index_get = rec_retrieve_res

        if original_query and rec_retrieve_res:
            query = original_query
            query_retrieve_res = rec_retrieve_res
            return_code = '103'
            logger.info(
                logger_prefix + f"指标追问状态：推荐指标召回成功，准备进入场景工作流。用户问题={original_query}，指标召回结果={query_retrieve_res}")
        else:
            confirm_status = False
            logger.error(logger_prefix + f"指标追问状态：处理失败，回归正常流程")

    # 创建LLM实例
    chat_model_change = Chat.create_chat(
        chat_model_name=llm_use,
        session_id=chat_id,
        stream=True,
        messages=history_change,
        token_consume=usage_change_before
    )

    # ======================3. FAQ召回=========================
    # 非追问状态下，执行FAQ召回
    if not confirm_status:
        faq_answer = retrieve_faq(emp_id, query)
        if faq_answer:
            # 命中FAQ，设置状态码105，进入FAQ回答分支
            return_code = '105'
            logger.info(logger_prefix + f"FAQ召回成功：{faq_answer}")

    # ======================4. 意图识别=========================
    # 非追问，并且FAQ无命中情况下，执行意图识别
    if (not confirm_status) and return_code != '105':
        logger.info(logger_prefix + "FAQ召回为空，进入意图识别")

        # 问题标准化
        query = "query_std(query, 'all')"
        logger.info(logger_prefix + f"问题标准化结果：{query}")

        if if_test:
            if_test_res.query_std = query

        # 调用LLM进行意图识别
        change_res = chat_model_change.get_llm_ans(query=query)
        logger.info(logger_prefix + f"模型返回结果:\n{change_res}")

        # 处理LLM响应
        if change_res != 'LLM_Error':
            return_code = '102'
            # 保存意图识别历史
            save_history_content(
                conn, start_time_history, channel_type, chat_label,
                chat_id, emp_id, llm_part_name, chat_model_change,
                change_res, logger_prefix
            )

            # 解析LLM响应
            query, mod_kpi_name_list, graph, return_code = parse_llm_response(
                change_res, logger_prefix, if_test, if_test_res
            )

            if mod_kpi_name_list:
                # return_code = '103'
                # ======================5. 对意图识别得到的指标进行召回=========================
                query_retrieve_res, confirm_indices = process_index_retrieval(
                    mod_kpi_name_list, emp_id, retrieve_num,
                    confirm_status, logger_prefix
                )

                if if_test:
                    if_test_res.retrieve_index = query_retrieve_res

                # ======================6. 设置指标追问状态=========================
                if confirm_indices:
                    # 如果有追问指标，进入追问处理分支
                    return_code = '104'

            # 测试模式
            if if_test and if_test_res:
                if_test_res.llm_query_std = query
                if_test_res.llm_index_get = graph

    # ======================7. 根据返回码处理不同分支=========================
    # 重置历史开始时间
    start_time_history = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if return_code == '101':
        # 101: LLM 错误
        rs_result = str(llm_error_return)
        if if_test:
            if_test_res.llm_res = rs_result
        yield str(json.dumps({"text": f"{rs_result}"}, ensure_ascii=False)) + "\n\n"

    elif return_code == '102':
        # 102: 未识别出指标，直接返回LLM的输出
        if if_test:
            if_test_res.llm_res = change_res
        yield json.dumps({"text": delimit_result}, ensure_ascii=False) + "\n\n"
        yield json.dumps({"text": change_res}, ensure_ascii=False) + "\n\n"

    elif return_code == '103':
        # 103：执行场景工作流
        # ======================7.1. 场景工作流处理=========================
        search_res, search_res_show, bi_urls, valid_sense_list = execute_sense_workflow(
            query_retrieve_res, user_sense, chat_id, emp_id, query,
            channel_type, conn, graph, if_test, if_test_res, logger_prefix
        )

        # 输出推荐问题
        recommendations_questions = RecommendationQuestionGenerator.generate_recommendation_questions(
            emp_id, valid_sense_list, 2
        )
        recommendations_json = f"{{\"recommendations_query\":{recommendations_questions}}}\n\n"
        yield recommendations_json

        # ======================7.2. 计算结果处理=========================
        logger.info(f"search_res_show:{search_res_show}")
        fin_res_show = process_calculation_result(
            query, search_res, search_res_show, chat_label, emp_id, logger_prefix
        )

        # ======================7.3. 流式输出查询数据=========================
        for data_output in stream_query_data(fin_res_show, bi_urls, channel_type, conn, logger_prefix):
            yield data_output

        # 输出最终结果标题
        yield json.dumps({"text": delimit_result}, ensure_ascii=False) + "\n\n"

        # ======================7.4. 流式输出最终答案=========================
        insert_res_ans = ""
        for answer_output in stream_final_answer(chat_model_change, search_res, llm_error_return, logger_prefix):
            yield answer_output

        fin_ans = chat_model_change.messages[-1].get('content', '')
        insert_res_ans = str(fin_ans)

        if if_test:
            if_test_res.llm_res = insert_res_ans

        # ======================7.5. 保存历史=========================
        save_history_content(
            conn, start_time_history, channel_type, chat_label,
            chat_id, emp_id, llm_part_name, chat_model_change,
            insert_res_ans, logger_prefix
        )

    elif return_code == '104':
        # 104: 指标追问
        confirm_content = generate_index_confirmation_message(confirm_indices)
        confirm_state = {
            "original_query": query,
            "confirm_indices": confirm_indices,
            "graph": graph
        }
        history_content = [json.dumps(chat_model_change.messages[1:], ensure_ascii=False)]

        save_confirm_content(
            conn, chat_id, emp_id, channel_type, start_time_history,
            confirm_state, history_content, chat_label, logger_prefix
        )

        if if_test:
            if_test_res.llm_res = confirm_content

        yield json.dumps({"status_code": return_code}, ensure_ascii=False) + "\n\n"
        yield json.dumps(
            {"notice": "请确认您想查询的是否为下述指标，如是，可点击指标继续查询，或者您也可查看指标清单后重新发起对话～"},
            ensure_ascii=False) + "\n\n"
        yield json.dumps({"text": confirm_content}, ensure_ascii=False) + "\n\n"

    elif return_code == '105':
        # 105: FAQ直接命中
        yield json.dumps({"text": delimit_result}, ensure_ascii=False) + "\n\n"
        yield str(json.dumps({"text": faq_answer}, ensure_ascii=False)) + "\n\n"

    # ======================8. 清理和测试输出=========================
    # 关闭数据库连接
    conn.close()
    logger.info(logger_prefix + f"登录人员:{emp_id}|数据库连接关闭")

    # 计算耗时
    end_time = time.time()
    time_use = end_time - start_time

    # 测试模式
    if if_test:
        if_test_res.time_use = time_use
        res_eval(if_test_res)
        yield json.dumps({"batch": if_test_res.to_dict()}, ensure_ascii=False) + "\n\n"

    logger.info(logger_prefix + f"耗时{time_use:.2f}s")

    # 输出流式结束标识
    yield json.dumps({"text": "[DONE]"}, ensure_ascii=False) + "\n\n"


def initialize_db_conn(emp_id: str, logger_prefix: str):
    """建立数据库连接并清理历史记录"""
    conn = pymysql.connect(**db_config)
    logger.info(logger_prefix + "创建mysql连接")

    # 保留15天会话记录
    delete_chat_history(conn, emp_id)
    return conn


def load_and_merge_chat_history(
        conn: pymysql.Connection,
        chat_id: str,
        chat_label: str,
        emp_id: str,
        llm_part_name: List[str],
        history_change: List[Dict],
        logger_prefix: str,
        if_test: bool,
        if_test_res: Optional[TestMode]):
    """加载合并对话历史"""
    usage_change_before = 0
    chat_id_his = get_chat_id(conn=conn, chat_label=chat_label, chat_id=chat_id)

    if chat_id_his:
        logger.info(logger_prefix + "存在对话历史")
        history_res = get_chat_history(
            conn=conn,
            llm_part_name=llm_part_name,
            chat_label=chat_label,
            session_id=chat_id,
            user_id=emp_id
        )
        logger.info(logger_prefix + f"对话历史查询：{history_res}")

        try:
            # 模型历史
            history_change_before = json.loads(history_res.get("change").get("content"))
            # token消耗历史
            usage_change_before = history_res.get("change").get("token_usage")
            # 拼接prompt
            history_change.extend(history_change_before)

            # 批量测试
            if if_test:
                if_test_res.history = history_change_before

        except Exception as e:
            add_error(e)
            logger.warning(logger_prefix + f"上一次回答提取失败{e}")
    else:
        logger.info(logger_prefix + f"新对话，新增chat_id：{chat_id}")

    return history_change, usage_change_before, bool(chat_id_his)


def process_confirmation(
        conn: pymysql.Connection,
        chat_id: str,
        emp_id: str,
        chat_label: str,
        confirm_kpi_str: str,
        retrieve_num: int,
        logger_prefix: str):
    """处理追问状态"""
    try:
        confirm_state = load_confirm_state(conn, chat_id, emp_id, chat_label, logger_prefix)
        if not confirm_state:
            logger.warning(logger_prefix + "未找到有效的追问状态")
            return None, None, None

        original_query = confirm_state.get("original_query", "")
        recommend_indices = confirm_state.get("confirm_indices", [])
        graph = confirm_state.get("graph", "柱状图")
        logger.info(
            logger_prefix + f"追问状态：原始问题=:{original_query}，追问指标={confirm_kpi_str}, 推荐指标={recommend_indices}，图表类型={graph}")

        # 使用追问时传入的指标（如果用户没有传入数据，使用推荐指标）进行向量召回
        query_retrieve_res = []
        confirm_kpi_list = confirm_kpi_str.split('|') if confirm_kpi_str else recommend_indices
        for confirm_index in confirm_kpi_list:
            query_retrieve_res_temp, _, _ = retrieve_index_all(emp_id, confirm_index)
            # 去重合并
            query_retrieve_res = list(
                {tuple(d.items()): d for d in (query_retrieve_res_temp + query_retrieve_res)}.values())
            logger.info(logger_prefix + f"追问状态: {confirm_index} 召回的指标: {query_retrieve_res_temp}")

        return original_query, query_retrieve_res, graph
    except Exception as e:
        add_error(e)
        logger.error(logger_prefix + f"处理追问状态失败：{e}")


def parse_llm_response(change_res: str, logger_prefix: str, if_test: bool, if_test_res: Optional[TestMode]):
    """解析LLM返回的意图识别结果"""
    change_res_list = []
    return_code = '102'
    # json提取
    for change_res_json in extract_jsons(change_res):
        change_res_list.append(change_res_json)
    # if not change_res_list:
    #     return None, None, None
    if change_res_list:
        return_code = '103'
        try:
            # 提取问题、指标清单、图表类型
            parsed_json = json.loads(change_res_list[0])
            query = parsed_json.get("query")
            mod_kpi_name_list = parsed_json.get("kpi_name")
            graph = parsed_json.get("graph")

            logger.info(logger_prefix + f"意图识别结果：{query}，指标识别结果：{mod_kpi_name_list}，图表类型：{graph}")

            return query, mod_kpi_name_list, graph, return_code

        except Exception as e:
            add_error(e)
            logger.warning(logger_prefix + f"意图和指标识别解析失败，异常{e}")
            return_code = '101'
            return None, None, None, return_code
    else:
        return None, None, None, return_code


def process_index_retrieval(mod_kpi_name_list: str, emp_id: str, retrieve_num: int, confirm_status: bool,
                            logger_prefix: str):
    """处理指标召回"""
    query_retrieve_res = []
    confirm_indices = []  # 需要追问的指标列表
    need_confirm = False

    for index_item in mod_kpi_name_list.split(','):
        try:
            query_retrieve_res_temp, confirm_index, current_index_need_confirm = retrieve_index_all(emp_id, index_item)

            # 处理指标追问逻辑
            if current_index_need_confirm:
                need_confirm = True
            
            confirm_indices.append(confirm_index)

            # 去重合并
            query_retrieve_res = list(
                {tuple(d.items()): d for d in (query_retrieve_res_temp + query_retrieve_res)}.values())
            logger.info(logger_prefix + f"{index_item}召回的指标:{query_retrieve_res_temp}，是否需要追问：{current_index_need_confirm}")
        except Exception as e:
            add_error(e)
            logger.info(logger_prefix + f"{index_item}召回指标失败。" + f"{str(e)}")

    # 如果当前会话已经处于追问状态，无须再次追问
    if confirm_status:
        need_confirm = False
    
    # 返回指标召回结果与推荐指标
    if need_confirm:
        return query_retrieve_res, confirm_indices
    else:
        return query_retrieve_res, []


def process_calculation_result(query: str, search_res: Dict, search_res_show: Dict, chat_label: str, emp_id: str,
                               logger_prefix: str):
    """处理计算模块结果"""
    fin_res_show = {}

    if not (search_res and search_res_show):
        return fin_res_show

    try:
        calculate_result = get_cal_result(
            user_query=query,
            data=search_res,
            chat_id=chat_label,
            emp_id=emp_id,
            chat_label=chat_label
        )

        if calculate_result:
            logger.info(logger_prefix + f"计算模块qwen2-72b-token提取后的结果：{calculate_result}")
            for key in calculate_result:
                if calculate_result[key]:
                    fin_res_show[key] = pd.DataFrame(flatten_dict(calculate_result[key]))
                else:
                    fin_res_show[key] = pd.DataFrame(
                        flatten_dict(json.loads(search_res[key][0]).get("data")))
        else:
            fin_res_show = search_res_show

    except Exception as e:
        add_error(e)
        fin_res_show = search_res_show
        logger.warning(logger_prefix + f"计算模块尝试出错：{e}")

    return fin_res_show


def execute_sense_workflow(
        query_retrieve_res: List[Dict],
        user_sense: List[str],
        chat_id: str,
        emp_id: str,
        query: str,
        channel_type: str,
        conn: pymysql.Connection,
        graph: str,
        if_test: bool,
        if_test_res: Optional[TestMode],
        logger_prefix: str):
    """执行场景工作流"""
    search_res = {}
    search_res_show = {}
    bi_urls = {}
    valid_sense_list = []

    sense_list = get_sense_list(user_sense)
    sense_name_list = get_sense_name_list(user_sense)

    for sense_name, sense_func in sense_list.items():
        search_res_temp, search_res_code_temp, bi_url_temp, rerank_index_list, sense_detail = sense_call(
            retrieve_index=query_retrieve_res,
            sense_name=sense_name,
            sense_func=sense_func,
            chat_id=chat_id,
            emp_id=emp_id,
            query_input=query,
            channel_type=channel_type,
            conn=conn,
            graph=graph,
            if_test=if_test
        )

        if search_res_temp:
            sense_name_list = get_sense_name_list(user_sense)
            sense_name_str = sense_name_list[sense_name]
            search_res[sense_name_str] = search_res_temp

            # 列表增加已处理过的有效场景
            valid_sense_list.append({
                "sense_name": sense_name,
                "index_list": rerank_index_list
            })

            # 展示结果转dataframe
            search_res_show_temp = res2df(search_res_code_temp, search_res_temp)
            if search_res_show_temp is not None and not search_res_show_temp.empty:
                search_res_show[sense_name_str] = search_res_show_temp
                logger.info(logger_prefix + f"{sense_name_str}dataframe展示：\n{search_res_show_temp}")

            if bi_url_temp:
                bi_urls[sense_name_str] = bi_url_temp

            if if_test and sense_detail:
                if_test_res.sense_detail_dict[sense_name] = sense_detail

    return search_res, search_res_show, bi_urls, valid_sense_list


def stream_query_data(fin_res_show: Dict, bi_urls: Dict, channel_type: str, conn: pymysql.Connection,
                      logger_prefix: str):
    """流式输出查询数据"""
    if not fin_res_show:
        return

    # 获取BI展示配置
    # is_bi_show = None
    # if channel_type == 'web':  # 移动端可视化不展示-20241120
    #     is_bi_show = '0'
    #     try:
    #         bi_show_res = get_sys_conf(conn, 'bi_001')
    #         if bi_show_res:
    #             is_bi_show = bi_show_res[3]
    #     except Exception as e:
    #         logger.warning(logger_prefix + f"is_bi_show获取异常，{e}")
    #     logger.info(logger_prefix + f"当前is_bi_show:{is_bi_show}")

    # 输出查询数据
    func_args_result_title = "<b>查询数据：</b>\n"
    yield json.dumps({"text": func_args_result_title}, ensure_ascii=False) + "\n\n"

    for k, v in fin_res_show.items():
        k_temp = f"<b>    {k}：</b>\n"
        yield json.dumps({"text": k_temp}, ensure_ascii=False) + "\n\n"

        func_args_result = f"{v.to_html(justify='center', col_space=10, index=False)}"
        yield json.dumps({"text": func_args_result}, ensure_ascii=False) + "\n\n"

        # # 输出bi
        # bi_url = bi_urls.get(k, "")
        # if is_bi_show == '1' and bi_url:
        #     bi_title = "<b>可视化展示：</b>\n"
        #     yield json.dumps({"text": bi_title}, ensure_ascii=False) + "\n\n"
        #     yield json.dumps(bi_url, ensure_ascii=False) + "\n\n"
        #     logger.info(logger_prefix + f"生成bi_url：{bi_url}")

        yield json.dumps({"text": "\n"}, ensure_ascii=False) + "\n\n"


def stream_final_answer(chat_model_change: Chat, search_res: Dict, llm_error_return: str, logger_prefix: str):
    if not search_res:
        search_res_to_use = '未查询到结果'
    else:
        search_res_to_use = search_res

    chat_model_messages_str = json.dumps(chat_model_change.messages, ensure_ascii=False)
    search_res_str = json.dumps(search_res_to_use, ensure_ascii=False)

    # 控制输入长度
    over_length = len(chat_model_messages_str) + len(search_res_str) - MAX_INPUT_MESSAGE_LENGTH
    if over_length > 0:
        search_res_str = search_res_str[:-over_length]

    fin_ans_stream = chat_model_change.get_llm_ans_api(query=search_res_str)

    for item in fin_ans_stream:
        try:
            item_text = json.loads(item)['text']
        except Exception as e:
            add_error(e)
            logger.warning(logger_prefix + f" 流式输出Error: {e}")
            continue

        if item_text == 'LLM_Error':
            rs_result = str(llm_error_return)
            yield str(json.dumps({"text": f"{rs_result}"}, ensure_ascii=False)) + "\n\n"
        else:
            yield item


def generate_index_confirmation_message(confirm_indices: list):
    """根据推荐指标，生成追问消息"""
    message = "|".join(confirm_indices)
    return message


def save_history_content(
        conn: pymysql.Connection,
        start_time: str,
        channel_type: str,
        chat_label: str,
        chat_id: str,
        emp_id: str,
        llm_part_name: List[str],
        chat_model_change: Chat,
        last_json: str,
        logger_prefix: str):
    """保存聊天历史记录"""
    try:
        end_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        history_content = [json.dumps(chat_model_change.messages[1:], ensure_ascii=False)]
        order_id = [1]
        usage_token = [chat_model_change.token_consume]
        usage_token_curr = [0]

        logger.info(logger_prefix + f"插入历史：{history_content}")

        insert_chat_history(
            conn=conn,
            start_time=start_time,
            channel=channel_type,
            chat_label=chat_label,
            session_id=chat_id,
            user_id=emp_id,
            llm_part_name=llm_part_name,
            content=history_content,
            last_json=last_json,
            end_time=end_time,
            order_id=order_id,
            usage_token=usage_token,
            usage_token_curr=usage_token_curr
        )
    except Exception as e:
        add_error(e)
        logger.error(logger_prefix + f"用户历史记录保存失败：{e}")


def save_confirm_content(conn, chat_id, emp_id, channel_type, start_time, confirm_state, history_content, chat_label,
                         logger_prefix):
    """保存追问状态到数据库"""
    try:
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        order_id = [1]
        usage_token = [0]
        usage_token_curr = [0]
        logger.info(logger_prefix + f"指标追问状态插入历史")
        llm_part_name = ['confirm']
        confirm_content = json.dumps(confirm_state, ensure_ascii=False)
        insert_chat_history(
            conn=conn,
            start_time=start_time,
            channel=channel_type,
            chat_label=chat_label,
            session_id=chat_id,
            user_id=emp_id,
            llm_part_name=llm_part_name,
            content=history_content,
            last_json=confirm_content,
            end_time=current_time,
            order_id=order_id,
            usage_token=usage_token,
            usage_token_curr=usage_token_curr
        )
        logger.info(logger_prefix + f"指标追问状态已保存：{confirm_state}")
    except Exception as e:
        add_error(e)
        logger.error(logger_prefix + f"指标追问状态保存失败：{e}")


def load_confirm_state(conn, chat_id, emp_id, chat_label, logger_prefix):
    """从数据库加载指标追问状态"""
    llm_part_name = ['change', 'confirm']
    try:
        history_res = get_chat_history(conn=conn,
                                       llm_part_name=llm_part_name,
                                       chat_label=chat_label,
                                       session_id=chat_id,
                                       user_id=emp_id
                                       )
        if history_res and 'confirm' in history_res:
            confirm_state = history_res['confirm'].get('last_ans')
            confirm_end_time = history_res['confirm'].get('end_time')
            change_end_time = history_res['change'].get('end_time') if 'change' in history_res else None
            if change_end_time and confirm_end_time < change_end_time:
                return None
            else:
                if confirm_state:
                    logger.info(logger_prefix + f"指标追问状态加载成功：{confirm_state}")
                    return json.loads(confirm_state)
    except Exception as e:
        add_error(e)
        logger.error(logger_prefix + f"指标追问状态加载失败：{e}")
    return None
