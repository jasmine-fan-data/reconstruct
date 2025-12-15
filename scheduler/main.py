import json
import sys
import logging
import uuid
import time
from pathlib import Path
from typing import Optional, Dict, Any

from .app.models.flow_schema import ExecuteRequest, FlowJson, TemplateInfo, OperatorInfo
from .app.api.runtime import execute_flow
from .app.core.operator_loader import set_current_registry
from .app.core.operator_registry import DynamicOperatorRegistry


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


async def handle_streaming_response(streaming_response, run_id, trace_id):
    """处理流式响应"""
    logger = logging.getLogger(__name__)
    logger.info("检测到流式响应，开始处理流式输出...")

    collected_chunks = []

    # 从流式响应中收集数据
    async for chunk in streaming_response.body_iterator:
        if hasattr(chunk, 'decode'):
            chunk = chunk.decode('utf-8')

        # 处理SSE格式
        if chunk.startswith('data: '):
            data_content = chunk[6:].strip()

            # 跳过结束标记
            if data_content == '[DONE]':
                logger.info("收到流式结束标记")
                break

            try:
                parsed_data = json.loads(data_content)
                collected_chunks.append(parsed_data)

                # 实时输出流式内容
                if parsed_data.get('type') == 'output':
                    output_data = parsed_data.get('data', {})
                    if isinstance(output_data, dict) and 'content' in output_data:
                        print(f"流式输出: {output_data['content']}", end='', flush=True)
                    else:
                        print(f"流式数据: {output_data}")

            except json.JSONDecodeError:
                logger.warning(f"无法解析的流式数据: {data_content}")

    print()  # 换行

    # 构建流式执行结果
    stream_result = {
        "run_id": run_id,
        "trace_id": trace_id,
        "status": "success",
        "start_time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "end_time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "latency_ms": 0,
        "input": {},
        "output": {"stream_data": collected_chunks},
        "logs": [],
        "stream_mode": True
    }

    return stream_result


async def execute_flow_directly(
        flow_data: Dict[str, Any],
        project_root: Optional[Path] = None
) -> Dict[str, Any]:
    """
    直接执行流程的核心逻辑

    Args:
        flow_data: 配置数据的JSON对象
        project_root: 项目根目录，用于日志保存等

    Returns:
        执行结果字典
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
        inputs_data = flow_data.get("inputs", {})
        operators_data = flow_data.get("operators", [])

        # 构建 OperatorInfo 列表
        operators = [OperatorInfo(**op) for op in operators_data]

        request = ExecuteRequest(
            inputs=inputs_data,
            flow_json=FlowJson(**flow_json_data),
            trace_id=trace_id,
            template=TemplateInfo(**template_data),
            operators=operators
        )

        logger.info(f"请求构建完成，Trace ID: {trace_id}，开始执行流程...")
        logger.info(f"包含 {len(operators)} 个算子配置")

        # 2. 设置动态算子注册表
        if operators:
            registry = DynamicOperatorRegistry(operators)
            set_current_registry(registry)
            logger.info(f"使用动态算子注册表，包含 {len(operators)} 个算子")
        else:
            logger.warning("请求中未包含算子信息，使用默认配置")

        # 3. 直接调用接口的执行函数
        result = await execute_flow(request)

        # 4. 检查返回类型并处理
        from fastapi.responses import StreamingResponse

        if isinstance(result, StreamingResponse):
            logger.info("检测到流式响应模式")
            # 处理流式响应
            run_id = f"stream-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"
            processed_result = await handle_streaming_response(result, run_id, trace_id)

            # 保存流式执行结果
            result_file = save_execution_result(processed_result, run_id, project_root / "logs")
            logger.info(f"流式执行结果已保存: {result_file}")

            # 记录执行摘要
            logger.info("=== 流式执行摘要 ===")
            logger.info(f"Run ID: {run_id}")
            logger.info(f"Trace ID: {trace_id}")
            logger.info(f"执行状态: {processed_result.get('status', 'unknown')}")
            logger.info(f"开始时间: {processed_result.get('start_time', 'unknown')}")
            logger.info(f"结束时间: {processed_result.get('end_time', 'unknown')}")
            logger.info(f"收集到 {len(processed_result.get('output', {}).get('stream_data', []))} 个流式数据块")

            return processed_result
        else:
            # 非流式响应处理
            result_dict = _convert_to_dict(result)
            run_id = result_dict.get('data', {}).get('run_id', 'unknown')
            result_file = save_execution_result(result_dict, run_id, project_root / "logs")
            logger.info(f"执行结果已保存: {result_file}")

            # 5. 记录执行摘要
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
            logger.info(f"输出节点: {flow_json_data.get('output_node', 'unknown')}")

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
        from app.core.executor.state import gen_run_id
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
                "input": {},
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