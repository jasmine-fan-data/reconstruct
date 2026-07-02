# -*- coding: utf-8 -*-

"""
日期降级策略模块
为不同场景提供日期调整逻辑，支持按年、按月、按季度的日期回退或前进
"""

from datetime import datetime
from typing import List, Tuple
from dateutil.relativedelta import relativedelta
from log import logger


# 最大降级次数常量
MAX_CHANGE_DATE_TIMES = 3


def get_scene_date_field(scene: str) -> str:
    """
    获取场景对应的日期字段名
    
    Args:
        scene: 场景标识（cwfx, cwfxkq, tj, ty, jg, ncma）
    
    Returns:
        str: 日期字段名
    """
    date_field_map = {
        "cwfx": "idx_dt",
        "cwfxkq": "index_dt",
        "tj": "DATE_DT",
        "ty": "DATE_DT",
        "jg": "DATA_DT",
        "ncma": "statis_dt",
        "rtbn": "statis_dt"
    }
    return date_field_map.get(scene, "idx_dt")


def get_last_year_date(date_list: List[str]) -> List[str]:
    """
    日期回退一年（用于cwfx, cwfxkq）
    
    Args:
        date_list: 日期列表（YYYY-MM-DD格式）
    
    Returns:
        list: 回退一年后的日期列表
    """
    new_date_list = []
    if date_list:
        for dt in date_list:
            try:
                orig_date = datetime.strptime(dt, "%Y-%m-%d")
                new_date_year = orig_date.year - 1
                # 回退到该年该月的月末
                new_date = datetime(new_date_year, orig_date.month, 1) + relativedelta(day=31)
                new_date_list.append(new_date.strftime('%Y-%m-%d'))
            except Exception as e:
                logger.error(f"日期回退失败 {dt}: {e}")
                new_date_list.append(dt)
    return new_date_list


def get_next_year_date(date_list: List[str]) -> List[str]:
    """
    日期前进一年（用于cwfx, cwfxkq）
    
    Args:
        date_list: 日期列表（YYYY-MM-DD格式）
    
    Returns:
        list: 前进一年后的日期列表
    """
    new_date_list = []
    if date_list:
        for dt in date_list:
            try:
                orig_date = datetime.strptime(dt, "%Y-%m-%d")
                new_date_year = orig_date.year + 1
                # 前进到该年该月的月末
                new_date = datetime(new_date_year, orig_date.month, 1) + relativedelta(day=31)
                new_date_list.append(new_date.strftime('%Y-%m-%d'))
            except Exception as e:
                logger.error(f"日期前进失败 {dt}: {e}")
                new_date_list.append(dt)
    return new_date_list


def get_new_month_date(date_list: List[str], label: str) -> List[str]:
    """
    按月调整日期（用于tj, ty, jg）
    
    Args:
        date_list: 日期列表（YYYY-MM-DD格式）
        label: 调整方向（"next"=前进, "last"=回退）
    
    Returns:
        list: 调整后的日期列表
    """
    change_month = 1 if label == "next" else -1
    new_date_list = []
    if date_list:
        for dt in date_list:
            try:
                orig_date = datetime.strptime(dt, "%Y-%m-%d")
                new_month = orig_date.month + change_month
                
                if new_month <= 0:
                    # 跨年向前
                    new_date = datetime(orig_date.year - 1, 12 + new_month, 1) + relativedelta(day=31)
                elif new_month > 12:
                    # 跨年向后
                    new_date = datetime(orig_date.year + 1, new_month - 12, 1) + relativedelta(day=31)
                else:
                    new_date = datetime(orig_date.year, new_month, 1) + relativedelta(day=31)
                
                new_date_list.append(new_date.strftime('%Y-%m-%d'))
            except Exception as e:
                logger.error(f"按月调整日期失败 {dt}: {e}")
                new_date_list.append(dt)
    return new_date_list


def get_new_quarter_date(date_list: List[str], label: str) -> List[str]:
    """
    按季度调整日期（用于tj, ty, jg中的不良贷款类指标）
    
    Args:
        date_list: 日期列表（YYYY-MM-DD格式）
        label: 调整方向（"next"=前进, "last"=回退）
    
    Returns:
        list: 调整后的日期列表
    """
    change_quarter = 1 if label == "next" else -1
    new_date_list = []
    if date_list:
        for dt in date_list:
            try:
                orig_date = datetime.strptime(dt, "%Y-%m-%d")
                # 计算当前季度
                now_quarter = orig_date.month // 3 if orig_date.month % 3 == 0 else orig_date.month // 3 + 1
                new_quarter = now_quarter + change_quarter
                new_quarter_month = new_quarter * 3
                
                if new_quarter_month <= 0:
                    # 跨年向前
                    last_quarter_date = datetime(orig_date.year - 1, 12 + new_quarter_month, 1) + relativedelta(day=31)
                else:
                    last_quarter_date = datetime(orig_date.year, new_quarter_month, 1) + relativedelta(day=31)
                
                new_date_list.append(last_quarter_date.strftime('%Y-%m-%d'))
            except Exception as e:
                logger.error(f"按季度调整日期失败 {dt}: {e}")
                new_date_list.append(dt)
    return new_date_list


def stand_dt_list_cwfx(date_list: List[str]) -> Tuple[List[str], str]:
    """
    cwfx/cwfxkq 场景的日期标准化（智能匹配最近6年/4年的可用日期）
    
    Args:
        date_list: 原始日期列表（YYYY-MM-DD格式）
    
    Returns:
        tuple: (标准化后的日期列表, 调整方向标识 "get_last" 或 "get_next")
    """
    try:
        # 生成最近6年的可用日期（月末）
        current_date = datetime.now()
        avail_date_list = []
        for year_offset in range(6):
            year = current_date.year - year_offset
            for month in range(1, 13):
                month_end = datetime(year, month, 1) + relativedelta(day=31)
                if month_end <= current_date:
                    avail_date_list.append(month_end)
        
        avail_date_list.sort()
        
        statis_date_list = [datetime.strptime(d.strip(), "%Y-%m-%d") for d in date_list]
        min_date = min(statis_date_list)
        max_date = max(statis_date_list)
        min_avail_date = min(avail_date_list)
        max_avail_date = max(avail_date_list)
        
        # 计算中位年份，判断调整方向
        mid_statis_year = (min_date.year + max_date.year) // 2
        mid_avail_year = (min_avail_date.year + max_avail_date.year) // 2
        
        if mid_statis_year >= mid_avail_year:
            new_dt_list = get_last_year_date(date_list)
            state = "get_last"
        else:
            new_dt_list = get_next_year_date(date_list)
            state = "get_next"
        
        return new_dt_list, state
    except Exception as e:
        logger.error(f"cwfx日期标准化失败: {e}", exc_info=True)
        return date_list, "get_last"


def stand_date_tj_jg(date_list: List[str]) -> Tuple[List[str], str]:
    """
    tj/ty/jg 场景的日期标准化（智能调整到最近2年内）
    
    Args:
        date_list: 原始日期列表（YYYY-MM-DD格式）
    
    Returns:
        tuple: (标准化后的日期列表, 调整方向标识 "next" 或 "last")
    """
    try:
        current_date = datetime.now()
        statis_date_list = [datetime.strptime(d.strip(), "%Y-%m-%d") for d in date_list]
        
        # 计算可用日期范围（最近2年到最近4个月）
        last_2year_date = current_date - relativedelta(years=2)
        last_4month_date = current_date - relativedelta(months=4)
        mid_avail_date = current_date - relativedelta(years=1, months=6)
        
        min_date = min(statis_date_list)
        max_date = max(statis_date_list)
        median_days = (max_date - min_date).days // 2
        mid_date = min_date + relativedelta(days=median_days)
        
        # 判断调整方向
        if mid_date < mid_avail_date:
            label = "next"
        else:
            label = "last"
        
        # 调整日期到可用范围内
        if all(d < last_2year_date for d in statis_date_list):
            # 所有日期都太早，向后调整
            change_days = (last_2year_date - max_date).days
            statis_date_list = [d + relativedelta(days=change_days) for d in statis_date_list]
        elif all(d > last_4month_date for d in statis_date_list):
            # 所有日期都太新，向前调整
            change_days = (min_date - last_4month_date).days
            statis_date_list = [d - relativedelta(days=change_days) for d in statis_date_list]
        elif any(last_2year_date <= d <= last_4month_date for d in statis_date_list):
            # 在范围内，不调整
            pass
        else:
            # 按年份差距调整
            last_year_y = current_date.year - 1
            last_2year_y = current_date.year - 2
            last_differ_years = min_date.year - last_year_y
            next_differ_years = max_date.year - last_2year_y
            
            if abs(last_differ_years) > abs(next_differ_years):
                statis_date_list = [
                    datetime(d.year - next_differ_years, d.month, 1) + relativedelta(day=31)
                    for d in statis_date_list
                ]
                label = "last"
            else:
                statis_date_list = [
                    datetime(d.year - last_differ_years, d.month, 1) + relativedelta(day=31)
                    for d in statis_date_list
                ]
                label = "next"
        
        # 统一格式化到月末
        statis_date_list = [datetime(d.year, d.month, 1) + relativedelta(day=31) for d in statis_date_list]
        new_dt_list = [d.strftime("%Y-%m-%d") for d in statis_date_list]
        
        return new_dt_list, label
    except Exception as e:
        logger.error(f"tj/jg日期标准化失败: {e}", exc_info=True)
        return date_list, "last"


def apply_fallback_strategy(scene: str, date_list: List[str], retry_count: int,
                            state: str = None) -> Tuple[List[str], str]:
    """
    根据场景和重试次数应用降级策略
    
    Args:
        scene: 场景标识
        date_list: 当前日期列表
        retry_count: 当前重试次数（0表示第一次调用）
        state: 当前状态（cwfx/cwfxkq使用）
        kpi_names: 指标名称（tj/jg判断是否为不良贷款类）
    
    Returns:
        tuple: (调整后的日期列表, 新状态)
    """
    logger.info(f"场景 {scene} 第 {retry_count} 次降级，当前状态: {state}")
    
    # cwfx 和 cwfxkq：按年调整
    if scene in ["cwfx_index", "cwfxkq_index"]:
        if retry_count == 0:
            # 第一次失败：标准化日期
            return stand_dt_list_cwfx(date_list)
        else:
            # 后续失败：按状态调整
            if not state:
                return stand_dt_list_cwfx(date_list)
            elif state == "get_last":
                return get_last_year_date(date_list), state
            elif state == "get_next":
                return get_next_year_date(date_list), state
    
    # tj, ty, jg：按月或按季度调整
    elif scene in ["tj_ty_index", "jg_index"]:
        if retry_count == 0:
            # 第一次失败：标准化日期
            return stand_date_tj_jg(date_list)
        else:
            # 后续失败：按月或按季度
            if not state:
                new_dates, new_state = stand_date_tj_jg(date_list)
                return new_dates, new_state
            
            get_new_month_date(date_list, state), state

            # # 判断是否为不良贷款类（需要按季度）
            # if kpi_names and "不良贷款" in kpi_names:
            #     return get_new_quarter_date(date_list, state), state
            # else:
            #     return get_new_month_date(date_list, state), state
    
    # ncma：不降级，返回原日期
    elif scene == "ncma":
        logger.info("ncma 场景不支持降级")
        return date_list, state
    # rtbn：不降级，返回原日期
    elif scene == "rtbn":
        logger.info("rtbn 场景不支持降级")
        return date_list, state
    
    # 未知场景：返回原日期
    else:
        logger.warning(f"未知场景 {scene}，不进行降级")
        return date_list, state
