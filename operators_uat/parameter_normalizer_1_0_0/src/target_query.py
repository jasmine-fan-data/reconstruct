import pymysql
from loguru import logger

from conf.all_params import db_config
from error_tracker import add_error
from src.mysql_conn import get_user_department
from src.question_optimization.data_list_manager import DataListManager
from src.question_optimization.scene_config_manager import SceneConfigManager
from src.question_optimization.target_query_process_manager import ProcessManager
from src.question_optimization.target_query_steps import Steps
from src.schemas import BaseResponse


def target_query(emp_id, scene_type: str, current_step: int, params: dict):
    """处理定向查询请求"""
    scene_config = SceneConfigManager.get_scene_config(scene_type)
    process_manager = ProcessManager(scene_config)

    try:
        connection = pymysql.connect(**db_config)
    except pymysql.MySQLError as e:
        add_error(e)
        logger.error(f"数据库连接失败: {e}")
        return BaseResponse.error_response(500, "数据库连接失败", str(e))

    try:
        current_step_info, next_step = process_manager.get_step_info_and_next_step(current_step_id=current_step)
    except Exception as e:
        add_error(e)
        logger.error(f"获取步骤信息失败: {e}")
        return BaseResponse.error_response(400, "步骤信息获取失败，请检查当前步骤是否正确", str(e))

    # 根据场景类型步骤类型调整 recommendation_list 内容
    recommendation_list, has_data_list = update_recommendation_list(emp_id=emp_id, connection=connection, scene_type=scene_type,
                                                     current_step_info=current_step_info, selected_values=params)
    # 确定数据列表类型
    data_list_type = DataListManager.determine_data_list_type(scene_type=scene_type, step_info=current_step_info,
                                                              selected_values=params)
    # 获取数据列表
    data_list = DataListManager.get_data_list(data_list_type=data_list_type, connection=connection) if has_data_list else []

    return BaseResponse.success_response({
        "current_step": current_step_info.get("step_id"),
        "next_step": next_step,
        "generate_question_rule": scene_config.get("generate_question_rule"),
        "guide_content": current_step_info.get("guide_content"),
        "recommendation_list": recommendation_list,
        "param_name": current_step_info.get("param_name"),
        "data_list_name": current_step_info.get("data_list_name"),
        "data_list": data_list
    })


def update_recommendation_list(emp_id, connection, scene_type, current_step_info, selected_values):
    """根据场景类型和步骤类型调整 recommendation_list 内容"""
    recommendation_list = current_step_info.get("recommendation_list")
    has_data_list = True
    #
    if scene_type in {"jg_index"} and current_step_info.get("step_id") == Steps.STEP_9.value.get("step_id"):
        user_departments = get_user_department(connection, emp_id)
        user_department = user_departments[0] if user_departments else None
        if "分行" in user_department:
            recommendation_list = [user_department]
        else:
            recommendation_list = ["浦发境内","上海分行"]
    elif scene_type in {"ncma_index", "wdsd_index"} and current_step_info.get("step_id") == Steps.STEP_9.value.get("step_id"):
        user_departments = get_user_department(connection, emp_id)
        user_department = user_departments[0] if user_departments else None
        if "分行" in user_department:
            recommendation_list = [user_department]
            has_data_list = False
        else:
            recommendation_list = ["全行"]
    elif scene_type == "tj_ty_index" and current_step_info.get("step_id") == Steps.STEP_3.value.get("step_id"):
        peer_metric = selected_values.get("peer_metric")
        if peer_metric and "全行" in peer_metric:
            recommendation_list = ["全行"]
    return recommendation_list, has_data_list
