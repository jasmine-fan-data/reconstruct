# -*- coding: utf-8 -*-

import pandas as pd
from typing import List, Dict, Any
from .log import logger


# 场景名称映射：scene标识 -> 中文描述
SCENE_NAME_MAPPING = {
    'ncma_index': '内部经营指标口径，来源于管理会计系统',
    'cwfx_index': '上市公司标准值口径，来源于财务分析组件',
    'cwfxkq_index': '行内客户标准值口径，来源于财务分析组件',
    'jg_index': '监管指标口径，来源于金融监管统计报送系统',
    'tj_ty_index': '同业指标口径，来源于金融监管统计报送系统'
}


def convert_to_markdown(data_list: List[Dict[str, Any]]) -> str:
    """
    将数据列表转换为Markdown表格
    
    参数：
        data_list: 数据列表，每个元素是一个字典
    
    返回：
        str: Markdown格式的表格字符串
    """
    if not data_list:
        return ""
    
    try:
        # 转换为DataFrame
        df = pd.DataFrame(data_list)
        
        # 手动生成Markdown表格（不依赖tabulate）
        # 获取列名
        columns = df.columns.tolist()
        
        # 构建表头行
        header = "| " + " | ".join(str(col) for col in columns) + " |"
        
        # 构建分隔行
        separator = "| " + " | ".join("---" for _ in columns) + " |"
        
        # 构建数据行
        rows = []
        for _, row in df.iterrows():
            row_str = "| " + " | ".join(str(val) if val is not None else "" for val in row) + " |"
            rows.append(row_str)
        
        # 组合成完整的Markdown表格
        markdown_table = "\n".join([header, separator] + rows)
        
        return markdown_table
    
    except Exception as e:
        logger.error(f"转换Markdown表格失败: {e}")
        return ""


def format_scene_result(scene: str, data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    格式化单个场景的查询结果
    
    参数：
        scene: 场景标识
        data: 数据列表
    
    返回：
        dict: 格式化后的结果，包含 content_no, content, score
    """
    # 获取场景中文名称
    scene_name = SCENE_NAME_MAPPING.get(scene, f"未知场景({scene})")
    
    # 转换数据为Markdown表格
    markdown_table = convert_to_markdown(data)
    
    if not markdown_table:
        logger.warning(f"场景 [{scene}] 的数据转换为Markdown失败")
        return None
    
    # 组合内容：场景名称（加粗）+ 换行 + Markdown表格
    content = f"**{scene_name}**\n\n{markdown_table}"
    
    logger.info(f"场景 [{scene}] 格式化成功，数据行数: {len(data)}")
    
    return {
        "content_no": scene,
        "content": content,
        "score": 1.0  # 精确查询结果，默认评分为1.0
    }


def format_all_results(query_result: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    格式化所有场景的查询结果
    
    参数：
        query_result: index_query_caller的输出结果列表，每个元素包含：
            - request_type: 接口类型（mdi/ggxx）
            - scene: 场景标识
            - data: 数据列表
    
    返回：
        list: 格式化后的结果列表，可直接作为answer_aggregator的candidate_docs
    """
    formatted_results = []
    
    logger.info(f"开始格式化查询结果，共 {len(query_result)} 个场景")
    
    for idx, item in enumerate(query_result):
        scene = item.get("scene", "")
        data = item.get("data", [])
        request_type = item.get("request_type", "")
        
        # 数据验证
        if not scene:
            logger.warning(f"第 {idx+1} 项数据缺少 scene 字段，跳过")
            continue
        
        if not data or not isinstance(data, list) or len(data) == 0:
            logger.warning(f"场景 [{scene}] 的 data 为空，跳过")
            continue
        
        logger.debug(f"处理场景 [{scene}]，接口类型: {request_type}，数据行数: {len(data)}")
        
        # 格式化单个场景结果
        formatted_item = format_scene_result(scene, data)
        
        if formatted_item:
            formatted_results.append(formatted_item)
    
    logger.info(f"格式化完成，有效场景数: {len(formatted_results)}")
    
    return formatted_results
