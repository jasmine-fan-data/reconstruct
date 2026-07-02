# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from collections.abc import Generator as GenType

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import answer_prompt  #
import datetime
from utils import build_effective_query,chat_listjoin,add_error,get_errors_str


def _bool_from_any(value) -> bool:
    """
    将各种形式的布尔配置统一转换为 bool。
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)


def _extract_answer_from_stream(stream_gen: GenType):
    """
    兜底：如果非流式调用意外返回了生成器（流式结果），
    按 OpenAI / QwQ 的 SSE 格式解析出文本和 reference。
    仅用于异常场景，正常不会触发。
    """
    answer_parts = []
    reference = []

    try:
        for line in stream_gen:
            if not line:
                continue
            text = line.strip()
            if not text.startswith("data:"):
                continue

            json_text = text[len("data:"):].strip()
            if json_text == "[DONE]":
                break

            try:
                obj = json.loads(json_text)
            except Exception:
                continue

            choices = obj.get("choices") or []
            if not choices:
                continue

            delta = choices[0].get("delta") or {}
            content_piece = delta.get("content")
            if content_piece:
                answer_parts.append(content_piece)

            # 尝试从 delta.reference 里取一次完整 reference
            if not reference:
                ref = delta.get("reference")
                if isinstance(ref, list):
                    reference = ref

    except Exception:
        logger.exception("解析流式结果时发生异常")

    return "".join(answer_parts).strip(), reference


def run(inputs: Dict[str, Any]):
    """
    答案聚合算子对外统一入口。

    - 入参：
      - query: 用户问题
      - candidate_docs: 筛选后的候选文档
      - llm_service: LLM 调用配置

    - 非流式返回：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {  # 这里是完整的 chat.completion JSON，已在 message.reference 注入参考文档
          "id": "...",
          "object": "chat.completion",
          "model": "...",
          "choices": [...],
          "usage": {...}
        }
      }

    - 流式返回：
      直接返回一个生成器，yield 形如：
      "data: {...json...}\\n"
      "data: [DONE]\\n"
    """
    resp = ResMsg()
    starttime = datetime.datetime.now()
    try:
        rewritten_query: str = inputs.get("rewritten_query", "")
        expanded_queries: List[str] = inputs.get("expanded_queries") or []
        messages: List[Dict[str, str]] = inputs.get("messages") or []
        candidate_docs = inputs.get("candidate_docs") or []
        llm_service = inputs.get("llm_service") or {}
        #query = inputs.get("query", "")
        # 构造query：按优先级获取最佳重排用查询
        query = build_effective_query(rewritten_query, expanded_queries, messages)
        his_messages_text = chat_listjoin(messages[-1*4:-1]) #此处默认用4轮
        #query = chat_listjoin(query) 

        # 基本参数校验
        if not all([messages, candidate_docs, llm_service]):
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data

        stream = _bool_from_any(llm_service.get("stream", False))
        stream = False
        # 流式：直接透传生成器，由上层以 text/event-stream 输出
        #if stream:
        #    return call_llm_for_answer(
        #        llm_cfg=llm_service,
        #        query=query,
        #        candidate_docs=candidate_docs,
        #        stream=True
        #    )

        ## 非流式：期望得到完整 JSON
        llm_model = llm_service["model_name"]
        log_prefix = "【answer_aggregator】"
        answer,reference,candidate_docs_new = answer_prompt(candidate_docs,query,his_messages_text,starttime,llm_service,log_prefix)
        #free_chat_system_prompt
        #r = call_llm_for_answer(
        #    llm_cfg=llm_service,
        #    query=query,
        #    candidate_docs=candidate_docs,
        #    stream=False
        #)

        # 理论上 r 一定是 dict，这里只是兜底
        if isinstance(answer, str):
            #logger.warning("非流式模式下收到了生成器结果，尝试按流式结果进行解析")
            #answer, reference = _extract_answer_from_stream(r)
            # 兜底构造一个最小的 chat.completion 结构，避免调用方崩溃
            minimal = {
                "id": "",
                "object": "chat.completion",
                "model": llm_model,
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": answer,
                            "reference": candidate_docs_new
                        },
                        "finish_reason": "stop"
                    }
                ],
                "usage": {
                     "prompt_tokens": 0,
                     "completion_tokens": 0,
                     "total_tokens": 0
                   },
                   "system_fingerprint": ""
                }
            resp.update(
                code=ResponseCode.SUCCESS,
                msg=ResponseMessage.SUCCESS,
                data=minimal
            )
            return resp.data

        if not isinstance(r, dict):
            logger.error(f"LLM 返回了未知类型: {type(r)}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data={}
            )
            return resp.data

        # 正常情况：r 就是完整的 OpenAI 风格 JSON，已在 core.py 里注入 reference
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=minimal
        )
        return resp.data

    except Exception  as e:
        
        logger.exception("run() 内发生业务异常")
        add_error(e)
        errors_str = get_errors_str()
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"业务处理失败: {errors_str}" if errors_str else f"业务处理失败: {str(e)}",
            data={"candidate_docs": []}
        )
        return resp.data


if __name__ == "__main__":

    demo_input = {
  "messages": [
    {
      "role": "user",
      "content": "黎巴嫩银行的外汇管理政策"
    },
    {
      "role": "assistant",
      "content": "浦发银行知识专家主要针对浦发银行业务提供咨询，对于黎巴嫩银行的外汇管理政策并不在我们的服务范围内。建议您直接联系黎巴嫩当地的金融机构或查阅相关金融监管机构发布的官方文件获取准确信息。"
    },
    {
      "role": "user",
      "content": "黎巴嫩银行的外汇管理政策"
    },
    {
      "role": "assistant",
      "content": "抱歉，没有获取到有效回答。"
    },
    {
      "role": "user",
      "content": "黎巴嫩银行的外汇管理政策"
    },
    {
      "role": "assistant",
      "content": "抱歉，没有获取到有效回答。"
    },
    {
      "role": "user",
      "content": "黎巴嫩银行的外汇管理政策"
    },
    {
      "role": "assistant",
      "content": "抱歉，没有获取到有效回答。"
    },
    {
      "role": "user",
      "content": "浦闪贷是什么"
    },
    {
      "role": "assistant",
      "content": "\"浦闪贷\"是浦发银行提供的一种无抵押信用类消费贷款产品。"
    },
    {
      "role": "user",
      "content": "浦发有哪些信贷产品"
    }
  ],
  "rewritten_query": "",
  "expanded_queries": "",
  "candidate_docs": [
    {
      "retriever_from": "kep.merge_gp_202506185_bak",
      "content_no": "e2a9a015-5456-49f5-99ef-b572a3362386",
      "content": "Q：浦发银行公司（贷款）产品指的是什么？",
      "score": 0.949254143635487,
      "metadata": {
        "doc_id": "582cd4b7-8eb9-493a-a4d1-479336736404",
        "name": "数据管理部常见问题",
        "corpus": "A：上海浦东发展银行有浦科并购贷、浦科履约贷、浦科小巨人贷、浦科成长贷、浦科含权贷、浦科上市贷、浦链贷、浦新贷、浦研贷、银信贷、银税贷等公司（贷款）产品。"
      }
    },
    {
      "retriever_from": "kep.merge_gp_202506185_bak",
      "content_no": "2013680a-61a7-417d-ae4e-85b9a017af53",
      "content": "Q：浦发银行零售（贷款）产品指的是什么？",
      "score": 0.9421193020230758,
      "metadata": {
        "doc_id": "582cd4b7-8eb9-493a-a4d1-479336736404",
        "name": "数据管理部常见问题",
        "corpus": "A：上海浦东发展银行有浦闪贷、浦银点贷、公积金点贷等零售贷款产品。"
      }
    },
    {
      "retriever_from": "kep.merge_gp_202506185_bak",
      "content_no": "8e7720f9-c93d-4c29-982d-eaf41edc0c54",
      "content": "Q：浦银理财的产品系列有哪些？",
      "score": 0.9405376132283167,
      "metadata": {
        "doc_id": "0db5a524-ac68-4b2d-80de-d8757153c28b",
        "name": "上海浦东发展银行集团协同五大赛道产品视图（2025年版）",
        "corpus": "A：根据集团协同五大赛道产品视图（2025年版），浦银理财建立了以“日、鑫、悦、益”为主干、另类特色产品为侧枝的品牌体系，包括：现金管理类“日”系列、债券投资类“鑫”系列、债项混合类“悦”系列、债项混合类“悦”系列。"
      }
    },
    {
      "retriever_from": "kep.merge_gp_202506185_bak",
      "content_no": "a476fd2a-ac9a-42f9-a3e7-06bce8fc9ff0",
      "content": "Q：请问，在浦银理财产品手册中，浦银理财信托贷款产品介绍？",
      "score": 0.8230035592965943,
      "metadata": {
        "doc_id": "9e2a0cde-ddf3-4c64-8d19-b977004756c9",
        "name": "12深化行业研究成果：从银行信贷角度看算力产业链--北京分行投行部",
        "corpus": "A：理财资金投资集合资金信托计划，信托计划向融资人发放信托贷款。按季付息，一次性还本。"
      }
    },
    {
      "retriever_from": "kep.merge_gp_202506185_bak",
      "content_no": "a43f64e1-18b3-4eaf-8881-35d794e657d2",
      "content": "Q：浦发银行的供应链贷款产品有哪些特点？",
      "score": 0.7136891180575721,
      "metadata": {
        "doc_id": "98dfc3fa-f91b-4ff0-9df7-279a9a02e0e0",
        "name": "浦发银行浦惠来了APP用户使用指南",
        "corpus": "A：浦发银行的供应链贷款产品旨在为供应链上下游企业提供融资支持，具有灵活的贷款额度、便捷的申请流程和较低的融资成本等特点。通过与核心企业的合作，浦发银行能够为供应链上的中小企业提供基于应收账款、存货等资产的融资服务，有效缓解企业资金压力，促进供应链整体稳定发展。"
      }
    }
  ],
  "llm_service": {
    "id": "15da6917a6d14640ae4b2f4c1fc731f7",
    "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
    "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
    "model_name": "qwen"
  }
}

    result = run(demo_input)

    # 流式 => generator
    if hasattr(result, "__iter__") and not isinstance(result, dict):
        print(">>> 流式输出开始")
        for part in result:
            print(part, end="")
        print("\n>>> 流式输出结束")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))