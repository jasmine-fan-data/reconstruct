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
        # "task_id": "test_task_id_001",
        # "raw_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jgfl7r8hra595u3al0/raw/仓储物流行业分析月报（2025年11月）.docx",
        # "parsed_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jgfl7r8hra595u3al0/parsed/d7jgfpnr8hra595u3aqg/仓储物流行业分析月报（2025年11月）/仓储物流行业分析月报（2025年11月）.json",
        # "output_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jgfl7r8hra595u3al0/reconstruct/仓储物流行业分析月报（2025年11月）_结果.docx",
        # "raw_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d76c1dnr8hr7k8p66qrg/raw/W60223_上信红宝石6652-11第223期_风险揭示文件_1772605331654.pdf",
        # "parsed_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d76c1dnr8hr7k8p66qrg/parsed/d7864rvr8hr7k8p67nj0/W60223_上信红宝石6652-11第223期_风险揭示文件_1772605331654/W60223_上信红宝石6652-11第223期_风险揭示文件_1772605331654.json",
        # "output_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d76c1dnr8hr7k8p66qrg/reconstruct/W60223_上信红宝石6652-11第223期_风险揭示文件_1772605331654_结果.docx",
        "raw_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jhbu7r8hra595u3b40/raw/20260421-001-存量QA.docx",  
        "parsed_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jhbu7r8hra595u3b40/parsed/d7jhc2fr8hra595u3b50/20260421-001-存量QA/20260421-001-存量QA.json", 
        "output_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jhbu7r8hra595u3b40/ai_resp/20260421-001-存量QA_结果.docx",
        # "raw_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d76c1dnr8hr7k8p66qn0/raw/D60671_华鑫证券鑫享盈增利12M04号集合资产管理计划_风险揭示文件_1772186325437.pdf",
        # "parsed_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d76c1dnr8hr7k8p66qn0/parsed/d785eu7r8hr7k8p67n3g/D60671_华鑫证券鑫享盈增利12M04号集合资产管理计划_风险揭示文件_1772186325437/D60671_华鑫证券鑫享盈增利12M04号集合资产管理计划_风险揭示文件_1772186325437.json",
        # "output_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d76c1dnr8hr7k8p66qn0/reconstruct/D60671_华鑫证券鑫享盈增利12M04号集合资产管理计划_风险揭示文件_1772186325437_结果.docx",
        # "raw_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d76c1dnr8hr7k8p66rf0/raw/T1E805_华润信托·宽德睿赢1000指增1号集合资金信托计划_电子合同文件_1768385832445.pdf",
        # "parsed_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d76c1dnr8hr7k8p66rf0/parsed/d7867tvr8hr7k8p67nmg/T1E805_华润信托·宽德睿赢1000指增1号集合资金信托计划_电子合同文件_1768385832445/T1E805_华润信托·宽德睿赢1000指增1号集合资金信托计划_电子合同文件_1768385832445.json",
        # "output_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7fiptnr8hr7k8p67u40/reconstruct/T1E805_华润信托·宽德睿赢1000指增1号集合资金信托计划_电子合同文件_1768385832445_结果.docx",
        # "raw_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jgfl7r8hra595u3ajg/raw/5G行业分析月报（2025年11月）.docx",
        # "parsed_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jgfl7r8hra595u3ajg/parsed/d7jgfpfr8hra595u3ap0/5G行业分析月报（2025年11月）/5G行业分析月报（2025年11月）.json",
        # "output_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7jgfl7r8hra595u3ajg/reconstruct/5G行业分析月报（2025年11月）_结果.docx",
        # "raw_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7fo4tnr8hr7k8p67usg/raw/IBM System360大型机：改写计算机与金融行业的划时代创举.docx",
        # "parsed_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7fo4tnr8hr7k8p67usg/parsed/d7fo62vr8hr7k8p67v40/IBM System360大型机：改写计算机与金融行业的划时代创举/IBM System360大型机：改写计算机与金融行业的划时代创举.json",
        # "output_uri": "obs://kep-kf-bucket-dev/sfs/tenants/kep-uat-assets/projs/kep/cvat/asset-file/d7fo4tnr8hr7k8p67usg/reconstruct/IBM System360大型机：改写计算机与金融行业的划时代创举_结果.docx",
        "obs_config": {
             "endpoint": "obs.sh-dev.oshxccloud.spdbdev.com",
             "access_key": "TVSCWO7J2XBQJXPWC48D",
             "secret_key": "vB2gogiJWn3DOzfg0HYjEYosa5VV0oqor3BmMsgt",
             "bucket": "kep-kf-bucket-dev",
             "temp_root": "temp",
             "keep_temp_on_failure": True,
             "keep_temp_on_success": True,
             "ssl_verify": False
        },   
        "llm_service": {
             "base_url": "http://msmpllm-xc.spdb.com:8080/4a0raz/v1/chat/completions",
             "api_key": "ytbrzcfkhc1nwpx0mja504hxo05nrsqu",
             "model_name": "qwen3-32b",
            #  "uid":"222",
            #  "gid":"111"
        },
         "vl_service": {
              "base_url": "http://msmpllm-xc.spdb.com:8080/fsz66i/v1/chat/completions",
              "api_key": "e0cd650077184e7f89be093055d3e785",
              "model_name": "qwen25-vl",
            #   "uid":"222",
            #   "gid":"111",
              "timeout": "120",
              "max_concurrency": "5",
              "full_pdf_timeout": "1800"

        }
    }
    print(json.dumps(run(demo_inputs), ensure_ascii=False, indent=2))
