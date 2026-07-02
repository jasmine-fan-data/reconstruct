import pymysql
from loguru import logger

from error_tracker import add_error
from .data_list_types import DataListType
from .data_list_types import SQL_MAP
from .target_query_steps import Steps


class DataListManager:
    """数据列表管理器"""

    @staticmethod
    def get_data_list(data_list_type, connection):
        """根据数据类型获取对应的数据列表（使用真实数据库数据）"""
        # 兼容全行数据
        if DataListType.BANKWIDE == data_list_type:
            return SQL_MAP.get(data_list_type.value)
        else:
            sql = SQL_MAP.get(data_list_type.value, "")
            if not sql:
                return []

            try:
                with connection.cursor() as cursor:
                    cursor.execute(sql)
                    result = cursor.fetchall()
                    return [item[0] for item in result]  # 假设查询结果为单列数据
            except pymysql.MySQLError as e:
                add_error(e)
                logger.error(f"数据库查询出错: {e}")
                return []
            except Exception as e:
                add_error(e)
                logger.error(f"未知错误: {e}")
                return []

    @staticmethod
    def get_data_list_from_mock(data_list_type):
        """根据数据类型获取对应的数据列表（使用mock数据）"""
        return data_list_type.default_data

    @staticmethod
    def determine_data_list_type(scene_type, step_info, selected_values) -> DataListType:
        """根据用户选值确定对应的数据列表类型"""
        if step_info["get_dynamic_data_list"]:
            if scene_type == "tj_ty_index" and step_info["step_id"] == Steps.STEP_3.value.get("step_id"):
                peer_metric = selected_values.get("peer_metric")
                if peer_metric and "全行" in peer_metric:
                    return DataListType.BANKWIDE
        return step_info.get("data_list_type")
