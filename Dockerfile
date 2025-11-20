# 使用官方轻量级 Python 镜像
FROM python:3.10-slim

# 设置工作目录
WORKDIR /app

# 设置 PIP 使用腾讯镜像源
RUN pip config set global.index-url https://mirrors.cloud.tencent.com/pypi/simple \
    && pip config set install.trusted-host mirrors.cloud.tencent.com

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 安装 uv
RUN pip install uv

# 首先复制依赖文件
COPY pyproject.toml uv.lock* ./

# 使用 uv 同步依赖到系统 Python 环境
RUN uv sync --no-dev --no-editable

# 复制项目代码
COPY . .

# 设置 PYTHONPATH 包含项目根目录
ENV PYTHONPATH=/app:/app/scheduler

# 暴露 FastAPI 默认端口
EXPOSE 8000

# 使用 uv run 启动应用
CMD ["uv", "run", "uvicorn", "scheduler.app.server:app", "--host", "0.0.0.0", "--port", "8000"]