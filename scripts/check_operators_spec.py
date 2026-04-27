# -*- coding: utf-8 -*-

import yaml
import os
from typing import Any, Dict, List, Optional, Tuple


# 必须存在的顶层字段
REQUIRED_TOP_FIELDS = {"operator_name", "operator_desc", "operator_version", "input_params", "output_params"}

# 输入输出参数中必须存在的字段
REQUIRED_PARAM_FIELDS = {"param_id", "param_name", "data_type", "type"}

# 允许的 type 枚举值
ALLOWED_TYPES = {
    "TYPE_NUMBER",
    "TYPE_INPUT",
    "TYPE_TEXTAREA",
    "TYPE_SELECT",
    "TYPE_RADIO",
    "TYPE_CHECKBOX",
    "TYPE_FORM_LIST",
    "TYPE_FORM_OBJECT",
    "TYPE_SWITCH",
}

# 允许的 data_type 值
ALLOWED_DATA_TYPES = {"integer", "string", "float", "boolean", "array", "object"}

# RL-003: data_type -> 允许的 type 映射
DATA_TYPE_ALLOWED_TYPES: Dict[str, set] = {
    "string":  {"TYPE_INPUT", "TYPE_TEXTAREA", "TYPE_SELECT", "TYPE_RADIO", "TYPE_CHECKBOX"},
    "float":   {"TYPE_NUMBER", "TYPE_SELECT", "TYPE_RADIO", "TYPE_CHECKBOX"},
    "integer": {"TYPE_NUMBER", "TYPE_SELECT", "TYPE_RADIO", "TYPE_CHECKBOX"},
    "array":   {"TYPE_FORM_LIST", "TYPE_SELECT", "TYPE_RADIO", "TYPE_CHECKBOX"},
    "object":  {"TYPE_FORM_OBJECT", "TYPE_SELECT", "TYPE_RADIO", "TYPE_CHECKBOX"},
    "boolean": {"TYPE_SWITCH", "TYPE_SELECT", "TYPE_RADIO", "TYPE_CHECKBOX"},
}

# RL-003/006-011: 允许非空 number_range 的 data_type
DATA_TYPES_ALLOWING_NUMBER_RANGE = {"integer", "float"}

# RL-005: 允许携带 options 的 type
TYPES_WITH_OPTIONS = {"TYPE_SELECT", "TYPE_RADIO", "TYPE_CHECKBOX"}

# RL-BUILTIN: 平台内置服务保留参数的结构定义。
# 键为保留的 param_id，值为该服务对象必须包含的子字段 param_id 列表（全部为 string 类型）。
# 当用户定义的参数 param_id 与此处的键匹配时，其结构必须严格符合此定义，
# 不允许缺字段、多字段或修改子字段类型。
BUILTIN_SERVICE_SCHEMAS: Dict[str, List[str]] = {
    "llm_service": ["base_url", "api_key", "model_name"],
    "embedding_service": ["ModelSDKUrl", "SourceSysId", "ConsumerId", "ServiceAdr", "ServiceAction", "ApiName"],
    "rerank_service": ["ModelSDKUrl", "SourceSysId", "ConsumerId", "ServiceAdr", "ServiceAction", "ApiName"],
    "vector_store": ["TRS_DATABASE_HOSTS", "TRS_DATABASE_DB", "TRS_DATABASE_LICENSE"],
}

# 服务对象 param_id 集合，由 BUILTIN_SERVICE_SCHEMAS 派生，保持单一数据源
SERVICE_OBJECT_IDS = set(BUILTIN_SERVICE_SCHEMAS.keys())


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def load_yaml(file_path: str) -> Optional[Dict[str, Any]]:
    """加载 YAML 文件"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        print(f"错误: 无法加载 YAML 文件 {file_path}: {e}")
        return None


def _is_service_object(param_id: Optional[str]) -> bool:
    """判断是否为服务对象参数"""
    return param_id is not None and param_id in SERVICE_OBJECT_IDS


def _validate_option_value_type(option_value: str, data_type: str, path: str) -> Tuple[List[str], List[str]]:
    """
    RL-005: 校验 option 的 value 类型是否与 data_type 一致。
    返回 (errors, warnings)。
    """
    errors: List[str] = []
    if not option_value:
        return errors, []
    if data_type == "integer":
        try:
            int(option_value)
        except (ValueError, TypeError):
            errors.append(f"错误: [{path}] option 的 value 应为整数，因为 data_type 为 integer")
    elif data_type == "float":
        try:
            float(option_value)
        except (ValueError, TypeError):
            errors.append(f"错误: [{path}] option 的 value 应为浮点数，因为 data_type 为 float")
    elif data_type == "boolean":
        if str(option_value).lower() not in ("true", "false"):
            errors.append(f"错误: [{path}] option 的 value 应为布尔值，因为 data_type 为 boolean")
    return errors, []


# ---------------------------------------------------------------------------
# RL-BUILTIN: 内置服务参数结构校验
# ---------------------------------------------------------------------------

def _validate_builtin_service(param: Dict[str, Any], path: str) -> bool:
    """
    RL-BUILTIN: 校验平台内置服务保留参数的结构合法性。

    规则：
      1. data_type 必须为 object
      2. type 必须为 TYPE_SELECT（平台通过下拉选择方式注入服务配置）
      3. items 必须包含且仅包含规定的子字段（不允许缺失或新增）
      4. 每个规定子字段的 data_type 必须为 string
    """
    ok = True
    param_id = param.get("param_id")
    required_fields = BUILTIN_SERVICE_SCHEMAS.get(param_id)
    if required_fields is None:
        return ok

    service_id = param_id

    # 规则1: data_type 必须为 object
    raw_data_type = param.get("data_type")
    data_type = str(raw_data_type).lower() if raw_data_type is not None else None
    if data_type != "object":
        print(f"错误: [{path}] 内置服务参数[{service_id}]的 data_type 必须为 object，不允许修改")
        ok = False

    # 规则2: type 必须为 TYPE_SELECT
    if param.get("type") != "TYPE_SELECT":
        print(f"错误: [{path}] 内置服务参数[{service_id}]的 type 必须为 TYPE_SELECT，不允许修改")
        ok = False

    # 规则3 & 4: items 必须精确匹配规定的子字段集合，且每个子字段 data_type 为 string
    items = param.get("items")
    if not isinstance(items, list) or len(items) == 0:
        print(f"错误: [{path}] 内置服务参数[{service_id}]的 items 不能为空，"
              f"必须包含: {', '.join(required_fields)}")
        return False

    required_set = set(required_fields)

    # 收集实际 item 的 param_id
    actual_item_map: Dict[str, Dict[str, Any]] = {}
    for item in items:
        if isinstance(item, dict) and item.get("param_id"):
            actual_item_map[item["param_id"]] = item

    # 检测缺失的必要子字段
    for required in required_fields:
        if required not in actual_item_map:
            print(f"错误: [{path}] 内置服务参数[{service_id}]缺少必需子字段: {required}")
            ok = False

    # 检测不允许的额外子字段
    for actual in actual_item_map.keys():
        if actual not in required_set:
            print(f"错误: [{path}] 内置服务参数[{service_id}]包含不允许的子字段: {actual}，"
                  f"允许的子字段为: {', '.join(required_fields)}")
            ok = False

    # 检测各规定子字段的 data_type 是否为 string
    for required in required_fields:
        item = actual_item_map.get(required)
        if item is not None:
            item_dt = str(item.get("data_type", "")).lower()
            if item_dt != "string":
                print(f"错误: [{path}.items.{required}] 内置服务参数[{service_id}]的子字段"
                      f"[{required}]的 data_type 必须为 string，不允许修改")
                ok = False

    return ok


# ---------------------------------------------------------------------------
# 顶层结构校验
# ---------------------------------------------------------------------------

def check_top_level(data: Dict[str, Any]) -> bool:
    """检查顶层必填字段"""
    ok = True
    for field in REQUIRED_TOP_FIELDS:
        if field not in data:
            print(f"错误: 缺少顶层字段: {field}")
            ok = False
    return ok


# ---------------------------------------------------------------------------
# 单参数校验
# ---------------------------------------------------------------------------

def check_param(param: Dict[str, Any], context: str, is_input_param: bool = True) -> bool:
    """
    校验单个参数，支持递归嵌套。

    Args:
        param: 参数字典
        context: 路径描述（用于错误信息定位）
        is_input_param: True 表示输入参数，False 表示输出参数
    """
    ok = True

    # --- 必填字段校验 ---
    for field in REQUIRED_PARAM_FIELDS:
        if field not in param or param[field] is None:
            print(f"错误: [{context}] 缺少必填字段: {field}")
            ok = False

    param_id = param.get("param_id")
    if not param_id or not str(param_id).strip():
        print(f"错误: [{context}] param_id 不能为空")
        ok = False

    if not param.get("param_name") or not str(param.get("param_name", "")).strip():
        print(f"错误: [{context}] param_name 不能为空")
        ok = False

    # 统一做小写处理
    raw_data_type = param.get("data_type")
    data_type = str(raw_data_type).lower() if raw_data_type is not None else None
    param_type = param.get("type")

    # --- data_type 枚举校验 ---
    if not data_type or data_type not in ALLOWED_DATA_TYPES:
        print(f"错误: [{context}] data_type '{data_type}' 不在允许的枚举中，"
              f"允许的值: {', '.join(sorted(ALLOWED_DATA_TYPES))}")
        ok = False
        data_type = None

    # --- type 枚举校验 ---
    if not param_type or param_type not in ALLOWED_TYPES:
        print(f"错误: [{context}] type '{param_type}' 不在允许的枚举中，"
              f"允许的值: {', '.join(sorted(ALLOWED_TYPES))}")
        ok = False
        param_type = None

    # --- RL-003: data_type -> type 映射校验 ---
    if data_type and param_type:
        allowed_for_dt = DATA_TYPE_ALLOWED_TYPES.get(data_type, set())
        if param_type not in allowed_for_dt:
            print(f"错误: [{context}] data_type 为 {data_type} 时，type 不允许为 {param_type}，"
                  f"允许的值: {', '.join(sorted(allowed_for_dt))}")
            ok = False

    # --- RL-003 + RL-006~011: number_range 校验（仅输入参数）---
    if is_input_param:
        number_range = param.get("number_range")
        if number_range is not None and number_range != {} and number_range != []:
            if data_type is None or data_type not in DATA_TYPES_ALLOWING_NUMBER_RANGE:
                print(f"错误: [{context}] data_type 为 {data_type} 时，number_range 必须为空")
                ok = False
            else:
                if not isinstance(number_range, dict) \
                        or "min" not in number_range \
                        or "max" not in number_range:
                    print(f"错误: [{context}] number_range 必须包含 min 和 max")
                    ok = False
                else:
                    min_val = number_range.get("min")
                    max_val = number_range.get("max")
                    if not isinstance(min_val, (int, float)) or not isinstance(max_val, (int, float)):
                        print(f"错误: [{context}] number_range 的 min 和 max 必须为数字")
                        ok = False
                    elif data_type == "integer":
                        # 整数精度校验：double 值不得含小数部分
                        if int(min_val) != min_val or int(max_val) != max_val:
                            print(f"错误: [{context}] data_type 为 integer 时，"
                                  f"number_range 的 min 和 max 必须为整数")
                            ok = False

    # --- RL-005: options 校验 ---
    if param_type in TYPES_WITH_OPTIONS:
        options = param.get("options")
        if is_input_param and not _is_service_object(param_id):
            # 输入参数（非服务对象）：必须提供 options，否则报错
            if not options:
                print(f"错误: [{context}] {param_type} 类型必须提供 options")
                ok = False
        elif not is_input_param:
            # 输出参数：建议提供 options，降级为警告
            if not options:
                print(f"警告: [{context}] 输出参数的 {param_type} 类型建议提供 options")

        # RL-005: option 结构 + value 类型一致性校验
        if options:
            if not isinstance(options, list):
                print(f"错误: [{context}] options 应为列表")
                ok = False
            else:
                for j, opt in enumerate(options):
                    opt_path = f"{context}.options[{j}]"
                    if not isinstance(opt, dict) or "name" not in opt or "value" not in opt:
                        print(f"错误: [{opt_path}] 每个 option 应为包含 name 和 value 的字典")
                        ok = False
                    elif data_type and opt.get("value") is not None:
                        errs, _ = _validate_option_value_type(str(opt["value"]), data_type, opt_path)
                        for e in errs:
                            print(e)
                        if errs:
                            ok = False
    else:
        # 非 TYPES_WITH_OPTIONS 有 options 时降级为警告（与 Java 一致）
        options = param.get("options")
        if options:
            print(f"警告: [{context}] type 为 {param_type} 时建议不要提供 options，"
                  f"仅 TYPE_SELECT/TYPE_RADIO/TYPE_CHECKBOX 通常需要 options")

    # --- RL-004: multiple 只有 TYPE_SELECT 可以为 true（仅输入参数）---
    if is_input_param and param.get("multiple") is True and param_type != "TYPE_SELECT":
        print(f"错误: [{context}] 仅 TYPE_SELECT 类型可以设置 multiple 为 true")
        ok = False

    # --- RL-006~011: items 校验 ---
    items = param.get("items")
    has_items = isinstance(items, list) and len(items) > 0

    if param_type == "TYPE_FORM_LIST":
        if not has_items:
            print(f"错误: [{context}] TYPE_FORM_LIST 类型必须提供 items")
            ok = False
    elif param_type == "TYPE_FORM_OBJECT":
        # 输出参数允许 items 为空（与 Java 一致）
        if is_input_param and not has_items:
            print(f"错误: [{context}] TYPE_FORM_OBJECT 类型必须提供 items")
            ok = False
    else:
        # 其他类型有 items 时报错（服务对象豁免）
        if has_items and not _is_service_object(param_id):
            print(f"错误: [{context}] type 为 {param_type} 时 items 必须为空")
            ok = False

    # --- RL-003: default_value 类型校验（仅输入参数）---
    if is_input_param and "default_value" in param and param["default_value"] is not None:
        dv = param["default_value"]
        if data_type == "array" and not isinstance(dv, list):
            print(f"错误: [{context}] default_value 应为列表，因为 data_type 为 array")
            ok = False
        elif data_type == "object" and not isinstance(dv, dict):
            print(f"错误: [{context}] default_value 应为对象，因为 data_type 为 object")
            ok = False
        elif data_type == "string" and not isinstance(dv, str):
            print(f"错误: [{context}] default_value 应为字符串，因为 data_type 为 string")
            ok = False
        elif data_type in ("integer", "float") and not isinstance(dv, (int, float)):
            print(f"错误: [{context}] default_value 应为数字，因为 data_type 为 {data_type}")
            ok = False
        elif data_type == "boolean" and not isinstance(dv, bool):
            print(f"错误: [{context}] default_value 应为布尔值，因为 data_type 为 boolean")
            ok = False

    # --- RL-BUILTIN: 内置服务参数结构校验 ---
    # 当 param_id 命中平台保留服务名称时，强制校验其结构必须符合平台规定，
    # 不允许用户自定义参数结构。
    if _is_service_object(param_id):
        if not _validate_builtin_service(param, context):
            ok = False

    # --- 递归校验 items（内置服务参数的子字段同样经过标准校验）---
    if has_items:
        for i, item in enumerate(items):
            item_path = f"{context}.items[{i}]"
            if not isinstance(item, dict):
                print(f"错误: [{item_path}] 应为字典")
                ok = False
            else:
                if not check_param(item, item_path, is_input_param):
                    ok = False

    return ok


# ---------------------------------------------------------------------------
# 参数列表校验
# ---------------------------------------------------------------------------

def check_params_list(params: List[Dict[str, Any]], context: str, is_input_param: bool = True) -> bool:
    """
    校验参数列表。

    Args:
        params: 参数列表
        context: 路径描述
        is_input_param: 是否为输入参数
    """
    ok = True
    for idx, param in enumerate(params):
        if not isinstance(param, dict):
            print(f"错误: [{context}[{idx}]] 应为字典")
            ok = False
        else:
            param_ctx = f"{context}[{idx}].{param.get('param_id', '?')}"
            if not check_param(param, param_ctx, is_input_param):
                ok = False
    return ok


# ---------------------------------------------------------------------------
# operator.yml 校验
# ---------------------------------------------------------------------------

def validate_operator_yml(file_path: str) -> bool:
    """验证单个算子描述文件（operator.yml）"""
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
    input_ok = check_params_list(input_params, "input_params", is_input_param=True)

    # 检查 output_params（is_input_param=False）
    output_params = data.get("output_params", [])
    if not isinstance(output_params, list):
        print("错误: output_params 应为列表")
        return False
    output_ok = check_params_list(output_params, "output_params", is_input_param=False)

    if input_ok and output_ok:
        print(f"文件 {os.path.basename(file_path)} 格式检查通过")
        return True
    return False


# ---------------------------------------------------------------------------
# 算子包目录结构校验
# ---------------------------------------------------------------------------

def check_directory_structure(operator_dir: str) -> bool:
    """检查算子目录结构（必须包含 main.py 和 operator.yml）"""
    ok = True
    required_files = ['main.py', 'operator.yml']
    for file_name in required_files:
        file_path = os.path.join(operator_dir, file_name)
        if not os.path.exists(file_path):
            print(f"错误: 缺少必需文件: {file_name}")
            ok = False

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

    # 验证 operator.yml
    yml_file = os.path.join(operator_dir, "operator.yml")
    if not os.path.exists(yml_file):
        print("错误: 缺少 operator.yml 文件")
        return False
    yml_result = validate_operator_yml(yml_file)

    # 验证 main.py 中存在 run() 函数
    main_file = os.path.join(operator_dir, "main.py")
    if os.path.exists(main_file):
        with open(main_file, 'r', encoding='utf-8') as f:
            content = f.read()
        has_run = (
            "def run(" in content
            or "def run (" in content
            or "def run\t(" in content
        )
        if not has_run:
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
        f"{BASE_DIR}/http_caller_1_0_0",
        f"{BASE_DIR}/database_querier_1_0_0",
        f"{BASE_DIR}/base_llm_caller_1_0_0",
        f"{BASE_DIR}/faq_generator_1_0_0",
        f"{BASE_DIR}/knowledge_generator_1_0_0",
        f"{BASE_DIR}/report_generator_1_0_0",
        f"{BASE_DIR}/data_merger_1_0_0",
        f"{BASE_DIR}/history_messages_generator_1_0_0",
        f"{BASE_DIR}/context_compressor_1_0_0",
        f"{BASE_DIR}/clarification_generator_1_0_0",
        f"{BASE_DIR}/question_decomposer_1_0_0",
        f"{BASE_DIR}/answer_evaluator_1_0_0",
        f"{BASE_DIR}/retrieval_evaluator_1_0_0",
        f"{BASE_DIR}/citation_generator_1_0_0",
        f"{BASE_DIR}/template_renderer_1_0_0",
        # 文件解析与操作类别
        f"{BASE_DIR}/image_parser_1_0_0",
        f"{BASE_DIR}/pdf_parser_1_0_0",
        f"{BASE_DIR}/word_parser_1_0_0",
        f"{BASE_DIR}/excel_parser_1_0_0",
        f"{BASE_DIR}/file_converter_1_0_0",
        f"{BASE_DIR}/file_meta_extractor_1_0_0"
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
