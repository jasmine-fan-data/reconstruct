import json

from conf.all_params import llm_use
from error_tracker import add_error
from models.test_model import TestMode
from src.chat_model import Chat

evaluate_prompt = """
目前有一款指标问答系统需要上线，该应用的处理流程如下：
1、接收用户问题，根据词表改写问题
2、大模型结合历史问答记录改写问题，提取问题中涉及的指标
3、将提取的指标放入向量库进行召回，获得标准指标名称
4、根据指标对应的场景选择需要查询的具体场景（可能选择多个）
5、选中的场景内部：a.根据问题和场景指标再次召回和精排。b.大模型根据问题和指标选择function，并提取参数。c.执行查询
6、根据各个场景返回的查询结果，大模型结合用户问题，润色最终回答
7、计算整体耗时
该问答应用共包括四个场景['ncma_index'（内部经营场景）, 'cwfx_index'（行业均值场景）, 'cwfxkq_index'（客群均值场景）, 'tj_ty_index'（同业场景）]
如果场景内的所有细节都是None，则代表召回的指标中没有这个场景的指标。
你需要评估其回答是否符合要求，请根据提供的工作流返回结果（问答系统中工作流程中每一步的返回结果）来进行评估问答系统的情况。
注意使用中文进行评估，严格按照以下格式进行输出：
{
    "评估": <对整个系统进行评估>,
    "评估结果": <整个系统是否正常输出，请回复："正常"/"异常">
}
"""


def res_eval(if_test_res: TestMode):
    messages = [{"role": "system", "content": evaluate_prompt}]
    llm = Chat.create_chat(chat_model_name=llm_use, messages=messages)

    temp = {
        "历史对话": if_test_res.history,
        "用户的问题": if_test_res.query,
        "问题标准改写": if_test_res.query_std,
        "大模型问题改写": if_test_res.llm_query_std,
        "大模型指标提取": if_test_res.llm_index_get,
        "向量库召回指标": set([index["knowledge_content"] for index in if_test_res.retrieve_index]),
        "场景细节": if_test_res.sense_detail_dict,
        "大模型润色结果": if_test_res.llm_res,
        "总耗时": if_test_res.time_use
    }
    res = llm.get_llm_ans(str(temp))
    try:
        res_json = json.loads(res)
        if_test_res.evaluate = res_json["评估"]
        if_test_res.if_right = res_json["评估结果"]
    except Exception as e:
        add_error(e)
        pass
