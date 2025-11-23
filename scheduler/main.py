import asyncio
import json
import sys
import logging
import uuid
import time
from pathlib import Path

# 设置路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.models.flow_schema import ExecuteRequest, FlowJson, TemplateInfo
from app.core.executor.executor import FlowExecutor
from app.core.operator_loader import load_operator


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
    result_dir = project_root / output_dir
    result_dir.mkdir(exist_ok=True)
    result_file = result_dir / f"{run_id}.json"
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return str(result_file)


def _bool_from_any(value: any, default: bool = False) -> bool:
    """
    将各种形式的布尔配置统一转换为 bool。
    支持: True/False, "true"/"false", 1/0 等。
    """
    if isinstance(value, bool):
        return value
    if value is None:
        return default

    s = str(value).strip().lower()
    if s in {"1", "true", "yes", "y", "on"}:
        return True
    if s in {"0", "false", "no", "n", "off"}:
        return False
    return default


def _detect_stream_flag(inputs: dict) -> bool:
    """
    根据 inputs 中的配置判断是否走流式。

    约定：
    - 从 inputs.answer_aggregator.llm_service.stream 读取；
    """
    try:
        cfg = inputs or {}
        agg_cfg = cfg.get("answer_aggregator") or {}
        llm_cfg = agg_cfg.get("llm_service") or {}
        stream = llm_cfg.get("stream", False)
        return _bool_from_any(stream, default=False)
    except Exception as e:
        logging.warning(f"解析 stream 配置出错，按非流式处理: {e}")
        return False


async def execute_non_streaming(executor: FlowExecutor):
    """执行非流式流程"""
    result = await executor.execute()
    return {
        "code": 200,
        "message": "ok",
        "data": result
    }


async def execute_streaming(executor: FlowExecutor, inputs: dict):
    """执行流式流程 - 使用与接口相同的逻辑"""
    # 先预跑前置节点，跳过答案聚合算子本身
    agg_node, agg_inputs = await executor.prepare_for_streaming_answer()
    if not agg_node or not agg_inputs:
        # 没命中答案聚合节点（比如流程提前结束），兜底回退为非流式，避免 500
        logging.warning("流式模式未命中答案聚合节点，回退为非流式执行。")
        return await execute_non_streaming(executor)

    # 确保下游算子拿到的是 stream=True，按流式逻辑处理
    llm_cfg = agg_inputs.get("llm_service")
    if isinstance(llm_cfg, dict):
        llm_cfg["stream"] = True

    # 通过和 NodeRunner 一样的方式加载算子入口
    operator = load_operator(agg_node.operator_id)
    logging.info(
        f"流式模式命中的答案聚合节点: {agg_node.name} ({agg_node.id}), operator_id={agg_node.operator_id}"
    )
    logging.info(f"流式模式下聚合节点实际入参: {agg_inputs}")

    # 调用算子入口（run/main），内部会根据 llm_service.stream 决定返回 dict 还是生成器
    op_result = operator(agg_inputs)

    # 如果算子入口是 async def，需要先 await 一下拿到真正结果
    if hasattr(op_result, "__await__"):
        op_result = await op_result

    # 处理流式结果：收集所有chunk并转换为非流式格式
    collected_content = ""
    final_result = None

    if hasattr(op_result, "__aiter__"):
        # 异步生成器
        async for chunk in op_result:
            if chunk == "[DONE]" or (isinstance(chunk, str) and "data: [DONE]" in chunk):
                break

            # 处理SSE格式数据
            if isinstance(chunk, str) and chunk.startswith("data: "):
                json_str = chunk[6:].strip()  # 去掉 "data: " 前缀
                if json_str and json_str != "[DONE]":
                    try:
                        chunk_data = json.loads(json_str)
                        # 提取content内容
                        if (chunk_data.get("choices") and
                                len(chunk_data["choices"]) > 0 and
                                chunk_data["choices"][0].get("delta")):
                            content = chunk_data["choices"][0]["delta"].get("content", "")
                            if content:
                                collected_content += content
                        # 保存最后一个有效chunk作为最终结果
                        final_result = chunk_data
                    except json.JSONDecodeError:
                        logging.warning(f"无法解析SSE数据: {json_str}")
            else:
                # 非SSE格式，直接使用
                final_result = chunk

    elif hasattr(op_result, "__iter__") and not isinstance(op_result, (dict, str)):
        # 同步生成器
        for chunk in op_result:
            if chunk == "[DONE]" or (isinstance(chunk, str) and "data: [DONE]" in chunk):
                break

            # 处理SSE格式数据
            if isinstance(chunk, str) and chunk.startswith("data: "):
                json_str = chunk[6:].strip()  # 去掉 "data: " 前缀
                if json_str and json_str != "[DONE]":
                    try:
                        chunk_data = json.loads(json_str)
                        # 提取content内容
                        if (chunk_data.get("choices") and
                                len(chunk_data["choices"]) > 0 and
                                chunk_data["choices"][0].get("delta")):
                            content = chunk_data["choices"][0]["delta"].get("content", "")
                            if content:
                                collected_content += content
                        # 保存最后一个有效chunk作为最终结果
                        final_result = chunk_data
                    except json.JSONDecodeError:
                        logging.warning(f"无法解析SSE数据: {json_str}")
            else:
                # 非SSE格式，直接使用
                final_result = chunk
    else:
        # 非生成器，直接使用结果
        final_result = op_result

    # 构建非流式格式的结果
    if final_result and isinstance(final_result, dict):
        # 如果有收集到完整内容，构建非流式格式
        if collected_content and final_result.get("choices"):
            # 构建非流式格式的响应
            non_streaming_result = {
                "id": final_result.get("id", ""),
                "object": "chat.completion",
                "created": final_result.get("created", 0),
                "model": final_result.get("model", ""),
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": collected_content,
                            "reference": final_result.get("choices", [{}])[0].get("delta", {}).get("reference", [])
                        },
                        "finish_reason": final_result.get("choices", [{}])[0].get("finish_reason", "stop")
                    }
                ],
                "usage": final_result.get("usage", {}),
                "system_fingerprint": final_result.get("system_fingerprint", "")
            }
            final_result = {
                "code": 200,
                "msg": "请求成功",
                "data": non_streaming_result
            }
        else:
            # 如果没有收集到内容，保持原格式但修改object
            if final_result.get("object") == "chat.completion.chunk":
                final_result["object"] = "chat.completion"
            final_result = {
                "code": 200,
                "msg": "请求成功",
                "data": final_result
            }
    elif isinstance(final_result, str):
        # 如果是字符串结果，包装成标准格式
        final_result = {
            "code": 200,
            "msg": "请求成功",
            "data": {
                "content": final_result
            }
        }

    logging.info(f"流式结果转换完成，收集内容长度: {len(collected_content)}")
    logging.info(f"最终结果: {json.dumps(final_result, ensure_ascii=False, indent=2)}")

    # 存储节点输出到上下文
    executor.ctx.set_node_output(agg_node.id, final_result)

    # 构建最终结果
    output_node_id = agg_node.id
    total_duration_ms = executor._calculate_total_duration_ms()
    execution_status = "success" if all(log.get("status") != "fail" for log in executor.logs) else "fail"

    # 获取模板信息
    template_info = executor._get_template_info()

    # 收集最终结果
    from app.core.executor.result_collector import ResultCollector
    result = ResultCollector.collect(
        executor.run_id,
        executor.trace_id,
        output_node_id,
        executor.ctx,
        executor.logs,
        executor.start_time,
        executor.end_time,
        executor.original_input,
        execution_status,
        total_duration_ms,
        template_info
    )

    logging.info("===== 流式流程结束 =====")
    if executor.template:
        template_name = executor.template.get('name') if isinstance(executor.template, dict) else getattr(executor.template, 'name', 'Unknown')
        logging.info(f"模板: {template_name}")
    logging.info(f"最终输出: {result['output']}")
    logging.info(f"执行状态: {execution_status}")
    logging.info(f"开始时间: {executor.start_time}")
    logging.info(f"结束时间: {executor.end_time}")
    logging.info(f"总耗时: {total_duration_ms}ms")

    return {
        "code": 200,
        "message": "ok",
        "data": result
    }


async def run():
    """直接执行流程 - 与接口逻辑完全一致"""

    # 设置日志
    setup_logging()
    logger = logging.getLogger(__name__)

    logger.info("开始执行流程...")

    try:
        trace_id = generate_direct_trace_id()
        logger.info(f"本次执行Trace ID: {trace_id}")

        # 1. 加载配置
        config_file = project_root / "tests" / "langgraph_flow.json"
        # config_file = project_root / "tests" / "langgraph_flow_no_query_rewriter.json"
        logger.info(f"加载配置文件: {config_file}")

        with open(config_file, 'r', encoding='utf-8') as f:
            config_data = json.load(f)

        # 2. 构建请求 - 使用新的模板结构
        template_data = config_data.get("template", {})
        flow_json_data = config_data.get("flow_json", {})
        inputs_data = config_data.get("inputs", {})

        request = ExecuteRequest(
            inputs=inputs_data,
            flow_json=FlowJson(**flow_json_data),
            trace_id=trace_id,
            template=TemplateInfo(**template_data)
        )

        logger.info(f"请求构建完成，Trace ID: {trace_id}，开始执行流程...")

        # 3. 检测流式标志
        is_stream = _detect_stream_flag(request.inputs)
        logger.info(f"本次执行模式: {'stream' if is_stream else 'non-stream'}")

        # 4. 创建执行器
        executor = FlowExecutor(
            request.flow_json,
            request.inputs,
            request.trace_id,
            template=request.template
        )

        logger.info(f"执行器实际使用的Trace ID: {executor.trace_id}")

        # 5. 根据流式标志选择执行方式
        if not is_stream:
            result = await execute_non_streaming(executor)
        else:
            result = await execute_streaming(executor, request.inputs)

        # 6. 保存执行结果
        run_id = result["data"]["run_id"]
        result_file = save_execution_result(result, run_id)
        logger.info(f"执行结果已保存: {result_file}")

        # 7. 记录执行摘要
        data = result["data"]
        logger.info("=== 执行摘要 ===")
        if data.get("template"):
            logger.info(f"模板: {data['template'].get('name', 'Unknown')}")
        logger.info(f"Run ID: {data['run_id']}")
        logger.info(f"Trace ID: {data['trace_id']}")
        logger.info(f"执行状态: {data['status']}")
        logger.info(f"开始时间: {data['start_time']}")
        logger.info(f"结束时间: {data['end_time']}")
        logger.info(f"总耗时: {data['latency_ms']}ms")
        logger.info(f"输出节点: {request.flow_json.output_node}")

        # 记录每个节点的执行状态
        for log in data['logs']:
            status_text = "成功" if log['status'] == 'success' else "失败" if log['status'] == 'fail' else "跳过"
            logger.info(f"节点 {log['node']} - 状态: {status_text} - 耗时: {log['latency_ms']}ms")

        return result

    except Exception as e:
        logger.error(f"执行过程中发生错误: {e}")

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
        error_file = save_execution_result(error_result, error_run_id)
        logger.error(f"执行结果已保存: {error_file}")

        return error_result


if __name__ == "__main__":
    try:
        result = asyncio.run(run())
        print(f"输出内容: {json.dumps(result, ensure_ascii=False, indent=2)}")
    except Exception as e:
        print(f"执行失败: {e}")
        sys.exit(1)