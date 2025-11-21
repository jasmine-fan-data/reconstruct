# 构建阶段
FROM python:3.10-slim AS builder

WORKDIR /app

RUN pip config set global.index-url https://mirrors.cloud.tencent.com/pypi/simple \
    && pip config set install.trusted-host mirrors.cloud.tencent.com

RUN pip install uv

COPY pyproject.toml uv.lock* ./
RUN uv pip install --system --no-cache -r pyproject.toml

# 运行阶段
FROM python:3.10-slim

WORKDIR /app

COPY --from=builder /usr/local/lib/python3.10/site-packages/ /usr/local/lib/python3.10/site-packages/
COPY --from=builder /usr/local/bin/ /usr/local/bin/
COPY . .

ENV PYTHONPATH=/app:/app/scheduler

EXPOSE 8000

# 使用多worker进程
CMD ["uvicorn", "scheduler.app.server:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "8"]