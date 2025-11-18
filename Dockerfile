# 使用官方轻量级 Python 镜像
FROM python:3.12-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# 将整个项目复制到容器中
COPY . .

# 安装 uv
RUN pip install uv

# 使用 uv 同步依赖
RUN uv sync

# 设置 PYTHONPATH
ENV PYTHONPATH=/app

# 暴露 FastAPI 默认端口
EXPOSE 8000

# 启动调度器（使用 scheduler/app/server.py，应用入口为 FastAPI）
CMD ["uvicorn", "scheduler.app.server:app", "--host", "0.0.0.0", "--port", "8000"]
