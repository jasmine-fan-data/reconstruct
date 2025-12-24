# -*- coding: utf-8 -*-

from datetime import datetime, timedelta
from typing import List, Tuple, Dict
from .log import logger


def normalize_date(date_string: str) -> str:
    """
    日期标准化，剔除非法日期，修正错误日期
    
    处理规则：
    1. 分割逗号分隔的日期列表
    2. 验证每个日期的合法性（年月日范围）
    3. 修正超出范围的日期（如2月30日 -> 2月28/29日）
    4. 如果所有日期都非法，使用上月末日期
    
    参数：
        date_string: 格式为'YYYYMMDD'的日期字符串，多个日期用逗号分隔
    
    返回：
        标准化后的日期字符串
    
    示例：
        输入：'20231231,20230931,20231301'
        输出：'20231231,20230930'（修正9月31日为9月30日，剔除13月）
    """
    if not date_string or not date_string.strip():
        # 如果为空，返回上月末
        last_month_end = (datetime.now().replace(day=1) - timedelta(days=1)).strftime("%Y%m%d")
        logger.warning(f"日期为空，使用上月末日期: {last_month_end}")
        return last_month_end
    
    date_list = [d.strip() for d in date_string.split(',') if d.strip()]
    valid_dates = []
    
    for date_str in date_list:
        try:
            # 验证日期格式
            if len(date_str) != 8 or not date_str.isdigit():
                logger.warning(f"日期格式错误: {date_str}，跳过")
                continue
            
            year = int(date_str[:4])
            month = int(date_str[4:6])
            day = int(date_str[6:8])
            
            # 验证年份范围 (1900-2100)
            if year < 1900 or year > 2100:
                logger.warning(f"年份超出范围: {year}，跳过")
                continue
            
            # 验证月份范围 (1-12)
            if month < 1 or month > 12:
                logger.warning(f"月份超出范围: {month}，跳过")
                continue
            
            # 修正日期
            try:
                # 尝试创建日期对象
                valid_date = datetime(year, month, day)
                valid_dates.append(valid_date.strftime("%Y%m%d"))
            except ValueError:
                # 如果日期无效（如2月30日），修正为当月最后一天
                if month == 2:
                    # 判断闰年
                    is_leap = (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)
                    corrected_day = 29 if is_leap else 28
                elif month in [4, 6, 9, 11]:
                    corrected_day = 30
                else:
                    corrected_day = 31
                
                valid_date = datetime(year, month, corrected_day)
                corrected_date_str = valid_date.strftime("%Y%m%d")
                logger.info(f"日期修正: {date_str} -> {corrected_date_str}")
                valid_dates.append(corrected_date_str)
        
        except Exception as e:
            logger.warning(f"日期处理异常: {date_str}, 错误: {e}")
            continue
    
    # 如果所有日期都无效，使用上月末
    if not valid_dates:
        last_month_end = (datetime.now().replace(day=1) - timedelta(days=1)).strftime("%Y%m%d")
        logger.warning(f"所有日期都无效，使用上月末日期: {last_month_end}")
        return last_month_end
    
    result = ",".join(valid_dates)
    logger.info(f"日期标准化: {date_string} -> {result}")
    return result


def convert_unit(value: str, target_unit: str, original_unit: str) -> float:
    """
    单位转换
    
    支持的单位：元、万元、亿元
    
    参数：
        value: 数值字符串
        target_unit: 目标单位
        original_unit: 原始单位
    
    返回：
        转换后的数值
    
    示例：
        convert_unit("1000000", "万元", "元") -> 100.0
        convert_unit("10000", "亿元", "万元") -> 1.0
    """
    try:
        num_value = float(value)
    except (ValueError, TypeError):
        logger.warning(f"无法转换数值: {value}")
        return 0.0
    
    # 单位转换率（相对于元）
    unit_rates = {
        "元": 1,
        "万元": 10000,
        "亿元": 100000000
    }
    
    # 获取原始单位和目标单位的转换率
    original_rate = unit_rates.get(original_unit, 1)
    target_rate = unit_rates.get(target_unit, 1)
    
    # 转换：先转换为元，再转换为目标单位
    result = (num_value * original_rate) / target_rate
    
    return result


def format_currency(value: str, target_unit: str, original_unit: str) -> str:
    """
    单位转换并格式化
    
    参数：
        value: 数值字符串
        target_unit: 目标单位
        original_unit: 原始单位
    
    返回：
        格式化后的数值字符串（保留2位小数）
    
    示例：
        format_currency("1234567.89", "万元", "元") -> "123.46"
        format_currency("9876543.21", "万元", "元") -> "987.65"
    """
    converted_value = convert_unit(value, target_unit, original_unit)
    return f"{converted_value:.2f}"


# Mock数据：指标ID映射字典
MOCK_KPI_MAPPING = {
    "营业利润": {
        "kpi_id": "COCAZ00010013BA1001M_001",
        "kpi_name": "营业利润行业均值",
        "meter_type": "万元"
    },
    "营业利润行业均值": {
        "kpi_id": "COCAZ00010013BA1001M_001",
        "kpi_name": "营业利润行业均值",
        "meter_type": "万元"
    },
    "营业收入": {
        "kpi_id": "COCAZ00010013BA1001M_002",
        "kpi_name": "营业收入行业均值",
        "meter_type": "万元"
    },
    "营业收入行业均值": {
        "kpi_id": "COCAZ00010013BA1001M_002",
        "kpi_name": "营业收入行业均值",
        "meter_type": "万元"
    },
    "资产收益率": {
        "kpi_id": "CWFXKQ_INDEX_001",
        "kpi_name": "资产收益率",
        "meter_type": "%"
    },
    "存贷款规模": {
        "kpi_id": "TJ_TY_INDEX_001",
        "kpi_name": "存贷款规模",
        "meter_type": "亿元"
    },
    "营业收入内部": {
        "kpi_id": "NCMA_INDEX_001",
        "kpi_name": "营业收入",
        "meter_type": "万元"
    },
    "资本充足率": {
        "kpi_id": "JG_INDEX_001",
        "kpi_name": "资本充足率",
        "meter_type": "%"
    }
}


# Mock数据：行业ID映射字典
MOCK_INDUSTRY_MAPPING = {
    "零售业": {"hy_id": "HY001", "hy_name": "零售业"},
    "制造业": {"hy_id": "HY002", "hy_name": "制造业"},
    "房地产": {"hy_id": "HY003", "hy_name": "房地产"},
    "金融业": {"hy_id": "HY004", "hy_name": "金融业"},
    "批发业": {"hy_id": "HY005", "hy_name": "批发业"},
    "建筑业": {"hy_id": "HY006", "hy_name": "建筑业"}
}


# Mock数据：机构ID映射字典
MOCK_ORG_MAPPING = {
    "总行": {"org_id": "ORG001", "org_name": "总行"},
    "上海分行": {"org_id": "ORG002", "org_name": "上海分行"},
    "北京分行": {"org_id": "ORG003", "org_name": "北京分行"},
    "深圳分行": {"org_id": "ORG004", "org_name": "深圳分行"},
    "广州分行": {"org_id": "ORG005", "org_name": "广州分行"}
}


# Mock数据：客群ID映射字典
MOCK_CUSTOMER_GROUP_MAPPING = {
    "大型企业": {"cust_scale_id": "KQ001", "cust_scale_name": "大型企业"},
    "中型企业": {"cust_scale_id": "KQ002", "cust_scale_name": "中型企业"},
    "小型企业": {"cust_scale_id": "KQ003", "cust_scale_name": "小型企业"},
    "微型企业": {"cust_scale_id": "KQ004", "cust_scale_name": "微型企业"}
}


# Mock数据：银行ID映射字典
MOCK_BANK_MAPPING = {
    "工商银行": {"bank_id": "BANK001", "bank_name": "工商银行"},
    "建设银行": {"bank_id": "BANK002", "bank_name": "建设银行"},
    "农业银行": {"bank_id": "BANK003", "bank_name": "农业银行"},
    "中国银行": {"bank_id": "BANK004", "bank_name": "中国银行"},
    "浦发银行": {"bank_id": "BANK005", "bank_name": "浦发银行"}
}


def map_kpi_to_id(kpi_names: List[str], 
                  kpi_name_to_id_map: dict = None) -> Tuple[List[str], List[str], List[str]]:
    """
    指标ID映射（优先使用传入的映射字典，避免重复检索）
    
    参数：
        kpi_names: 指标名称列表
        kpi_name_to_id_map: 从mapped_indices构建的映射字典（优先使用）
    
    返回：
        (kpi_ids, kpi_name_list, meter_types)
    
    示例：
        输入: ["营业利润", "营业收入"]
        输出: (["COCAZ00010013BA1001M_001", "COCAZ00010013BA1001M_002"],
               ["营业利润行业均值", "营业收入行业均值"],
               ["万元", "万元"])
    """
    kpi_ids = []
    kpi_name_list = []
    meter_types = []
    
    for kpi_name in kpi_names:
        kpi_name_stripped = kpi_name.strip()
        mapping = None
        
        # 优先从传入的映射字典中查找
        if kpi_name_to_id_map and kpi_name_stripped in kpi_name_to_id_map:
            mapped_data = kpi_name_to_id_map[kpi_name_stripped]
            kpi_id = mapped_data.get("kpi_id", "")
            metadata = mapped_data.get("metadata", {})
            meter_type = metadata.get("backup_field1", "元")
            
            kpi_ids.append(kpi_id)
            kpi_name_list.append(kpi_name_stripped)
            meter_types.append(meter_type)
            logger.info(f"指标映射（从mapped_indices）: {kpi_name_stripped} -> {kpi_id}")
        else:
            # 降级：从Mock数据中查找
            mapping = MOCK_KPI_MAPPING.get(kpi_name_stripped)
            if mapping:
                kpi_ids.append(mapping["kpi_id"])
                kpi_name_list.append(mapping["kpi_name"])
                meter_types.append(mapping["meter_type"])
                logger.info(f"指标映射（从Mock数据）: {kpi_name_stripped} -> {mapping['kpi_id']}")
            else:
                logger.warning(f"未找到指标映射: {kpi_name_stripped}")
                # 未找到映射时，保留原名称
                kpi_ids.append(kpi_name_stripped)
            kpi_name_list.append(kpi_name)
            meter_types.append("万元")  # 默认单位
    
    return kpi_ids, kpi_name_list, meter_types


def map_industry_to_id(industry_names: List[str]) -> Tuple[List[str], List[str]]:
    """
    行业ID映射（Mock实现）
    
    参数：
        industry_names: 行业名称列表
    
    返回：
        (hy_ids, hy_names)
    
    示例：
        输入: ["零售业", "制造业"]
        输出: (["HY001", "HY002"], ["零售业", "制造业"])
    """
    hy_ids = []
    hy_names = []
    
    for hy_name in industry_names:
        mapping = MOCK_INDUSTRY_MAPPING.get(hy_name.strip())
        if mapping:
            hy_ids.append(mapping["hy_id"])
            hy_names.append(mapping["hy_name"])
            logger.info(f"行业映射: {hy_name} -> {mapping['hy_id']}")
        else:
            logger.warning(f"未找到行业映射: {hy_name}")
            # 未找到映射时，保留原名称
            hy_ids.append(hy_name)
            hy_names.append(hy_name)
    
    return hy_ids, hy_names


def map_org_to_id(org_names: List[str]) -> Tuple[List[str], List[str]]:
    """
    机构ID映射（Mock实现）
    
    参数：
        org_names: 机构名称列表
    
    返回：
        (org_ids, org_names)
    """
    org_ids = []
    org_name_list = []
    
    for org_name in org_names:
        mapping = MOCK_ORG_MAPPING.get(org_name.strip())
        if mapping:
            org_ids.append(mapping["org_id"])
            org_name_list.append(mapping["org_name"])
            logger.info(f"机构映射: {org_name} -> {mapping['org_id']}")
        else:
            logger.warning(f"未找到机构映射: {org_name}")
            org_ids.append(org_name)
            org_name_list.append(org_name)
    
    return org_ids, org_name_list


def map_customer_group_to_id(cust_scale_names: List[str]) -> Tuple[List[str], List[str]]:
    """
    客群ID映射（Mock实现）
    
    参数：
        cust_scale_names: 客群名称列表
    
    返回：
        (cust_scale_ids, cust_scale_names)
    """
    cust_scale_ids = []
    cust_scale_name_list = []
    
    for cust_scale_name in cust_scale_names:
        mapping = MOCK_CUSTOMER_GROUP_MAPPING.get(cust_scale_name.strip())
        if mapping:
            cust_scale_ids.append(mapping["cust_scale_id"])
            cust_scale_name_list.append(mapping["cust_scale_name"])
            logger.info(f"客群映射: {cust_scale_name} -> {mapping['cust_scale_id']}")
        else:
            logger.warning(f"未找到客群映射: {cust_scale_name}")
            cust_scale_ids.append(cust_scale_name)
            cust_scale_name_list.append(cust_scale_name)
    
    return cust_scale_ids, cust_scale_name_list


def map_bank_to_id(bank_names: List[str]) -> Tuple[List[str], List[str]]:
    """
    银行ID映射（Mock实现）
    
    参数：
        bank_names: 银行名称列表
    
    返回：
        (bank_ids, bank_names)
    """
    bank_ids = []
    bank_name_list = []
    
    for bank_name in bank_names:
        mapping = MOCK_BANK_MAPPING.get(bank_name.strip())
        if mapping:
            bank_ids.append(mapping["bank_id"])
            bank_name_list.append(mapping["bank_name"])
            logger.info(f"银行映射: {bank_name} -> {mapping['bank_id']}")
        else:
            logger.warning(f"未找到银行映射: {bank_name}")
            bank_ids.append(bank_name)
            bank_name_list.append(bank_name)
    
    return bank_ids, bank_name_list

