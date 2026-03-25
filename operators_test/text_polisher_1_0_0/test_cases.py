"""text_polisher business cases -- 手动运行查看输出

Run: uv run pytest -s operators_test/text_polisher_v1/test_cases.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir

# 定位算子目录和用例文件
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_polisher_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_run_case(case):
    # 加载算子主函数
    main = load_operator_main(OPERATOR_DIR)
    # 执行算子
    result = main.run(case["input"])

    # 打印用例信息和结果（便于手动查看）
    print(f"\n[text_polisher] {case['name']}: {case.get('desc', '')}")
    print("输入：")
    print(json.dumps(case["input"], ensure_ascii=False, indent=2))
    print("输出：")
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # 通用断言：校验返回值基础结构（code/msg/data）
    assert_response_shape(result)
    # 业务通用断言：成功场景需返回润色文本字段
    if result["code"] == 200:
        assert "polished_text" in result["data"]  # 核心输出字段：润色后的文本
        assert isinstance(result["data"]["polished_text"], str)  # 校验字段类型为字符串
        assert len(result["data"]["polished_text"]) > 0  # 润色结果非空