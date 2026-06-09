## 智能问答组件执行引擎

一个基于 LangGraph 的多算子编排执行引擎，支持多种问答流程场景。通过模块化的算子设计实现灵活编排，支持接入 LLM 服务、向量检索服务、重排序服务，适用于构建企业级知识库问答系统的场景。

## 1. 整体概述

本项目提供了一个高可扩展的智能问答执行框架，包含多个功能算子，这些算子可以通过编排节点的方式组合成完整问答流程。

目前包含如下核心能力：

- 基于 LLM 的问题重写、意图识别
- 向量检索与全文检索混合召回
- 基于模型重排序的结果精排
- 基于规则或模型的过滤处理
- 最终答案生成与参考文献输出

算子采用插件式设计，利用沙箱机制，可以独立部署与测试，灵活组合。

## 2. 目录结构

```
project/
├── docs/                                     # 文档资源目录
├── operators/                                # 算子实现目录
│   ├── query_rewriter/                       # 重写扩展算子
│   ├── intent_classifier/                    # 意图识别算子
│   ├── faq_retriever/                        # FAQ检索算子
│   ├── hybrid_retriever/                     # 混合检索算子
│   ├── doc_reranker/                         # 文档重排序算子
│   ├── data_filter/                          # 数据过滤算子
│   ├── answer_aggregator/                    # 答案聚合算子
│   ├── entity_extractor/                     # 实体提取算子
│   ├── function_call_operator/               # 函数调用算子
│   ├── index_mapper/                         # 索引映射算子
│   ├── index_query_caller/                   # 索引查询调用算子
│   ├── parameter_normalizer/                 # 参数规范化算子
│   ├── result_formatter/                     # 结果格式化算子
│   ├── image_generator/                      # 文生图算子
│   ├── ner_extractor/                        # 命名实体识别算子
│   ├── text_analyzer/                        # 文本分析算子
│   ├── doc_meta_searcher/                    # 文档元信息查询算子
│   ├── tts_generator/                        # 文本转语音算子
│   ├── deep_researcher/                      # 深度研究算子
│   ├── text_summarizer/                      # 文本归纳总结算子
│   └── generic_knowledge_retriever/          # 通用知识检索算子
├── scheduler/                                # 调度器目录
│   ├── app/                                  # 应用核心代码
│   │   ├── api/                              # API接口层
│   │   │   ├── health.py                     # 健康检查接口
│   │   │   ├── build_operator.py             # whl打包执行接口
│   │   │   ├── execute_operator.py           # 算子单独执行接口
│   │   │   └── execute_graph.py              # 编排流程执行接口
│   │   ├── core/                             # 核心业务逻辑层
│   │   │   ├── base_executor.py              # 基础执行器
│   │   │   ├── build/                        # 打包模块
│   │   │   │   ├── build_templates           # 打包额外引入的文件
│   │   │   │   ├── wheel_builder_core        # 打包核心实现逻辑
│   │   │   │   ├── build_logger.py           # 打包日志
│   │   │   │   ├── build_service.py          # 打包服务
│   │   │   │   └── wheel_builder.py          # whl包构建器
│   │   │   ├── common/                       # 公共模块
│   │   │   │   ├── build_config_accessor.py  # 打包配置访问器
│   │   │   │   ├── config_accessor.py        # 配置访问器
│   │   │   │   ├── config_manager.py         # 配置管理
│   │   │   │   ├── constants.py              # 常量定义
│   │   │   │   ├── context_manager.py        # 上下文管理
│   │   │   │   ├── error_handler.py          # 错误处理
│   │   │   │   ├── error_response.py         # 错误响应
│   │   │   │   ├── logger_formatter.py       # 日志格式化
│   │   │   │   ├── redis_logger.py           # Redis日志客户端
│   │   │   │   ├── unified_logger.py         # 统一日志管理器
│   │   │   │   ├── server_logger.py          # 服务日志管理器
│   │   │   │   ├── retry_timeout_handler.py  # 重试与超时处理
│   │   │   │   └── minio_client.py           # MinIO/S3客户端
│   │   │   ├── utils/                        # 工具函数层
│   │   │   │   ├── time_utils.py             # 时间处理工具
│   │   │   │   ├── path_utils.py             # 路径处理工具
│   │   │   │   ├── data_utils.py             # 数据处理工具
│   │   │   │   ├── evaluator_utils.py        # 表达式求值工具
│   │   │   │   ├── type_utils.py             # 类型转换工具
│   │   │   │   ├── hash_utils.py             # 哈希计算工具
│   │   │   │   └── obs_utils.py              # OBS相关工具
│   │   │   ├── operator/                     # 算子执行模块
│   │   │   │   ├── code_executor.py          # 代码内置节点
│   │   │   │   ├── llm_stream_executor.py    # 流式内置节点
│   │   │   │   ├── operator_cache.py         # 算子缓存管理
│   │   │   │   ├── operator_executor.py      # 算子执行器
│   │   │   │   ├── operator_registry.py      # 算子注册表
│   │   │   │   ├── operator_runner.py        # 算子运行器
│   │   │   │   └── operator_sandbox.py       # 算子沙箱隔离
│   │   │   └── template/                     # 模板流程模块
│   │   │       ├── template_builder.py       # 模板构建器
│   │   │       ├── template_executor.py      # 模板执行器
│   │   │       ├── template_result_collector.py  # 结果收集器
│   │   │       ├── template_router.py        # 路由决策器
│   │   │       └── template_runner.py        # 模板节点运行器
│   │   └── models/                           # 数据模型层
│   │       ├── base.py                       # 基础模型类
│   │       ├── build_models.py               # 打包模型类
│   │       └── schemas.py                    # API数据模型
│   ├── config/                               # 配置文件目录
│   │   └── config.yaml                       # 应用配置文件
│   ├── main.py                               # 函数调用入口
│   └── server.py                             # FastAPI服务启动器
├── config/                                   # 配置文件目录
│   └── config.yaml                           # 应用配置文件
├── main.py                                   # 函数调用入口
└── server.py                                 # FastAPI服务启动器
├── engine_tests/                             # 测试目录
│   ├── template_batch_test                   # 模板编排批量跑数据集测试
│   ├── scheduler_test.sh                     # 算子与模板接口测试脚本
│   ├── test_operators.json                   # 算子单独运行的输入
│   ├── test_knowledge_template_v1.json       # 知识问答模板编排输入
│   ├── test_index_template_v2.json           # 指标问答模板编排输入
│   ├── test_whole_template_v2.json           # 完整模板编排输入
│   ├── test_parallel_template_v3.json        # 算子并行执行编排模板输入
│   ├── test_api_concurrency.py               # API方式请求模板压力测试
│   ├── test_def_concurrency.py               # 函数方式请求模板压力测试
│   └── test_whl_build.sh                     # whl打包接口测试脚本
├── scripts/                                  # 工具脚本
│   ├── cat_redis_log.py                      # 查看Redis实时日志脚本
│   ├── local_build_wheels.py                 # 本地whl打包脚本
│   ├── check_operators_spec.py               # 算子格式检查脚本
│   ├── zip_operators.py                      # 算子压缩备份脚本
│   └── llm_stress_test.py                    # 大模型服务压力测试脚本
├── deploy.sh                                 # Docker部署脚本
├── Dockerfile                                # Docker镜像构建
├── scheduler_main.py                         # 编排执行器的函数调用
├── pyproject.toml                            # 项目配置和依赖管理
└── README.md                                 # 项目说明文档
```

## 3. 本地运行

### 3.1 环境准备

本项目使用 Python 3.10.16 及 `uv` 进行依赖管理，请确保本地已安装：

```shell
$ uv sync
```

### 3.2 测试算子

进入任意算子目录，例如：

```shell
$ cd operators/answer_aggregator
$ python main.py
```

### 3.3 启动调度器

```shell
$ cd scheduler
$ uvicorn server:app --host 0.0.0.0 --port 8000 --reload  // 开发调试
$ uvicorn server:app --host 0.0.0.0 --port 8000           // 生产环境
```

## 4. 项目部署

本项目使用 `FastAPI + Uvicorn` 构建服务，使用 `Docker` 部署服务。

```shell
$ docker build -t znwd_engine_image:latest .
$ docker run --name znwd_engine -itd -p 8000:8000 znwd_engine_image:latest
$ docker update znwd_engine --restart=always
```

## 5. 版本控制

### 5.1 提交规范

[1] 按模块提交：如果一次修改涉及多个功能点，请分开多次提交，提交时必须写注释。

[2] 语义化注释：注释首行简明扼要说明本次提交内容，并在注释前面添加前缀。

- feat: 新功能、新特性
- fix: 修改 bug
- perf: 更改代码，以提高性能
- refactor: 代码重构
- docs: 文档修改
- style: 代码格式修改
- test: 测试用例新增、修改
- build: 影响项目构建或依赖项修改
- revert: 恢复上一次提交
- ci: 持续集成相关文件修改
- release: 发布新版本
- workflow: 工作流相关文件修改
- chore: 其他修改

### 5.2 分支规范

分支规范支持以下前缀，其结构应为：`<type>/<description>`

- `main`：主要开发分支（例如 `main`、`master` 或 `develop`）
- `feature/` (或 `feat/`)：用于新功能（例如 `feature/add-login-page`, `feat/add-login-page`）
- `bugfix/` (或 `fix/`)：用于错误修复（例如 `bugfix/fix-header-bug`, `fix/header-bug`）
- `hotfix/`：用于紧急修复（例如 `hotfix/security-patch`）
- `release/`：用于准备发布的分支（例如 `release/v1.2.0`）
- `chore/`：用于非代码任务，如依赖项、文档更新（例如 `chore/update-dependencies`）

基本规则：

- 使用小写字母、数字、连字符和点：分支名称应全部使用小写字母 (`a-z`)、数字 (`0-9`) 及连字符 (`-`) 进行分隔。避免使用特殊字符、下划线或空格。对于 release 分支，可以在描述中使用点 (`.`) 来表示版本号（例如 `release/v1.2.0`）。
- 禁止连续、开头或结尾的连字符或点：确保连字符和点不能连续出现（例如 `feature/new--login`, `release/v1.-2.0`），也不能出现在描述的开头或结尾（例如 `feature/-new-login`, `release/v1.2.0.`）。
- 保持清晰简洁：分支名称应简明扼要，清楚表达工作的内容和目的。

### 5.3 版本规范

语义版本号分为 X.Y.Z 三位，分别代表主版本号、次版本号和补丁版本号。当代码变更时，版本号按以下原则更新。

- 如果只是修复bug，需要更新Z位。
- 如果是新增了功能，但是向下兼容，需要更新Y位。
- 如果有大变动，向下不兼容，需要更新X位。
