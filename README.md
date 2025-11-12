# znwd-engine

znwd-engine 是后端问答组件的执行引擎，用于根据存储在数据库或上游传入的 `flow_json` 执行算子编排流程。

## 特性

- Python 3.12
- FastAPI 提供 HTTP API
- 使用 uv 管理依赖
- 通过 .env 注入配置（数据库、超时时间等）
- 基于拓扑排序执行 DAG，统一 HTTP 调用算子
- GoldenDB/MySQL 记录运行日志

## 项目结构

```
langgraph-runtime/
├── app/
│   ├── __init__.py
│   ├── main.py                # FastAPI 入口
│   ├── config.py              # 读取 .env 配置
│   ├── api/
│   │   ├── __init__.py
│   │   ├── runtime.py         # POST /runtime/graph/execute
│   │   ├── health.py          # GET /health
│   │   └── log.py             # GET /runtime/graph/logs
│   ├── core/
│   │   ├── logger.py          # loguru 初始化
│   │   ├── db_client.py       # GoldenDB(MySQL) 访问封装
│   │   ├── context_manager.py # 上下文与 {{ }} 模板渲染
│   │   ├── operator_caller.py # 调用算子 HTTP 服务
│   │   └── executor.py        # DAG 执行器（拓扑排序 + 调度）
│   ├── models/
│   │   ├── flow_schema.py     # flow_json / 请求响应模型
│   │   ├── operator_model.py
│   │   └── runtime_result.py
│   └── utils/
│       ├── http_client.py     # httpx + 重试
│       ├── time_utils.py
│       └── id_utils.py        # run_id / trace_id
├── tests/
│   ├── test_executor.py
│   ├── test_operator_call.py
│   └── test_end_to_end.py
├── pyproject.toml             # uv 使用，定义依赖
├── .env.example               # 环境变量示例
├── Dockerfile                 # 生产镜像构建
└── README.md
```

## 本地运行

复制 `.env.example` 为 `.env`，补全数据库信息。

```bash
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Docker部署

```bash
docker build -t langgraph-runtime:0.1.0 .
docker run --env-file .env -p 8000:8000 langgraph-runtime:0.1.0
```

## API列表

- `POST /runtime/graph/execute` 执行编排
- `GET /runtime/graph/logs?run_id=...` 查询运行日志
- `GET /health` 健康检查
