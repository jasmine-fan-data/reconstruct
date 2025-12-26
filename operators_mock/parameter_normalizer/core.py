# -*- coding: utf-8 -*-

import json
from typing import List, Dict, Any, Tuple
from .log import logger
from .normalizers import (
    normalize_date,
    map_kpi_to_id,
    map_industry_to_id,
    map_org_to_id,
    map_customer_group_to_id,
    map_bank_to_id
)


def normalize_parameters(function_params: List[Dict[str, Any]], 
                        scene: str,
                        emp_id: str,
                        kpi_name_to_id_map: Dict[str, Dict] = None,
                        vector_store: Dict = None,
                        index_config: List[Dict] = None,
                        embedding_service: Dict = None) -> List[Dict[str, Any]]:
    """
    参数标准化处理
    
    参数：
        function_params: 函数参数列表
        scene: 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）
        emp_id: 员工ID
        kpi_name_to_id_map: 指标名称到ID的映射字典（优先使用，避免重复检索）
        vector_store: 向量检索库连接信息（本Mock实现中不使用）
        index_config: 向量库索引配置（本Mock实现中不使用）
        embedding_service: Embedding服务连接信息（本Mock实现中不使用）
    
    返回：
        标准化后的参数列表
    """
    normalized_params = []
    
    for param in function_params:
        function_name = param.get("function", "")
        arguments = param.get("arguments", {})
        
        logger.info(f"开始标准化参数: function={function_name}, scene={scene}")
        
        # 创建标准化后的参数副本
        normalized_args = arguments.copy()
        
        # 1. 日期标准化
        if "statis_dt" in arguments:
            statis_dt = arguments.get("statis_dt", "")
            normalized_args["statis_dt"] = normalize_date(statis_dt)
        
        # 2. 指标ID映射（优先使用传入的映射字典）
        if "kpi_name" in arguments:
            kpi_name_str = arguments.get("kpi_name", "")
            if kpi_name_str:
                kpi_names = [k.strip() for k in kpi_name_str.split(',') if k.strip()]
                kpi_ids, kpi_name_list, meter_types = map_kpi_to_id(
                    kpi_names, 
                    kpi_name_to_id_map=kpi_name_to_id_map
                )
                
                # 添加指标ID字段
                normalized_args["kpi_id"] = ",".join(kpi_ids)
                normalized_args["kpi_name"] = ",".join(kpi_name_list)
                normalized_args["meter_type"] = ",".join(meter_types)
                
                # 如果没有指定meter，使用第一个指标的单位
                if not arguments.get("meter") and meter_types:
                    normalized_args["meter"] = meter_types[0]
        
        # 3. 场景特定的ID映射
        if scene == "cwfx":
            # 财务分析场景：行业ID映射
            if "hy_name" in arguments:
                hy_name_str = arguments.get("hy_name", "")
                if hy_name_str:
                    hy_names = [h.strip() for h in hy_name_str.split(',') if h.strip()]
                    hy_ids, hy_name_list = map_industry_to_id(hy_names)
                    normalized_args["hy_id"] = ",".join(hy_ids)
                    normalized_args["hy_name"] = ",".join(hy_name_list)
        
        elif scene == "cwfxkq":
            # 财务客群场景：客群ID映射和行业ID映射
            if "cust_scale_name" in arguments:
                cust_scale_name_str = arguments.get("cust_scale_name", "")
                if cust_scale_name_str:
                    cust_scale_names = [k.strip() for k in cust_scale_name_str.split(',') if k.strip()]
                    cust_scale_ids, cust_scale_name_list = map_customer_group_to_id(cust_scale_names)
                    normalized_args["cust_scale_id"] = ",".join(cust_scale_ids)
                    normalized_args["cust_scale_name"] = ",".join(cust_scale_name_list)
            
            if "hy_name" in arguments:
                hy_name_str = arguments.get("hy_name", "")
                if hy_name_str:
                    hy_names = [h.strip() for h in hy_name_str.split(',') if h.strip()]
                    hy_ids, hy_name_list = map_industry_to_id(hy_names)
                    normalized_args["hy_id"] = ",".join(hy_ids)
                    normalized_args["hy_name"] = ",".join(hy_name_list)
        
        elif scene == "tj_ty":
            # 同业场景：银行ID映射
            if "bank_name" in arguments:
                bank_name_str = arguments.get("bank_name", "")
                if bank_name_str:
                    bank_names = [b.strip() for b in bank_name_str.split(',') if b.strip()]
                    bank_ids, bank_name_list = map_bank_to_id(bank_names)
                    normalized_args["bank_id"] = ",".join(bank_ids)
                    normalized_args["bank_name"] = ",".join(bank_name_list)
            
            if "branch_name" in arguments:
                branch_name_str = arguments.get("branch_name", "")
                if branch_name_str:
                    branch_names = [b.strip() for b in branch_name_str.split(',') if b.strip()]
                    branch_ids, branch_name_list = map_org_to_id(branch_names)
                    normalized_args["branch_id"] = ",".join(branch_ids)
                    normalized_args["branch_name"] = ",".join(branch_name_list)
        
        elif scene == "ncma":
            # 管会场景：机构ID映射
            if "branch_name" in arguments:
                branch_name_str = arguments.get("branch_name", "")
                if branch_name_str:
                    branch_names = [b.strip() for b in branch_name_str.split(',') if b.strip()]
                    branch_ids, branch_name_list = map_org_to_id(branch_names)
                    normalized_args["branch_id"] = ",".join(branch_ids)
                    normalized_args["branch_name"] = ",".join(branch_name_list)
            
            if "department" in arguments:
                dept_name_str = arguments.get("department", "")
                if dept_name_str:
                    dept_names = [d.strip() for d in dept_name_str.split(',') if d.strip()]
                    dept_ids, dept_name_list = map_org_to_id(dept_names)
                    normalized_args["department_id"] = ",".join(dept_ids)
                    normalized_args["department"] = ",".join(dept_name_list)
        
        elif scene == "jg":
            # 监管场景：暂无特殊映射需求
            pass
        
        # 4. 构建标准化后的参数
        normalized_param = {
            "function": function_name,
            "arguments": normalized_args
        }
        
        normalized_params.append(normalized_param)
        
        logger.info(f"参数标准化完成: {function_name}")
    
    return normalized_params


def normalize_parameters_with_entities(function_params: List[Dict[str, Any]], 
                                       scene: str,
                                       emp_id: str,
                                       kpi_name_to_id_map: Dict[str, Dict] = None,
                                       entities: Dict[str, Dict[str, str]] = None,
                                       vector_store: Dict = None,
                                       index_config: List[Dict] = None,
                                       embedding_service: Dict = None) -> List[Dict[str, Any]]:
    """
    参数标准化处理，同时收集实体映射关系
    
    参数：
        function_params: 函数参数列表
        scene: 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）
        emp_id: 员工ID
        kpi_name_to_id_map: 指标名称到ID的映射字典
        entities: 实体收集器（按类型分类的ID-名称映射）
        vector_store: 向量检索库连接信息
        index_config: 向量库索引配置
        embedding_service: Embedding服务连接信息
    
    返回：
        标准化后的参数列表
    """
    # 初始化 entities 收集器（如果未传入）
    if entities is None:
        entities = {}
    
    # 确保各类别的字典存在
    for entity_type in ["kpi", "industry", "organization", "customer_group", "bank", "department"]:
        if entity_type not in entities:
            entities[entity_type] = {}
    
    normalized_params = []
    
    for param in function_params:
        function_name = param.get("function", "")
        arguments = param.get("arguments", {})
        
        logger.info(f"开始标准化参数（带实体收集）: function={function_name}, scene={scene}")
        
        # 创建标准化后的参数副本
        normalized_args = arguments.copy()
        
        # 1. 日期标准化
        if "statis_dt" in arguments:
            statis_dt = arguments.get("statis_dt", "")
            normalized_args["statis_dt"] = normalize_date(statis_dt)
        
        # 2. 指标ID映射（同时收集实体映射）
        if "kpi_name" in arguments:
            kpi_name_str = arguments.get("kpi_name", "")
            if kpi_name_str:
                kpi_names = [k.strip() for k in kpi_name_str.split(',') if k.strip()]
                kpi_ids, kpi_name_list, meter_types = map_kpi_to_id(
                    kpi_names, 
                    kpi_name_to_id_map=kpi_name_to_id_map
                )
                
                # 添加指标ID字段
                normalized_args["kpi_id"] = ",".join(kpi_ids)
                normalized_args["kpi_name"] = ",".join(kpi_name_list)
                normalized_args["meter_type"] = ",".join(meter_types)
                
                # 收集指标实体映射
                for kpi_id, kpi_name in zip(kpi_ids, kpi_name_list):
                    if kpi_id and kpi_name:
                        entities["kpi"][kpi_id] = kpi_name
                
                # 如果没有指定meter，使用第一个指标的单位
                if not arguments.get("meter") and meter_types:
                    normalized_args["meter"] = meter_types[0]
        
        # 3. 场景特定的ID映射（同时收集实体映射）
        if scene == "cwfx":
            # 财务分析场景：行业ID映射
            if "hy_name" in arguments:
                hy_name_str = arguments.get("hy_name", "")
                if hy_name_str:
                    hy_names = [h.strip() for h in hy_name_str.split(',') if h.strip()]
                    hy_ids, hy_name_list = map_industry_to_id(hy_names)
                    normalized_args["hy_id"] = ",".join(hy_ids)
                    normalized_args["hy_name"] = ",".join(hy_name_list)
                    
                    # 收集行业实体映射
                    for hy_id, hy_name in zip(hy_ids, hy_name_list):
                        if hy_id and hy_name:
                            entities["industry"][hy_id] = hy_name
        
        elif scene == "cwfxkq":
            # 财务客群场景：客群ID映射和行业ID映射
            if "cust_scale_name" in arguments:
                cust_scale_name_str = arguments.get("cust_scale_name", "")
                if cust_scale_name_str:
                    cust_scale_names = [k.strip() for k in cust_scale_name_str.split(',') if k.strip()]
                    cust_scale_ids, cust_scale_name_list = map_customer_group_to_id(cust_scale_names)
                    normalized_args["cust_scale_id"] = ",".join(cust_scale_ids)
                    normalized_args["cust_scale_name"] = ",".join(cust_scale_name_list)
                    
                    # 收集客群实体映射
                    for cust_scale_id, cust_scale_name in zip(cust_scale_ids, cust_scale_name_list):
                        if cust_scale_id and cust_scale_name:
                            entities["customer_group"][cust_scale_id] = cust_scale_name
            
            if "hy_name" in arguments:
                hy_name_str = arguments.get("hy_name", "")
                if hy_name_str:
                    hy_names = [h.strip() for h in hy_name_str.split(',') if h.strip()]
                    hy_ids, hy_name_list = map_industry_to_id(hy_names)
                    normalized_args["hy_id"] = ",".join(hy_ids)
                    normalized_args["hy_name"] = ",".join(hy_name_list)
                    
                    # 收集行业实体映射
                    for hy_id, hy_name in zip(hy_ids, hy_name_list):
                        if hy_id and hy_name:
                            entities["industry"][hy_id] = hy_name
        
        elif scene == "tj_ty":
            # 同业场景：银行ID映射
            if "bank_name" in arguments:
                bank_name_str = arguments.get("bank_name", "")
                if bank_name_str:
                    bank_names = [b.strip() for b in bank_name_str.split(',') if b.strip()]
                    bank_ids, bank_name_list = map_bank_to_id(bank_names)
                    normalized_args["bank_id"] = ",".join(bank_ids)
                    normalized_args["bank_name"] = ",".join(bank_name_list)
                    
                    # 收集银行实体映射
                    for bank_id, bank_name in zip(bank_ids, bank_name_list):
                        if bank_id and bank_name:
                            entities["bank"][bank_id] = bank_name
            
            if "branch_name" in arguments:
                branch_name_str = arguments.get("branch_name", "")
                if branch_name_str:
                    branch_names = [b.strip() for b in branch_name_str.split(',') if b.strip()]
                    branch_ids, branch_name_list = map_org_to_id(branch_names)
                    normalized_args["branch_id"] = ",".join(branch_ids)
                    normalized_args["branch_name"] = ",".join(branch_name_list)
                    
                    # 收集机构实体映射
                    for branch_id, branch_name in zip(branch_ids, branch_name_list):
                        if branch_id and branch_name:
                            entities["organization"][branch_id] = branch_name
        
        elif scene == "ncma":
            # 管会场景：机构ID映射
            if "branch_name" in arguments:
                branch_name_str = arguments.get("branch_name", "")
                if branch_name_str:
                    branch_names = [b.strip() for b in branch_name_str.split(',') if b.strip()]
                    branch_ids, branch_name_list = map_org_to_id(branch_names)
                    normalized_args["branch_id"] = ",".join(branch_ids)
                    normalized_args["branch_name"] = ",".join(branch_name_list)
                    
                    # 收集机构实体映射
                    for branch_id, branch_name in zip(branch_ids, branch_name_list):
                        if branch_id and branch_name:
                            entities["organization"][branch_id] = branch_name
            
            if "department" in arguments:
                dept_name_str = arguments.get("department", "")
                if dept_name_str:
                    dept_names = [d.strip() for d in dept_name_str.split(',') if d.strip()]
                    dept_ids, dept_name_list = map_org_to_id(dept_names)
                    normalized_args["department_id"] = ",".join(dept_ids)
                    normalized_args["department"] = ",".join(dept_name_list)
                    
                    # 收集部门实体映射
                    for dept_id, dept_name in zip(dept_ids, dept_name_list):
                        if dept_id and dept_name:
                            entities["department"][dept_id] = dept_name
        
        elif scene == "jg":
            # 监管场景：暂无特殊映射需求
            pass
        
        # 4. 构建标准化后的参数
        normalized_param = {
            "function": function_name,
            "arguments": normalized_args
        }
        
        normalized_params.append(normalized_param)
        
        logger.info(f"参数标准化完成（已收集实体）: {function_name}")
    
    return normalized_params


def build_api_request(normalized_param: Dict[str, Any], scene: str) -> Dict[str, Any]:
    """
    构建单个API请求参数
    
    参数：
        normalized_param: 标准化后的参数
        scene: 场景标识
    
    返回：
        API请求对象（包含function, request_type, api_params, scene）
    """
    arguments = normalized_param.get("arguments", {})
    function_name = normalized_param.get("function", "")
    
    # 根据场景选择接口类型
    if scene == "ncma":
        # 构建安鲸接口参数
        return {
            "function": function_name,
            "request_type": "ggxx",
            "api_params": _build_ggxx_params(arguments),
            "scene": scene
        }
    else:
        # 构建MDI接口参数
        return {
            "function": function_name,
            "request_type": "mdi",
            "api_params": _build_mdi_params(arguments, scene),
            "scene": scene
        }


def _build_mdi_params(arguments: Dict[str, Any], scene: str) -> Dict[str, Any]:
    """
    构建MDI接口参数
    
    参数：
        arguments: 函数参数
        scene: 场景标识
    
    返回：
        MDI接口参数字典
    """
    logger.debug(f"构建MDI参数，场景: {scene}")
    
    # 提取指标ID，用于确定mdiId（去掉后缀）
    kpi_id = arguments.get("kpi_id", "")
    if "_" in kpi_id:
        # 如果包含下划线，提取基础ID（去掉最后一段）
        mdi_id = "_".join(kpi_id.split("_")[:-1])
    else:
        mdi_id = kpi_id
    
    # 构建selectWD（查询维度）- 根据场景定制
    select_wd = _get_select_wd_by_scene(scene)
    
    # 构建selectDL（数据来源）
    select_dl = "000"
    
    # 构建whereParam（查询条件）- 使用JSON格式
    where_conditions = {}
    
    # 指标ID条件
    if arguments.get("kpi_id"):
        where_conditions["idx_cd"] = [arguments.get("kpi_id")]
    
    # 日期条件
    if arguments.get("statis_dt"):
        formatted_date = _format_date(arguments.get("statis_dt"))
        where_conditions["idx_dt"] = [formatted_date]
    
    # 根据场景添加特定维度条件
    if scene == "cwfx":
        # 财务分析场景
        if arguments.get("hy_id"):
            where_conditions["idy_cd"] = [arguments.get("hy_id")]
        if arguments.get("cust_scale_id"):
            where_conditions["cust_scale_name"] = [arguments.get("cust_scale_name", "")]
    elif scene == "cwfxkq":
        # 财务客群场景
        if arguments.get("kq_id"):
            where_conditions["kq_cd"] = [arguments.get("kq_id")]
    elif scene == "tj_ty":
        # 同业场景
        if arguments.get("bank_id"):
            bank_ids = arguments.get("bank_id").split(",") if "," in arguments.get("bank_id", "") else [arguments.get("bank_id")]
            where_conditions["bank_cd"] = [b.strip() for b in bank_ids]
    elif scene == "jg":
        # 监管场景
        if arguments.get("report_type"):
            where_conditions["report_type"] = [arguments.get("report_type")]
    
    # 转换为JSON字符串
    where_param = json.dumps(where_conditions, ensure_ascii=False)
    
    # 构建orderBy（排序）
    order_by = arguments.get("orderBy", "")
    
    # 构建limit（数量限制）
    limit = arguments.get("limit", "")
    
    return {
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": select_dl,
        "whereParam": where_param,
        "orderBy": order_by,
        "limit": limit
    }


def _build_ggxx_params(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    构建安鲸（公共信息）接口参数
    
    参数：
        arguments: 函数参数
    
    返回：
        安鲸接口参数字典
    """
    logger.debug("构建安鲸接口参数")
    
    # 指标ID
    index_id = arguments.get("kpi_id", "")
    
    # 查询字段
    select_fields = "idx_name,idx_cd,branch_name,branch_cd,idx_dt"
    
    # 查询条件
    query_conditions = {}
    
    if arguments.get("kpi_id"):
        query_conditions["idx_cd"] = arguments.get("kpi_id")
    
    if arguments.get("statis_dt"):
        formatted_date = _format_date(arguments.get("statis_dt"))
        query_conditions["idx_dt"] = formatted_date
    
    if arguments.get("branch_id"):
        query_conditions["branch_cd"] = arguments.get("branch_id")
    
    # 排序条件
    order_by = arguments.get("orderBy", "")
    
    # 数量限制
    limit = int(arguments.get("limit", 100)) if arguments.get("limit") else 100
    
    return {
        "indexId": index_id,
        "selectFields": select_fields,
        "queryConditions": query_conditions,
        "orderBy": order_by,
        "limit": limit
    }


def _get_select_wd_by_scene(scene: str) -> str:
    """
    根据场景获取查询维度字段
    
    参数：
        scene: 场景标识
    
    返回：
        维度字段，逗号分隔
    """
    scene_select_wd = {
        "cwfx": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
        "cwfxkq": "idx_name,idx_cd,kq_name,kq_cd,idx_dt",
        "tj_ty": "idx_name,idx_cd,bank_name,bank_cd,idx_dt",
        "ncma": "idx_name,idx_cd,branch_name,branch_cd,idx_dt",
        "jg": "idx_name,idx_cd,report_type,idx_dt"
    }
    
    return scene_select_wd.get(scene, "idx_name,idx_cd,idx_dt")


def _format_date(date_str: str) -> str:
    """
    格式化日期：YYYYMMDD -> YYYY-MM-DD
    
    参数：
        date_str: 日期字符串
    
    返回：
        格式化后的日期
    """
    if not date_str:
        return ""
    
    # 去除空格
    date_str = date_str.strip()
    
    # 如果已经是 YYYY-MM-DD 格式，直接返回
    if "-" in date_str:
        return date_str
    
    # 如果是 YYYYMMDD 格式，转换为 YYYY-MM-DD
    if len(date_str) == 8 and date_str.isdigit():
        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
    
    return date_str

