# 构建阶段
FROM python:3.10-slim AS builder

WORKDIR /app

#RUN pip config set global.index-url https://mirrors.cloud.tencent.com/pypi/simple \
#    && pip config set install.trusted-host mirrors.cloud.tencent.com

RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple \
    && pip config set install.trusted-host mirrors.aliyun.com

RUN pip install uv

COPY pyproject.toml uv.lock* ./
RUN uv pip install --system --no-cache -r pyproject.toml

# 运行阶段
FROM python:3.10-slim

WORKDIR /app

# 创建必要的目录
RUN mkdir -p /app/operators /app/config /app/logs

COPY --from=builder /usr/local/lib/python3.10/site-packages/ /usr/local/lib/python3.10/site-packages/
COPY --from=builder /usr/local/bin/ /usr/local/bin/
COPY . .

# 设置适当的权限
RUN chmod -R 755 /app/operators /app/logs

ENV PYTHONPATH=/app:/app/scheduler

EXPOSE 8000

# 使用多worker进程
CMD ["uvicorn", "scheduler.server:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "8"]