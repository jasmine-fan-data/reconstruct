from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta


class TimeParam:
    def __init__(self, current_date):
        time_format = "%Y%m%d"
        current_date = current_date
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

        last_4month_m = now_month - 4
        if last_4month_m <= 0:
            last_4month_date = datetime(now_year - 1, 12 + last_4month_m, 1) + relativedelta(day=31)
        else:
            last_4month_date = datetime(now_year, last_4month_m, 1) + relativedelta(day=31)
        last_4month = last_4month_date.strftime(time_format)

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

        # 确定在当月的前后：
        if now_month - 3 <= 0:
            example_date_3 = datetime(now_year - 1, 3, 1) + relativedelta(day=31)
        else:
            example_date_3 = datetime(now_year, 3, 1) + relativedelta(day=31)
        example_date_3 = example_date_3.strftime(time_format)
        if now_month - 9 <= 0:
            example_date_quarter3 = datetime(now_year - 1, 9, 1) + relativedelta(day=31)
        else:
            example_date_quarter3 = datetime(now_year, 9, 1) + relativedelta(day=31)
        example_date_quarter3 = example_date_quarter3.strftime(time_format)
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
        last_4years = ",".join(y for y in last_4years_list)
        last_6years_list = [last_6year, last_5year, last_4year, last_3year, last_2year, last_year]
        last_6years = ",".join(y for y in last_6years_list)

        self.today = today
        self.now_year = now_year
        self.now_month = now_month
        self.yesterday = yesterday
        self.last_month = last_month
        self.last_2month = last_2month
        self.last_4month_date = last_4month_date
        self.last_4month = last_4month
        self.now_quarter = now_quarter
        self.last_quarter = last_quarter
        self.last_2quarter = last_2quarter
        self.example_date_3 = example_date_3
        self.example_date_quarter3 = example_date_quarter3
        self.last_year_y = last_year_y
        self.last_2year_y = last_2year_y
        self.last_3year_y = last_3year_y
        self.last_year_date = last_year_date
        self.last_2year_date = last_2year_date
        self.last_3year_date = last_3year_date
        self.last_4year_date = last_4year_date
        self.last_5year_date = last_5year_date
        self.last_6year_date = last_6year_date
        self.last_year = last_year
        self.last_2year = last_2year
        self.last_3year = last_3year
        self.last_4year = last_4year
        self.last_5year = last_5year
        self.last_6year = last_6year
        self.last_4years_list = last_4years_list
        self.last_6years_list = last_6years_list
        self.last_4years = last_4years
        self.last_6years = last_6years
