# -*- coding: utf-8 -*-

import hashlib
from .log import logger


def generate_mock_index_data(kpi_name, scene="cwfxkq_index"):
    """
    动态生成指标的Mock数据
    
    参数:
        kpi_name: 指标名称
        scene: 场景标识，默认为 cwfxkq_index
    
    返回:
        Mock指标数据字典
    """
    # 根据指标名称生成唯一ID（使用简单哈希）
    hash_obj = hashlib.md5(kpi_name.encode('utf-8'))
    hash_hex = hash_obj.hexdigest()[:8]
    knowledge_id = f"gd{hash_hex}"
    
    # cwfxkq_index 场景配置
    scene_config = {
        "cwfxkq_index": {
            "doc_id": "CWFXKQ_INDEX_METADATA",
            "doc_name": "财务分析客群指标元数据",
            "label_1_name": "财务分析客群指标查询",
            "label_1_id": "cwfxkq_index",
            "label_2_name": "客群指标",
            "label_2_id": "KQZB"
        }
    }
    
    config = scene_config.get(scene, scene_config["cwfxkq_index"])
    
    return {
        "content": kpi_name,
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": config["doc_id"],
            "doc_name": config["doc_name"],
            "is_valid": "1",
            "label_1_name": config["label_1_name"],
            "label_1_id": config["label_1_id"],
            "label_2_name": config["label_2_name"],
            "label_2_id": config["label_2_id"],
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": knowledge_id,
            "knowledge_content": kpi_name,
            "knowledge_sup": kpi_name,
            "knowledge_scope": "None",
            "search_method": "MDI",
            "data_source": "财报分析",
            "dep_name": "总行数管",
            "backup_field1": "元",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    }


# Mock数据：预定义的指标映射库（模拟向量库中的实际元数据格式）
MOCK_INDEX_KNOWLEDGE = [
    {
        "content": "营业利润行业均值",
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": "CWFX_INDEX_METADATA",
            "doc_name": "财务分析指标元数据",
            "is_valid": "1",
            "label_1_name": "财务分析指标查询",
            "label_1_id": "cwfx_index",
            "label_2_name": "行业均值",
            "label_2_id": "HYJZ",
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": "gd0200101",
            "knowledge_content": "营业利润行业均值",
            "knowledge_sup": "营业利润行业均值",
            "knowledge_scope": "None",
            "search_method": "MDI",
            "data_source": "财报分析",
            "dep_name": "总行数管",
            "backup_field1": "万元",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    },
    {
        "content": "营业收入行业均值",
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": "CWFX_INDEX_METADATA",
            "doc_name": "财务分析指标元数据",
            "is_valid": "1",
            "label_1_name": "财务分析指标查询",
            "label_1_id": "cwfx_index",
            "label_2_name": "行业均值",
            "label_2_id": "HYJZ",
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": "gd0200102",
            "knowledge_content": "营业收入行业均值",
            "knowledge_sup": "营业收入行业均值",
            "knowledge_scope": "None",
            "search_method": "MDI",
            "data_source": "财报分析",
            "dep_name": "总行数管",
            "backup_field1": "万元",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    },
    {
        "content": "总资产",
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": "CWFX_INDEX_METADATA",
            "doc_name": "财务分析指标元数据",
            "is_valid": "1",
            "label_1_name": "财务分析指标查询",
            "label_1_id": "cwfx_index",
            "label_2_name": "资产类",
            "label_2_id": "ZCL",
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": "gd0200103",
            "knowledge_content": "总资产",
            "knowledge_sup": "总资产",
            "knowledge_scope": "None",
            "search_method": "MDI",
            "data_source": "财报分析",
            "dep_name": "总行数管",
            "backup_field1": "万元",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    },
    {
        "content": "净利润",
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": "CWFX_INDEX_METADATA",
            "doc_name": "财务分析指标元数据",
            "is_valid": "1",
            "label_1_name": "财务分析指标查询",
            "label_1_id": "cwfx_index",
            "label_2_name": "利润类",
            "label_2_id": "LRL",
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": "gd0200104",
            "knowledge_content": "净利润",
            "knowledge_sup": "净利润",
            "knowledge_scope": "None",
            "search_method": "MDI",
            "data_source": "财报分析",
            "dep_name": "总行数管",
            "backup_field1": "万元",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    },
    {
        "content": "营业收入行业均值（行内客户）",
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": "CWFXKQ_INDEX_METADATA",
            "doc_name": "财务分析客群指标元数据",
            "is_valid": "1",
            "label_1_name": "财务分析客群指标查询",
            "label_1_id": "cwfxkq_index",
            "label_2_name": "客群行业均值",
            "label_2_id": "KQHYJZ",
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": "gd0200218",
            "knowledge_content": "营业收入行业均值（行内客户）",
            "knowledge_sup": "营业收入行业均值",
            "knowledge_scope": "None",
            "search_method": "MDI",
            "data_source": "财报分析",
            "dep_name": "总行数管",
            "backup_field1": "元",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    },
    {
        "content": "存贷款规模",
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": "TJ_TY_INDEX_METADATA",
            "doc_name": "同业指标元数据",
            "is_valid": "1",
            "label_1_name": "同业指标查询",
            "label_1_id": "tj_ty_index",
            "label_2_name": "规模指标",
            "label_2_id": "GMZB",
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": "gd0300105",
            "knowledge_content": "存贷款规模",
            "knowledge_sup": "存贷款规模",
            "knowledge_scope": "None",
            "search_method": "MDI",
            "data_source": "同业数据",
            "dep_name": "总行金融市场部",
            "backup_field1": "亿元",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    },
    {
        "content": "营业收入",
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": "NCMA_INDEX_METADATA",
            "doc_name": "管会指标元数据",
            "is_valid": "1",
            "label_1_name": "内部经营指标查询",
            "label_1_id": "ncma_index",
            "label_2_name": "收入类",
            "label_2_id": "SRL",
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": "gd0400106",
            "knowledge_content": "营业收入",
            "knowledge_sup": "营业收入",
            "knowledge_scope": "None",
            "search_method": "ANJING",
            "data_source": "管会系统",
            "dep_name": "总行计财部",
            "backup_field1": "万元",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    },
    {
        "content": "资本充足率",
        "metadata": {
            "statis_dt": "20250711",
            "knowledge_type": "INDEX",
            "doc_id": "JG_INDEX_METADATA",
            "doc_name": "监管指标元数据",
            "is_valid": "1",
            "label_1_name": "监管指标查询",
            "label_1_id": "jg_index",
            "label_2_name": "资本类",
            "label_2_id": "ZBL",
            "label_3_name": "None",
            "label_3_id": "None",
            "label_4_name": "None",
            "label_4_id": "None",
            "knowledge_id": "gd0500107",
            "knowledge_content": "资本充足率",
            "knowledge_sup": "资本充足率",
            "knowledge_scope": "None",
            "search_method": "MDI",
            "data_source": "监管报表",
            "dep_name": "总行风险管理部",
            "backup_field1": "%",
            "backup_field2": "None",
            "backup_field3": "None",
            "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
            "backup_field5": "None"
        }
    }
]


def mock_vector_search(query_text, index_name, top_k=5):
    """
    Mock向量检索 - 使用简单的字符串匹配，未匹配到时动态生成cwfxkq_index数据
    
    参数:
        query_text: 查询文本
        index_name: 索引名称
        top_k: 召回数量
    
    返回:
        检索结果列表
    """
    logger.info(f"[Mock] 向量检索: {query_text}, index_name: {index_name}, top_k: {top_k}")
    
    results = []
    
    # 简单的字符串匹配模拟向量相似度
    for item in MOCK_INDEX_KNOWLEDGE:
        content = item["content"]
        
        # 计算简单的匹配分数
        if query_text in content or content in query_text:
            # 完全匹配或包含关系：高分
            score = 1.95
        else:
            # 计算共同字符比例
            common_chars = set(query_text) & set(content)
            if common_chars:
                score = 1.0 + len(common_chars) / max(len(query_text), len(content))
            else:
                score = 1.0
        
        results.append({
            "score": score,
            "content": content,
            "metadata": item["metadata"],
            "index_name": index_name
        })
    
    # 按分数排序
    results.sort(key=lambda x: x["score"], reverse=True)
    
    # 如果没有高质量匹配（最高分<1.5），动态生成cwfxkq_index数据
    if not results or results[0]["score"] < 1.5:
        logger.info(f"[Mock] 未找到高质量匹配，为指标 '{query_text}' 动态生成cwfxkq_index数据")
        mock_data = generate_mock_index_data(query_text, scene="cwfxkq_index")
        results.insert(0, {
            "score": 1.95,  # 给动态生成的数据高分
            "content": mock_data["content"],
            "metadata": mock_data["metadata"],
            "index_name": index_name
        })
    
    # 限制返回数量
    results = results[:top_k]
    
    logger.info(f"[Mock] 向量检索完成，索引 {index_name} 召回 {len(results)} 条结果")
    return results


def mock_rerank(query, candidates):
    """
    Mock Rerank精排 - 简单地根据字符串相似度重新打分
    
    参数:
        query: 查询文本
        candidates: 候选文档列表
    
    返回:
        重排序后的结果列表
    """
    if not candidates:
        return []
    
    logger.info(f"[Mock] Rerank精排: query={query}, candidates数量={len(candidates)}")
    
    # 模拟Rerank：根据精确匹配度给分
    for candidate in candidates:
        content = candidate.get("content", "")
        
        # 完全匹配
        if query == content:
            rerank_score = 0.98
        # 包含关系
        elif query in content:
            rerank_score = 0.90
        elif content in query:
            rerank_score = 0.85
        # 部分匹配
        else:
            common_chars = set(query) & set(content)
            rerank_score = 0.70 + 0.15 * len(common_chars) / max(len(query), len(content))
        
        candidate["rerank_score"] = rerank_score
    
    # 按rerank_score降序排序
    reranked_results = sorted(candidates, key=lambda x: x.get("rerank_score", 0), reverse=True)
    
    logger.info(f"[Mock] Rerank完成，返回 {len(reranked_results)} 条结果")
    return reranked_results


def map_kpi_to_index(kpi_name, emp_id, vector_store, embedding_service, 
                     rerank_service, index_config, rerank_num=5, retrieval_score=0.7):
    """
    将指标名称映射到标准指标ID（Mock实现）
    
    参数:
        kpi_name: 指标名称
        emp_id: 员工ID
        vector_store: 向量库配置（Mock中不使用）
        embedding_service: Embedding服务配置（Mock中不使用）
        rerank_service: Rerank服务配置（Mock中不使用）
        index_config: 索引配置列表，格式: [{"index_name": "index1", "top_k": 5}, ...]
        rerank_num: Rerank后取前N条
        retrieval_score: 召回相似度阈值
    
    返回:
        映射结果列表（最多返回rerank_num条）
    """
    try:
        logger.info(f"开始映射指标: {kpi_name}, 索引配置数量: {len(index_config)}")
        
        # 1. 对所有索引进行向量召回并合并结果
        all_search_results = []
        for idx_cfg in index_config:
            index_name = idx_cfg.get("index_name", "")
            top_k = idx_cfg.get("top_k", 5)
            
            if not index_name:
                logger.warning(f"跳过空索引名称配置")
                continue
            
            # Mock向量召回
            search_results = mock_vector_search(kpi_name, index_name, top_k)
            all_search_results.extend(search_results)
        
        logger.info(f"从 {len(index_config)} 个索引召回共 {len(all_search_results)} 条结果")
        
        # 2. 过滤低分结果
        # score范围是[1.0, 2.0]，需要转换为[0, 1]
        filtered_results = []
        for result in all_search_results:
            normalized_score = (result["score"] - 1.0) if result["score"] > 1.0 else 0
            if normalized_score >= retrieval_score:
                result["normalized_score"] = normalized_score
                filtered_results.append(result)
        
        logger.info(f"召回 {len(all_search_results)} 条，过滤后剩余 {len(filtered_results)} 条")
        
        if not filtered_results:
            logger.warning(f"指标 {kpi_name} 召回结果为空")
            return []
        
        # 3. Mock Rerank精排
        reranked_results = mock_rerank(kpi_name, filtered_results)
        
        # 限制返回数量为rerank_num
        reranked_results = reranked_results[:rerank_num]
        
        # 4. 构建映射结果
        mapped_results = []
        for result in reranked_results:
            metadata = result.get("metadata", {})
            
            mapped_item = {
                "kpi_name": result.get("content", ""),
                "kpi_id": metadata.get("knowledge_id", ""),
                "scene": metadata.get("label_1_id", ""),
                "scene_name": get_scene_name(metadata.get("label_1_id", "")),
                "score": result.get("rerank_score", result.get("normalized_score", 0)),
                "metadata": metadata
            }
            
            mapped_results.append(mapped_item)
        
        logger.info(f"指标 {kpi_name} 映射完成，返回 {len(mapped_results)} 条结果")
        return mapped_results
        
    except Exception as e:
        logger.exception(f"指标映射异常: {kpi_name}, {str(e)}")
        return []


def get_scene_name(scene_id):
    """
    获取场景名称
    
    参数:
        scene_id: 场景ID
    
    返回:
        场景名称
    """
    scene_mapping = {
        "cwfx_index": "上市公司标准值口径",
        "cwfxkq_index": "行内客户标准值口径",
        "tj_ty_index": "同业指标口径",
        "ncma_index": "内部经营指标口径",
        "jg_index": "监管指标口径"
    }
    
    return scene_mapping.get(scene_id, scene_id)

