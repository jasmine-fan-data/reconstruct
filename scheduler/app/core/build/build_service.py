# -*- coding: utf-8 -*-

import asyncio
import tempfile
import shutil
import uuid
import sys
from pathlib import Path
from typing import List
from datetime import datetime
from loguru import logger

from ..common.build_config_accessor import BuildConfigAccessor
from ..common.minio_client import MinioClient
from ...models.build_models import (
    BuildStatus,
    OperatorBuildRequest,
    OperatorBuildResponse, OperatorBuildInfo
)


class OperatorBuildService:
    """算子构建服务"""

    def __init__(self):
        self.config = BuildConfigAccessor()
        self.minio_client = MinioClient()

    async def build_operators_wheel(
            self,
            request: OperatorBuildRequest,
            trace_id: str = None
    ) -> OperatorBuildResponse:
        """构建算子Wheel包"""
        build_id = f"build_{uuid.uuid4().hex[:8]}"
        start_time = datetime.now()

        # 创建构建响应
        response = OperatorBuildResponse(
            build_id=build_id,
            status=BuildStatus.BUILDING,
            build_version=request.build_version,
            operator_count=len(request.operators),
            wheel_path="",
            wheel_name="",
            duration_ms=0,
            error_message=None
        )

        logger.info(f"[{build_id}] 开始构建算子Wheel包, 版本: {request.build_version}")
        logger.info(f"[{build_id}] 算子数量: {len(request.operators)}")

        try:
            # 1. 构建Wheel包
            wheel_file = await self._build_wheel_package(
                build_id, request, response
            )

            # 2. 上传到OBS
            obs_path = await self._upload_to_obs(
                build_id, wheel_file, request.build_version
            )

            # 3. 更新响应状态
            duration = int((datetime.now() - start_time).total_seconds() * 1000)
            response.status = BuildStatus.SUCCESS
            response.wheel_path = obs_path
            response.wheel_name = wheel_file.name
            response.duration_ms = duration

            logger.info(f"[{build_id}] Wheel包构建成功, 存储路径: {obs_path}")
            logger.info(f"[{build_id}] 构建耗时: {duration}ms")

            return response

        except Exception as e:
            duration = int((datetime.now() - start_time).total_seconds() * 1000)
            response.status = BuildStatus.FAILED
            response.error_message = str(e)
            response.duration_ms = duration

            logger.error(f"[{build_id}] Wheel包构建失败: {e}")

            return response

    async def _build_wheel_package(
            self,
            build_id: str,
            request: OperatorBuildRequest,
            response: OperatorBuildResponse
    ) -> Path:
        """构建Wheel包"""
        logger.info(f"[{build_id}] 开始构建Wheel包...")

        original_sys_path = sys.path.copy()

        try:
            try:
                from build_whl.wheel_builder.config import create_build_config
                logger.info(f"[{build_id}] 成功导入构建配置模块")
            except ImportError as e:
                current_file = Path(__file__).resolve()

                possible_roots = [
                    current_file.parent.parent.parent.parent.parent,
                    Path.cwd()
                ]

                build_whl_path = None
                for root in possible_roots:
                    candidate = root / "build_whl"
                    if candidate.exists():
                        build_whl_path = candidate
                        logger.info(f"[{build_id}] 找到build_whl目录: {build_whl_path}")
                        break

                if not build_whl_path:
                    for root in [current_file.parent] + list(current_file.parents):
                        candidate = root / "build_whl"
                        if candidate.exists():
                            build_whl_path = candidate
                            logger.info(f"[{build_id}] 通过遍历找到build_whl目录: {build_whl_path}")
                            break

                if not build_whl_path:
                    for item in Path.cwd().iterdir():
                        if item.is_dir() and item.name == "build_whl":
                            build_whl_path = item
                            logger.info(f"[{build_id}] 在当前目录找到build_whl目录: {build_whl_path}")
                            break

                if not build_whl_path:
                    raise RuntimeError(f"[{build_id}] 无法找到build_whl目录")

                if str(build_whl_path) not in sys.path:
                    sys.path.insert(0, str(build_whl_path))
                    logger.info(f"[{build_id}] 已将 {build_whl_path} 添加到 sys.path")

                try:
                    from wheel_builder.config import create_build_config
                    logger.info(f"[{build_id}] 成功导入构建配置模块（动态路径）")
                except ImportError as e2:
                    logger.error(f"[{build_id}] 仍然无法导入构建模块: {e2}")
                    logger.info(f"[{build_id}] 当前sys.path: {sys.path[:10]}")  # 只显示前10个路径
                    raise RuntimeError(f"构建模块导入失败: {e2}")

            # 导入构建模块
            try:
                from wheel_builder.builders.operators_wheel import build_operators_wheel as build_wheel_func
                from wheel_builder.templates import load_templates
                from wheel_builder.utils import ensure_build_tools
                logger.info(f"[{build_id}] 构建模块导入成功")
            except ImportError as e:
                logger.error(f"[{build_id}] 导入构建模块失败: {e}")
                logger.info(f"[{build_id}] 尝试从build_whl子模块导入...")

                # 尝试另一种导入方式
                try:
                    from build_whl.wheel_builder.builders.operators_wheel import \
                        build_operators_wheel as build_wheel_func
                    from build_whl.wheel_builder.templates import load_templates
                    from build_whl.wheel_builder.utils import ensure_build_tools
                    logger.info(f"[{build_id}] 从build_whl子模块导入成功")
                except ImportError as e2:
                    logger.error(f"[{build_id}] 两种导入方式都失败: {e}, {e2}")

                    # 检查模块是否存在
                    current_file = Path(__file__).resolve()
                    possible_locations = [
                        current_file.parent.parent.parent.parent.parent / "build_whl" / "wheel_builder" / "builders" / "operators_wheel.py",
                        Path.cwd() / "build_whl" / "wheel_builder" / "builders" / "operators_wheel.py",
                    ]

                    for loc in possible_locations:
                        logger.info(f"[{build_id}] 检查文件是否存在: {loc}")
                        logger.info(f"[{build_id}] 文件存在: {loc.exists()}")

                    raise RuntimeError(f"构建模块导入失败: {e2}")

            # 创建临时目录
            temp_dir = Path(tempfile.mkdtemp(prefix=f"wheel_build_{build_id}_"))
            logger.info(f"[{build_id}] 创建临时目录: {temp_dir}")

            try:
                # 创建构建配置
                config = create_build_config(
                    version=request.build_version,
                    use_uv=None,
                    tmp_root_name=".build_tmp",
                    dist_dir_name="dist"
                )

                # 确保构建工具可用
                ensure_build_tools(config.use_uv)

                # 加载模板
                templates = load_templates(config)
                operators_template = templates["znwd_operators"]

                # 记录模板信息用于调试
                logger.info(f"[{build_id}] 使用模板文件: {operators_template.template_file}")
                logger.info(f"[{build_id}] 模板文件存在: {operators_template.template_file.exists()}")

                # 创建过滤后的算子目录（从OBS下载指定算子）
                filtered_dir = await self._create_filtered_operators_dir(
                    build_id, temp_dir, request.operators
                )

                # 更新配置中的算子目录、临时目录和输出目录
                config = config.replace(
                    operators_dir=filtered_dir,
                    tmp_root=temp_dir,
                    dist_dir=temp_dir / "dist"
                )

                # 创建项目目录
                proj_dir = temp_dir / "znwd_operators"
                proj_dir.mkdir(parents=True, exist_ok=True)

                # 异步执行构建
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None,
                    lambda: build_wheel_func(config, proj_dir, operators_template)
                )

                # 查找生成的Wheel文件
                dist_dir = config.dist_dir
                wheel_files = list(dist_dir.glob("*.whl"))

                if not wheel_files:
                    raise RuntimeError(f"[{build_id}] 未找到生成的Wheel文件")

                wheel_file = wheel_files[0]
                logger.info(f"[{build_id}] Wheel文件生成成功: {wheel_file}")

                return wheel_file

            except Exception as e:
                if temp_dir.exists():
                    shutil.rmtree(temp_dir, ignore_errors=True)
                raise

        except Exception as e:
            logger.error(f"[{build_id}] Wheel包构建过程异常: {e}")
            raise
        finally:
            sys.path = original_sys_path

    async def _create_filtered_operators_dir(
            self,
            build_id: str,
            temp_dir: Path,
            operators: List[OperatorBuildInfo]
    ) -> Path:
        """
        从OBS下载算子并创建过滤后的算子目录
        """
        filtered_dir = temp_dir / "filtered_operators"
        filtered_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"[{build_id}] 创建过滤后的算子目录: {filtered_dir}")
        logger.info(f"[{build_id}] 需要下载的算子数量: {len(operators)}")

        # 获取OBS配置
        bucket_name = self.config.get_minio_value("bucket_name", "znwd")
        operators_path = self.config.get_minio_value("operators_path", "operators")

        success_count = 0
        for op_info in operators:
            operator_code = op_info.code

            if not operator_code:
                logger.warning(f"[{build_id}] 跳过无效的算子信息: {op_info}")
                continue

            logger.info(f"[{build_id}] 开始下载算子: {operator_code}")

            try:
                # 构建OBS中的算子包路径
                if op_info.published_path:
                    object_name = op_info.published_path
                    if object_name.startswith(f"{bucket_name}/"):
                        object_name = object_name[len(f"{bucket_name}/"):]
                    zip_name = object_name.split("/")[-1]
                else:
                    version_suffix = f"_{op_info.version}" if op_info.version else ""
                    zip_name = f"{operator_code}{version_suffix}.zip"
                    object_name = f"{operators_path}/{zip_name}"

                # 创建算子目标目录
                op_dest_dir = filtered_dir / operator_code

                # 创建临时下载目录
                op_temp_dir = temp_dir / f"download_{operator_code}"
                op_temp_dir.mkdir(parents=True, exist_ok=True)

                # 下载算子zip文件
                local_zip_path = op_temp_dir / zip_name

                logger.info(f"[{build_id}] 从OBS下载算子包: {bucket_name}/{object_name}")

                # 异步下载文件
                success = await self._download_with_retry(
                    build_id, bucket_name, object_name, local_zip_path, max_retries=3
                )

                if not success:
                    logger.error(f"[{build_id}] 算子下载失败: {operator_code}")
                    continue

                logger.info(f"[{build_id}] 下载完成，开始解压: {local_zip_path}")

                # 解压算子包
                await self._async_extract_operator_zip(local_zip_path, op_dest_dir)

                # 清理临时文件
                if local_zip_path.exists():
                    local_zip_path.unlink()

                # 清理临时目录
                shutil.rmtree(op_temp_dir, ignore_errors=True)

                success_count += 1
                logger.info(f"[{build_id}] 算子下载解压成功: {operator_code}")

            except Exception as e:
                logger.error(f"[{build_id}] 下载算子 {operator_code} 失败: {e}")
                continue

        # 检查是否成功下载了算子
        if success_count == 0:
            raise RuntimeError(f"[{build_id}] 未成功下载任何算子")

        logger.info(f"[{build_id}] 成功下载算子数量: {success_count}/{len(operators)}")
        return filtered_dir

    async def _download_with_retry(
            self,
            build_id: str,
            bucket_name: str,
            object_name: str,
            local_path: Path,
            max_retries: int = 3
    ) -> bool:
        """
        带重试的下载函数
        """
        for attempt in range(max_retries):
            try:
                loop = asyncio.get_event_loop()

                def download_sync():
                    return self.minio_client.client.fget_object(
                        bucket_name=bucket_name,
                        object_name=object_name,
                        file_path=str(local_path)
                    )

                await loop.run_in_executor(
                    self.minio_client._executor,
                    download_sync
                )
                logger.info(f"[{build_id}] 下载成功: {object_name}")
                return True

            except Exception as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # 指数退避
                    logger.warning(f"[{build_id}] 下载失败，{wait_time}秒后重试 (尝试 {attempt + 1}/{max_retries}): {e}")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"[{build_id}] 下载失败，已达最大重试次数: {e}")
                    return False

        return False

    async def _async_extract_operator_zip(self, zip_path: Path, extract_dir: Path):
        """
        异步解压算子zip文件
        """
        loop = asyncio.get_event_loop()

        def extract_sync():
            import zipfile
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                # 获取所有文件
                members = zip_ref.infolist()

                # 检查是否有顶层目录
                top_level_dirs = {
                    m.filename.split('/')[0]
                    for m in members
                    if m.filename.count('/') > 0
                }

                strip_prefix = ""
                if len(top_level_dirs) == 1:
                    strip_prefix = list(top_level_dirs)[0] + "/"

                # 解压文件
                for m in members:
                    filename = m.filename

                    if strip_prefix and filename.startswith(strip_prefix):
                        filename = filename[len(strip_prefix):]

                    if not filename:
                        continue

                    target_path = extract_dir / filename

                    if m.is_dir():
                        target_path.mkdir(parents=True, exist_ok=True)
                    else:
                        target_path.parent.mkdir(parents=True, exist_ok=True)
                        with zip_ref.open(m) as src, open(target_path, "wb") as dst:
                            shutil.copyfileobj(src, dst)

        await loop.run_in_executor(
            None,
            extract_sync
        )

    async def _upload_to_obs(
            self,
            build_id: str,
            wheel_file: Path,
            version: str
    ) -> str:
        """
        上传Wheel文件到OBS
        """
        logger.info(f"[{build_id}] 开始上传Wheel文件到OBS...")

        # 获取配置
        bucket_name = self.config.get_minio_value("bucket_name", "znwd")
        operators_whl_path = self.config.get_operators_whl_path()

        # 生成OBS中的对象名称
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        object_name = f"{operators_whl_path}/{version}/{wheel_file.name}"

        logger.info(f"[{build_id}] 上传Wheel文件到OBS: {object_name}")

        try:
            # 异步上传文件
            loop = asyncio.get_event_loop()

            def upload_sync():
                return self.minio_client.client.fput_object(
                    bucket_name=bucket_name,
                    object_name=object_name,
                    file_path=str(wheel_file),
                    content_type="application/zip"
                )

            # 执行上传
            await loop.run_in_executor(
                self.minio_client._executor,
                upload_sync
            )

            # 构建完整的OBS路径
            obs_path = f"{bucket_name}/{object_name}"
            logger.info(f"[{build_id}] Wheel文件上传成功: {obs_path}")

            return obs_path

        except Exception as e:
            logger.error(f"[{build_id}] 上传到OBS失败: {e}")
            raise RuntimeError(f"上传到OBS失败: {str(e)}")