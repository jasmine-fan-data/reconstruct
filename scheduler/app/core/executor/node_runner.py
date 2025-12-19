import time
import json
import sys
import io
import yaml
from pathlib import Path
from loguru import logger
from ...core.operator_cache import OperatorCacheManager


class NodeRunner:
    def __init__(self, ctx, node_logs):
        self.ctx = ctx
        self.node_logs = node_logs
        # 从 ctx 中读取需要跳过执行的算子 ID（用于流式等特殊模式）
        skip_ids = getattr(ctx, "skip_operator_ids", None)
        self.skip_operator_ids = set(skip_ids) if skip_ids else set()

    async def run(self, node):
        # 找到当前节点对应的日志对象
        log = next((l for l in self.node_logs if l["node_id"] == node.id), None)
        if not log:
            log = {
                "node": node.name,
                "node_id": node.id,
                "operator_id": node.operator_id,
                "operator_code": node.operator_code,
                "operator_type": "unknown",
                "status": "pending",
                "latency_ms": 0,
                "error": None,
                "inputs": None,
                "output": None,
                "start_time": None,
                "end_time": None
            }
            self.node_logs.append(log)

        logger.info(f"===== 执行节点：{node.name} ({node.id}) =====")
        logger.info(f"算子 ID: {node.operator_id}")
        logger.info(f"算子代码: {node.operator_code}")
        logger.info(f"发布路径: {node.published_path}")
        logger.info(f"原始输入配置: {json.dumps(node.inputs, ensure_ascii=False, indent=2)}")

        # ===== 执行起止时间 =====
        log["start_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        log["end_time"] = None

        log["status"] = "executing"
        start = time.time()

        try:
            # 变量渲染：把 ${...} 替换成实际的上下文数据
            resolved = self.ctx.render_value(node.inputs)
            logger.info(f"解析后实际入参: {json.dumps(resolved, ensure_ascii=False, indent=2)}")

            # 日志里的 inputs 字段，记录的就是"算子真正收到的完整入参"
            log["inputs"] = resolved

            # 在某些模式下（例如答案聚合流式输出），可以选择跳过部分算子
            if self.skip_operator_ids and node.operator_id in self.skip_operator_ids:
                logger.info(
                    f"当前算子 {node.operator_id} 已配置为跳过执行，由外层流程单独处理。"
                )
                # 仍然占位一份输出，避免后续通过 ctx.get_node_output 访问时报错
                skipped_output = {"skipped": True, "data": {}}
                self.ctx.set_node_output(node.id, skipped_output)

                log["status"] = "skipped"
                log["error"] = None
                log["output"] = skipped_output

                # ===== 设置结束时间 =====
                log["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

                return {"current_node": node.id}

            # 动态加载算子
            operator = self._load_operator(node)
            logger.info("调用算子执行...")

            # 临时重定向标准输出，避免算子内部日志重复打印
            original_stdout = sys.stdout
            original_stderr = sys.stderr
            suppressed_output = io.StringIO()

            try:
                sys.stdout = suppressed_output
                sys.stderr = suppressed_output

                r = operator(resolved)
                if hasattr(r, "__await__"):
                    r = await r

            finally:
                # 恢复标准输出
                sys.stdout = original_stdout
                sys.stderr = original_stderr

                # 如果有需要，可以记录被抑制的输出（用于调试）
                suppressed_text = suppressed_output.getvalue()
                if suppressed_text.strip():
                    logger.debug(f"算子内部输出已被抑制: {suppressed_text[:200]}...")

            logger.info(f"算子执行完成，输出：{json.dumps(r, ensure_ascii=False, indent=2)}")

            # 输出结构检测
            if isinstance(r, dict) and "data" in r:
                try:
                    keys = list(r["data"].keys())
                except Exception:
                    keys = []
                logger.info(f"算子输出 data 字段 keys: {keys}")

            # 存储节点输出到上下文，供后续节点引用
            self.ctx.set_node_output(node.id, r)

            log["status"] = "success"
            log["error"] = None
            log["output"] = r

        except Exception as e:
            logger.error(f"节点执行失败：{node.name} ({node.id})")
            logger.error(f"异常类型: {type(e).__name__}")
            logger.error(f"异常信息: {e}")

            logger.error("节点上下文输出：")
            for k, v in self.ctx.node_outputs.items():
                try:
                    logger.error(f" {k}: {json.dumps(v, ensure_ascii=False, indent=2)}")
                except TypeError:
                    logger.error(f" {k}: {v}")

            log["status"] = "fail"
            log["error"] = str(e)

        finally:
            duration = int((time.time() - start) * 1000)
            log["latency_ms"] = duration

            # ===== 设置 end_time =====
            log["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

            logger.info(f"节点执行耗时：{duration} ms")
            logger.info(f"===== 节点结束：{node.name} ({node.id}) =====")

        return {"current_node": node.id}

    def _load_operator(self, node):
        """动态加载算子函数 - 只根据 operator_code 查找"""
        try:
            if not node.operator_code:
                raise RuntimeError(f"节点 {node.id} 缺少 operator_code 字段")

            cache_manager = OperatorCacheManager()
            operator_dir = cache_manager.get_operator_path_by_code(node.operator_code)

            if not operator_dir:
                raise RuntimeError(f"未找到算子代码对应的本地算子: {node.operator_code}")

            logger.info(f"通过算子代码找到本地算子: {node.operator_code}")
            return self._import_operator_from_dir(operator_dir)

        except Exception as e:
            logger.error(f"加载算子失败: {node.operator_id}, operator_code: {node.operator_code}, error: {e}")
            raise

    def _import_operator_from_dir(self, operator_dir: Path):
        """从算子目录导入算子"""
        logger.info(f"从目录导入算子: {operator_dir}")

        # 读取operator.yml获取算子配置
        operator_yml_path = operator_dir / "operator.yml"
        if not operator_yml_path.exists():
            raise FileNotFoundError(f"算子配置文件不存在: {operator_yml_path}")

        with open(operator_yml_path, 'r', encoding='utf-8') as f:
            operator_config = yaml.safe_load(f)

        logger.info(f"算子配置加载成功: {operator_config.get('operator_name', 'unknown')}")

        try:
            run_func = OperatorImporter.import_operator(operator_dir)
            logger.info(f"算子导入成功: {operator_dir.name}")
            return run_func
        except Exception as e:
            logger.error(f"导入算子失败: {operator_dir.name}, error: {e}")
            raise


class OperatorImporter:
    """算子导入器，处理算子模块的导入问题"""

    @staticmethod
    def import_operator(operator_dir: Path):
        """导入算子模块并返回run函数"""
        logger.info(f"导入算子: {operator_dir.name}")

        # 方法1：作为Python包导入（需要算子目录有__init__.py）
        try:
            return OperatorImporter._import_as_package(operator_dir)
        except ImportError as e:
            logger.debug(f"作为包导入失败: {e}")

        # 方法2：作为单个模块导入
        try:
            return OperatorImporter._import_as_module(operator_dir)
        except Exception as e:
            logger.debug(f"作为模块导入失败: {e}")

        # 方法3：使用exec直接执行
        try:
            return OperatorImporter._import_with_exec(operator_dir)
        except Exception as e:
            logger.debug(f"使用exec导入失败: {e}")

        # 所有方法都失败
        raise ImportError(f"无法导入算子: {operator_dir.name}")

    @staticmethod
    def _import_as_package(operator_dir: Path):
        """将算子目录作为Python包导入"""
        import importlib
        import sys

        # 确保算子目录的父目录在sys.path中
        parent_dir = str(operator_dir.parent)
        if parent_dir not in sys.path:
            sys.path.insert(0, parent_dir)

        # 检查是否有__init__.py，如果没有则创建一个临时文件
        init_file = operator_dir / "__init__.py"
        if not init_file.exists():
            # 创建临时__init__.py文件
            with open(init_file, 'w', encoding='utf-8') as f:
                f.write("# Auto-generated for package import\n")
                f.write("from .main import run\n")
                f.write("__all__ = ['run']\n")

        # 导入包中的main模块
        package_name = operator_dir.name
        main_module = importlib.import_module(f"{package_name}.main")

        if hasattr(main_module, "run"):
            return main_module.run
        else:
            raise AttributeError(f"包中没有run函数")

    @staticmethod
    def _import_as_module(operator_dir: Path):
        """将算子目录作为一个模块导入"""
        import importlib.util
        import sys

        main_file = operator_dir / "main.py"
        if not main_file.exists():
            raise FileNotFoundError(f"main.py不存在: {main_file}")

        # 创建唯一的模块名
        module_name = f"operator_{operator_dir.name}"

        # 创建spec并导入
        spec = importlib.util.spec_from_file_location(
            module_name,
            main_file,
            submodule_search_locations=[str(operator_dir)]
        )
        if spec is None:
            raise ImportError(f"无法创建模块spec")

        module = importlib.util.module_from_spec(spec)

        # 设置必要的属性以支持相对导入
        module.__package__ = operator_dir.name
        module.__name__ = module_name

        # 执行模块
        spec.loader.exec_module(module)

        # 注册模块
        sys.modules[module_name] = module

        # 获取run函数
        if hasattr(module, "run"):
            return module.run
        else:
            # 尝试从模块字典中查找
            if "run" in module.__dict__:
                return module.__dict__["run"]
            raise AttributeError(f"模块中没有run函数")

    @staticmethod
    def _import_with_exec(operator_dir: Path):
        """使用exec直接执行main.py"""
        import sys
        import types

        main_file = operator_dir / "main.py"
        if not main_file.exists():
            raise FileNotFoundError(f"main.py不存在: {main_file}")

        # 读取代码
        with open(main_file, 'r', encoding='utf-8') as f:
            code = f.read()

        # 创建一个模块对象
        module = types.ModuleType("operator_main")
        module.__file__ = str(main_file)
        module.__package__ = operator_dir.name

        # 设置sys.path以支持相对导入
        original_sys_path = sys.path.copy()
        try:
            # 添加算子目录到sys.path
            if str(operator_dir) not in sys.path:
                sys.path.insert(0, str(operator_dir))

            # 执行代码
            exec(code, module.__dict__)
        finally:
            # 恢复sys.path
            sys.path = original_sys_path

        # 查找run函数
        if hasattr(module, "run"):
            return module.run
        elif "run" in module.__dict__:
            return module.__dict__["run"]
        else:
            # 在模块的全局字典中查找
            for key, value in module.__dict__.items():
                if callable(value) and value.__name__ == "run":
                    return value
            raise AttributeError(f"模块中没有run函数")