# -*- coding: utf-8 -*-

import asyncio
import shutil
from typing import List, Optional
from loguru import logger
import sys
import zipfile
from pathlib import Path

from ...models.build_models import OperatorBuildInfo
from ..common.minio_client import MinioClient


class WheelBuilder:
    """Wheel包构建器"""

    def __init__(self, minio_client: MinioClient = None):
        self.minio_client = minio_client or MinioClient()

    async def prepare_operators_from_obs(
            self,
            build_id: str,
            operators: List[OperatorBuildInfo],
            output_dir: Path,
            bucket_name: str = "znwd",
            operators_path: str = "operators"
    ) -> Path:
        """从OBS下载算子并准备构建目录"""
        operators_dir = output_dir / "operators"
        operators_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"[{build_id}] 准备从OBS下载算子，数量: {len(operators)}")

        for op_info in operators:
            try:
                # 构建下载路径
                if op_info.published_path:
                    object_name = op_info.published_path
                    if object_name.startswith(f"{bucket_name}/"):
                        object_name = object_name[len(f"{bucket_name}/"):]
                else:
                    version_suffix = f"_{op_info.version}" if op_info.version else ""
                    zip_name = f"{op_info.code}{version_suffix}.zip"
                    object_name = f"{operators_path}/{zip_name}"

                # 创建目标目录
                op_dest_dir = operators_dir / op_info.code

                # 下载和解压
                success = await self._download_and_extract_operator(
                    build_id, bucket_name, object_name, op_dest_dir
                )

                if success:
                    logger.info(f"[{build_id}] 算子准备完成: {op_info.code}")
                else:
                    logger.error(f"[{build_id}] 算子下载失败: {op_info.code}")

            except Exception as e:
                logger.error(f"[{build_id}] 算子准备异常 {op_info.code}: {e}")

        return operators_dir

    async def _download_and_extract_operator(
            self,
            build_id: str,
            bucket_name: str,
            object_name: str,
            dest_dir: Path
    ) -> bool:
        """下载并解压单个算子"""
        temp_dir = dest_dir.parent / f"temp_{dest_dir.name}"
        temp_dir.mkdir(parents=True, exist_ok=True)

        try:
            # 下载zip文件
            zip_file = temp_dir / object_name.split('/')[-1]

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self.minio_client._executor,
                lambda: self.minio_client.client.fget_object(
                    bucket_name=bucket_name,
                    object_name=object_name,
                    file_path=str(zip_file)
                )
            )

            # 解压
            await self._async_extract_zip(zip_file, dest_dir)
            return True

        except Exception as e:
            logger.error(f"[{build_id}] 下载解压失败 {object_name}: {e}")
            return False
        finally:
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    async def _async_extract_zip(self, zip_path: Path, extract_dir: Path):
        """异步解压zip文件"""

        loop = asyncio.get_event_loop()

        def extract_sync():
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                members = zip_ref.infolist()
                top_level_dirs = {
                    m.filename.split('/')[0]
                    for m in members
                    if m.filename.count('/') > 0
                }

                strip_prefix = ""
                if len(top_level_dirs) == 1:
                    strip_prefix = list(top_level_dirs)[0] + "/"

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

        await loop.run_in_executor(None, extract_sync)

    @staticmethod
    async def build_wheel_package(
            operators_dir: Path,
            version: str,
            build_id: str,
            use_uv: Optional[bool] = None,
            output_dir: Optional[Path] = None
    ) -> Path:
        """构建Wheel包"""

        # 找到build_whl目录
        current_file = Path(__file__).resolve()
        build_whl_path = current_file.parent.parent.parent.parent / "build_whl"

        if not build_whl_path.exists():
            raise RuntimeError(f"未找到build_whl目录: {build_whl_path}")

        if str(build_whl_path) not in sys.path:
            sys.path.insert(0, str(build_whl_path))

        try:
            from wheel_builder.api_builder import build_operators_wheel
        except ImportError:
            raise RuntimeError(f"导入构建模块失败: {e}")

        # 创建配置
        config = {
            'version': version,
            'use_uv': use_uv,
            'tmp_root': operators_dir.parent / ".build_tmp",
            'dist_dir': output_dir or (operators_dir.parent / "dist"),
            'operators_dir': operators_dir
        }

        logger.info(f"[{build_id}] 开始构建Wheel包，版本: {version}")

        # 异步执行构建
        loop = asyncio.get_event_loop()
        wheel_file = await loop.run_in_executor(
            None,
            lambda: build_operators_wheel(config, build_id)
        )

        logger.info(f"[{build_id}] Wheel包构建完成: {wheel_file}")
        return Path(wheel_file)