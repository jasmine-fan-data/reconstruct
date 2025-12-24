# -*- coding: utf-8 -*-

from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta


class TimeParam:
    """时间参数计算工具类"""
    
    def __init__(self, current_date=None):
        if current_date is None:
            current_date = datetime.now().date()
        
        time_format = "%Y%m%d"
        previous_day = current_date - timedelta(days=1)
        now_year = current_date.year
        now_month = current_date.month
        last_month_m = now_month - 1

        today = current_date.strftime(time_format)
        yesterday = previous_day.strftime(time_format)

        if last_month_m == 0:
            last_month_date = datetime(now_year - 1, 12, 1) + relativedelta(day=31)
        else:
            last_month_date = datetime(now_year, last_month_m, 1) + relativedelta(day=31)
        last_month = last_month_date.strftime(time_format)

        last_2month_m = now_month - 2
        if last_2month_m <= 0:
            last_2month_date = datetime(now_year - 1, 12 + last_2month_m, 1) + relativedelta(day=31)
        else:
            last_2month_date = datetime(now_year, last_2month_m, 1) + relativedelta(day=31)
        last_2month = last_2month_date.strftime(time_format)

        # 当前月份所属季度
        now_quarter = (now_month - 1) // 3 + 1
        # 获取上个季度的月末
        last_quarter_month = (now_quarter - 1) * 3
        if last_quarter_month == 0:
            last_quarter_date = datetime(now_year - 1, 12, 1) + relativedelta(day=31)
        else:
            last_quarter_date = datetime(now_year, last_quarter_month, 1) + relativedelta(day=31)
        last_quarter = last_quarter_date.strftime(time_format)

        last_2quarter_month = (now_quarter - 2) * 3
        if last_2quarter_month <= 0:
            last_2quarter_date = datetime(now_year - 1, 12 + last_2quarter_month, 1) + relativedelta(day=31)
        else:
            last_2quarter_date = datetime(now_year, last_2quarter_month, 1) + relativedelta(day=31)
        last_2quarter = last_2quarter_date.strftime(time_format)

        last_year_y = now_year - 1
        last_year_date = datetime(last_year_y, 12, 1) + relativedelta(day=31)
        last_year = last_year_date.strftime(time_format)
        
        last_2year_y = now_year - 2
        last_2year_date = datetime(last_2year_y, 12, 1) + relativedelta(day=31)
        last_2year = last_2year_date.strftime(time_format)
        
        last_3year_y = now_year - 3
        last_3year_date = datetime(last_3year_y, 12, 1) + relativedelta(day=31)
        last_3year = last_3year_date.strftime(time_format)
        
        last_4year_y = now_year - 4
        last_4year_date = datetime(last_4year_y, 12, 1) + relativedelta(day=31)
        last_4year = last_4year_date.strftime(time_format)
        
        last_5year_y = now_year - 5
        last_5year_date = datetime(last_5year_y, 12, 1) + relativedelta(day=31)
        last_5year = last_5year_date.strftime(time_format)
        
        last_6year_y = now_year - 6
        last_6year_date = datetime(last_6year_y, 12, 1) + relativedelta(day=31)
        last_6year = last_6year_date.strftime(time_format)

        last_4years_list = [last_4year, last_3year, last_2year, last_year]
        last_4years = ','.join(y for y in last_4years_list)
        last_6years_list = [last_6year, last_5year, last_4year, last_3year, last_2year, last_year]
        last_6years = ','.join(y for y in last_6years_list)

        self.today = today
        self.now_year = now_year
        self.now_month = now_month
        self.yesterday = yesterday
        self.last_month = last_month
        self.last_2month = last_2month
        self.now_quarter = now_quarter
        self.last_quarter = last_quarter
        self.last_2quarter = last_2quarter
        self.last_year_y = last_year_y
        self.last_2year_y = last_2year_y
        self.last_3year_y = last_3year_y
        self.last_year = last_year
        self.last_2year = last_2year
        self.last_3year = last_3year
        self.last_4year = last_4year
        self.last_5year = last_5year
        self.last_6year = last_6year
        self.last_4years = last_4years
        self.last_6years = last_6years


def calculate_time_context():
    """计算当前时间上下文"""
    time_param = TimeParam()
    return {
        # 基础日期
        "today": time_param.today,
        "yesterday": time_param.yesterday,
        "tx_dt": time_param.today,  # ncma 场景使用
        "pd_dt": time_param.yesterday,  # ncma 场景使用
        
        # 月末日期
        "last_month_end": time_param.last_month,
        "last_2month_end": time_param.last_2month,
        "pd_month": time_param.last_month,  # ncma 场景使用
        "pd2_month": time_param.last_2month,  # ncma 场景使用
        
        # 季末日期
        "last_quarter_end": time_param.last_quarter,
        "last_2quarter_end": time_param.last_2quarter,
        "pd_quarter": time_param.last_quarter,  # ncma 场景使用
        "pd2_quarter": time_param.last_2quarter,  # ncma 场景使用
        
        # 年末日期
        "last_year_end": time_param.last_year,
        "last_2year_end": time_param.last_2year,
        "last_year": time_param.last_year,  # 提示词中使用
        "last_2year": time_param.last_2year,  # 提示词中使用
        "last_3year": time_param.last_3year,
        "last_4year": time_param.last_4year,
        "last_5year": time_param.last_5year,
        "last_6year": time_param.last_6year,
        
        # 年份
        "last_year_y": str(time_param.last_year_y),
        "last_2year_y": str(time_param.last_2year_y),
        "last_3year_y": str(time_param.last_3year_y),
        
        # 多年列表
        "last_4years": time_param.last_4years,
        "last_6years": time_param.last_6years
    }

