# scene_config_manager.py
import calendar
import random
from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta

from .target_query_steps import Steps


class SceneConfigManager:
    """场景配置管理器"""
    SCENE_CONFIGS = {
        "tj_ty_index": {
            "name": "同业场景",
            "start_date": "2023-12-31",
            "end_date": "2024-12-31",
            "date_type": "month_end",  # 月末
            "date_offset": -4,
            "default_data_date": "2024年12月31日",
            "steps": [Steps.STEP_1, Steps.STEP_2, Steps.STEP_3],
            "generate_question_rule": "{data_date}{peer_bank}{region}的{peer_metric}是多少？"
        },
        "cwfx_index": {
            "name": "行业均值场景",  # 上市公司
            "start_date": "2019-01-31",
            "end_date": "2023-12-31",
            "date_type": "year_end",  # 年末
            "default_data_date": "2023年12月31日",
            "steps": [Steps.STEP_4, Steps.STEP_5],
            "generate_question_rule": "{data_date}{industry}行业的{industry_metric}是多少？"
        },
        "cwfxkq_index": {
            "name": "客群均值场景",  # 行内客户
            "start_date": "2021-12-31",
            "end_date": "2023-12-31",
            "date_type": "year_end",  # 年末
            "default_data_date": "2023年12月31日",
            "steps": [Steps.STEP_6, Steps.STEP_12, Steps.STEP_7],
            "generate_question_rule": "{data_date}{industry}行业的{customer_segment_size_type}的{customer_segment_metric}是多少？"
        },
        "ncma_index": {
            "name": "内部经营场景",
            "start_date": "2022-12-31",
            "end_date": None,
            "date_type": "month_end",  # 月末
            "default_data_date": "2024年12月31日",
            "steps": [Steps.STEP_8, Steps.STEP_9],
            "generate_question_rule": "{data_date}{org_name}的{internal_operation_metric}是多少？"
        },
        "wdsd_index": {
            "name": "五大赛道场景",
            "start_date": "2024-1-31",
            "end_date": None,
            "date_type": "month_end",  # 月末
            "default_data_date": "2024年12月31日",
            "steps": [Steps.STEP_10, Steps.STEP_9],
            "generate_question_rule": "{data_date}{org_name}的{five_major_tracks_metric}是多少？"
        },
        "jg_index": {
            "name": "监管场景",
            "start_date": "2024-4-30",
            "end_date": None,
            "date_type": "month_end",  # 月末
            "default_data_date": "2024年12月31日",
            "date_offset": -4,
            "steps": [Steps.STEP_11, Steps.STEP_9],
            "generate_question_rule": "{data_date}{org_name}的{supervision_operation_metric}是多少？"
        }
    }

    @staticmethod
    def get_scene_config(scene_type):
        """获取指定场景的配置信息"""
        return SceneConfigManager.SCENE_CONFIGS.get(scene_type, {})

    @staticmethod
    def get_random_date(scene_type, date_count=2):
        """生成指定场景范围内的随机日期列表（支持月末/年末）"""
        config = SceneConfigManager.SCENE_CONFIGS.get(scene_type, {})
        if not config:
            return []

        # 处理空结束日期
        end_date_str = config.get("end_date")
        if not end_date_str:
            end_date = datetime.now()
            # 结束日期为 T+n 月
            date_offset = config.get("date_offset", None)
            if date_offset and config["date_type"] == "month_end":
                end_date = end_date + relativedelta(months=int(date_offset))
        else:
            end_date = datetime.strptime(end_date_str, "%Y-%m-%d")

        start_date = datetime.strptime(config["start_date"], "%Y-%m-%d")

        if config["date_type"] == "year_end":
            # 年末日期逻辑：生成所有符合条件的年末日期
            year_end_dates = []
            current_year = start_date.year

            while True:
                # 生成年末日期对象
                year_end = datetime(current_year, 12, 31)

                # 确保年末日期在[start_date, end_date]范围内
                if year_end >= start_date and year_end <= end_date:
                    # 格式化为要求的字符串格式
                    formatted_date = year_end.strftime("%Y年%m月%d日")
                    year_end_dates.append(formatted_date)

                # 移动到下一年
                current_year += 1

                # 如果超过end_date的年份，停止循环
                if current_year > end_date.year:
                    break

            if not year_end_dates:
                return []

            # 随机选择date_count个日期
            return random.sample(year_end_dates, min(date_count, len(year_end_dates)))
        else:
            # 月末日期逻辑：生成所有符合条件的月末日期
            month_end_dates = []
            current_date = start_date

            while current_date <= end_date:
                # 获取当前日期的月末
                year, month = current_date.year, current_date.month
                last_day = calendar.monthrange(year, month)[1]
                month_end = datetime(year, month, last_day)

                # 确保月末日期不超过end_date
                if month_end <= end_date:
                    # 格式化为要求的字符串格式
                    formatted_date = month_end.strftime("%Y年%m月%d日")
                    month_end_dates.append(formatted_date)

                # 移动到下一个月
                current_date = month_end + timedelta(days=1)

            if not month_end_dates:
                return []

            # 随机选择date_count个日期
            return random.sample(month_end_dates, min(date_count, len(month_end_dates)))
