# -*- coding: utf-8 -*-

import json
import random
import time

from xml.sax.saxutils import escape
from typing import List, Dict, Any, TypedDict, Literal
from log import logger
from llm_service import LLMClient, get_llm_client
from langgraph.graph import StateGraph, END
from deep_research_prompt import get_prompt_template, format_prompt
from response import EmbeddingServiceException, IndexConnectionException, RerankServiceException, ESFServiceException
from trs_select import execute_select, parse_trs_raw_result, bge_rerank, query_embedding, dedup_by_id


def _get_prompt(key: str, variables: Dict[str, Any] = None,
                default_text: str = "") -> str:
    """
    从提示词配置模块获取提示词，支持变量替换。

    Args:
        key: 提示词键名（如 'plan_system'）
        variables: 用于 {key} 替换的变量字典
        default_text: 如果无法获取时的默认文本

    Returns:
        渲染后的提示词
    """
    try:
        template = get_prompt_template(key)

        if not variables:
            return template

        return format_prompt(template, variables)

    except (KeyError, ValueError) as e:
        logger.warning(f"[获取提示词失败] {e}，使用默认提示词")
        return default_text


# ========================================
# 状态定义
# ========================================


class ResearchState(TypedDict, total=False):
    """LangGraph 研究流程状态，所有字段可选以兼容节点返回部分更新。"""

    # --- 核心查询 ---
    query: str
    sub_query: str

    # --- 计划与步骤 ---
    plan: List[Dict[str, str]]
    current_step_idx: int
    replan_count: int

    # --- 检索上下文 ---
    context: List[Dict[str, Any]]
    global_context: List[Dict[str, Any]]

    # --- 执行结果 ---
    intermediate_results: Dict[int, str]
    draft_answer_for_step: str
    final_answer: str

    # --- 反思与决策 ---
    critique: str
    decision: Literal["SUB_RETRIEVE", "NEXT_STEP", "REPLAN", "SYNTHESIZE", ""]

    # --- 迭代控制 ---
    total_iterations: int
    step_iterations: int
    max_total_iters: int
    max_step_iters: int

    # --- 服务配置（只读，初始化后不变） ---
    deep_research_config: Dict[str, Any]
    llm_client: LLMClient
    vector_store: Dict[str, Any]
    embedding_service: Dict[str, Any]
    rerank_service: Dict[str, Any]
    index_config: List[Dict[str, Any]]
    rerank_num: int
    retrieval_score: float

    # --- 计时 ---
    step_start_time: float
    step_timings: Dict[int, Dict[str, float]]
    total_start_time: float


def _normalize_plan(obj: Any) -> List[Dict[str, Any]]:
    """规范化 LLM 返回的规划结构"""
    # 如果直接是列表，返回
    if isinstance(obj, list):
        logger.debug(f"规划格式: 列表，包含 {len(obj)} 个步骤")
        return obj if len(obj) > 0 else []
    
    # 如果是字典，尝试提取规划列表
    if isinstance(obj, dict):
        for key in ["plan", "steps", "research_plan", "research_steps"]:
            v = obj.get(key)
            if isinstance(v, list) and len(v) > 0:
                logger.debug(f"规划格式: 字典，从键 '{key}' 提取，包含 {len(v)} 个步骤")
                return v
    
    # 如果转换失败
    logger.warning(f"[规范化失败] 对象类型: {type(obj).__name__}，内容: {str(obj)[:100]}")
    return []


def normalize(text: str) -> str:
    """统一的轻量标准化：去除多余空白"""
    if not isinstance(text, str):
        return ""
    return " ".join(text.split())


def _get_default_deep_research_config() -> Dict[str, Any]:
    """获取深度调研的默认配置"""
    return {
        'max_total_iterations': 5,
        'max_step_iterations': 2,
        'planning': {
            'min_steps': 3,
            'max_steps': 5
        },
        'reasoning': {'max_answer_length': 500},
        'answer': {
            'target_length': 800,
            'max_length': 2000
        },
        'replanning': {
            'enable_replan': True, 
            'max_replan_count': 2,
            'replan_scope': 'remaining'  # 可选: remaining(推荐)/step/reset
            # remaining: 保留当前成果，优化后续方向（适用于方向微调）
            # step: 重做当前步骤及后续（适用于当前步骤有问题）
            # reset: 完全推倒重来（适用于方向完全错误）
        }
    }


def _merge_config(user_config: Dict[str, Any], default_config: Dict[str, Any]) -> Dict[str, Any]:
    """递归合并用户配置和默认配置，用户配置优先
    
    合并规则：
    1. 先复制所有默认配置，确保所有key都存在
    2. 遍历用户配置，用传入的值覆盖默认值
    3. 如果用户未传入某个key，保持默认值
    4. 对于嵌套字典，递归合并，确保嵌套层级的未传入key也保持默认值
    
    示例：
        default = {"a": 1, "b": {"c": 2, "d": 3}}
        user = {"b": {"c": 10}}  # 缺少 "a" 和 "b.d"
        结果 = {"a": 1, "b": {"c": 10, "d": 3}}  # 缺失的key使用默认值
    """
    # 先复制所有默认配置，确保所有必需的key都存在
    merged = default_config.copy()
    
    # 遍历用户配置，用传入的值覆盖默认值
    for key, value in user_config.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            # 递归合并嵌套字典，确保嵌套字典中未传入的key也保持默认值
            merged[key] = _merge_config(value, merged[key])
        else:
            # 直接覆盖（用户传入的值，无论是什么）
            merged[key] = value
    
    return merged


def load_deep_research_config(user_config: Dict[str, Any] = None) -> Dict[str, Any]:
    """加载深度调研专用配置，支持用户传入配置与默认配置合并
    
    Args:
        user_config: 用户传入的配置字典，如果为空则使用默认配置
    
    Returns:
        合并后的配置字典
    """
    default_config = _get_default_deep_research_config()
    
    if not user_config:
        logger.info("未传入用户配置，使用默认配置")
        return default_config
    
    # 合并用户配置和默认配置
    merged_config = _merge_config(user_config, default_config)
    logger.info("已合并用户配置和默认配置")
    return merged_config


# ========================================
# LangGraph 节点函数
# ========================================

def node_plan(state: ResearchState) -> ResearchState:
    """计划节点：根据用户问题生成结构化的研究计划"""
    logger.info("\n" + "="*60)
    logger.info("计划阶段")
    logger.info("="*60)
    
    logger.info("输入信息:")
    logger.info(f"用户问题: {state['query']}")
    
    llm_client = state.get('llm_client')
    # 从配置中读取规划步骤数范围
    min_steps = state.get("deep_research_config", {}).get("planning", {}).get("min_steps", 3)
    max_steps = state.get("deep_research_config", {}).get("planning", {}).get("max_steps", 5)
    
    system_prompt = _get_prompt(
        "plan_system", {"min_steps": min_steps, "max_steps": max_steps},
        default_text="你是资深研究规划专家。根据用户问题，制定3-5个具体的研究步骤。"
    )
    user_prompt = _get_prompt(
         "plan_user", {"query": state["query"], "min_steps": min_steps, "max_steps": max_steps},
        default_text=f"请制定关于 {state['query']} 的详细研究计划，将问题分解为3-5个可执行的子任务。"
    )
    
    success = False
    try:
        plan_raw = llm_client.invoke_json(system_prompt, user_prompt)
        logger.info(f"LLM 规划返回类型: {type(plan_raw).__name__}")
        plan = _normalize_plan(plan_raw)
        
        # 验证规划
        if not isinstance(plan, list) or len(plan) == 0:
            raise ValueError(f"规划格式无效: {type(plan).__name__}, 长度: {len(plan) if isinstance(plan, list) else 'N/A'}")
        
        # 验证每个步骤的结构
        for i, step in enumerate(plan):
            if not isinstance(step, dict) or 'step' not in step or 'description' not in step:
                logger.warning(f"步骤 {i} 结构不完整: {step}")
                raise ValueError(f"步骤 {i} 缺少必要字段")
        
        success = True
        logger.info(f"规划生成成功，包含 {len(plan)} 个步骤")
    except Exception as e:
        logger.error(f"LLM规划失败: {e}，使用兜底计划")
        plan = [
            {"step": "步骤1", "description": "分析问题背景和定义"},
            {"step": "步骤2", "description": "检索相关实践和案例"},
            {"step": "步骤3", "description": "总结关键要点和建议"}
        ]
    
    logger.info("\n输出信息:")
    logger.info(f"计划步骤数: {len(plan)}")
    logger.info(f"LLM生成状态: {'成功' if success else '失败，使用兜底计划'}")
    
    for i, step in enumerate(plan, 1):
        step_title = step.get('step', f'步骤{i}')
        step_desc = step.get('description', '无描述')
        logger.info(f"  {i}. {step_title}: {step_desc}")
    
    return {**state, "plan": plan, "current_step_idx": 0, "step_start_time": time.time()}


def node_sub_retrieve(state: ResearchState) -> ResearchState:
    """子查询检索节点：根据当前计划步骤进行针对性检索"""
    current_step_idx = state["current_step_idx"]
    plan = state.get("plan", [])
    
    # 防御性检查：确保索引在范围内
    if current_step_idx >= len(plan):
        logger.error(f"步骤索引越界: current_step_idx={current_step_idx}, plan_length={len(plan)}")
        # 返回空结果并触发合成
        return {**state, "decision": "SYNTHESIZE"}
    
    current_step = plan[current_step_idx]
    step_num = current_step_idx + 1
    step_iterations = int(state.get("step_iterations", 0))
    
    logger.info(f"\n{'='*60}")
    logger.info(f"步骤{step_num} - 检索阶段")
    logger.info(f"{'='*60}")
    
    logger.info("输入信息:")
    logger.info(f"原问题: {state['query']}")
    logger.info(f"当前步骤: {current_step['step']}")
    logger.info(f"步骤迭代: {step_iterations + 1}")
    
    # 构建聚焦查询
    llm_client = state.get('llm_client') # 获取 state 中的 client
    
    sub_query = _build_focused_query(
        state["query"], 
        current_step, 
        state.get("context", []), 
        step_iterations,
        llm_client=llm_client
    )
    
    logger.info("检索过程:")
    logger.info(f"生成子查询: {sub_query}")
    
    # 获取检索配置
    vector_store = state.get("vector_store", {})
    embedding_service = state.get("embedding_service", {})
    rerank_service = state.get("rerank_service", {})
    rerank_num = state.get("rerank_num", 3)
    retrieval_score = state.get("retrieval_score", 0.7)
    
    # 提取 index_config 中的 top_k
    index_config = state.get("index_config", [])
    # top_k = 5  # 默认值
    # if index_config and isinstance(index_config, list) and len(index_config) > 0:
    #     config_top_k = index_config[0].get("top_k")
    #     if config_top_k:
    #         top_k = int(config_top_k)

    # 混合检索
    new_context = _retrieve_and_rerank_context(
        query=sub_query,
        vector_store=vector_store,
        embedding_service=embedding_service,
        rerank_service=rerank_service,
        index_config=index_config,
        rerank_num=rerank_num,
        retrieval_score=retrieval_score,
        # top_k=top_k
    )
    
    # 累积检索结果（去重）
    existing_context = state.get("context", [])
    existing_ids = {item.get('content_no') for item in existing_context if isinstance(item, dict) and item.get('content_no')}
    
    accumulated_context = existing_context.copy()
    for item in new_context:
        if isinstance(item, dict) and item.get('content_no') not in existing_ids:
            accumulated_context.append(item)
    
    # 全局累积
    global_context = state.get("global_context", []) or []
    global_ids = {item.get('content_no') for item in global_context if isinstance(item, dict) and item.get('content_no')}
    updated_global_context = global_context.copy()
    for item in new_context:
        if isinstance(item, dict) and item.get('content_no') not in global_ids:
            updated_global_context.append(item)
    
    logger.info("\n[检索结果]")
    logger.info(f"本次获取: {len(new_context)} 个相关片段")
    logger.info(f"累计结果: {len(accumulated_context)} 个相关片段")
    
    return {
        **state,
        "sub_query": sub_query,
        "context": accumulated_context,
        "global_context": updated_global_context,
        "step_start_time": time.time()
    }


def _build_focused_query(original_query: str, current_step: Dict[str, str], 
                        previous_context: List[Dict[str, Any]] = None, iteration: int = 0,llm_client: Any = None) -> str:
    """
    构建聚焦的子查询，根据步骤内容提取关键信息；内部采用结构化 JSON 生成，
    但对外仍返回主查询字符串（向下兼容现有调用）。
    
    Args:
        original_query: 原始问题
        current_step: 当前步骤信息
        previous_context: 之前的检索结果（用于调整查询）
        iteration: 当前迭代次数
        llm_client: LLM客户端
    Returns:
        主查询字符串（≤20 字，优选 ≤15 字）。
    """
    step_desc = current_step.get("description", "")
    step_name = current_step.get("step", "")
    

    def _try_json_rewrite(prompt: str, system_prompt: str) -> str:
        """使用 JSON 结构产出查询，并提取主查询字符串。"""
        if not llm_client:
            raise ValueError("llm_client not available")
        
        schema_hint = (
            "输出严格 JSON 对象，字段包括：\n"
            "- query: string, 主查询（不超过15字，避免虚词）\n"
            "- must_include: string[], 需要包含的关键术语（可为空）\n"
            "- must_exclude: string[], 需要排除的术语（可为空）\n"
            "- entities: string[], 相关实体（可为空）\n"
            "- intent: string, 步骤意图\n"
        )
        sys = system_prompt + "\n" + schema_hint
        
        obj = llm_client.invoke_json(sys, prompt)
        
        if isinstance(obj, dict):
            q = normalize(obj.get("query", "").strip())
        elif isinstance(obj, list) and obj:
            first = obj[0] if isinstance(obj[0], dict) else {}
            q = normalize(first.get("query", "").strip())
        else:
            q = ""
        
        if 2 <= len(q) <= 20:
            return q
        raise ValueError("invalid query from json rewrite")

    # 第一次迭代：面向步骤语义生成聚焦查询
    if iteration == 0:
        system_prompt = _get_prompt(
            "focused_query_first_system",
            {},
            default_text="你是检索查询生成器。根据原问题与当前处理步骤，生成聚焦且高辨识度的短查询。",
        )
        prompt = _get_prompt(
            "focused_query_first_user",
            {"original_query": original_query, "step_name": step_name, "step_desc": step_desc},
            default_text=f"原问题: {original_query}\n当前步骤: {step_name}: {step_desc}\n请产出上述 JSON 对象。",
        )
        try:
            return _try_json_rewrite(prompt, system_prompt)
        except Exception as e:
            logger.warning(f"子查询生成失败(初次迭代): {e}, 使用兜底查询")
            # 兜底：拼接步骤名称和描述的前20字
            fallback = normalize(f"{step_name} {step_desc}")
            return fallback[:20] if len(fallback) > 20 else fallback

    # 后续迭代：基于已有检索上下文做差异化改写
    else:
        context_summary = ""
        if previous_context:
            context_summary = "之前检索结果（摘要，限3条）:\n"
            for i, item in enumerate(previous_context[:3]):
                if isinstance(item, dict):
                    # title = item.get('metadata', {}).get('name', '')
                    # content = item.get('content', '')[:50]
                    # context_summary += f"- {title}: {content}...\n"
                    content = item.get('content', '')[:50]
                    context_summary += f"- {content}...\n"


        system_prompt = _get_prompt(
            "focused_query_iter_system",
            {},
            default_text="你是检索查询优化专家。基于先前结果生成更具体且不重复的新查询，优先覆盖缺失要素。",
        )
        prompt = _get_prompt(
            "focused_query_iter_user",
            {
                "original_query": original_query,
                "step_name": step_name,
                "step_desc": step_desc,
                "iteration": iteration + 1,
                "context_summary": context_summary
            },
            default_text=f"原问题: {original_query}\n当前步骤: {step_name}: {step_desc}\n当前迭代: 第{iteration + 1}次\n{context_summary}\n请产出上述 JSON 对象，并确保 query 不超过15字，且与前次查询形成差异化。",
        )
        try:
            return _try_json_rewrite(prompt, system_prompt)
        except Exception as e:
            logger.warning(f"子查询生成失败(第{iteration + 1}次迭代): {e}, 使用兜底查询")
            # 兜底：拼接步骤名称和描述的前20字
            fallback = normalize(f"{step_name} {step_desc}")
            return fallback[:20] if len(fallback) > 20 else fallback


def _retrieve_and_rerank_context(query: str, vector_store: Dict[str, Any] = None,
                     embedding_service: Dict[str, Any] = None,
                     rerank_service: Dict[str, Any] = None,
                     index_config: List[Dict[str, Any]] = None,
                     rerank_num: int = 3,
                     retrieval_score: float = 0.7) -> List[Dict[str, Any]]:
    """混合检索函数: embedding -> 向量检索 -> 去重 -> rerank -> 分数过滤 -> 截取

    Args:
        query: 查询字符串
        vector_store: 向量存储配置（TRS数据库配置）
        embedding_service: 向量化服务配置
        rerank_service: 重排序服务配置
        index_config: 索引配置列表，每项包含 index_name/top_k/threshold/vector_field 等
        rerank_num: 重排序后保留的文档数
        retrieval_score: 检索分数阈值（rerank 后的分数过滤）
        top_k: 单索引返回的文档数量（备用默认值）

    Returns:
        检索结果列表，每项包含 content_no/content/score/retrieve_from/metadata 字段
    """
    log_prefix = "[deep_researcher] "

    try:
        logger.info(f"{log_prefix}[执行混合检索] 查询: {query}")

        # 1. 使用 embedding_service 将 query 向量化
        embedding_str = query_embedding(query, embedding_service, log_prefix)

        # 2. 在向量数据库中检索相似文档（遍历所有索引配置）
        all_results: List[Dict[str, Any]] = []
        for idx_cfg in (index_config or []):
            results = _hybrid_search(query, embedding_str, retrieval_score, vector_store, idx_cfg, log_prefix)
            all_results.extend(results)
        logger.info(f"{log_prefix}向量检索完成，共获取 {len(all_results)} 条结果")

        # 跨索引去重（按 text 字段，保留首次出现即 relevance 更高的记录）
        seen_texts = set()
        deduped_results = []
        for item in all_results:
            text_key = item.get("content", "")
            if text_key and text_key not in seen_texts:
                seen_texts.add(text_key)
                deduped_results.append(item)
        all_results = deduped_results
        logger.info(f"{log_prefix}去重后剩余 {len(all_results)} 条结果")

        # 3. 使用 rerank_service 对检索结果重排序
        if rerank_service and all_results:
            docs_list = [escape(item.get("content", "")) for item in all_results]
            try:
                rerank_response = bge_rerank(
                    query=query,
                    rrk_model_connection=rerank_service,
                    rerank_num=rerank_num,
                    docs_list=docs_list,
                    log_prefix=log_prefix
                )

                # 解析 rerank 结果，更新相关性分数
                rankings = rerank_response.get("output", {}).get("rankings", [])

                for ranking in rankings:
                    idx = ranking.get("index", -1)
                    score = ranking.get("relevance_score", 0)
                    if 0 <= idx < len(all_results):
                        all_results[idx]["score"] = score
                
                # 按更新后的分数重新排序
                all_results = sorted(all_results, key=lambda x: x.get("score", 0), reverse=True)
                logger.info(f"{log_prefix}Rerank 完成，已更新相关性分数")

            except RerankServiceException as e:
                logger.warning(f"{log_prefix}Rerank 服务调用失败: {e}，使用原始检索排序")
        else:
            if not rerank_service:
                logger.info(f"{log_prefix}未配置 Rerank 服务，跳过重排序")

        # # 4. 根据 retrieval_score 过滤低分文档
        # if retrieval_score > 0:
        #     original_count = len(all_results)
        #     all_results = [r for r in all_results if r.get("score", 0) >= retrieval_score]
        #     filtered_count = original_count - len(all_results)
        #     if filtered_count > 0:
        #         logger.info(f"{log_prefix}分数过滤: 过滤掉 {filtered_count} 条低于 {retrieval_score} 的结果")

        # 5. 返回 top rerank_num 个文档，并映射为下游期望的格式
        final_results = all_results[:rerank_num]

        logger.info(f"{log_prefix}混合检索完成，返回 {len(final_results)} 条结果")
        return final_results

    except ESFServiceException as e:
        logger.error(f"{log_prefix}[混合检索失败] ESF服务异常: {str(e)}")
        raise e
    except EmbeddingServiceException as e:
        logger.error(f"{log_prefix}[混合检索失败] Embedding服务异常: {str(e)}")
        raise e
    except IndexConnectionException as e:
        logger.error(f"{log_prefix}[混合检索失败] 索引连接异常: {str(e)}")
        raise e
    except RerankServiceException as e:
        logger.error(f"{log_prefix}[混合检索失败] Rerank服务异常: {str(e)}")
        raise e
    except Exception as e:
        logger.error(f"{log_prefix}[混合检索失败] {str(e)}")
        raise e

def _hybrid_search(
    query: str,
    embedding_str: str, 
    threshold: float,
    vector_store: Dict[str, Any], 
    index_config: Dict[str, Any],
    log_prefix: str = "deep_researcher"
) -> List[Dict[str, Any]]:
    """
    混合检索函数
    """
    index_name = index_config.get("index_name", "unknown")
    top_k = index_config.get("top_k", 5)
    threshold = index_config.get("threshold", 0.0)
    vector_field = index_config.get("vector_field", "feature")
    text_field = index_config.get("text_field", "content")
    id_field = index_config.get("id_field", "content_no")
    filter_emb = index_config.get("filter_emb", "")
    filter_text = index_config.get("filter_text", "")
    retrieve_mode = index_config.get("retrieval_mode", "vector")

    vector_params = {**vector_store, "index": index_name, "vector_field": vector_field}

    # 全文检索条件
    if filter_text:
        fulltext_query = filter_text + f' AND {text_field}:{query}'
    else:
        fulltext_query = f'{text_field}:{query}'

    # 多请求一些结果用于阈值过滤后仍有足够数据
    fetch_k = top_k * 2 if threshold > 0 else top_k

    results: List[Dict[str, Any]] = []

    if retrieve_mode == "fulltext":
        trs_raw = execute_select(
            base_expr=fulltext_query, 
            vector_params=vector_params, 
            query=query, 
            k=fetch_k,
            log_prefix=log_prefix, 
            querytype="fulltext"
        )

        results = [parse_trs_raw_result(item, "fulltext", id_field, text_field) for item in trs_raw]
        results = sorted(results, key=lambda x: x["score"], reverse=True)

        # 按阈值过滤
        if threshold > 0:
            original_count = len(results)
            results = [r for r in results if r["score"] >= threshold]
            if original_count > len(results):
                logger.info(f"{log_prefix} 阈值过滤: 过滤掉 {original_count - len(results)} 条低于 {threshold} 的结果")

        # 获取 top_k 
        results = results[:top_k]

    elif retrieve_mode == "hybrid":
        vector_raw = execute_select(
            base_expr=filter_emb, 
            vector_params=vector_params, 
            query=embedding_str, 
            k=fetch_k,
            log_prefix=log_prefix, 
            querytype="embedding"
        )

        fulltext_raw = execute_select(
            base_expr=fulltext_query, 
            vector_params=vector_params, 
            query=query, 
            k=fetch_k,
            log_prefix=log_prefix, 
            querytype="fulltext"
        )

        results_vector = [parse_trs_raw_result(item, "vector", id_field, text_field) for item in vector_raw]
        results_fulltext = [parse_trs_raw_result(item, "fulltext", id_field, text_field) for item in fulltext_raw]

        # 按阈值过滤
        if threshold > 0:
            results_vector = [r for r in results_vector if r["score"] >= threshold]
            results_fulltext = [r for r in results_fulltext if r["score"] >= threshold]

        # 获取 top_k 
        results_vector = results_vector[:top_k]
        results_fulltext = results_fulltext[:top_k]

        combined = results_vector + results_fulltext
        results = dedup_by_id(combined, "content_no")

    else:
        trs_raw = execute_select(
            base_expr=filter_emb, 
            vector_params=vector_params, 
            query=embedding_str, 
            k=fetch_k,
            log_prefix=log_prefix, 
            querytype="embedding"
        )

        results = [parse_trs_raw_result(item, "vector", id_field, text_field) for item in trs_raw]
        results = sorted(results, key=lambda x: x["score"], reverse=True)

        # 按阈值过滤
        if threshold > 0:
            original_count = len(results)
            results = [r for r in results if r["score"] >= threshold]
            if original_count > len(results):
                logger.info(f"{log_prefix} 阈值过滤: 过滤掉 {original_count - len(results)} 条低于 {threshold} 的结果")

        # 获取 top_k 
        results = results[:top_k]

    return results

def node_execute(state: ResearchState) -> ResearchState:
    """执行节点：基于检索结果对当前步骤进行推理和回答"""
    current_step_idx = state["current_step_idx"]
    plan = state.get("plan", [])
    
    # 防御性检查：确保索引在范围内
    if current_step_idx >= len(plan):
        logger.error(f"[步骤索引越界] current_step_idx={current_step_idx}, plan_length={len(plan)}")
        # 返回空结果
        return {**state, "draft_answer_for_step": ""}
    
    current_step = plan[current_step_idx]
    step_num = current_step_idx + 1
    
    logger.info(f"\n{'='*60}")
    logger.info(f"步骤{step_num} - 推理阶段")
    logger.info(f"{'='*60}")
    
    logger.info(f"任务: {current_step['step']} - {current_step['description']}")
    logger.info(f"输入: 检索结果数量 {len(state.get('context', []))}")
    
    llm_client = state.get('llm_client')
    # 从配置中读取推理答案的最大长度
    max_answer_length = state.get("deep_research_config", {}).get("reasoning", {}).get("max_answer_length", 500)
    
    system_prompt = _get_prompt(
        "execute_system", {"max_answer_length": max_answer_length},
        default_text="你是专业的研究分析师。"
    )
    
    context_items = state.get("context", [])
    context_block = "\n\n".join([
        f"[#{item.get('content_no', 'unknown')}] - {item.get('content', '')}"
        for item in context_items
    ])
    
    user_prompt = _get_prompt(
        "execute_user", 
        {"current_step": f"{current_step['step']}: {current_step['description']}", 
         "context_block": context_block, "max_answer_length": max_answer_length},
        default_text=f"【研究步骤】\n{current_step['step']}\n"
    )
    
    draft_answer = llm_client.invoke_text(system_prompt, user_prompt)
    step_iterations = int(state.get("step_iterations", 0)) + 1
    total_iterations = int(state.get("total_iterations", 0)) + 1
    
    logger.info(f"   输出: 推理结果 {len(draft_answer)} 字符")
    
    return {
        **state,
        "draft_answer_for_step": draft_answer,
        "step_iterations": step_iterations,
        "total_iterations": total_iterations
    }


def node_reflect_step(state: ResearchState) -> ResearchState:
    """步骤反思节点：评估当前步骤的执行质量"""
    current_step_idx = state["current_step_idx"]
    plan = state.get("plan", [])
    
    # 防御性检查：确保索引在范围内
    if current_step_idx >= len(plan):
        logger.error(f"[步骤索引越界] current_step_idx={current_step_idx}, plan_length={len(plan)}")
        # 返回决策为SYNTHESIZE以进入总结阶段
        return {**state, "decision": "SYNTHESIZE"}
    
    current_step = plan[current_step_idx]
    step_num = current_step_idx + 1
    step_iterations = int(state.get("step_iterations", 0))
    
    logger.info(f"\n{'='*60}")
    logger.info(f"步骤{step_num} - 反思阶段")
    logger.info(f"{'='*60}")
    
    logger.info(f"   输入: 迭代={step_iterations}, 检索={len(state.get('context', []))}")
    
    # 检查检索结果数量
    min_context_count = 2
    context_items = state.get("context", [])
    if len(context_items) < min_context_count:
        logger.info("输出: 检索结果不足，触发SUB_RETRIEVE")
        return {**state, "critique": f"检索结果不足（{len(context_items)}<{min_context_count}）", "decision": "SUB_RETRIEVE"}
    
    # 检查迭代次数
    if step_iterations >= state.get("max_step_iters", 2):
        logger.info("输出: 达到迭代上限，触发NEXT_STEP")
        return {**state, "critique": "达到迭代上限", "decision": "NEXT_STEP"}
    
    # LLM评估
    llm_client = state.get('llm_client')
    
    system_prompt = _get_prompt(
         "critique_system", {"min_context_count":min_context_count},
        default_text="你是研究质量评估专家。"
    )
    
    ## 构建上下文块，提供给大模型做质量判断。但是目前没用到，保留以备后续扩展
    context_block = "\n\n".join([
        f"[#{item.get('content_no', 'unknown')}] {item.get('content', '')}"
        for item in context_items
    ])
    
    user_prompt = _get_prompt(
        "critique_user",
        {"current_step": f"{current_step['step']}: {current_step['description']}", 
         "context_count": len(context_items), 
         "current_answer_len": len(state.get('draft_answer_for_step', '')),
         "step_iterations": step_iterations},
        default_text=f"评估步骤质量：{current_step['step']}"
    )
    
    try:
        critique = llm_client.invoke_text(system_prompt, user_prompt)
    except Exception:
        critique = "NEXT_STEP"
    
    # 解析决策
    decision = "NEXT_STEP"
    if "RETRIEVE_MORE" in critique.upper() or "SUB_RETRIEVE" in critique.upper():
        decision = "SUB_RETRIEVE"
    elif "REPLAN" in critique.upper():
        decision = "REPLAN"
    
    logger.info(f"输出: 决策={decision}")
    
    return {**state, "critique": critique, "decision": decision}


def node_next_step(state: ResearchState) -> ResearchState:
    """下一步节点：保存当前步骤结果，移动到下一个步骤"""
    current_step_idx = int(state.get("current_step_idx", 0))
    next_step_idx = current_step_idx + 1
    
    logger.info(f"\n{'='*60}")
    logger.info(f"步骤{current_step_idx + 1} → 步骤{next_step_idx + 1}")
    logger.info(f"{'='*60}")
    
    # 记录耗时
    step_end_time = time.time()
    step_start_time = state.get("step_start_time", step_end_time)
    step_duration = step_end_time - step_start_time
    
    step_timings = state.get("step_timings", {})
    step_timings[current_step_idx] = {"start": step_start_time, "end": step_end_time, "duration": step_duration}
    
    # 保存中间结果
    intermediate_results = state.get("intermediate_results", {})
    intermediate_results[current_step_idx] = state.get("draft_answer_for_step", "")
    
    logger.info(f"输出: 步骤{current_step_idx + 1}完成，耗时{step_duration:.2f}秒")
    
    return {
        **state,
        "intermediate_results": intermediate_results,
        "current_step_idx": next_step_idx,
        "step_iterations": 0,
        "context": [],
        "draft_answer_for_step": "",
        "step_timings": step_timings,
        "step_start_time": time.time()
    }


def node_replan(state: ResearchState) -> ResearchState:
    """重新规划节点：基于当前执行情况重新规划后续步骤"""
    current_step_idx = int(state.get("current_step_idx", 0))
    
    logger.info(f"\n{'='*60}")
    logger.info("重新规划阶段")
    logger.info(f"{'='*60}")
    
    logger.info("输入信息:")
    logger.info(f"已完成步骤: {len(state.get('intermediate_results', {}))}")
    logger.info(f"当前步骤索引: {current_step_idx}")
    
    # 检查重新规划是否启用
    enable_replan = state.get("deep_research_config", {}).get("replanning", {}).get("enable_replan", True)
    if not enable_replan:
        logger.warning("重新规划已禁用")
        return {**state, "decision": "NEXT_STEP"}
    
    # 构建已完成步骤的总结
    completed_results = state.get("intermediate_results", {})
    original_plan = state.get("plan", [])
    completed_summary = ""
    if completed_results:
        for step_idx, result in completed_results.items():
            step_info = original_plan[int(step_idx)]
            completed_summary += f"\n【{step_info['step']}】\n{result[:100]}...\n"
    
    llm_client = state.get('llm_client')
    
    # 从配置中读取重规划相关参数
    replanning_config = state.get("deep_research_config", {}).get("replanning", {})
    max_replan_count = replanning_config.get("max_replan_count", 2)
    replan_scope = replanning_config.get("replan_scope", "remaining")
    
    # 验证 replan_scope 的有效性（仅支持三种模式）
    valid_scopes = ["step", "remaining", "reset"]
    if replan_scope not in valid_scopes:
        logger.warning(f"无效的 replan_scope: {replan_scope}，使用默认值 'remaining'")
        replan_scope = "remaining"
    
    logger.info(f"  重规划范围: {replan_scope}")
    
    # 根据不同的 scope 调整 LLM 的重规划提示
    scope_instructions = {
        "step": "需要重新执行当前步骤并调整后续研究方向",
        "remaining": "当前步骤已完成，需要基于当前成果优化后续研究方向", 
        "reset": "发现研究方向完全偏离，需要基于原始问题完全重新规划"
    }
    scope_instruction = scope_instructions.get(replan_scope, scope_instructions["remaining"])
    
    system_prompt = _get_prompt(
        "replan_system", {"max_replan_count": max_replan_count},
        default_text="你是资深研究规划专家。"
    )
    
    user_prompt = _get_prompt(
        "replan_user",
        {
            "query": state['query'], 
            "completed_summary": completed_summary, 
            "completed_count": len(completed_results),
            "current_step_idx": current_step_idx,
            "original_plan_count": len(original_plan),
            "replan_scope": replan_scope,
            "scope_instruction": scope_instruction  # 添加场景说明
        },
        default_text="请重新规划剩余研究步骤。"
    )
    
    success = False
    try:
        new_plan_raw = llm_client.invoke_json(system_prompt, user_prompt)
        new_plan = _normalize_plan(new_plan_raw)
        new_plan = [p for p in new_plan if isinstance(p, dict) and p.get("step") and p.get("description")]
        if not new_plan:
            raise ValueError("invalid plan format")
        success = True
    except Exception as e:
        logger.warning(f"重新规划失败: {e}，使用兜底计划")
        new_plan = [
            {"step": "步骤1", "description": "继续深入研究"},
            {"step": "步骤2", "description": "总结关键发现"}
        ]
    
    logger.info("输出信息:")
    logger.info(f"新计划步骤数: {len(new_plan)}")
    logger.info(f"状态: {'成功' if success else '失败，使用兜底'}")
    
    reset_fields = {}
    # 根据 replan_scope 合并计划
    if replan_scope == "step":
        # step: 重写当前步骤及其后的所有步骤
        # 保留当前步骤之前的已完成步骤，从当前步骤开始用新计划替换
        merged_plan = original_plan[:current_step_idx] + new_plan
        new_start_idx = current_step_idx
        logger.info(f"合并策略: 从当前步骤(索引{current_step_idx})开始重写")
        
    elif replan_scope == "remaining":
        # remaining: 重写剩余步骤（保留当前步骤的执行结果）
        # 保留当前步骤及之前的已完成步骤，从下一步开始用新计划替换
        # 需要先完成当前步骤，然后移到下一步
        if current_step_idx not in state.get("intermediate_results", {}):
            # 如果当前步骤还没完成，保留当前步骤
            merged_plan = original_plan[:current_step_idx + 1] + new_plan
            new_start_idx = current_step_idx
            logger.info(f"合并策略: 保留到当前步骤(索引{current_step_idx})，从下一步开始重写")
        else:
            # 如果当前步骤已完成，从下一步开始
            merged_plan = original_plan[:current_step_idx + 1] + new_plan
            new_start_idx = current_step_idx + 1
            logger.info(f"合并策略: 当前步骤已完成，从下一步(索引{current_step_idx + 1})开始重写")
    elif replan_scope == "reset":
        # reset: 完全重写（不保留原计划，基于原始问题完全重新规划）
        # 抛弃原计划，使用全新的计划，并清空已有的中间结果
        merged_plan = new_plan
        new_start_idx = 0
        logger.info(f"合并策略: 完全重置，废弃原计划，使用全新计划（共{len(new_plan)}步），从索引0开始")
        logger.warning(f"注意：原计划已废弃，已完成的 {len(state.get('intermediate_results', {}))} 个步骤结果将被清空")
        # 清空中间结果和上下文
        reset_fields = {
            "intermediate_results": {},
            "context": [],
            "global_context": [],
        }
        
    else:
        # 默认行为（兜底）
        merged_plan = original_plan[:current_step_idx] + new_plan
        new_start_idx = current_step_idx
        logger.warning(f"未知的 replan_scope: {replan_scope}，使用默认合并策略")
    
    # 递增重规划计数
    replan_count = int(state.get("replan_count", 0)) + 1
    logger.info(f"重规划次数: {replan_count}")
    logger.info(f"新计划总步骤数: {len(merged_plan)}, 从索引 {new_start_idx} 继续执行")
    
    replan_state = {
        **state,
        "plan": merged_plan,
        "current_step_idx": new_start_idx,
        "step_iterations": 0,
        "context": [],
        "draft_answer_for_step": "",
        "step_start_time": time.time(),
        "replan_count": replan_count
    }

    if reset_fields:
        replan_state.update(reset_fields)

    return replan_state


def node_synthesize(state: ResearchState) -> ResearchState:
    """总结节点：整合所有步骤的中间结果，生成最终答案"""
    logger.info("\n" + "="*60)
    logger.info("最终回答 - 整合总结")
    logger.info("="*60)
    
    # 记录最后的耗时
    current_step_idx = state.get("current_step_idx", 0)
    if current_step_idx > 0:
        step_end_time = time.time()
        step_start_time = state.get("step_start_time", step_end_time)
        step_duration = step_end_time - step_start_time
        step_timings = state.get("step_timings", {})
        step_timings[current_step_idx - 1] = {"start": step_start_time, "end": step_end_time, "duration": step_duration}
    
    # 确保最后一步也被纳入中间结果
    intermediate_results = state.get("intermediate_results", {})
    current_step_answer = state.get("draft_answer_for_step", "")
    if current_step_answer and current_step_idx not in intermediate_results:
        intermediate_results[current_step_idx] = current_step_answer
    
    llm_client = state.get('llm_client')
    
    logger.info(f"\n[步骤汇总] {len(intermediate_results)} 个步骤已完成")
    
    # 构建中间结果摘要
    intermediate_summary = ""
    for step_idx, result in intermediate_results.items():
        idx = int(step_idx)
        if idx < len(state["plan"]):
            step_info = state["plan"][idx]
        else:
            step_info = {"step": f"步骤{idx + 1}", "description": "（已被重规划替代）"}

        intermediate_summary += f"\n【{step_info['step']}】\n{result}\n"
    target_length = state.get("deep_research_config", {}).get("answer", {}).get("target_length", 800)
    max_length = state.get("deep_research_config", {}).get("answer", {}).get("max_length", 2000)

    system_prompt = _get_prompt(
         "synthesis_comprehensive_system",{"target_length": target_length, "max_length": max_length},
        default_text="你是研究报告撰稿专家。请基于已收集的证据，撰写清晰、专业的答复。"
    )
    
    user_prompt = _get_prompt(
         "synthesis_with_intermediate",
        {"query": state['query'], "intermediate_summary": intermediate_summary},
        default_text=f"请总结关于 {state['query']} 的研究结果。"
    )
    
    final_answer = llm_client.invoke_text(system_prompt, user_prompt)
    
    logger.info(f"总结完成: {len(final_answer)} 字符")
    
    return {**state, "final_answer": final_answer, "intermediate_results": intermediate_results}


def decide_after_reflect(state: ResearchState) -> str:
    """决策函数：根据反思结果和迭代限制决定下一步行动"""
    decision = state.get("decision", "NEXT_STEP")
    current_step_idx = int(state.get("current_step_idx", 0))
    step_iterations = int(state.get("step_iterations", 0))
    total_iterations = int(state.get("total_iterations", 0))
    max_step_iters = int(state.get("max_step_iters", 2))
    max_total_iters = int(state.get("max_total_iters", 5))
    plan = state.get("plan", [])
    
    # 检查总迭代限制
    if total_iterations >= max_total_iters:
        logger.warning("达到最大总迭代次数，进入总结")
        return "SYNTHESIZE"
    
    # 检查步骤迭代限制
    if step_iterations >= max_step_iters:
        logger.warning("达到步骤最大迭代次数，检查是否还有下一步")
        # 如果还有更多步骤，进入下一步；否则进入总结
        if current_step_idx + 1 < len(plan):
            logger.info("进入下一步")
            return "NEXT_STEP"
        else:
            logger.info("所有步骤完成，进入总结")
            return "SYNTHESIZE"
    
    # 根据反思决策
    if decision == "SUB_RETRIEVE":
        logger.info("重新检索")
        return "SUB_RETRIEVE"
    elif decision == "REPLAN":
        # 检查重规划次数限制
        replan_count = int(state.get("replan_count", 0))
        max_replan_count = state.get("deep_research_config", {}).get("replanning", {}).get("max_replan_count", 2)
        
        if replan_count >= max_replan_count:
            logger.warning(f"达到重规划次数上限 ({replan_count}/{max_replan_count})，无法继续重规划")
            # 降级处理：尝试进入下一步，如果没有下一步则总结
            if current_step_idx + 1 < len(plan):
                logger.info("强制进入下一步")
                return "NEXT_STEP"
            else:
                logger.info("所有步骤完成，进入总结")
                return "SYNTHESIZE"
        
        logger.info(f"重新规划 (第{replan_count + 1}次)")
        return "REPLAN"
    else:
        # 检查是否还有更多步骤
        if current_step_idx + 1 < len(plan):
            logger.info("进入下一步")
            return "NEXT_STEP"
        else:
            logger.info("所有步骤完成，进入总结")
            return "SYNTHESIZE"


def agentic_rag_deep_research(query: str, llm_config: Dict[str, Any] = None,
                              deep_research_config: Dict[str, Any] = None,
                              vector_store: Dict[str, Any] = None,
                              embedding_service: Dict[str, Any] = None,
                              rerank_service: Dict[str, Any] = None,
                              index_config: List[Dict[str, Any]] = None,
                              rerank_num: int = 3,
                              retrieval_score: float = 0.7) -> Dict[str, Any]:
    """
    使用 LangGraph 构建的 Agentic RAG 深度研究流程。
    返回包含最终答案与中间产物的字典。
    
    Args:
        query: 用户查询问题
        llm_config: LLM服务配置
        deep_research_config: 深度研究配置（可选，未传入则使用默认值）
        vector_store: 向量存储配置
        embedding_service: 向量化服务配置
        rerank_service: 重排序服务配置
        index_config: 索引配置
        rerank_num: 重排序保留文档数
        retrieval_score: 检索分数阈值
    
    Returns:
        包含answer、plan、intermediate_results等的结果字典
    """
    # 加载配置和初始化 LLM 客户端
    deep_research_config = load_deep_research_config(deep_research_config)
    llm_client = get_llm_client(llm_config)
    
    logger.info("[深研] 构建 LangGraph…")
    graph = StateGraph(ResearchState)
    
    # 添加所有节点
    graph.add_node("plan_node", node_plan)
    graph.add_node("sub_retrieve", node_sub_retrieve)
    graph.add_node("execute", node_execute)
    graph.add_node("reflect_step", node_reflect_step)
    graph.add_node("next_step", node_next_step)
    graph.add_node("replan", node_replan)
    graph.add_node("synthesize", node_synthesize)
    
    # 设置入口点
    graph.set_entry_point("plan_node")
    
    # 添加无条件边
    graph.add_edge("plan_node", "sub_retrieve")
    graph.add_edge("sub_retrieve", "execute")
    graph.add_edge("execute", "reflect_step")
    graph.add_edge("next_step", "sub_retrieve")
    graph.add_edge("replan", "sub_retrieve")
    
    # 添加条件边
    graph.add_conditional_edges(
        "reflect_step",
        decide_after_reflect,
        {
            "SUB_RETRIEVE": "sub_retrieve",
            "NEXT_STEP": "next_step",
            "REPLAN": "replan",
            "SYNTHESIZE": "synthesize"
        }
    )
    
    # 设置结束点
    graph.add_edge("synthesize", END)
    
    app = graph.compile()
    
    logger.info("[深研] 启动执行…")
    
    # 初始化状态
    state: ResearchState = {
        "query": query,
        "plan": [],
        "current_step_idx": 0,
        "replan_count": 0,
        "sub_query": "",
        "context": [],
        "global_context": [],
        "intermediate_results": {},
        "draft_answer_for_step": "",
        "critique": "",
        "decision": "",
        "final_answer": "",
        "total_iterations": 0,
        "step_iterations": 0,
        "deep_research_config": deep_research_config,
        "llm_client": llm_client,
        "vector_store": vector_store or {},
        "embedding_service": embedding_service or {},
        "rerank_service": rerank_service or {},
        "index_config": index_config or [],
        "rerank_num": rerank_num,
        "retrieval_score": retrieval_score,
        "max_total_iters": deep_research_config.get('max_total_iterations', 5),
        "max_step_iters": deep_research_config.get('max_step_iterations', 2),
        "step_start_time": time.time(),
        "step_timings": {},
        "total_start_time": time.time()
    }
    
    # 执行图
    config = {"recursion_limit": 50}
    final_state: ResearchState = app.invoke(state, config=config)
    
    answer = final_state.get("final_answer", "")
    retrieved_items = final_state.get("global_context", []) or []
    
    total_start_time = final_state.get("total_start_time", time.time())
    total_duration = time.time() - total_start_time
    
    logger.info("[深研] 完成。")
    
    return {
        "answer": answer,
        "plan": final_state.get("plan", []),
        "intermediate_results": final_state.get("intermediate_results", {}),
        "retrieved_items": retrieved_items,
        "trace": {
            "total_iterations": final_state.get("total_iterations", 0),
            "timing": {
                "total_duration": total_duration,
                "step_timings": final_state.get("step_timings", {})
            }
        }
    }
