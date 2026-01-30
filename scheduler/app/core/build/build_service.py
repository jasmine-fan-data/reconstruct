# -*- coding: utf-8 -*-

import asyncio
import shutil
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from loguru import logger

from .wheel_builder import WheelBuilder
from .build_logger import BuildLogger
from ..common.build_config_accessor import BuildConfigAccessor
from ..common.minio_client import MinioClient
from ...models.build_models import (
    BuildStatus,
    OperatorBuildRequest,
    OperatorBuildResponse
)


class OperatorBuildService:
    """算子构建服务 - API模式（从OBS下载指定算子）"""

    def __init__(self):
        self.config = BuildConfigAccessor()
        self.wheel_builder = WheelBuilder()
        self.minio_client = MinioClient()

    async def build_operators_wheel(
            self,
            request: OperatorBuildRequest,
            trace_id: str = None
    ) -> OperatorBuildResponse:
        """构建算子Wheel包并上传到OBS"""
        build_id = f"build_{uuid.uuid4().hex[:8]}"
        trace_id = trace_id or request.trace_id or f"trace_build_{uuid.uuid4().hex[:8]}"

        BuildLogger.log_build_start(trace_id, {
            'build_id': build_id,
            'build_version': request.build_version,
            'operator_count': len(request.operators),
            'build_type': 'api_from_obs'
        })

        start_time = datetime.now()

        response = OperatorBuildResponse(
            build_id=build_id,
            trace_id=trace_id,
            status=BuildStatus.BUILDING,
            build_version=request.build_version,
            operator_count=len(request.operators),
            wheel_path="",
            wheel_name="",
            duration_ms=0,
            error_message=None
        )

        try:
            BuildLogger.log_build_progress(trace_id, "准备阶段", "创建临时目录")

            # 1. 创建临时目录
            temp_dir = Path(tempfile.mkdtemp(prefix=f"wheel_build_{build_id}_"))

            try:
                # 2. 从OBS下载算子
                BuildLogger.log_build_progress(trace_id, "下载阶段", f"开始下载{len(request.operators)}个算子")

                bucket_name = self.config.get_minio_value("bucket_name", "znwd")
                operators_path = self.config.get_minio_value("operators_path", "operators")

                operators_dir = await self.wheel_builder.prepare_operators_from_obs(
                    build_id=build_id,
                    operators=request.operators,
                    output_dir=temp_dir,
                    bucket_name=bucket_name,
                    operators_path=operators_path
                )

                # 3. 构建Wheel包
                BuildLogger.log_build_progress(trace_id, "构建阶段", "开始构建Wheel包")

                wheel_file = await WheelBuilder.build_wheel_package(
                    operators_dir=operators_dir,
                    version=request.build_version,
                    build_id=build_id,
                    use_uv=None,  # 使用默认配置
                    output_dir=temp_dir / "dist"
                )

                # 4. 上传到OBS
                BuildLogger.log_build_progress(trace_id, "上传阶段", "上传到OBS")

                obs_path = await self._upload_to_obs(
                    build_id, wheel_file
                )

                # 5. 更新响应
                duration = int((datetime.now() - start_time).total_seconds() * 1000)
                response.status = BuildStatus.SUCCESS
                response.wheel_path = obs_path
                response.wheel_name = wheel_file.name
                response.duration_ms = duration

                BuildLogger.log_build_end(
                    trace_id=trace_id,
                    status="success",
                    build_info={
                        'build_id': build_id,
                        'wheel_path': obs_path,
                        'wheel_name': wheel_file.name
                    },
                    duration_ms=duration
                )

                return response

            finally:
                # 清理临时目录
                if temp_dir.exists():
                    shutil.rmtree(temp_dir, ignore_errors=True)

        except Exception as e:
            duration = int((datetime.now() - start_time).total_seconds() * 1000)
            response.status = BuildStatus.FAILED
            response.error_message = str(e)
            response.duration_ms = duration

            BuildLogger.log_build_end(
                trace_id=trace_id,
                status="fail",
                build_info={
                    'build_id': build_id,
                    'error': str(e)
                },
                duration_ms=duration
            )

            logger.error(f"[{build_id}] Wheel包构建失败: {e}")
            return response

    async def _upload_to_obs(self, build_id: str, wheel_file: Path) -> str:
        """上传Wheel文件到OBS"""
        bucket_name = self.config.get_minio_value("bucket_name", "znwd")
        operators_whl_path = self.config.get_operators_whl_path()

        object_name = f"{operators_whl_path}/{wheel_file.name}"

        loop = asyncio.get_event_loop()

        await loop.run_in_executor(
            self.minio_client._executor,
            lambda: self.minio_client.client.fput_object(
                bucket_name=bucket_name,
                object_name=object_name,
                file_path=str(wheel_file),
                content_type="application/zip"
            )
        )

        obs_path = f"{bucket_name}/{object_name}"
        logger.info(f"[{build_id}] 上传成功: {obs_path}")

        return obs_path