import asyncio
import json
import sys
import logging
from pathlib import Path

# 设置路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.models.flow_schema import ExecuteRequest, FlowJson, APIResponse, ExecuteResponseData
from app.core.executor.executor import FlowExecutor


def setup_logging():
    """设置日志配置，只输出到控制台"""
    # 配置日志格式
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

    # 配置根日志记录器，只输出到控制台
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[logging.StreamHandler(sys.stdout)]
    )


def save_execution_result(result, run_id, output_dir="logs"):
    """保存执行结果到JSON文件，使用run_id作为文件名"""
    # 创建结果目录
    result_dir = project_root / output_dir
    result_dir.mkdir(exist_ok=True)

    # 使用run_id作为文件名
    result_file = result_dir / f"{run_id}.json"

    # 保存结果
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    return str(result_file)


async def run():
    """直接执行流程"""
    # 设置日志（只输出到控制台）
    setup_logging()
    logger = logging.getLogger(__name__)

    logger.info("开始执行流程...")

    try:
        # 1. 加载配置
        config_file = project_root / "tests" / "langgraph_flow.json"
        logger.info(f"加载配置文件: {config_file}")

        with open(config_file, 'r', encoding='utf-8') as f:
            config_data = json.load(f)

        # 2. 构建请求（与接口完全一样）
        request = ExecuteRequest(
            template_id=config_data["template_id"],
            template_version_id=config_data["template_version_id"],
            inputs=config_data["inputs"],
            flow_json=FlowJson(**config_data["flow_json"]),
            trace_id="direct-execution"
        )

        logger.info("请求构建完成，开始执行流程...")

        # 3. 执行（与接口完全一样的逻辑）
        executor = FlowExecutor(request.flow_json, request.inputs, request.trace_id)
        result = await executor.execute()

        # 4. 构建与接口完全相同的返回结构
        api_response = APIResponse(
            code=200,
            message="ok",
            data=ExecuteResponseData(**result)
        )

        # 5. 转换为字典
        response_dict = {
            "code": api_response.code,
            "message": api_response.message,
            "data": {
                "run_id": api_response.data.run_id,
                "trace_id": api_response.data.trace_id,
                "output": api_response.data.output,
                "logs": api_response.data.logs,
                "success": api_response.data.success
            }
        }

        # 6. 保存执行结果（使用run_id作为文件名）
        result_file = save_execution_result(response_dict, api_response.data.run_id)
        logger.info(f"执行结果已保存: {result_file}")

        # 7. 记录执行摘要
        logger.info("=== 执行摘要 ===")
        logger.info(f"Run ID: {response_dict['data']['run_id']}")
        logger.info(f"Trace ID: {response_dict['data']['trace_id']}")
        logger.info(f"执行成功: {response_dict['data']['success']}")
        logger.info(f"输出节点: {request.flow_json.output_node}")

        # 记录每个节点的执行状态
        for log in response_dict['data']['logs']:
            status_text = "成功" if log['status'] == 'success' else "失败" if log['status'] == 'fail' else "跳过"
            logger.info(f"节点 {log['node']} - 状态: {status_text} - 耗时: {log['latency_ms']}ms")

        return response_dict

    except Exception as e:
        logger.error(f"执行过程中发生错误: {e}")
        from app.core.executor.state import gen_run_id
        error_run_id = gen_run_id()

        # 保存错误信息
        error_result = {
            "code": 500,
            "message": str(e),
            "data": {
                "run_id": error_run_id,
                "trace_id": "direct-execution",
                "output": {},
                "logs": [],
                "success": False,
                "error": str(e)
            }
        }
        error_file = save_execution_result(error_result, error_run_id)
        logger.error(f"执行结果已保存: {error_file}")
        raise


if __name__ == "__main__":
    try:
        result = asyncio.run(run())
        print("\n" + "=" * 50)
        print("执行完成！")
        print("=" * 50)
        print(f"结果文件: logs/{result['data']['run_id']}.json")
        print(f"执行成功: {result['data']['success']}")
        print(f"输出内容: {json.dumps(result['data']['output'], ensure_ascii=False, indent=2)}")
    except Exception as e:
        print(f"执行失败: {e}")
        sys.exit(1)