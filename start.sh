#!/bin/sh
set -e

# 启动 mock api 服务
uvicorn log_analysis_mock_api:app \
  --host 0.0.0.0 \
  --port 8005 \
  --app-dir /app/scripts/log_analysis_mock_api &

# 启动 engine 主服务
exec uvicorn scheduler.server:app --host 0.0.0.0 --port 8000 --workers 8