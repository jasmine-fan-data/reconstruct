# -*- coding: utf-8 -*-

import os


if __name__ == "__main__":

    # 目标目录路径
    target_path = "../operators_mock"

    # 检查目录是否存在
    if not os.path.isdir(target_path):
        print(f"错误：目录不存在 - {target_path}")

    # 获取该目录下所有一级子目录名
    try:
        items = os.listdir(target_path)
        dirs_in_fs = {
            item for item in items
            if os.path.isdir(os.path.join(target_path, item))
        }
    except PermissionError:
        print(f"错误：没有权限访问目录 - {target_path}")

    # 预定义的目录列表
    directories_to_zip = [
        # 知识问答
        "answer_aggregator_1_0_0",
        "data_filter_1_0_0",
        "doc_reranker_1_0_0",
        "hybrid_retriever_1_0_0",
        "faq_retriever_1_0_0",
        "query_rewriter_1_0_0",
        "intent_classifier_1_0_0",
        "answer_evaluator_1_0_0",
        # 指标问答
        "entity_extractor_1_0_0",
        "function_caller_1_0_0",
        "index_mapper_1_0_0",
        "index_query_caller_1_0_0",
        "parameter_normalizer_1_0_0",
        "result_formatter_1_0_0",
        # 多模态与分析
        "doc_meta_searcher_1_0_0",
        "generic_knowledge_retriever_1_0_0",
        "image_generator_1_0_0",
        "ner_extractor_1_0_0",
        "text_analyzer_1_0_0",
        "text_summarizer_1_0_0",
        "tts_generator_1_0_0",
        "deep_researcher_1_0_0",
        "result_table_formatter_1_0_0",
        # 数据加工类别
        "entity_normalizer_1_0_0",
        "structured_extractor_1_0_0",
        "unit_normalizer_1_0_0",
        "date_normalizer_1_0_0",
        "data_transformer_1_0_0",
        "text_corrector_1_0_0",
        "text_polisher_1_0_0",
        "text_completer_1_0_0",
        "text_style_transfer_1_0_0",
        "generic_filter_1_0_0",
        "safety_guardrails_1_0_0",
        "prompt_generator_1_0_0",
        "query_expander_1_0_0",
        "http_caller_1_0_0",
        "database_querier_1_0_0",
        "base_llm_caller_1_0_0",
        "faq_generator_1_0_0",
        "knowledge_generator_1_0_0",
        "report_generator_1_0_0",
        "data_merger_1_0_0",
        "history_messages_generator_1_0_0",
        "context_compressor_1_0_0",
        "clarification_generator_1_0_0",
        "question_decomposer_1_0_0",
        "answer_evaluator_1_0_0",
        "retrieval_evaluator_1_0_0",
        "citation_generator_1_0_0",
        "template_renderer_1_0_0",
        # 文件解析与操作类别
        "image_parser_1_0_0",
        "pdf_parser_1_0_0",
        "word_parser_1_0_0",
        "excel_parser_1_0_0",
        "file_converter_1_0_0",
        "file_meta_extractor_1_0_0",
    ]
    dirs_in_list = set(directories_to_zip)

    # 比对差异
    only_in_list = dirs_in_list - dirs_in_fs   # 列表中存在，但文件系统中缺失
    only_in_fs = dirs_in_fs - dirs_in_list     # 文件系统中存在，但列表中缺失

    # 输出结果
    print("比对结果：")
    if only_in_list:
        print("只在列表中存在的目录（文件系统中缺失）：")
        for d in sorted(only_in_list):
            print(f"  - {d}")
    else:
        print("所有列表中的目录都存在于文件系统中。")

    if only_in_fs:
        print("只在文件系统中存在的目录（列表中缺失）：")
        for d in sorted(only_in_fs):
            print(f"  - {d}")
    else:
        print("文件系统中的所有目录都在列表中。")
