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
        

        # 复杂结构的pdf研报
        "task_id": "debug-0630-光大",
        "raw_uri": "obs://kep/reconstruct_test/raw/光大.pdf",
        "parsed_uri": "obs://kep/reconstruct_test/parsed/光大.jsonl",
        "output_uri": "obs://kep/reconstructed/光大_结果.docx",

        # 有层级结构的docx，层级较少
        # "通过：无硬失败项，切片内容相似度 0.957578 达到直接通过阈值 0.85。"
        # "task_id": "debug-0626-互联网保险业务监管办法",
        # "raw_uri": "obs://kep/reconstruct_test/raw/互联网保险业务监管办法.docx",
        # "parsed_uri": "obs://kep/reconstruct_test/parsed/互联网保险业务监管办法.json",
        # "output_uri": "obs://kep/reconstructed/互联网保险业务监管办法_结果.docx",
 
        # 文本型pdf
        # "task_id": "debug-0629-中国煤炭行业展望2024年1月",
        # "raw_uri": "obs://kep/reconstruct_test/raw/中国煤炭行业展望2024年1月.pdf",
        # "parsed_uri": "obs://kep/reconstruct_test/parsed/中国煤炭行业展望2024年1月.jsonl", # ocr版本
        # # "parsed_uri": "obs://kep/reconstruct_test/parsed/中国煤炭行业展望2024年1月_(1).jsonl", #快速解析版本
        # "output_uri": "obs://kep/reconstructed/中国煤炭行业展望2024年1月_结果.docx",


        # 扫描版pdf
        # "raw_uri": "obs://kep/reconstruct_test/raw/scanned_中国煤炭行业展望2024年1月.pdf",
        # "parsed_uri": "obs://kep/reconstruct_test/parsed/scanned_中国煤炭行业展望2024年1月.jsonl",
        # "output_uri": "obs://kep/reconstructed/scanned_中国煤炭行业展望2024年1月_结果.docx",


        # 有层级结构的docx
        # "raw_uri": "obs://kep/reconstruct_test/raw/Waterdrop使用手册.docx",
        # "parsed_uri": "obs://kep/reconstruct_test/parsed/Waterdrop使用手册.jsonl",
        # "output_uri": "obs://kep/reconstructed/Waterdrop使用手册_结果.docx",

        # 无层级结构的docx
        # "raw_uri": "obs://kep/reconstruct_test/raw/关于对XX县20XX年度反腐倡廉建设工作情况的考核报告.docx",
        # "parsed_uri": "obs://kep/reconstruct_test/parsed/关于对XX县20XX年度反腐倡廉建设工作情况的考核报告.jsonl",
        # "output_uri": "obs://kep/reconstructed/关于对XX县20XX年度反腐倡廉建设工作情况的考核报告_结果.docx",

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
            "api_key": "Bearer sk-rtznvqwmfvithfpwesslzpdwpygzheocwezrydmvmvvzpecj",
            "model_name": "Qwen/Qwen3-32B",
            # "base_url": "https://llmops.transwarp.io/vibecoding/v1/chat/completions",
            # "api_key": "Bearer llmops-jiaminfan01-bba8f760a93105c5c9d10c6dd32ee566",
            # "model_name": "openai/qwen3.6-35b-a3b"
            # "timeout":300,
            # "uid":111,
            # "gid":222

        },
        "vl_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "Bearer sk-rtznvqwmfvithfpwesslzpdwpygzheocwezrydmvmvvzpecj",
            "model_name": "Qwen/Qwen3-VL-32B-Instruct",
            "timeout":120,
            # "uid":111,
            # "gid":222
            "max_concurrency": "5",
            "full_pdf_timeout": "1800"
        },
    }
    print(json.dumps(run(demo_inputs), ensure_ascii=False, indent=2))
