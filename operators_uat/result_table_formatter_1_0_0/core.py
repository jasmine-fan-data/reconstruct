# -*- coding: utf-8 -*-

import pandas as pd
import json
from typing import List, Dict, Any
from log import logger


# 场景名称映射：scene标识 -> 中文描述
SCENE_NAME_MAPPING = {
    'ncma_index': '内部经营指标口径，来源于管理会计系统',
    'cwfx_index': '上市公司标准值口径，来源于财务分析组件',
    'cwfxkq_index': '行内客户标准值口径，来源于财务分析组件',
    'jg_index': '监管指标口径，来源于金融监管统计报送系统',
    'tj_ty_index': '同业指标口径，来源于金融监管统计报送系统'
}


# 各场景英文key到中文key的转换词典
# 格式: scene -> {英文key: 中文key}
KEY_MAPPING_BY_SCENE = {
    'cwfx_index': {
        'idx_name': '指标名',
        'kpi_name': '指标名',
        'COCAZ00010013BA1001M': '指标值',
        'idy_name': '行业名',
        'industry_name': '行业名',
        'cust_scale_name': '客群规模',
        'idx_dt': '数据日期',
        'statis_dt': '数据日期',
        'RANK': '排名',
        'rank': '排名',
        # 需要忽略的字段（不输出）
        '__ignore__': ['idx_cd', 'idy_cd']
    },
    'cwfxkq_index': {
        'index_name': '指标名',
        'kpi_name': '指标名',
        'COCAZ00010856BA1001D': '指标值',
        'indus_type_name': '行业名',
        'industry_name': '行业名',
        'cust_scale_name': '客群规模',
        'index_dt': '数据日期',
        'statis_dt': '数据日期',
        'RANK': '排名',
        'rank': '排名',
        # 需要忽略的字段（不输出）
        '__ignore__': ['index_id', 'indus_type']
    },
    'tj_ty_index': {
        'ORG': '机构名称',
        'org_name': '机构名称',
        'AREA': '区域名称',
        'area_name': '区域名称',
        'PROVINCE': '省份',
        'province_name': '省份',
        'BRANCH': '分行',
        'branch': '分行',
        'DATE_DT': '统计日期',
        'DATA_DT': '统计日期',
        'statis_dt': '统计日期',
        'RANK': '排名',
        'rank': '排名',
        'kpi_name': '指标名',
        'kpi_value': '指标值',
        'kpi_id': '指标名'
    },
    'jg_index': {
        'BRANCH': '分行',
        'branch': '分行',
        'DATE_DT': '统计日期',
        'DATA_DT': '统计日期',
        'statis_dt': '统计日期',
        'kpi_name': '指标名',
        'kpi_value': '指标值',
        'kpi_id': '指标名'
    },
    'ncma_index': {
        'kpi_name': '指标名',
        'kpi_value': '指标值',
        'subtract': '指标差值',
        'index_substract': '指标差值',
        'index_increase': '指标增幅',
        'increase': '指标增幅',
        'org_id': '机构号',
        'org_name': '机构名',
        'statis_dt': '数据日期',
        'org_lev_cd': '机构层级',
        'org_level': '机构层级',
        'area_name': '区域名',
        'area_id': '区域编号',
        'rank': '排名',
        'rate_increase': '增长率'
    }
}


# 通用字段映射（所有场景都适用）
COMMON_KEY_MAPPING = {
    'RANK': '排名',
    'rank': '排名',
    'DATE_DT': '统计日期',
    'DATA_DT': '统计日期',
    'kpi_id': '指标名',
    'kpi_value': '指标值'
}


def convert_keys_to_chinese(
    data_list: List[Dict[str, Any]],
    scene: str,
    index_dict: Dict[str, str] = None
) -> List[Dict[str, Any]]:
    """
    将数据列表中的英文key转换为中文key

    参数：
        data_list: 原始数据列表（英文key）
        scene: 场景标识
        index_dict: 指标字典，用于将指标ID转换为指标名称（可选）

    返回：
        list: 转换后的数据列表（中文key）
    """
    if not data_list:
        return []

    # 获取该场景的映射配置
    scene_mapping = KEY_MAPPING_BY_SCENE.get(scene, {})

    # 获取需要忽略的字段列表
    ignore_keys = scene_mapping.get('__ignore__', [])

    converted_list = []

    for item in data_list:
        new_item = {}
        for eng_key, value in item.items():
            # 跳过需要忽略的字段
            if eng_key in ignore_keys:
                continue

            # 处理日期字段截断（取前10位）
            if eng_key in ('DATE_DT', 'DATA_DT', 'statis_dt', 'idx_dt', 'index_dt'):
                if value and len(str(value)) > 10:
                    value = str(value)[:10]

            # 处理百分比格式转换（increase, rate_increase字段）
            if eng_key in ('increase', 'rate_increase') and value is not None:
                try:
                    num_value = float(value)
                    value = f"{num_value * 100:.2f}%"
                except (ValueError, TypeError):
                    pass

            # 处理金额乘以10000并格式化（jg_index场景的kpi_value）
            if scene == 'jg_index' and eng_key == 'kpi_value' and value is not None:
                try:
                    num_value = float(value)
                    value = f"{num_value * 10000:,.2f}"
                except (ValueError, TypeError):
                    pass

            # 处理空客群规模显示为"/"（cwfxkq_index场景）
            if scene == 'cwfxkq_index' and eng_key == 'cust_scale_name':
                if value is None or value == '':
                    value = "/"

            # 处理kpi_id字段（通过index_dict查找指标名称）
            if eng_key == 'kpi_id' and index_dict:
                value = index_dict.get(str(value), value)

            # 处理动态指标ID字段（tj_ty_index和jg_index场景）
            # 如果key是指标ID（在index_dict.values()中），转换为指标名称
            if index_dict and eng_key in index_dict.values():
                # 反向查找：通过指标ID找到指标名称
                for idx_name, idx_id in index_dict.items():
                    if idx_id == eng_key:
                        new_item['指标名'] = value
                        break
                continue

            # 根据场景映射转换key
            if eng_key in scene_mapping:
                chi_key = scene_mapping[eng_key]
                new_item[chi_key] = value
            else:
                # 未在场景映射中定义的key，保持原样
                new_item[eng_key] = value

        converted_list.append(new_item)

    return converted_list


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
        # 如果 data_list 是字符串，先解析为列表
        if isinstance(data_list, str):
            data_list = json.loads(data_list)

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


def convert_to_html(data_list: List[Dict[str, Any]]) -> str:
    """
    将数据列表转换为HTML表格

    参数：
        data_list: 数据列表，每个元素是一个字典

    返回：
        str: HTML格式的表格字符串
    """
    if not data_list:
        return ""

    try:
        # 如果 data_list 是字符串，先解析为列表
        if isinstance(data_list, str):
            data_list = json.loads(data_list)

        # 转换为DataFrame
        df = pd.DataFrame(data_list)

        # 获取列名
        columns = df.columns.tolist()

        # 构建HTML表格
        html_parts = ['<table border="1" cellpadding="5" cellspacing="0">']

        # 构建表头
        html_parts.append('  <thead>')
        html_parts.append('    <tr>')
        for col in columns:
            html_parts.append(f'      <th>{col}</th>')
        html_parts.append('    </tr>')
        html_parts.append('  </thead>')

        # 构建数据行
        html_parts.append('  <tbody>')
        for _, row in df.iterrows():
            html_parts.append('    <tr>')
            for val in row:
                cell_value = str(val) if val is not None else ""
                html_parts.append(f'      <td>{cell_value}</td>')
            html_parts.append('    </tr>')
        html_parts.append('  </tbody>')

        html_parts.append('</table>')

        return "\n".join(html_parts)

    except Exception as e:
        logger.error(f"转换HTML表格失败: {e}")
        return ""


def convert_to_raw_text(data_list: List[Dict[str, Any]], scene_name: str) -> str:
    """
    将数据列表转换为原始文本格式（DataFrame的to_string输出）

    参数：
        data_list: 数据列表，每个元素是一个字典
        scene_name: 场景名称

    返回：
        str: DataFrame的字符串表示，带场景名称标题
    """
    if not data_list:
        return ""

    try:
        # 如果 data_list 是字符串，先解析为列表
        if isinstance(data_list, str):
            data_list = json.loads(data_list)

        # 转换为DataFrame
        df = pd.DataFrame(data_list)

        # 使用to_string生成文本格式
        df_text = df.to_string(index=False)

        # 组合场景名称和数据
        raw_text = f"**{scene_name}**\n\n{df_text}"

        return raw_text

    except Exception as e:
        logger.error(f"转换原始文本失败: {e}")
        return ""


def format_scene_table(
    scene: str,
    data: List[Dict[str, Any]],
    output_format: str = "markdown"
) -> Dict[str, Any]:
    """
    格式化单个场景的查询结果为表格

    参数：
        scene: 场景标识
        data: 数据列表或JSON字符串
        output_format: 输出格式，支持 "markdown" 或 "html"

    返回：
        dict: 格式化后的结果，包含 scene, scene_name, content, raw_text
    """
    # 获取场景中文名称
    scene_name = SCENE_NAME_MAPPING.get(scene, f"未知场景({scene})")

    # 解析数据
    try:
        if isinstance(data, str):
            data_list = json.loads(data)
        else:
            data_list = data
    except Exception as e:
        logger.error(f"场景 [{scene}] 的数据解析失败: {e}")
        return None

    if not data_list:
        logger.warning(f"场景 [{scene}] 的数据为空")
        return None

    # 将英文key转换为中文key
    data_list = convert_keys_to_chinese(data_list, scene)

    # 根据输出格式转换数据
    if output_format == "html":
        table_content = convert_to_html(data_list)
    else:
        table_content = convert_to_markdown(data_list)

    # 生成原始文本格式
    raw_text = convert_to_raw_text(data_list, scene_name)

    if not table_content:
        logger.warning(f"场景 [{scene}] 的数据转换为表格失败")
        return None

    logger.info(f"场景 [{scene}] 格式化成功，数据行数: {len(data_list)}")

    return {
        "scene": scene,
        "scene_name": scene_name,
        "content": table_content,
        "raw_text": raw_text  # 用于内部传递，不包含在最终tables输出中
    }


def generate_tables(
    query_result: List[Dict[str, Any]],
    output_format: str = "markdown"
) -> Dict[str, Any]:
    """
    根据查询结果生成表格

    参数：
        query_result: 指标查询结果列表
        output_format: 输出格式，支持 "markdown" 或 "html"

    返回：
        dict: 包含 formatted_output 和 raw_output 的结果
    """
    tables = []
    raw_parts = []

    logger.info(f"开始生成表格，共 {len(query_result)} 个场景，输出格式: {output_format}")

    for idx, item in enumerate(query_result):
        scene = item.get("scene", "")
        data = item.get("data", [])

        # 数据验证
        if not scene:
            logger.warning(f"第 {idx + 1} 项数据缺少 scene 字段，跳过")
            continue

        if not data:
            logger.warning(f"场景 [{scene}] 的 data 为空，跳过")
            continue

        # 格式化单个场景的表格
        table_result = format_scene_table(scene, data, output_format)

        if table_result:
            # 添加到tables列表（不包含raw_text）
            tables.append({
                "scene": table_result["scene"],
                "scene_name": table_result["scene_name"],
                "content": table_result["content"]
            })
            # 收集raw_text用于拼接
            if table_result.get("raw_text"):
                raw_parts.append(table_result["raw_text"])

    # 拼接所有场景的原始文本
    raw_output = "\n\n".join(raw_parts)

    logger.info(f"表格生成完成，共 {len(tables)} 个有效场景")

    return {
        "formatted_output": {
            "tables": tables,
            "format": output_format
        },
        "raw_output": raw_output
    }
