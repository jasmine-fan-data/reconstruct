import random

import pymysql
from loguru import logger

from conf.all_params import db_config
from error_tracker import add_error
from src.mysql_conn import get_user_department
from .data_list_manager import DataListManager
from .data_list_types import DataListType
from .scene_config_manager import SceneConfigManager


class RecommendationQuestionGenerator:

    @staticmethod
    def generate_recommendation_questions(emp_id, valid_sense_list, questions_number):
        """生成推荐问题"""
        if not valid_sense_list or len(valid_sense_list) <= 0:
            logger.info(f"生成推荐问题时,无有效场景：valid_sense_list={valid_sense_list}")
            return []
        scene_info = valid_sense_list[0]
        scene_type = scene_info.get("sense_name")
        index_list = scene_info.get("index_list")
        connection = None

        # 创建数据库连接
        try:
            connection = pymysql.connect(**db_config)
        except pymysql.MySQLError as e:
            add_error(e)
            logger.error(f"数据库连接失败: {e}")

        scene_type = RecommendationQuestionGenerator._update_sence_type(scene_type, index_list, connection)
        scene_config = SceneConfigManager.get_scene_config(scene_type)

        # 1. 获取随机日期列表
        date_list = SceneConfigManager.get_random_date(scene_type, questions_number)
        logger.info(f"开始生成推荐问题，场景类型: {scene_type}")

        # 2. 从Steps配置中获取参数映射关系
        param_mapping = RecommendationQuestionGenerator._get_param_mapping(scene_config["steps"])
        logger.info(f"参数-数据列表映射关系:{param_mapping}")

        # 3. 获取推荐问题-参数列表数据
        params = {}
        for param_name, data_list_type in param_mapping.items():
            # 内部经营、五大赛道机构选择-分行权限处理
            if data_list_type == DataListType.ORG_LIST and scene_type in {"ncma_index", "wdsd_index"}:
                user_departments = get_user_department(connection, emp_id)
                user_department = user_departments[0] if user_departments else None
                data_list = [user_department] if user_department and '分行' in user_department else DataListManager.get_data_list(data_list_type, connection)
            else:
                data_list = DataListManager.get_data_list(data_list_type, connection)
            params[param_name] = data_list or ""

        # 4. 生成推荐问题
        recommendations = []
        logger.info("开始生成推荐问题")
        for i in range(questions_number):
            # 5. 动态获取当前问题的日期
            data_date = date_list[i]

            # 6. 获取随机参数组合
            selected_params = RecommendationQuestionGenerator._get_random_param_combination(params)
            logger.info(f"selected_params:{selected_params}")

            # 7. 生成问题（使用动态日期）
            question = scene_config["generate_question_rule"].format(
                **{**selected_params, "data_date": data_date}
            )
            logger.info(f"生成问题 {i + 1}: {question}")
            recommendations.append(question)
        logger.info(f"成功生成 {len(recommendations)} 个推荐问题")

        # 关闭数据库连接
        connection.close()
        return recommendations

    @staticmethod
    def _update_sence_type(scene_type, index_list, connection):
        if scene_type == "ncma_index":
            five_major_tracks_metric_list = DataListManager.get_data_list(DataListType.FIVE_MAJOR_TRACKS_METRIC_LIST,
                                                                          connection)
            for metric in index_list:
                if metric in five_major_tracks_metric_list:
                    scene_type = "wdsd_index"
                    break
        return scene_type

    @staticmethod
    def _get_param_mapping(steps):
        """从Steps配置中提取参数映射关系"""
        param_mapping = {}
        for step in steps:
            step_info = step.value
            param_name = step_info["param_name"]
            data_list_type = step_info["data_list_type"]
            param_mapping[param_name] = data_list_type
        return param_mapping

    @staticmethod
    def _get_random_param_combination(params):
        """生成不同参数组合"""
        return {param: random.choice(data_list) if isinstance(data_list, list) else data_list for param, data_list in
                params.items()}
