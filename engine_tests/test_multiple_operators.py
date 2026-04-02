# -*- coding: utf-8 -*-

import importlib
import sys
import json

import znwd_operators


def run_operator(operator_name: str, payload: dict) -> dict:
    """带清理机制的 znwd_operators.run() 包装，防止多算子间同名模块污染。"""
    path_before = set(sys.path)

    try:
        return znwd_operators.run(operator_name, payload)
    finally:
        # 找出本次调用新增的路径
        added_paths = set(sys.path) - path_before

        # 清除这些路径下的所有模块缓存
        for mod_name, mod in list(sys.modules.items()):
            mod_file = getattr(mod, "__file__", None) or ""
            if any(p in mod_file for p in added_paths):
                sys.modules.pop(mod_name, None)

        # 从 sys.path 中移除新增路径
        for p in added_paths:
            if p in sys.path:
                sys.path.remove(p)

        importlib.invalidate_caches()


if __name__ == "__main__":
    messages = [
        {"role": "user",      "content": "信用卡额度提升需要满足哪些条件？"},
        {"role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件"},
        {"role": "user",      "content": "那这个要怎么申请？"},
    ]

    llm_service = {
        "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
        "api_key": "sk-xxx",
        "model_name": "Qwen/Qwen3-14B",
    }

    # Step 1: 查询改写与扩展
    rewriter_out = run_operator("query_rewriter_1_0_0", {
        "messages":       messages,
        "llm_service":    llm_service,
        "rewrite_rounds": 2,
        "expand_size":    3,
    })
    print(json.dumps(rewriter_out, ensure_ascii=False, indent=2))

    rewriter_data = rewriter_out.get("data", {})
    rewritten_query = rewriter_data.get("rewritten_query", "")
    expanded_queries = rewriter_data.get("expanded_queries", [])

    # Step 2: 答案聚合
    aggregator_out = run_operator("answer_aggregator_1_0_0", {
        "messages":         messages,
        "llm_service":      llm_service,
        "rewritten_query":  rewritten_query,
        "expanded_queries": expanded_queries,
        "candidate_docs":   [],
    })
    print(json.dumps(aggregator_out, ensure_ascii=False, indent=2))