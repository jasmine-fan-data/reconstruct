# -*- coding: utf-8 -*-

import random
import yaml
import time
from typing import List, Dict, Any, Optional
from log import logger
from llm_service import LLMClient, get_llm_client
from langgraph.graph import StateGraph, END


def _get_prompt( key: str, variables: Dict[str, Any] = None,
                default_text: str = "") -> str:
    """
    从 YAML 配置文件获取提示词，支持变量替换。
    
    Args:
        config_path: YAML 配置文件路径
        key: 提示词键名（如 'plan_system'）
        variables: 用于 {{}} 替换的变量字典
        default_text: 如果无法获取时的默认文本
    
    Returns:
        渲染后的提示词
    """
    prompt_path = "config/deep_research_prompt.yaml"
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        if key not in config:
            return default_text
        
        template = config[key]
        
        if not variables:
            return template
        
        # 进行变量替换（{{key}} 格式）
        result = template
        for var_name, var_value in variables.items():
            placeholder = "{{" + var_name + "}}"
            result = result.replace(placeholder, str(var_value))
        
        return result
    
    except Exception as e:
        logger.warning(f"获取提示词失败: {e}，使用默认提示词")
        return default_text


# ========================================
# 状态定义
# ========================================

ResearchState = Dict[str, Any]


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
    logger.warning(f"规范化失败，对象类型: {type(obj).__name__}，内容: {str(obj)[:100]}")
    return []


def normalize(text: str) -> str:
    """统一的轻量标准化：去除多余空白"""
    if not isinstance(text, str):
        return ""
    return " ".join(text.split())


def load_deep_research_config(config_path: str) -> Dict[str, Any]:
    """加载深度调研专用配置"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config.get('deep_research', {})
    except Exception as e:
        logger.warning(f"无法加载深度调研配置 {config_path}, 使用默认配置: {e}")
        return {
            'max_total_iterations': 5,
            'max_step_iterations': 2,
            'retrieval': {
                'rerank_k': 4,
                'recall_num': 20,
                'min_context_count': 2
            },
            'reasoning': {'max_answer_length': 500, 'min_answer_length': 50},
            'answer': {
                'style': 'comprehensive',
                'target_length': 800,
                'max_length': 2000
            },
            'reflection': {'enable_llm_evaluation': True},
            'replanning': {'enable_replan': True, 'max_replan_count': 2}
        }


# ========================================
# 模拟知识库 - 深度研究相关的知识文档
# ========================================
_KNOWLEDGE_STORE = [
    {
        "doc_id": "doc_deep_1001",
        "chunk_id": "chunk_deep_1001",
        "source_file": "普惠金融产品设计指南.pdf",
        "content": "普惠金融产品应考虑目标客户的现金流特点。对于养殖户，建议提供基于农产品周期的贷款产品，月息0.5-1%，贷款期限3-12个月。",
        "corpus": "普惠金融产品面向小微企业和农户设计，应充分考虑其季节性、周期性的现金流特征。对于养殖户等农业生产者，推荐设计与农产品生长周期相匹配的短期、中期贷款产品，年化利率5-12%，期限灵活。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "产品部门",
            "knowledge_field": "产品设计",
            "knowledge_type": "政策文件",
            "knowledge_column": "普惠产品",
            "type": "PDF文档",
            "is_valid": "有效",
            "datetime": "2024-01-20 10:00:00"
        }
    },
    {
        "doc_id": "doc_deep_1002",
        "chunk_id": "chunk_deep_1002",
        "source_file": "养殖行业市场分析报告.pdf",
        "content": "2023年中国养殖行业市场规模超过1.5万亿元，猪、鸡、牛养殖是主要品种。中小规模养殖户（500-5000头牲畜）占60%以上，融资需求旺盛。",
        "corpus": "养殖行业是传统农业的重要组成部分，产值占农业总产值的30%以上。根据最新数据，中国养殖业年产值超过1.5万亿元人民币，其中猪、家禽、牛羊为主要品种。中小规模养殖户占比过60%，这部分养户普遍存在融资难、融资贵的问题，是普惠金融的重点服务对象。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "研究部门",
            "knowledge_field": "行业研究",
            "knowledge_type": "研究报告",
            "knowledge_column": "养殖业",
            "type": "PDF文档",
            "is_valid": "有效",
            "datetime": "2024-02-10 14:30:00"
        }
    },
    {
        "doc_id": "doc_deep_1003",
        "chunk_id": "chunk_deep_1003",
        "source_file": "白酒行业客户风险评估.pdf",
        "content": "白酒行业客户多为经销商和小酒厂。该行业具有较强的现金流，但库存压力大。建议普惠产品提供供应链金融方案，利率6-8%。",
        "corpus": "白酒行业在中国具有悠久历史和文化底蕴，是传统优势产业。该行业的融资需求主要来自经销商和小型酒厂，这些客户现金流相对稳定但季节性波动较大。通常在春节前、中秋前有大量备货需求。建议为这类客户提供库存融资和应收账款质押贷款等供应链金融产品。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "行业研究部",
            "knowledge_field": "行业研究",
            "knowledge_type": "分析报告",
            "knowledge_column": "白酒行业",
            "type": "PDF文档",
            "is_valid": "有效",
            "datetime": "2024-02-15 09:15:00"
        }
    },
    {
        "doc_id": "doc_deep_1004",
        "chunk_id": "chunk_deep_1004",
        "source_file": "小微企业融资方案.pdf",
        "content": "小微企业普遍存在抵押品不足的问题。银行应创新担保模式，推动信用贷款，建立风险补偿基金。年化利率建议在8-10%。",
        "corpus": "小微企业融资难的根本原因是缺乏足够的有形资产作为抵押物。传统抵押贷款模式不适用于小微客群。银行应该加强大数据风险评估能力，推动无抵押信用贷款，同时政府部门应建立融资担保基金或补偿基金来降低银行风险。这样既能支持实体经济，又能保护银行资产安全。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "风险管理部",
            "knowledge_field": "融资方案",
            "knowledge_type": "内部指导",
            "knowledge_column": "普惠融资",
            "type": "Word文档",
            "is_valid": "有效",
            "datetime": "2024-02-20 11:45:00"
        }
    },
    {
        "doc_id": "doc_deep_1005",
        "chunk_id": "chunk_deep_1005",
        "source_file": "政策性农业贷款管理办法.pdf",
        "content": "农业贷款享受政府贴息支持。对农户、合作社、龙头企业的贷款可获得2-3%的贴息，期限最长可达3年。",
        "corpus": "为支持农业发展，政府出台了多项财税和金融政策。其中政策性农业贷款是重要工具，涉农贷款可享受中央和地方财政的贴息支持。贴息比例通常为2-3%，对于新型农业经营主体（如合作社、龙头企业）还有倾斜政策。这为银行提供了低风险、高收益的业务机会。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "政策研究部",
            "knowledge_field": "政策法规",
            "knowledge_type": "管理办法",
            "knowledge_column": "农业政策",
            "type": "PDF文档",
            "is_valid": "有效",
            "datetime": "2024-03-01 08:30:00"
        }
    },
    {
        "doc_id": "doc_deep_1006",
        "chunk_id": "chunk_deep_1006",
        "source_file": "典型成功案例集锦.pdf",
        "content": "养殖户李某年销售额200万元，通过我行3次迭代贷款，从初期10万扩大到50万，年均增长率25%。白酒经销商王某库存融资贷款200万，周转率提升30%。",
        "corpus": "最近一年的成功案例表明，普惠产品对客户增长有显著促进作用。养殖户客户通过循环贷款可实现产能升级；白酒、食品等行业的经销商通过库存融资产品，显著降低资金成本，提升商品周转效率。这些案例验证了我们产品设计的有效性，也为后续产品优化提供了宝贵反馈。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "业务部门",
            "knowledge_field": "案例研究",
            "knowledge_type": "案例集",
            "knowledge_column": "成功案例",
            "type": "Word文档",
            "is_valid": "有效",
            "datetime": "2024-03-05 16:00:00"
        }
    },
    {
        "doc_id": "doc_deep_1007",
        "chunk_id": "chunk_deep_1007",
        "source_file": "产品竞争力分析.pdf",
        "content": "相比竞争对手，我们的普惠产品具有三大优势：1）审批快（3天内）2）利率低（行业低10%）3）额度灵活（10万-500万）。",
        "corpus": "通过市场调研与竞争分析，我行的普惠金融产品在以下方面处于领先地位：第一，审批效率高，从申请到放款平均3个工作日，远短于行业平均7-10天；第二，融资成本低，年化利率比同类产品低5-10%，这对中小企业成本控制至关重要；第三，服务灵活，贷款额度从10万到500万可定制，还款方式可根据客户现金流灵活安排。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "市场部",
            "knowledge_field": "竞争分析",
            "knowledge_type": "分析报告",
            "knowledge_column": "产品竞争",
            "type": "Excel报表",
            "is_valid": "有效",
            "datetime": "2024-03-08 13:20:00"
        }
    }
]


# ========================================
# LangGraph 节点函数
# ========================================

def node_plan(state: ResearchState) -> ResearchState:
    """计划节点：根据用户问题生成结构化的研究计划"""
    logger.info("\n" + "="*60)
    logger.info("🧠 计划阶段")
    logger.info("="*60)
    
    logger.info(f"📥 输入信息:")
    logger.info(f"  用户问题: {state['query']}")
    
    llm_client = state.get('llm_client')
    min_steps = 3
    max_steps = 5
    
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
        logger.info(f"📥 LLM 规划返回类型: {type(plan_raw).__name__}")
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
        logger.info(f"✅ 规划生成成功，包含 {len(plan)} 个步骤")
    except Exception as e:
        logger.error(f"❌ LLM规划失败: {e}，使用兜底计划")
        plan = [
            {"step": "步骤1", "description": "分析问题背景和定义"},
            {"step": "步骤2", "description": "检索相关实践和案例"},
            {"step": "步骤3", "description": "总结关键要点和建议"}
        ]
    
    logger.info(f"\n📤 输出信息:")
    logger.info(f"  计划步骤数: {len(plan)}")
    logger.info(f"  LLM生成状态: {'成功' if success else '失败，使用兜底计划'}")
    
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
        logger.error(f"❌ 步骤索引越界: current_step_idx={current_step_idx}, plan_length={len(plan)}")
        # 返回空结果并触发合成
        return {**state, "decision": "SYNTHESIZE"}
    
    current_step = plan[current_step_idx]
    step_num = current_step_idx + 1
    step_iterations = int(state.get("step_iterations", 0))
    
    logger.info(f"\n{'='*60}")
    logger.info(f"🔍 步骤{step_num} - 检索阶段")
    logger.info(f"{'='*60}")
    
    logger.info(f"📥 输入信息:")
    logger.info(f"  原问题: {state['query']}")
    logger.info(f"  当前步骤: {current_step['step']}")
    logger.info(f"  步骤迭代: {step_iterations + 1}")
    
    # 构建聚焦查询
    llm_client = state.get('llm_client') # 获取 state 中的 client
    
    sub_query = _build_focused_query(
        state["query"], 
        current_step, 
        state["config_path"], 
        state.get("context", []), 
        step_iterations,
        llm_client=llm_client  # <--- 显式传进去
    )
    
    logger.info(f"\n🔍 检索过程:")
    logger.info(f"  生成子查询: {sub_query}")
    
    # 获取检索配置
    vector_store = state.get("vector_store", {})
    embedding_service = state.get("embedding_service", {})
    rerank_service = state.get("rerank_service", {})
    rerank_num = state.get("rerank_num", 3)
    retrieval_score = state.get("retrieval_score", 0.7)
    
    # 混合检索
    new_context = _hybrid_retrieval(
        query=sub_query,
        vector_store=vector_store,
        embedding_service=embedding_service,
        rerank_service=rerank_service,
        rerank_num=rerank_num,
        retrieval_score=retrieval_score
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
    
    logger.info(f"\n📤 检索结果:")
    logger.info(f"  本次获取: {len(new_context)} 个相关片段")
    logger.info(f"  累计结果: {len(accumulated_context)} 个相关片段")
    
    return {
        **state,
        "sub_query": sub_query,
        "context": accumulated_context,
        "global_context": updated_global_context,
        "step_start_time": time.time()
    }


def _build_focused_query(original_query: str, current_step: Dict[str, str], config_path: str, 
                        previous_context: List[Dict[str, Any]] = None, iteration: int = 0,llm_client: Any = None) -> str:
    """
    构建聚焦的子查询，根据步骤内容提取关键信息；内部采用结构化 JSON 生成，
    但对外仍返回主查询字符串（向下兼容现有调用）。
    
    Args:
        original_query: 原始问题
        current_step: 当前步骤信息
        config_path: 配置文件路径
        previous_context: 之前的检索结果（用于调整查询）
        iteration: 当前迭代次数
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
        return _try_json_rewrite(prompt, system_prompt)

    # 后续迭代：基于已有检索上下文做差异化改写
    else:
        context_summary = ""
        if previous_context:
            context_summary = "之前检索结果（摘要，限3条）:\n"
            for i, item in enumerate(previous_context[:3]):
                if isinstance(item, dict):
                    title = item.get('metadata', {}).get('name', '')
                    content = item.get('content', '')[:50]
                    context_summary += f"- {title}: {content}...\n"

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
        return _try_json_rewrite(prompt, system_prompt)


def _hybrid_retrieval(query: str, vector_store: Dict[str, Any] = None, 
                     embedding_service: Dict[str, Any] = None,
                     rerank_service: Dict[str, Any] = None,
                     rerank_num: int = 3,
                     retrieval_score: float = 0.7,
                     top_k: int = 5) -> List[Dict[str, Any]]:
    """混合检索函数
    
    Args:
        query: 查询字符串
        vector_store: 向量存储配置（TRS数据库配置）
        embedding_service: 向量化服务配置
        rerank_service: 重排序服务配置
        rerank_num: 重排序后保留的文档数
        retrieval_score: 检索分数阈值
        top_k: 返回的文档数量
    
    ⚠️  注意：这是模拟接口，仅用于开发测试！
    实际使用时需要接入真实的向量检索服务（vector_store）、
    向量化服务（embedding_service）和重排序服务（rerank_service）
    """

    try:
        logger.info(f"🔍 执行混合检索，查询: {query}")
        
        # 打印配置信息（仅用于调试）
        if vector_store:
            logger.info(f"  向量存储: {vector_store.get('TRS_DATABASE_DB', 'N/A')}")
        if embedding_service:
            logger.info(f"  向量化服务: {embedding_service.get('ApiName', 'N/A')}")
        if rerank_service:
            logger.info(f"  重排序服务: {rerank_service.get('ApiName', 'N/A')}")
        logger.info(f"  重排序数量: {rerank_num}, 分数阈值: {retrieval_score}")
        
        # TODO: 接入真实的向量检索服务
        # 1. 使用 embedding_service 将 query 向量化
        # 2. 使用 vector_store 在向量数据库中检索相似文档
        # 3. 使用 rerank_service 对检索结果重排序
        # 4. 根据 retrieval_score 过滤低分文档
        # 5. 返回 top rerank_num 个文档
        
        # 以下是模拟实现
        candidates = []
        retrieval_sources = ["emb_res", "text_res"]
        
        for doc in _KNOWLEDGE_STORE:
            for source in retrieval_sources:
                if source == "emb_res":
                    score = round(random.uniform(0.8, 1.0), 4)
                else:
                    score = round(random.uniform(0.6, 0.9), 4)
                
                # 应用分数阈值过滤
                if score < retrieval_score:
                    continue
                
                candidate = {
                    "retriever_from": source,
                    "content_no": doc["chunk_id"],
                    "content": doc["content"],
                    "score": score,
                    "metadata": {
                        "doc_id": doc["doc_id"],
                        "name": doc["source_file"],
                        "corpus": doc["corpus"],
                        "sharing_scope": doc["metadata"]["sharing_scope"],
                        "department": doc["metadata"]["department"],
                        "knowledge_field": doc["metadata"]["knowledge_field"],
                        "knowledge_type": doc["metadata"]["knowledge_type"],
                        "knowledge_column": doc["metadata"]["knowledge_column"],
                        "type": doc["metadata"]["type"],
                        "is_valid": doc["metadata"]["is_valid"],
                        "datetime": doc["metadata"]["datetime"]
                    }
                }
                candidates.append(candidate)
        
        # 排序并应用 rerank_num 限制
        sorted_candidates = sorted(candidates, key=lambda x: x["score"], reverse=True)
        result = sorted_candidates[:min(rerank_num, top_k)]
        
        logger.info(f"✅ 混合检索完成，返回 {len(result)} 个候选文档")
        return result
    
    except Exception as e:
        logger.exception("❌ 混合检索失败")
        raise


def node_execute(state: ResearchState) -> ResearchState:
    """执行节点：基于检索结果对当前步骤进行推理和回答"""
    current_step_idx = state["current_step_idx"]
    plan = state.get("plan", [])
    
    # 防御性检查：确保索引在范围内
    if current_step_idx >= len(plan):
        logger.error(f"❌ 步骤索引越界: current_step_idx={current_step_idx}, plan_length={len(plan)}")
        # 返回空结果
        return {**state, "draft_answer_for_step": ""}
    
    current_step = plan[current_step_idx]
    step_num = current_step_idx + 1
    
    logger.info(f"\n{'='*60}")
    logger.info(f"🧩 步骤{step_num} - 推理阶段")
    logger.info(f"{'='*60}")
    
    logger.info(f"   任务: {current_step['step']} - {current_step['description']}")
    logger.info(f"   📥 输入: 检索结果数量 {len(state.get('context', []))}")
    
    llm_client = state.get('llm_client')
    max_answer_length = state.get("deep_research_config", {}).get("reasoning", {}).get("max_answer_length", 500)
    
    system_prompt = _get_prompt(
        "execute_system", {"max_answer_length": max_answer_length},
        default_text="你是专业的研究分析师。"
    )
    
    context_items = state.get("context", [])
    context_block = "\n\n".join([
        f"[#{item.get('content_no', 'unknown')}] {item.get('metadata', {}).get('name', '')} - {item.get('content', '')}"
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
    
    logger.info(f"   📤 输出: 推理结果 {len(draft_answer)} 字符")
    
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
        logger.error(f"❌ 步骤索引越界: current_step_idx={current_step_idx}, plan_length={len(plan)}")
        # 返回决策为SYNTHESIZE以进入总结阶段
        return {**state, "decision": "SYNTHESIZE"}
    
    current_step = plan[current_step_idx]
    step_num = current_step_idx + 1
    step_iterations = int(state.get("step_iterations", 0))
    
    logger.info(f"\n{'='*60}")
    logger.info(f"🤔 步骤{step_num} - 反思阶段")
    logger.info(f"{'='*60}")
    
    logger.info(f"   📥 输入: 迭代={step_iterations}, 检索={len(state.get('context', []))}")
    
    # 检查检索结果数量
    min_context_count = 2
    context_items = state.get("context", [])
    if len(context_items) < min_context_count:
        logger.info(f"   📤 输出: 检索结果不足，触发SUB_RETRIEVE")
        return {**state, "critique": f"检索结果不足（{len(context_items)}<{min_context_count}）", "decision": "SUB_RETRIEVE"}
    
    # 检查迭代次数
    if step_iterations >= state.get("max_step_iters", 2):
        logger.info(f"   📤 输出: 达到迭代上限，触发NEXT_STEP")
        return {**state, "critique": "达到迭代上限", "decision": "NEXT_STEP"}
    
    # LLM评估
    llm_client = state.get('llm_client')
    
    system_prompt = _get_prompt(
         "critique_system", {},
        default_text="你是研究质量评估专家。"
    )
    
    context_block = "\n\n".join([
        f"[#{item.get('content_no', 'unknown')}] {item.get('content', '')}"
        for item in context_items
    ])
    
    user_prompt = _get_prompt(
        "critique_user",
        {"current_step": f"{current_step['step']}: {current_step['description']}", 
         "context_count": len(context_items), "current_answer_len": len(state.get('draft_answer_for_step', ''))},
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
    
    logger.info(f"   📤 输出: 决策={decision}")
    
    return {**state, "critique": critique, "decision": decision}


def node_next_step(state: ResearchState) -> ResearchState:
    """下一步节点：保存当前步骤结果，移动到下一个步骤"""
    current_step_idx = int(state.get("current_step_idx", 0))
    next_step_idx = current_step_idx + 1
    
    logger.info(f"\n{'='*60}")
    logger.info(f"🔁 步骤{current_step_idx + 1} → 步骤{next_step_idx + 1}")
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
    
    logger.info(f"   📤 输出: 步骤{current_step_idx + 1}完成，耗时{step_duration:.2f}秒")
    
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
    logger.info(f"🔄 重新规划阶段")
    logger.info(f"{'='*60}")
    
    logger.info(f"📥 输入信息:")
    logger.info(f"  已完成步骤: {len(state.get('intermediate_results', {}))}")
    logger.info(f"  当前步骤索引: {current_step_idx}")
    
    # 检查重新规划是否启用
    enable_replan = state.get("deep_research_config", {}).get("replanning", {}).get("enable_replan", True)
    if not enable_replan:
        logger.warning("   重新规划已禁用")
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
    config_path = state.get('config_path')
    
    system_prompt = _get_prompt(
        "replan_system", {},
        default_text="你是资深研究规划专家。"
    )
    
    user_prompt = _get_prompt(
        "replan_user",
        {"query": state['query'], "completed_summary": completed_summary, "completed_count": len(completed_results)},
        default_text=f"请重新规划剩余研究步骤。"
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
    
    logger.info(f"📤 输出信息:")
    logger.info(f"  新计划步骤数: {len(new_plan)}")
    logger.info(f"  状态: {'成功' if success else '失败，使用兜底'}")
    
    # 合并计划：保留已完成，用新计划替换剩余
    merged_plan = original_plan[:current_step_idx] + new_plan
    new_start_idx = current_step_idx
    
    return {
        **state,
        "plan": merged_plan,
        "current_step_idx": new_start_idx,
        "step_iterations": 0,
        "context": [],
        "draft_answer_for_step": "",
        "step_start_time": time.time()
    }


def node_synthesize(state: ResearchState) -> ResearchState:
    """总结节点：整合所有步骤的中间结果，生成最终答案"""
    logger.info("\n" + "="*60)
    logger.info("✅ 最终回答 - 整合总结")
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
    
    logger.info(f"\n📊 步骤汇总: {len(intermediate_results)} 个步骤已完成")
    
    # 构建中间结果摘要
    intermediate_summary = ""
    for step_idx, result in intermediate_results.items():
        step_info = state["plan"][int(step_idx)]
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
    
    logger.info(f"✅ 总结完成: {len(final_answer)} 字符")
    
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
        logger.warning(f"   达到最大总迭代次数，进入总结")
        return "SYNTHESIZE"
    
    # 检查步骤迭代限制
    if step_iterations >= max_step_iters:
        logger.warning(f"   达到步骤最大迭代次数，检查是否还有下一步")
        # 如果还有更多步骤，进入下一步；否则进入总结
        if current_step_idx + 1 < len(plan):
            logger.info(f"   ➡️  进入下一步")
            return "NEXT_STEP"
        else:
            logger.info(f"   ✅ 所有步骤完成，进入总结")
            return "SYNTHESIZE"
    
    # 根据反思决策
    if decision == "SUB_RETRIEVE":
        logger.info(f"   🔄 重新检索")
        return "SUB_RETRIEVE"
    elif decision == "REPLAN":
        logger.info(f"   🔄 重新规划")
        return "REPLAN"
    else:
        # 检查是否还有更多步骤
        if current_step_idx + 1 < len(plan):
            logger.info(f"   ➡️  进入下一步")
            return "NEXT_STEP"
        else:
            logger.info(f"   ✅ 所有步骤完成，进入总结")
            return "SYNTHESIZE"


def agentic_rag_deep_research(query: str, llm_config: Dict[str, Any] = None,
                              config_path: str = None,
                              vector_store: Dict[str, Any] = None,
                              embedding_service: Dict[str, Any] = None,
                              rerank_service: Dict[str, Any] = None,
                              index_config: List[Dict[str, Any]] = None,
                              rerank_num: int = 3,
                              retrieval_score: float = 0.7) -> Dict[str, Any]:
    """
    使用 LangGraph 构建的 Agentic RAG 深度研究流程。
    返回包含最终答案与中间产物的字典。
    """
    if config_path is None:
        config_path = "./config/config_local.yaml"
    
    # 加载配置和初始化 LLM 客户端
    deep_research_config = load_deep_research_config(config_path)
    llm_client = get_llm_client(llm_config)
    
    logger.info("[深研] 构建 LangGraph…")
    graph = StateGraph(ResearchState)
    
    # 添加所有节点
    graph.add_node("plan", node_plan)
    graph.add_node("sub_retrieve", node_sub_retrieve)
    graph.add_node("execute", node_execute)
    graph.add_node("reflect_step", node_reflect_step)
    graph.add_node("next_step", node_next_step)
    graph.add_node("replan", node_replan)
    graph.add_node("synthesize", node_synthesize)
    
    # 设置入口点
    graph.set_entry_point("plan")
    
    # 添加无条件边
    graph.add_edge("plan", "sub_retrieve")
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
        "config_path": config_path,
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
