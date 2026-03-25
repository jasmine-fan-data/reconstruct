"""text_completer business cases -- 手动运行查看输出

Run: uv run pytest -s operators_test/text_completer_1_0_0/test_cases.py

测试覆盖范围：
1. 参数校验测试（15+ 用例）
   - 必填参数缺失（messages、llm_service）
   - 参数类型错误（非数组、非对象、非字符串）
   - 空值/空白字符串处理
   - messages 数组元素结构校验（缺少 role/content）
   - 不允许的 role 值
   - llm_service 缺少必需字段（base_url、api_key、model_name）
   - complete_prompt 类型校验

2. 核心逻辑测试（3 用例）
   - 正常文本补全（单轮对话）
   - 多轮对话上下文补全
   - 自定义 complete_prompt / 默认提示词

3. 异常处理测试（2 用例）
   - LLM 服务调用失败（网络错误/无效地址）
   - LLM API 返回错误状态码（无效密钥）

4. 边界情况测试（6 用例）
   - 空文本输入
   - 超长文本输入（500+ 字）
   - 特殊字符和换行符处理
   - 多轮对话边界（0条、1条、多条）
   - 混合角色消息
   - complete_prompt 为 None
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir

# 定位算子目录和用例文件
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_completer_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_run_case(case):
    # 加载算子主函数
    main = load_operator_main(OPERATOR_DIR)
    # 执行算子
    result = main.run(case["input"])

    # 打印用例信息和结果（便于手动查看）
    print(f"\n[text_completer] {case['name']}: {case.get('desc', '')}")
    print("输入：")
    print(json.dumps(case["input"], ensure_ascii=False, indent=2))
    print("输出：")
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # 通用断言：校验返回值基础结构（code/msg/data）
    assert_response_shape(result)

    # 业务通用断言：成功场景需返回补全文本字段
    if result["code"] == 200:
        assert "completed_text" in result["data"], "成功响应必须包含 completed_text 字段"
        assert isinstance(result["data"]["completed_text"], str), "completed_text 必须为字符串类型"
        assert len(result["data"]["completed_text"]) > 0, "completed_text 不能为空字符串"

    # 参数校验断言：400 错误应有清晰的错误信息
    if result["code"] == 400:
        assert "参数校验失败" in result["msg"] or "PARAM_FAIL" in result["msg"], \
            "参数错误应包含明确的错误提示信息"

    # 业务异常断言：500 错误应有业务失败信息
    if result["code"] == 500:
        assert "失败" in result["msg"] or "BUSINESS_FAIL" in result["msg"], \
            "业务异常应包含失败提示信息"


# ===== 分类测试集合（可选，用于针对性测试）=====

def test_parameter_validation():
    """仅运行参数校验相关的测试用例"""
    param_cases = [
        c for c in CASES
        if c["name"].startswith("参数校验_") and "支持model别名" not in c["name"]
    ]

    main = load_operator_main(OPERATOR_DIR)

    for case in param_cases:
        result = main.run(case["input"])
        print(f"\n[text_completer] {case['name']}: {case.get('desc', '')}")
        print("输出：")
        print(json.dumps(result, ensure_ascii=False, indent=2))

        # 参数校验用例应返回 400 错误
        assert result["code"] == 400, f"{case['name']} 应返回 400 参数错误，实际返回 {result['code']}"
        assert_response_shape(result)


def test_normal_scenarios():
    """仅运行正常业务场景的测试用例"""
    normal_cases = [
        c for c in CASES
        if c["name"].startswith("正常场景_") or "支持model别名" in c["name"]
    ]

    main = load_operator_main(OPERATOR_DIR)

    for case in normal_cases:
        result = main.run(case["input"])
        print(f"\n[text_completer] {case['name']}: {case.get('desc', '')}")
        print("输入：")
        print(json.dumps(case["input"], ensure_ascii=False, indent=2))
        print("输出：")
        print(json.dumps(result, ensure_ascii=False, indent=2))

        # 正常场景应返回 200 成功
        assert result["code"] == 200, f"{case['name']} 应返回 200 成功，实际返回 {result['code']}"
        assert_response_shape(result)
        assert "completed_text" in result["data"]


def test_exception_handling():
    """仅运行异常处理的测试用例"""
    exception_cases = [
        c for c in CASES
        if c["name"].startswith("异常处理_")
    ]

    main = load_operator_main(OPERATOR_DIR)

    for case in exception_cases:
        result = main.run(case["input"])
        print(f"\n[text_completer] {case['name']}: {case.get('desc', '')}")
        print("输出：")
        print(json.dumps(result, ensure_ascii=False, indent=2))

        # 异常场景应返回 5xx 业务异常或 500 错误
        assert result["code"] in [500, 501], \
            f"{case['name']} 应返回 500/501 异常，实际返回 {result['code']}"
        assert_response_shape(result)


def test_boundary_cases():
    """仅运行边界情况的测试用例"""
    boundary_cases = [
        c for c in CASES
        if c["name"].startswith("边界场景_")
    ]

    main = load_operator_main(OPERATOR_DIR)

    for case in boundary_cases:
        result = main.run(case["input"])
        print(f"\n[text_completer] {case['name']}: {case.get('desc', '')}")
        print("输出：")
        print(json.dumps(result, ensure_ascii=False, indent=2))

        assert_response_shape(result)

        # 部分边界场景会返回 400（如空内容），部分会返回 200（如特殊字符、长文本）
        if result["code"] == 200:
            assert "completed_text" in result["data"]
