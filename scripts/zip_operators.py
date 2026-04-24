# -*- coding: utf-8 -*-

import os
import shutil


if __name__ == "__main__":

    source_base_dir = "../operators_mock"
    backup_dir = "../operators_bak"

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

    os.makedirs(backup_dir, exist_ok=True)

    if os.path.exists(backup_dir):
        print(f"清理备份目录: {backup_dir}")
        for item in os.listdir(backup_dir):
            item_path = os.path.join(backup_dir, item)
            try:
                if os.path.isfile(item_path):
                    os.remove(item_path)
                elif os.path.isdir(item_path):
                    shutil.rmtree(item_path)
            except Exception as e:
                print(f"删除失败: {item_path} - {e}")

    print(f"开始压缩 {len(directories_to_zip)} 个目录...")

    for dir_name in directories_to_zip:
        dir_path = os.path.join(source_base_dir, dir_name)

        if not os.path.exists(dir_path):
            print(f"跳过: {dir_name} 不存在")
            continue

        if not os.path.isdir(dir_path):
            print(f"跳过: {dir_name} 不是目录")
            continue

        pycache_path = os.path.join(dir_path, "__pycache__")
        if os.path.exists(pycache_path):
            try:
                shutil.rmtree(pycache_path)
                print(f"清理: {dir_name}/__pycache__")
            except Exception as e:
                print(f"清理失败: {pycache_path} - {e}")

        zip_path = os.path.join(backup_dir, f"{dir_name}.zip")
        print(f"压缩: {dir_name} -> {dir_name}.zip")

        try:
            shutil.make_archive(
                base_name=os.path.join(backup_dir, dir_name),
                format='zip',
                root_dir=source_base_dir,
                base_dir=dir_name
            )

            zip_size = os.path.getsize(zip_path) / 1024
            print(f"完成! 大小: {zip_size:.2f} KB")

        except Exception as e:
            print(f"压缩失败: {dir_name} - {e}")

    print("\n操作完成!")
    print(f"保存到: {backup_dir}")
