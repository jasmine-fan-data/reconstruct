import asyncio
import json
import sys
from pathlib import Path

# 设置路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.models.flow_schema import ExecuteRequest, FlowJson, APIResponse, ExecuteResponseData
from app.core.executor.executor import FlowExecutor


async def run():
    """直接执行流程"""
    # 1. 加载配置
    config_file = project_root / "tests" / "langgraph_flow.json"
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

    # 3. 执行（与接口完全一样的逻辑）
    executor = FlowExecutor(request.flow_json, request.inputs, request.trace_id)
    result = await executor.execute()

    # 4. 构建与接口完全相同的返回结构
    api_response = APIResponse(
        code=200,
        message="ok",
        data=ExecuteResponseData(**result)
    )

    # 5. 转换为字典并打印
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

    return response_dict


if __name__ == "__main__":
    result = asyncio.run(run())
    print(json.dumps(result, ensure_ascii=False, indent=2))