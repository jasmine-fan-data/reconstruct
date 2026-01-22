# -*- coding: utf-8 -*-

import asyncio
import json
import os
import time
import uuid
from pathlib import Path
from typing import List, Dict, Any
import logging

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class FlowTester:
    def __init__(self, flow_template_path: str):
        """
        初始化Flow测试器
        """
        self.flow_template_path = Path(flow_template_path)

        # 加载flow模板
        with open(self.flow_template_path, 'r', encoding='utf-8') as f:
            self.template_data = json.load(f)

        # 导入run函数
        try:
            from scheduler.main import run
            self.run_func = run
        except ImportError:
            logger.error("无法导入scheduler.main.run函数，请确保模块路径正确")
            raise

        # 结果存储
        self.results = []
        self.success_count = 0
        self.failure_count = 0
        self.failed_trace_ids = []
        self.min_time = float('inf')
        self.max_time = 0

    def load_datasets(self, dataset_paths: List[str]) -> List[Dict[str, Any]]:
        """
        从多个数据集中加载问题，跳过有问题的数据
        """
        all_questions = []
        skipped_count = 0

        for dataset_path in dataset_paths:
            path = Path(dataset_path)
            if not path.exists():
                logger.warning(f"数据集文件不存在: {dataset_path}")
                skipped_count += 1
                self._record_failure(
                    trace_id=self.generate_trace_id(),
                    question=f"数据集文件不存在: {dataset_path}",
                    error="文件不存在"
                )
                continue

            try:
                with open(path, 'r', encoding='utf-8') as f:
                    dataset = json.load(f)
            except json.JSONDecodeError as e:
                logger.error(f"解析数据集失败 {dataset_path}: {e}")
                skipped_count += 1
                # 记录失败
                self._record_failure(
                    trace_id=self.generate_trace_id(),
                    question=f"数据集解析失败: {dataset_path}",
                    error=f"JSON解析失败: {str(e)[:100]}"
                )
                continue

            if not isinstance(dataset, list):
                logger.warning(f"数据集格式不是列表: {dataset_path}")
                skipped_count += 1
                self._record_failure(
                    trace_id=self.generate_trace_id(),
                    question=f"数据集格式错误: {dataset_path}",
                    error="数据格式不是列表"
                )
                continue

            # 检查每个数据项
            for i, item in enumerate(dataset):
                if not isinstance(item, dict) or "messages" not in item:
                    skipped_count += 1
                    self._record_failure(
                        trace_id=self.generate_trace_id(),
                        question=f"数据格式错误: {dataset_path}[{i}]",
                        error="缺少messages字段或不是字典"
                    )
                    continue

                messages = item["messages"]
                if not isinstance(messages, list) or len(messages) == 0:
                    skipped_count += 1
                    self._record_failure(
                        trace_id=self.generate_trace_id(),
                        question=f"消息格式错误: {dataset_path}[{i}]",
                        error="messages不是列表或为空"
                    )
                    continue

                # 检查第一个消息
                first_msg = messages[0]
                if not isinstance(first_msg, dict) or "content" not in first_msg:
                    skipped_count += 1
                    self._record_failure(
                        trace_id=self.generate_trace_id(),
                        question=f"消息内容格式错误: {dataset_path}[{i}]",
                        error="第一个消息缺少content字段或不是字典"
                    )
                    continue

                # 数据格式正确，添加到问题列表
                all_questions.append({
                    "messages": messages,
                    "source_file": dataset_path,
                    "item_index": i
                })

        if skipped_count > 0:
            logger.warning(f"跳过了 {skipped_count} 个有问题的数据项")

        logger.info(f"从 {len(dataset_paths)} 个数据集中加载了 {len(all_questions)} 个有效问题")
        return all_questions

    def _record_failure(self, trace_id: str, question: str, error: str):
        """
        记录失败结果
        """
        self.failure_count += 1
        self.failed_trace_ids.append(trace_id)

        failure_result = {
            "trace_id": trace_id,
            "question": question,
            "status": "failed",
            "success": False,
            "elapsed_time": 0,
            "error": error,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        self.results.append(failure_result)
        logger.warning(f"数据问题记录: {trace_id} - {error}")

    def generate_trace_id(self) -> str:
        """生成trace_id"""
        timestamp = int(time.time() * 1000)
        unique_id = str(uuid.uuid4())[:8]
        return f"trace_batch_{timestamp}_{unique_id}"

    async def run_single_test(self, question: Dict[str, Any], semaphore) -> Dict[str, Any]:
        """
        执行单个测试
        """
        async with semaphore:
            try:
                # 生成trace_id
                trace_id = self.generate_trace_id()

                # 构建请求数据
                request_data = {
                    "trace_id": trace_id,
                    "template": self.template_data.get("template", {}),
                    "messages": question["messages"],
                    "flow_json": self.template_data.get("flow_json", {})
                }

                # 记录开始时间
                start_time = time.time()

                # 执行run函数
                result = await self.run_func(request_data, ".")

                # 计算耗时
                elapsed_time = time.time() - start_time

                # 更新最短和最长耗时
                if elapsed_time > 0:
                    self.min_time = min(self.min_time, elapsed_time)
                    self.max_time = max(self.max_time, elapsed_time)

                # 解析结果状态
                status = "unknown"
                if isinstance(result, dict):
                    status = result.get("status", "unknown")
                    if status == "unknown":
                        data = result.get("data", {})
                        if isinstance(data, dict):
                            status = data.get("status", "unknown")

                # 判断是否成功
                is_success = status == "success"

                # 获取问题内容
                question_content = "未知问题"
                try:
                    if question.get("messages") and len(question["messages"]) > 0:
                        first_msg = question["messages"][0]
                        if isinstance(first_msg, dict):
                            question_content = first_msg.get("content", "")
                except Exception:
                    pass

                # 存储结果
                test_result = {
                    "trace_id": trace_id,
                    "question": question_content,
                    "status": status,
                    "success": is_success,
                    "elapsed_time": elapsed_time,
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
                }

                # 更新统计
                if is_success:
                    self.success_count += 1
                else:
                    self.failure_count += 1
                    self.failed_trace_ids.append(trace_id)
                    # 失败时保存错误信息
                    if isinstance(result, dict):
                        error_msg = result.get("error", str(result)[:200])
                        test_result["error"] = error_msg

                logger.info(f"测试完成: {trace_id} - 状态: {status} - 耗时: {elapsed_time:.2f}s")
                return test_result

            except Exception as e:
                logger.error(f"请求失败: {e}")
                trace_id = self.generate_trace_id()
                self.failure_count += 1
                self.failed_trace_ids.append(trace_id)

                # 获取问题内容
                question_content = "未知问题"
                try:
                    if question.get("messages") and len(question["messages"]) > 0:
                        first_msg = question["messages"][0]
                        if isinstance(first_msg, dict):
                            question_content = first_msg.get("content", "")
                except Exception:
                    pass

                return {
                    "trace_id": trace_id,
                    "question": question_content,
                    "status": "failed",
                    "success": False,
                    "elapsed_time": 0,
                    "error": str(e),
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
                }

    async def run_batch_tests(self, questions: List[Dict[str, Any]], concurrency: int = 5) -> List[Dict[str, Any]]:
        """
        批量执行测试
        """
        # 创建信号量控制并发
        semaphore = asyncio.Semaphore(concurrency)

        tasks = []
        for question in questions:
            task = self.run_single_test(question, semaphore)
            tasks.append(task)

        # 收集结果
        batch_results = []
        for i, task in enumerate(tasks):
            try:
                result = await task
                batch_results.append(result)
            except Exception as e:
                logger.error(f"任务 {i} 执行异常: {e}")
                trace_id = self.generate_trace_id()
                self.failure_count += 1
                self.failed_trace_ids.append(trace_id)

                # 获取问题内容
                question_content = "未知问题"
                if i < len(questions):
                    question = questions[i]
                    try:
                        if question.get("messages") and len(question["messages"]) > 0:
                            first_msg = question["messages"][0]
                            if isinstance(first_msg, dict):
                                question_content = first_msg.get("content", "")
                    except Exception:
                        pass

                batch_results.append({
                    "trace_id": trace_id,
                    "question": question_content,
                    "status": "failed",
                    "success": False,
                    "elapsed_time": 0,
                    "error": str(e),
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
                })

        return batch_results

    def print_statistics(self):
        """
        打印统计信息
        """
        # 计算总耗时和平均耗时
        total_time = sum(r.get("elapsed_time", 0) for r in self.results)
        avg_time = total_time / len(self.results) if self.results else 0

        min_time_display = self.min_time if self.min_time != float('inf') else 0

        # 打印统计信息
        print("\n" + "=" * 70)
        print("批量测试结果统计")
        print("=" * 70)
        print(f"Flow模板: {self.flow_template_path}")
        print(f"测试时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"总测试数: {len(self.results)}")
        print(f"成功数: {self.success_count}")
        print(f"失败数: {self.failure_count}")
        print(f"成功率: {self.success_count / len(self.results) * 100:.2f}%" if self.results else "0.00%")
        print(f"总耗时: {total_time:.2f}秒")
        print(f"平均耗时: {avg_time:.2f}秒")
        print(f"最短耗时: {min_time_display:.2f}秒")
        print(f"最长耗时: {self.max_time:.2f}秒")

        # 失败的trace_id
        if self.failed_trace_ids:
            print(f"\n失败的trace_id列表 (共{len(self.failed_trace_ids)}个):")
            for trace_id in self.failed_trace_ids:
                # 查找对应的失败信息
                for result in self.results:
                    if result.get("trace_id") == trace_id:
                        question = result.get("question", "未知问题")
                        error = result.get("error", "未知错误")
                        question_preview = question[:50] + "..." if len(question) > 50 else question
                        error_preview = str(error)[:100] + "..." if len(str(error)) > 100 else str(error)
                        print(f"  - {trace_id}: {question_preview}")
                        if error and error != "未知错误":
                            print(f"    错误: {error_preview}")
                        break

        print("=" * 70)

    async def test(self, dataset_paths: List[str], concurrency: int = 5):
        """
        执行批量测试
        """
        logger.info(f"开始批量测试")
        logger.info(f"Flow模板: {self.flow_template_path}")
        logger.info(f"数据集: {dataset_paths}")
        logger.info(f"并发度: {concurrency}")

        # 加载数据集
        questions = self.load_datasets(dataset_paths)

        # 执行有效的测试
        if questions:
            print(f"\n开始执行 {len(questions)} 个有效测试...")
            batch_results = await self.run_batch_tests(questions, concurrency)
            self.results.extend(batch_results)
        else:
            print(f"\n没有有效的测试问题")

        # 打印统计信息
        self.print_statistics()


async def main():

    current_dir = os.path.dirname(os.path.abspath(__file__))

    # Flow模板文件路径
    FLOW_TEMPLATE = os.path.join(current_dir, "flow/test_knowledge_template_v1_flow.json")

    # 数据集文件路径
    DATASETS = [
        os.path.join(current_dir, "dataset/knowledge_dataset.json"),
        os.path.join(current_dir, "dataset/open_dataset.json"),
        os.path.join(current_dir, "dataset/index_dataset.json")
    ]

    # 并发度
    CONCURRENCY = 10

    print("=" * 70)
    print("批量测试脚本")
    print("=" * 70)
    print(f"Flow模板: {FLOW_TEMPLATE}")
    print(f"数据集: {DATASETS}")
    print(f"并发度: {CONCURRENCY}")
    print("=" * 70)

    try:
        tester = FlowTester(FLOW_TEMPLATE)
        await tester.test(DATASETS, CONCURRENCY)
    except Exception as e:
        logger.error(f"批量测试主流程异常: {e}")
        print(f"\n批量测试主流程异常: {e}")
    finally:
        print("\n批量测试执行完成")


if __name__ == "__main__":
    asyncio.run(main())