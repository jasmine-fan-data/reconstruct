import json
import sys
import logging
import time
from pathlib import Path
from typing import Optional, Dict, Any
import traceback
import multiprocessing

from .app.core.operator.operator_sandbox import ProcessSandbox
from .app.core.common.unified_logger import LogQueueConsumer
from .app.core.common.error_response import ErrorResponseBuilder
from .app.core.utils import TimeUtils
from .app.models.schemas import ExecuteRequest, FlowJson, TemplateInfo, APIResponse
from .app.api.execute_graph import execute_flow
from .app.core.common.config_manager import ConfigManager


def save_execution_result(result: Dict[str, Any], run_id: str, output_dir: Path) -> Optional[str]:
    """保存执行结果到JSON文件，使用run_id作为文件名，根据配置决定是否生成"""
    config_manager = ConfigManager()
    logs_config = config_manager.logs_config

    # 检查是否启用日志生成
    generate_logs = logs_config.get('generate_logs', False)
    if not generate_logs:
        return None

    # 获取日志目录配置
    log_dir_name = logs_config.get('log_dir', './logs')
    log_dir = output_dir / log_dir_name

    # 确保日志目录存在
    log_dir.mkdir(parents=True, exist_ok=True)

    if not run_id or run_id == "unknown":
        run_id = f"run-{int(time.time() * 1000)}"

    result_file = log_dir / f"{run_id}.json"

    try:
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        return str(result_file)
    except Exception as e:
        logging.warning(f"保存日志文件失败: {e}")
        return None


async def execute_flow_directly(
        flow_data: Dict[str, Any],
        project_root: Optional[Path] = None
) -> Dict[str, Any]:
    """
    直接执行流程的核心逻辑
    """
    # 设置日志
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[logging.StreamHandler(sys.stdout)]
    )
    logger = logging.getLogger(__name__)

    if project_root is None:
        project_root = Path.cwd()

    logger.info("开始执行流程...")

    try:
        # 使用统一的 trace_id 生成函数
        trace_id = flow_data.get("trace_id")
        if not trace_id:
            trace_id = TimeUtils.gen_trace_id()

        logger.info(f"本次执行Trace ID: {trace_id}")

        # 1. 直接从传入的JSON对象中获取数据
        template_data = flow_data.get("template", {})
        flow_json_data = flow_data.get("flow_json", {})
        messages_data = flow_data.get("messages", [])

        execute_request = ExecuteRequest(
            messages=messages_data,
            flow_json=FlowJson(**flow_json_data),
            trace_id=trace_id,
            template=TemplateInfo(**template_data),
        )

        logger.info(f"请求构建完成，Trace ID: {trace_id}，开始执行流程...")
        logger.info(f"消息数量: {len(messages_data)}")

        # 2. 直接调用接口的执行函数
        result = await execute_flow(execute_request, request=None)
        result_dict = result.dict()

        # 保存执行结果到日志文件
        run_id = result_dict.get('data', {}).get('run_id', 'unknown')
        result_file = save_execution_result(result_dict, run_id, project_root)

        if result_file:
            logger.info(f"执行结果已保存: {result_file}")
        else:
            logger.info("日志文件生成已禁用，未保存日志文件")

        # 3. 记录执行摘要
        data = result_dict.get('data', {})
        logger.info("=== 执行摘要 ===")
        if data.get("template"):
            template_info = data['template']
            template_name = template_info.get('name', 'Unknown') if isinstance(template_info, dict) else getattr(
                template_info, 'name', 'Unknown')
            logger.info(f"模板: {template_name}")
        logger.info(f"Run ID: {data.get('run_id', 'unknown')}")
        logger.info(f"Trace ID: {data.get('trace_id', 'unknown')}")
        logger.info(f"执行状态: {data.get('status', 'unknown')}")
        logger.info(f"开始时间: {data.get('start_time', 'unknown')}")
        logger.info(f"结束时间: {data.get('end_time', 'unknown')}")
        logger.info(f"总耗时: {data.get('latency_ms', 0)}ms")
        logger.info(f"输出节点: {data.get('output', {}).keys()}")

        # 记录每个节点的执行状态
        logs = data.get('logs', [])
        for log in logs:
            status = log.get('status', 'unknown')
            status_text = "成功" if status == 'success' else "失败" if status == 'fail' else "跳过"
            logger.info(f"节点 {log.get('node', 'unknown')} - 状态: {status_text} - 耗时: {log.get('latency_ms', 0)}ms")

        return result_dict

    except Exception as e:
        logger.error(f"执行过程中发生错误: {e}")
        logger.error(f"错误详情: {traceback.format_exc()}")

        # 使用统一的错误响应构建器
        error_response = ErrorResponseBuilder.create_execute_error(
            trace_id=trace_id if 'trace_id' in locals() else None,
            run_id=None,
            messages=flow_data.get("messages", []),
            template=flow_data.get("template"),
            flow_json=flow_data.get("flow_json"),
            error_message=str(e)
        )

        error_api_response = APIResponse(
            code=500,
            message=str(e),
            data=error_response.dict()
        )

        error_dict = error_api_response.dict()

        # 保存错误日志
        run_id = error_dict.get('data', {}).get('run_id', 'unknown')
        error_file = save_execution_result(error_dict, run_id, project_root)

        if error_file:
            logger.error(f"执行结果已保存: {error_file}")
        else:
            logger.error("日志文件生成已禁用，未保存错误日志")

        return error_dict


async def run(flow_data: Dict[str, Any], project_root: Optional[str] = None):
    """
    执行流程的主入口

    Args:
        flow_data: 配置数据的JSON对象
        project_root: 项目根目录

    Returns:
        执行结果
    """
    if not flow_data:
        error_result = ErrorResponseBuilder.create_execute_error()
        return error_result.dict()

    root_path = Path(project_root) if project_root else Path.cwd()

    log_queue = multiprocessing.Queue()
    ProcessSandbox.set_log_queue(log_queue)
    log_consumer = LogQueueConsumer(log_queue)

    try:
        result = await execute_flow_directly(flow_data, root_path)
    finally:
        log_consumer.stop()

    return result