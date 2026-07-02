from datetime import datetime, timedelta


def statis_dt_stand(date_string: str) -> str:
    """
    剔除非法日期，如果为空，补充当前日期的上月末

    参数:
    date_string (str): 格式为 'YYYYMMDD' 的日期字符串，多个日期之间用逗号分隔。

    返回:
    str: 合法且修正后的日期字符串，多个日期之间用逗号分隔。
    """

    def is_leap_year(year_in):
        """检查给定的年份是否是闰年"""
        return (year_in % 4 == 0 and year_in % 100 != 0) or (year_in % 400 == 0)

    # 分割日期字符串
    dates = date_string.split(',')
    valid_dates = []

    for date in dates:
        try:
            year = int(date[:4])
            month = int(date[4:6])
            day = int(date[6:])

            # 根据月份确定最大天数
            if month == 2:
                max_day = 29 if is_leap_year(year) else 28
            elif month in [4, 6, 9, 11]:
                max_day = 30
            else:
                max_day = 31

            # 如果日期超出最大天数，修正为最大天数
            if day > max_day:
                day = max_day

            # 创建datetime对象
            dt = datetime(year, month, day)

            # 添加修正后的日期到列表
            valid_dates.append(dt.strftime('%Y%m%d'))
        except ValueError:
            continue

    result = ','.join(valid_dates)
    if not result:
        today = datetime.now()
        last_month_end = (today.replace(day=1) - timedelta(days=1)).strftime("%Y%m%d")
        result = last_month_end
    return result


def format_currency(meter, num, meter_type):
    try:
        num = float(num)
    except (ValueError, TypeError):
        return 'null'
    unit = ''
    if meter_type == '元':
        if meter == '无':
            if 10000 <= abs(num) < 100000000:
                num /= 10000
                unit = '万元'
            elif abs(num) >= 100000000:
                num /= 100000000
                unit = '亿元'
            elif abs(num) < 10000:
                unit = '元'

        elif meter == '十元':
            num /= 10
            unit = '十元'
        elif meter == '百元':
            num /= 100
            unit = '百元'
        elif meter == '千元':
            num /= 1000
            unit = '千元'
        elif meter == '万元':
            num /= 10000
            unit = '万元'
        elif meter == '十万元':
            num /= 100000
            unit = '十万元'
        elif meter == '百万元':
            num /= 1000000
            unit = '百万元'
        elif meter == '千万元':
            num /= 10000000
            unit = '千万元'
        elif meter == '亿元':
            num /= 100000000
            unit = '亿元'
        elif meter == '十亿元':
            num /= 1000000000
            unit = '十亿元'
        elif meter == '百亿元':
            num /= 10000000000
            unit = '百亿元'
        elif meter == '千亿元':
            num /= 100000000000
            unit = '千亿元'
        elif meter == '万亿元':
            num /= 1000000000000
            unit = '万亿元'
    elif meter_type == '户数':
        if 10000 <= abs(num) < 100000000:
            num /= 10000
            unit = '万户'
        elif abs(num) >= 100000000:
            num /= 100000000
            unit = '亿户'
        elif abs(num) < 10000:
            unit = '户'
    elif meter_type == '百分比':
        num *= 100
        unit = '%'
    elif meter_type == '无':
        if 10000 <= abs(num) < 100000000:
            num /= 10000
            unit = '万'
        elif abs(num) >= 100000000:
            num /= 100000000
            unit = '亿'

    # 使用字符串格式化添加千分位
    formatted_num = f"{num:,.2f}"  # 保留两位小数

    # 拼接单位和数值
    return formatted_num + unit

def flatten_dict_list(data):
    result = []
    for item in data:
        if isinstance(item, list):
            result.extend(flatten_dict_list(item))
        elif isinstance(item, dict):
            result.append(item)
    return result