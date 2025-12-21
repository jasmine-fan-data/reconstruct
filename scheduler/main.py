import json
import sys
import logging
import uuid
import time
from pathlib import Path
from typing import Optional, Dict, Any

from .app.models.flow_schema import ExecuteRequest, FlowJson, TemplateInfo, OperatorInfo
from .app.api.runtime import execute_flow


def generate_direct_trace_id():
    """为直接执行生成唯一的trace_id"""
    timestamp = int(time.time() * 1000)
    short_uuid = uuid.uuid4().hex[:8]
    return f"direct-{timestamp}-{short_uuid}"


def setup_logging():
    """设置日志配置，只输出到控制台"""
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[logging.StreamHandler(sys.stdout)]
    )


def save_execution_result(result, run_id, output_dir="logs"):
    """保存执行结果到JSON文件，使用run_id作为文件名"""
    result_dir = Path(output_dir)
    result_dir.mkdir(exist_ok=True)
    result_file = result_dir / f"{run_id}.json"
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return str(result_file)


def _convert_to_dict(obj):
    """将Pydantic对象转换为字典"""
    if hasattr(obj, 'model_dump'):
        return obj.model_dump()
    elif hasattr(obj, 'dict'):
        return obj.dict()
    elif isinstance(obj, dict):
        return obj
    else:
        return obj


async def execute_flow_directly(
        flow_data: Dict[str, Any],
        project_root: Optional[Path] = None
) -> Dict[str, Any]:
    """
    直接执行流程的核心逻辑
    """
    setup_logging()
    logger = logging.getLogger(__name__)

    if project_root is None:
        project_root = Path.cwd()

    logger.info("开始执行流程...")

    try:
        trace_id = generate_direct_trace_id()
        logger.info(f"本次执行Trace ID: {trace_id}")

        # 1. 直接从传入的JSON对象中获取数据
        template_data = flow_data.get("template", {})
        flow_json_data = flow_data.get("flow_json", {})

        # 从JSON中提取messages
        messages_data = flow_data.get("messages", [])

        # 从JSON中提取operators
        operators_data = flow_data.get("operators", [])

        # 构建 OperatorInfo 列表
        operators = [OperatorInfo(**op) for op in operators_data]

        request = ExecuteRequest(
            messages=messages_data,
            flow_json=FlowJson(**flow_json_data),
            trace_id=trace_id,
            template=TemplateInfo(**template_data),
            operators=operators
        )

        logger.info(f"请求构建完成，Trace ID: {trace_id}，开始执行流程...")
        logger.info(f"消息数量: {len(messages_data)}")

        # 2. 直接调用接口的执行函数
        result = await execute_flow(request)
        result_dict = _convert_to_dict(result)

        run_id = result_dict.get('data', {}).get('run_id', 'unknown')
        result_file = save_execution_result(result_dict, run_id, project_root / "logs")
        logger.info(f"执行结果已保存: {result_file}")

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
        import traceback
        logger.error(f"错误详情: {traceback.format_exc()}")

        # 构建错误响应
        from app.core.common.state_manager import gen_run_id
        error_run_id = gen_run_id()
        error_trace_id = generate_direct_trace_id()

        error_result = {
            "code": 500,
            "message": str(e),
            "data": {
                "run_id": error_run_id,
                "trace_id": error_trace_id,
                "status": "error",
                "start_time": None,
                "end_time": None,
                "latency_ms": 0,
                "messages": {},
                "output": {},
                "logs": [],
                "template": None,
                "flow_json": None
            }
        }

        # 保存错误信息
        error_file = save_execution_result(error_result, error_run_id, project_root / "logs")
        logger.error(f"执行结果已保存: {error_file}")

        return error_result


async def run(flow_data: Dict[str, Any], project_root: Optional[str] = None):
    """
    执行流程的主入口

    Args:
        flow_data: 配置数据的JSON对象
        project_root: 项目根目录

    Returns:
        执行结果
    """
    if not isinstance(flow_data, dict):
        raise ValueError("flow_data 必须是字典类型")

    if not flow_data:
        raise ValueError("flow_data 不能为空")

    root_path = Path(project_root) if project_root else Path.cwd()

    return await execute_flow_directly(flow_data, root_path)