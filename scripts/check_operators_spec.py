# -*- coding: utf-8 -*-

import yaml
import os
from typing import Any, Dict, List, Optional


# 必须存在的顶层字段
REQUIRED_TOP_FIELDS = {"operator_name", "operator_desc", "operator_version", "input_params", "output_params"}

# 输入输出参数中必须存在的字段
REQUIRED_PARAM_FIELDS = {"param_id", "param_name", "desc", "data_type", "type", "options"}

# 允许的 type 枚举值
ALLOWED_TYPES = {
    "TYPE_NUMBER",
    "TYPE_INPUT",
    "TYPE_TEXTAREA",
    "TYPE_SELECT",
    "TYPE_RADIO",
    "TYPE_CHECKBOX",
    "TYPE_FORM_LIST",
    "TYPE_FORM_OBJECT"
}

# 允许的 data_type 值
ALLOWED_DATA_TYPES = {"integer", "string", "float", "boolean", "array", "object"}


def load_yaml(file_path: str) -> Optional[Dict[str, Any]]:
    """加载 YAML 文件"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        print(f"错误: 无法加载 YAML 文件 {file_path}: {e}")
        return None


def check_top_level(data: Dict[str, Any]) -> bool:
    """检查顶层结构"""
    ok = True
    for field in REQUIRED_TOP_FIELDS:
        if field not in data:
            print(f"错误: 缺少顶层字段: {field}")
            ok = False
    return ok


def check_param(param: Dict[str, Any], context: str, is_input_param: bool = True) -> bool:
    """检查单个参数（支持递归嵌套）

    Args:
        param: 参数字典
        context: 上下文路径
        is_input_param: 是否为输入参数（True表示输入参数，False表示输出参数）
    """
    ok = True

    # 检查必填字段
    for field in REQUIRED_PARAM_FIELDS:
        if field not in param:
            print(f"错误: [{context}] 参数缺少字段: {field}")
            ok = False

    # 检查 type 是否在允许范围内
    param_type = param.get("type")
    if param_type and param_type not in ALLOWED_TYPES:
        print(f"错误: [{context}] 参数 type '{param_type}' 不在允许的枚举中")
        ok = False

    # 检查 data_type 是否在允许范围内
    data_type = param.get("data_type")
    if data_type and data_type not in ALLOWED_DATA_TYPES:
        print(f"错误: [{context}] 参数 data_type '{data_type}' 不在允许的枚举中")
        ok = False

    # 检查 number_range（仅当 type 为 TYPE_NUMBER 且是输入参数时有效）
    if param_type == "TYPE_NUMBER" and is_input_param:
        number_range = param.get("number_range")
        if number_range and isinstance(number_range, dict):
            if "min" not in number_range or "max" not in number_range:
                print(f"警告: [{context}] number_range 应包含 min 和 max 键")
        elif not number_range:
            print(f"警告: [{context}] TYPE_NUMBER 参数建议提供 number_range")

    # 对于输出参数的TYPE_NUMBER类型，不要求number_range
    elif param_type == "TYPE_NUMBER" and not is_input_param:
        # 输出参数的TYPE_NUMBER类型不需要number_range，跳过检查
        pass

    # 检查 options（仅当 type 为 TYPE_SELECT 或 TYPE_RADIO 时有效）
    if param_type in ["TYPE_SELECT", "TYPE_RADIO", "TYPE_CHECKBOX"]:
        options = param.get("options", [])
        if not isinstance(options, list):
            print(f"错误: [{context}] options 应为列表")
            ok = False
        else:
            for opt in options:
                if not isinstance(opt, dict) or "name" not in opt or "value" not in opt:
                    print(f"错误: [{context}] 每个 option 应为包含 name 和 value 的字典")
                    ok = False

    # 检查 items（嵌套参数，仅当 type 为 TYPE_FORM_LIST 时有效）
    if param_type == "TYPE_FORM_LIST":
        items = param.get("items", [])
        if not isinstance(items, list):
            print(f"错误: [{context}] items 应为列表")
            ok = False
        else:
            for idx, item in enumerate(items):
                if not isinstance(item, dict):
                    print(f"错误: [{context}] items[{idx}] 应为字典")
                    ok = False
                else:
                    # 递归检查子项时，传递相同的is_input_param值
                    item_ok = check_param(item, f"{context}.items[{idx}]", is_input_param)
                    if not item_ok:
                        ok = False

    # 仅对输入参数检查 default_value 类型是否与 data_type 匹配
    if is_input_param and "default_value" in param:
        dv = param["default_value"]
        dt = param.get("data_type")
        if dt == "array" and not isinstance(dv, list):
            print(f"警告: [{context}] default_value 应为列表，因为 data_type 为 array")
        elif dt == "string" and not isinstance(dv, str):
            print(f"警告: [{context}] default_value 应为字符串，因为 data_type 为 string")
        elif dt == "number" and not isinstance(dv, (int, float)):
            print(f"警告: [{context}] default_value 应为数字，因为 data_type 为 number")
        elif dt == "boolean" and not isinstance(dv, bool):
            print(f"警告: [{context}] default_value 应为布尔值，因为 data_type 为 boolean")

    return ok


def check_params_list(params: List[Dict[str, Any]], context: str, is_input_param: bool = True) -> bool:
    """检查参数列表

    Args:
        params: 参数列表
        context: 上下文路径
        is_input_param: 是否为输入参数
    """
    ok = True
    for idx, param in enumerate(params):
        if not isinstance(param, dict):
            print(f"错误: [{context}] 参数[{idx}] 应为字典")
            ok = False
        else:
            param_ok = check_param(param, f"{context}[{idx}].{param.get('param_id', '?')}", is_input_param)
            if not param_ok:
                ok = False
    return ok


def validate_operator_yml(file_path: str) -> bool:
    """验证单个算子描述文件"""
    print(f"开始验证文件: {file_path}")
    data = load_yaml(file_path)

    if data is None:
        return False

    if not isinstance(data, dict):
        print("错误: 文件内容不是一个字典")
        return False

    # 检查顶层结构
    if not check_top_level(data):
        return False

    # 检查 input_params（is_input_param=True）
    input_params = data.get("input_params", [])
    if not isinstance(input_params, list):
        print("错误: input_params 应为列表")
        return False
    if not check_params_list(input_params, "input_params", is_input_param=True):
        return False

    # 检查 output_params（is_input_param=False）
    output_params = data.get("output_params", [])
    if not isinstance(output_params, list):
        print("错误: output_params 应为列表")
        return False
    if not check_params_list(output_params, "output_params", is_input_param=False):
        return False

    print(f"文件 {os.path.basename(file_path)} 格式检查通过")
    return True


def check_directory_structure(operator_dir: str) -> bool:
    """检查算子目录结构"""
    ok = True

    # 检查必需的文件
    required_files = ['main.py', 'operator.yml']
    for file_name in required_files:
        file_path = os.path.join(operator_dir, file_name)
        if not os.path.exists(file_path):
            print(f"错误: 缺少必需文件: {file_name}")
            ok = False

    # 检查是否有 Python 文件
    python_files = [f for f in os.listdir(operator_dir) if f.endswith('.py')]
    if not python_files:
        print("警告: 没有找到 Python 实现文件")

    return ok


def validate_operator_package(operator_dir: str) -> bool:
    """验证指定的算子包目录"""
    print(f"开始验证算子包目录: {operator_dir}")

    if not os.path.exists(operator_dir):
        print(f"错误: 目录不存在: {operator_dir}")
        return False

    if not os.path.isdir(operator_dir):
        print(f"错误: 不是目录: {operator_dir}")
        return False

    # 检查目录结构
    if not check_directory_structure(operator_dir):
        return False

    # 验证 operator.yml 文件
    yml_file = os.path.join(operator_dir, "operator.yml")
    if not os.path.exists(yml_file):
        print(f"错误: 缺少 operator.yml 文件")
        return False

    yml_result = validate_operator_yml(yml_file)

    # 检查 main.py 文件
    main_file = os.path.join(operator_dir, "main.py")
    if os.path.exists(main_file):
        with open(main_file, 'r', encoding='utf-8') as f:
            content = f.read()
            if 'def run(' not in content:
                print("警告: main.py 中没有找到 run() 函数")
    else:
        print("错误: 缺少 main.py 文件")
        return False

    return yml_result


if __name__ == "__main__":

    # 指定要检测的算子包目录
    BASE_DIR = "../operators_mock"
    operator_packages = [
        # 知识问答
        f"{BASE_DIR}/query_rewriter_1_0_0",
        f"{BASE_DIR}/intent_classifier_1_0_0",
        f"{BASE_DIR}/hybrid_retriever_1_0_0",
        f"{BASE_DIR}/faq_retriever_1_0_0",
        f"{BASE_DIR}/doc_reranker_1_0_0",
        f"{BASE_DIR}/data_filter_1_0_0",
        f"{BASE_DIR}/answer_aggregator_1_0_0",
        # 指标问答
        f"{BASE_DIR}/index_query_caller_1_0_0",
        f"{BASE_DIR}/entity_extractor_1_0_0",
        f"{BASE_DIR}/index_mapper_1_0_0",
        f"{BASE_DIR}/function_caller_1_0_0",
        f"{BASE_DIR}/parameter_normalizer_1_0_0",
        f"{BASE_DIR}/result_formatter_1_0_0",
        # 多模态与分析
        f"{BASE_DIR}/doc_meta_searcher_1_0_0",
        f"{BASE_DIR}/generic_knowledge_retriever_1_0_0",
        f"{BASE_DIR}/image_generator_1_0_0",
        f"{BASE_DIR}/ner_extractor_1_0_0",
        f"{BASE_DIR}/text_analyzer_1_0_0",
        f"{BASE_DIR}/text_summarizer_1_0_0",
        f"{BASE_DIR}/tts_generator_1_0_0",
        f"{BASE_DIR}/deep_researcher_1_0_0",
        f"{BASE_DIR}/result_table_formatter_1_0_0",
        # 数据加工类别
        f"{BASE_DIR}/entity_normalizer_1_0_0",
        f"{BASE_DIR}/structured_extractor_1_0_0",
        f"{BASE_DIR}/unit_normalizer_1_0_0",
        f"{BASE_DIR}/date_normalizer_1_0_0",
        f"{BASE_DIR}/data_transformer_1_0_0",
        f"{BASE_DIR}/text_corrector_1_0_0",
        f"{BASE_DIR}/text_polisher_1_0_0",
        f"{BASE_DIR}/text_completer_1_0_0",
        f"{BASE_DIR}/text_style_transfer_1_0_0",
        f"{BASE_DIR}/generic_filter_1_0_0",
        f"{BASE_DIR}/safety_guardrails_1_0_0",
        f"{BASE_DIR}/prompt_generator_1_0_0",
        f"{BASE_DIR}/query_expander_1_0_0",
        f"{BASE_DIR}/image_parser_1_0_0",
        f"{BASE_DIR}/http_caller_1_0_0",
        f"{BASE_DIR}/database_querier_1_0_0",
        f"{BASE_DIR}/base_llm_caller_1_0_0",
        f"{BASE_DIR}/faq_generator_1_0_0",
        f"{BASE_DIR}/knowledge_generator_1_0_0"
    ]

    if not operator_packages:
        print("错误: 未指定任何算子包目录")

    all_passed = True
    for operator_dir in operator_packages:
        print(f"{'-' * 60}")
        op_name = os.path.basename(operator_dir)
        print(f"验证算子包: {op_name}")
        print(f"目录路径: {operator_dir}")

        if not validate_operator_package(operator_dir):
            all_passed = False
        else:
            print(f"算子包 '{op_name}' 验证通过")

    print(f"{'=' * 60}")
    if all_passed:
        print("所有算子包验证通过")
    else:
        print("部分算子包验证失败")