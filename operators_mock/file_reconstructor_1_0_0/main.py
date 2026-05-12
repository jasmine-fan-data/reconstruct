"""平台算子入口"""

import json
from pathlib import Path
from typing import Any, Dict

from gen_annotator import run_operator_task
from log import init_logger
from response import ResponseCode, ResponseMessage, error_response, success_response


logger = init_logger(name="file_reconstructor_operator")


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子标准入口，自动路由单任务或目录前缀批量任务。"""
    try:
        result = run_operator_task(inputs)
        return success_response(result)
    except ValueError as exc:
        logger.warning("invalid operator input: %s", exc)
        return error_response(str(exc), code=ResponseCode.BAD_REQUEST, data={})
    except Exception as exc:
        logger.exception("operator run failed")
        return error_response(f"{ResponseMessage.INTERNAL_ERROR}: {exc}", code=ResponseCode.INTERNAL_ERROR, data={})


if __name__ == "__main__":
    demo_inputs = {
        "task_id": "file-reconstruct-debug",
        "raw_uri": "obs://kep/reconstruct_test/raw/",
        "parsed_uri": "obs://kep/reconstruct_test/parsed/",
        "output_uri": "obs://kep/reconstructed",
        "obs_config": {
            "endpoint": "http://172.18.132.71:9000",
            "access_key": "minioadmin",
            "secret_key": "transwarp123",
            "bucket": "kep",
            "temp_root": "temp",
            "keep_temp_on_failure": True,
            "keep_temp_on_success": True,
            "ssl_verify": False,
        },
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "Bearer sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "vl_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "Bearer sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-VL-32B-Instruct"
        },
    }
    print(json.dumps(run(demo_inputs), ensure_ascii=False, indent=2))
