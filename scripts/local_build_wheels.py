# -*- coding: utf-8 -*-

import sys
import argparse
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger
import shutil

from scheduler.app.core.build.wheel_builder_core.config import BuildConfig
from scheduler.app.core.build.wheel_builder_core.templates import load_templates
from scheduler.app.core.build.wheel_builder_core.utils import ensure_build_tools
from scheduler.app.core.build.wheel_builder_core.builders.dependencies_wheel import build_dependencies_wheel
from scheduler.app.core.build.wheel_builder_core.builders.operators_wheel import build_operators_wheel
from scheduler.app.core.build.wheel_builder_core.builders.scheduler_wheel import build_scheduler_wheel
from scheduler.app.core.build.wheel_builder_core.validator import validate_inputs


class BuildAll:

    def __init__(
        self,
        version: str,
        operators_dir: Path,
        scheduler_dir: Optional[Path] = None,
        use_uv: bool = None,
        dist_dir: Path = None,
        tmp_root: Path = None
    ):
        """
        初始化构建器

        Args:
            version: 版本号，如 "1.0.0"
            operators_dir: 算子目录路径
            scheduler_dir: scheduler 目录路径（若未指定，则尝试默认位置）
            use_uv: 是否使用uv进行构建
            dist_dir: 输出目录
            tmp_root: 临时目录
        """
        self.version = version
        self.operators_dir = operators_dir
        self.use_uv = use_uv

        # 查找项目根目录
        project_root = self._find_project_root(operators_dir)

        # 设置路径
        self.dist_dir = dist_dir or (project_root / "dist_wheels")
        self.tmp_root = tmp_root or (project_root / ".build_tmp")

        # 确定 scheduler 目录
        if scheduler_dir is not None:
            self.scheduler_dir = scheduler_dir
            logger.info(f"使用指定的 scheduler 目录: {self.scheduler_dir}")
        else:
            # 默认 scheduler 与 operators 同级
            default_scheduler = operators_dir.parent / "scheduler"
            if default_scheduler.exists() and default_scheduler.is_dir():
                self.scheduler_dir = default_scheduler
                logger.info(f"使用默认 scheduler 目录: {self.scheduler_dir}")

        logger.info(f"构建配置:")
        logger.info(f"  版本: {self.version}")
        logger.info(f"  算子目录: {self.operators_dir}")
        logger.info(f"  scheduler 目录: {self.scheduler_dir}")
        logger.info(f"  输出目录: {self.dist_dir}")
        logger.info(f"  临时目录: {self.tmp_root}")
        logger.info(f"  使用uv: {self.use_uv}")
        logger.info(f"  项目根目录: {project_root}")

    def _find_project_root(self, start_dir: Path) -> Path:
        """查找项目根目录（包含 pyproject.toml 的目录）"""
        current = start_dir.resolve()

        # 向上查找最多5级目录
        for _ in range(5):
            pyproject = current / "pyproject.toml"
            if pyproject.exists():
                logger.debug(f"找到项目根目录: {current}")
                return current
            if current.parent == current:
                break
            current = current.parent

        # 如果没找到，回退到算子的父目录
        logger.warning(f"未找到 pyproject.toml，使用算子目录的父目录: {start_dir.parent}")
        return start_dir.parent

    def prepare_directories(self):
        """准备构建目录"""
        logger.info("准备构建目录...")

        # 清理并创建输出目录
        if self.dist_dir.exists():
            logger.info(f"清理输出目录: {self.dist_dir}")
            shutil.rmtree(self.dist_dir, ignore_errors=True)

        self.dist_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"创建输出目录: {self.dist_dir}")

        # 清理并创建临时目录
        if self.tmp_root.exists():
            logger.info(f"清理临时目录: {self.tmp_root}")
            shutil.rmtree(self.tmp_root, ignore_errors=True)

        self.tmp_root.mkdir(parents=True, exist_ok=True)
        logger.info(f"创建临时目录: {self.tmp_root}")

    def build_dependencies(self, cfg: BuildConfig, templates: Dict[str, Any]) -> str:
        """构建 dependencies wheel"""
        logger.info("开始构建 znwd_dependencies wheel...")

        # 为dependencies创建独立的临时目录
        deps_tmp = self.tmp_root / "dependencies_build"
        deps_tmp.mkdir(parents=True, exist_ok=True)

        wheel_path = build_dependencies_wheel(cfg, deps_tmp, templates["znwd_dependencies"])

        if not wheel_path:
            raise RuntimeError("构建 znwd_dependencies wheel 失败")

        logger.info(f"znwd_dependencies 构建完成: {Path(wheel_path).name}")
        return wheel_path

    def build_operators(self, cfg: BuildConfig, templates: Dict[str, Any]) -> str:
        """构建 operators wheel"""
        logger.info("开始构建 znwd_operators wheel...")

        # 为operators创建独立的临时目录
        ops_tmp = self.tmp_root / "operators_build"
        ops_tmp.mkdir(parents=True, exist_ok=True)

        wheel_path = build_operators_wheel(cfg, ops_tmp, templates["znwd_operators"])

        if not wheel_path:
            raise RuntimeError("构建 znwd_operators wheel 失败")

        logger.info(f"znwd_operators 构建完成: {Path(wheel_path).name}")
        return wheel_path

    def build_scheduler(self, cfg: BuildConfig, templates: Dict[str, Any]) -> str:
        """构建 scheduler wheel"""
        logger.info("开始构建 znwd_scheduler wheel...")

        # 为scheduler创建独立的临时目录
        scheduler_tmp = self.tmp_root / "scheduler_build"
        scheduler_tmp.mkdir(parents=True, exist_ok=True)

        # 调用构建函数
        build_scheduler_wheel(cfg, scheduler_tmp, templates["znwd_scheduler"])

        # 查找生成的wheel文件
        wheel_files = list(self.dist_dir.glob("znwd_scheduler*.whl"))
        if not wheel_files:
            raise RuntimeError("构建 znwd_scheduler wheel 失败")

        wheel_path = str(wheel_files[0])
        logger.info(f"znwd_scheduler 构建完成: {Path(wheel_path).name}")
        return wheel_path

    def run(self):
        """执行构建过程"""
        logger.info("开始构建所有三个Wheel包...")

        # 准备目录
        self.prepare_directories()

        # 创建配置对象
        cfg = BuildConfig(
            version=self.version,
            operators_dir=self.operators_dir,
            use_uv=self.use_uv,
            dist_dir=self.dist_dir,
            tmp_root=self.tmp_root,
            scheduler_dir=self.scheduler_dir
        )

        # 验证输入
        logger.info("验证构建配置...")
        try:
            validate_inputs(cfg)
        except Exception as e:
            logger.error(f"配置验证失败: {e}")
            logger.info("尝试检查 scheduler 目录是否存在...")

        # 确保构建工具可用
        logger.info("检查构建工具...")
        ensure_build_tools(self.use_uv)

        # 加载模板
        logger.info("加载构建模板...")
        templates = load_templates(cfg)

        # 构建三个包
        wheels = []

        try:
            # 1. 构建 dependencies
            deps_wheel = self.build_dependencies(cfg, templates)
            wheels.append(("znwd_dependencies", deps_wheel))

            # 2. 构建 operators
            ops_wheel = self.build_operators(cfg, templates)
            wheels.append(("znwd_operators", ops_wheel))

            # 3. 构建 scheduler
            scheduler_wheel = self.build_scheduler(cfg, templates)
            wheels.append(("znwd_scheduler", scheduler_wheel))

            # 输出结果
            logger.info("=" * 50)
            logger.info("构建完成！")
            logger.info("=" * 50)

            for name, path in wheels:
                wheel_file = Path(path).name
                logger.info(f"  {name}: {wheel_file}")

            logger.info(f"所有Wheel包已输出到: {self.dist_dir}")

            # 显示文件列表
            logger.info("文件列表:")
            for wheel_file in sorted(self.dist_dir.glob("*.whl")):
                logger.info(f"  {wheel_file.name}")

            return True

        except Exception as e:
            logger.error(f"构建失败: {e}")
            import traceback
            logger.error(f"详细错误:\n{traceback.format_exc()}")
            return False


if __name__ == "__main__":

    # 解析命令行参数
    parser = argparse.ArgumentParser(description="构建Wheel包")
    parser.add_argument("--version", default="1.0.0", help="版本号")
    parser.add_argument("--operators-dir", type=Path,
                        default=Path.cwd() / "../operators",
                        help="算子目录路径")
    parser.add_argument("--scheduler-dir", type=Path, default=None,
                        help="scheduler 目录路径（若未指定，则尝试默认位置）")
    parser.add_argument("--use-uv", default=None,
                        help="使用uv进行构建 (如果未指定，将自动检测)")
    parser.add_argument("--dist-dir", type=Path,
                        default=Path.cwd() / "../dist_wheels",
                        help="输出目录")
    parser.add_argument("--tmp-root", type=Path,
                        default=Path.cwd() / "../.build_tmp",
                        help="临时目录")

    args = parser.parse_args()

    # 检查算子目录是否存在
    if not args.operators_dir.exists():
        logger.error(f"算子目录不存在: {args.operators_dir}")
        logger.info("请确保存在包含 operator.yml 文件的算子目录")
        sys.exit(1)

    # 创建并运行构建器
    builder = BuildAll(
        version=args.version,
        operators_dir=args.operators_dir,
        scheduler_dir=args.scheduler_dir,
        use_uv=args.use_uv,
        dist_dir=args.dist_dir,
        tmp_root=args.tmp_root,
    )

    # 运行构建并直接退出
    sys.exit(0 if builder.run() else 1)