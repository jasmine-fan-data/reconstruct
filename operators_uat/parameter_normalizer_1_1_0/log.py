    # -*- coding: utf-8 -*-

import logging
import sys
import functools
import json

# 配置日志
logger = logging.getLogger("parameter_normalizer")
logger.setLevel(logging.INFO)
logger.propagate = False

# 创建控制台处理器
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)

# 设置日志格式
formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
console_handler.setFormatter(formatter)

# 添加处理器到日志记录器
if not logger.handlers:
    logger.addHandler(console_handler)


# 函数日志配置注册表: 函数名 -> (入参提示, 出参提示, 错误提示)
TRACE_LOG_CONFIG = {
    # Hybase_retrieve_func
    "embedding_module": ("embedding入参", "embedding出参", "embedding错误"),
    "Hybase_retrieve": ("向量库召回入参", "向量库召回出参", "向量库召回错误"),
    # core
    "_input_formatter": ("入参格式化入参", "入参格式化出参", "入参处理错误"),
    "_output_formatter": ("出参格式化入参", "出参格式化出参", "出参处理错误"),
    "normalizer_router": ("标准化路由入参", "标准化路由出参", "标准化错误"),
    # cwfx_normalizer
    "cwfx_param_std": ("cwfx场景stage1入参", "cwfx场景stage1出参", "cwfx场景stage1错误"),
    "cwfx_param_std_stage_2": ("cwfx场景stage2入参", "cwfx场景stage2出参", "cwfx场景stage2错误"),
    # cwfxkq_normalizer
    "cwfxkq_param_std": ("cwfxkq场景stage1入参", "cwfxkq场景stage1出参", "cwfxkq场景stage1错误"),
    "cwfxkq_param_std_stage_2": ("cwfxkq场景stage2入参", "cwfxkq场景stage2出参", "cwfxkq场景stage2错误"),
    # jg_normalizer
    "jg_param_std": ("jg场景stage1入参", "jg场景stage1出参", "jg场景stage1错误"),
    "jg_param_std_stage_2": ("jg场景stage2入参", "jg场景stage2出参", "jg场景stage2错误"),
    # tj_ty_normalizer
    "tj_ty_param_std": ("tj_ty场景stage1入参", "tj_ty场景stage1出参", "tj_ty场景stage1错误"),
    "tj_ty_param_std_stage_2": ("tj_ty场景stage2入参", "tj_ty场景stage2出参", "tj_ty场景stage2错误"),
    "decrypt_license":("解析证书入参", "解析证书出参", "解析证书错误"),
    "_build_entities_mapping":("提取entities_mapping入参", "提取entities_mapping出参", "提取entities_mapping错误"),
}


def trace_log(func):
    """
    日志追踪装饰器，根据函数名从TRACE_LOG_CONFIG获取配置
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        func_name = func.__name__
        # 从注册表获取配置，默认值
        input_msg, output_msg, error_msg = TRACE_LOG_CONFIG.get(
            func_name, (f"{func_name}入参", f"{func_name}出参", f"{func_name}处理错误")
        )

        # 打印入参
        try:
            args_str = json.dumps(args, ensure_ascii=False, indent=4, default=str)
        except:
            args_str = str(args)[:2000]
        try:
            kwargs_str = json.dumps(kwargs, ensure_ascii=False,indent=4, default=str)[:2000]
        except:
            kwargs_str = str(kwargs)[:2000]
        logger.info(f"[{func_name}] {input_msg}: args={args_str}, kwargs={kwargs_str}")

        try:
            result = func(*args, **kwargs)
            # 打印出参
            try:
                result_str = json.dumps(result, ensure_ascii=False, default=str)[:2000]
            except:
                result_str = str(result)[:2000]
            logger.info(f"[{func_name}] {output_msg}: {result_str}")
            return result
        except Exception as e:
            logger.exception(f"[{func_name}] {error_msg}: {e}")
            raise
    return wrapper
