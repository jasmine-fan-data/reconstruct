from typing import Dict, Any, List

# 兼容项目内log模块和原生logging
try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


def call_llm_for_expand(
        llm_cfg: Dict[str, Any],
        messages: List[Dict[str, Any]],
        expand_type: str = "broaden",
        expand_size: int = 3,
        extra_context: str = ""
) -> Dict[str, List[Dict[str, str]]]:
    """
    Mock 版本的扩展问题生成核心调用函数。
    不进行实际的大模型网络请求，模拟扩展问题生成逻辑并返回固定结果。

    :param llm_cfg: 大模型配置（base_url/api_key/model_name等）
    :param messages: 对话上下文消息列表
    :param expand_type: 扩展方向（broaden/deepen/diverse_angles）
    :param expand_size: 期望生成的扩展问题数量
    :param extra_context: 额外上下文信息
    :return: 包含expanded_queries的字典，对齐业务约定格式
    """
    # 1. 打印参数日志（日志粒度与其他算子保持一致）
    logger.info("=== [Mock query_expander] 收到扩展问题生成请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name', '未知模型')}")
    logger.info(f"扩展方向: {expand_type} | 生成数量: {expand_size}")
    logger.info(f"对话上下文数: {len(messages) if messages else 0}")
    logger.info(f"额外上下文: {extra_context if extra_context else '无'}")

    # 2. 模拟不同扩展方向的生成结果（贴合示例场景）
    mock_expanded_queries = []
    if expand_type == "broaden":
        mock_expanded_queries = [
            {"expanded_query": "哪些理财产品最适合风险承受能力较低的老年人？"},
            {"expanded_query": "R1级别的理财产品和大额存单相比，哪个保本更安全？"},
            {"expanded_query": "如果理财产品发生亏损，本金还能拿回来吗？"},
            {"expanded_query": "老年人购买理财产品需要提供哪些证件？"},
            {"expanded_query": "大额存单的利率是多少，是否会浮动？"}
        ]
    elif expand_type == "deepen":
        mock_expanded_queries = [
            {"expanded_query": "R1级别理财产品的风险评级标准是什么？"},
            {"expanded_query": "大额存单的保本条款具体包含哪些内容？"},
            {"expanded_query": "银行对老年人购买理财产品有哪些专属的风险提示？"}
        ]
    elif expand_type == "diverse_angles":
        mock_expanded_queries = [
            {"expanded_query": "从收益角度看，老年人选择大额存单还是R1理财更合适？"},
            {"expanded_query": "子女可以代老年人办理理财产品购买手续吗？"},
            {"expanded_query": "老年人购买的理财产品到期后，本金和收益如何支取？"}
        ]

    # 3. 按指定数量截取结果（兜底处理数量不足的情况）
    final_queries = mock_expanded_queries[:expand_size]
    if len(final_queries) < expand_size:
        # 补充默认问题，保证数量达标
        for i in range(expand_size - len(final_queries)):
            final_queries.append({"expanded_query": f"扩展问题{len(final_queries)+1}：关于老年人理财的相关咨询"})

    # 4. 严格对齐返回格式
    return {
        "expanded_queries": final_queries
    }