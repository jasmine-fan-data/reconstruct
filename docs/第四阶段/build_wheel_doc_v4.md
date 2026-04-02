## 1. 对外交付

### 1.1 对外交付目标

- 算子、编排模板都可在外部创设平台单独运行。 

### 1.2 创设平台局限

- 外部智能体平台存在限制：1）不支持配置镜像与虚拟环境  2）只能走函数调用，起不了服务  3）没有测试环境，只有生产环境

### 1.3 对外交付形式

3个wheel包（公共依赖1个、所有算子1个、编排执行器1个），配套说明文档，编排模板

- 算子交付：2个wheel包（公共依赖+所有算子），在创设平台拖Python代码组件，根据说明文档直接调用。
- 编排交付：3个wheel包（公共依赖+所有算子），在创设平台拖Python代码组件，根据说明文档写main函数，里面引用编排模板JSON，调用。

## 2. 打包过程

### 2.1 依赖安装

打包需要安装的依赖，需要加到 pyproject.toml 里（目前版本已将其集成进去）。

```shell
$ uv pip install build hatchling
```

注：如果不使用 uv 的话，也可以用 pip，去掉开头的 uv 即可。

### 2.2 wheel打包

打包配置文件在 ./build_wheel/wheel_builder/config.py，可按需调整这里的配置，大多用默认的即可。

./scheduler/config/config.yaml 还有几项需要固定配置（目前版本的打包脚本会自动替换，无需手动修改）。

- 将 cache.operators_dir 的值改为 ../znwd_operators/operators
- 将 cache.enable_obs_download 的值改为 false
- 将 redis_logs.enabled 的值改为 false 

执行 ./scripts/local_build_wheels.py 即可。

打包的核心逻辑在 ./scheduler/app/core/build，目录结构如下：

```INI
.
├── build_service.py
├── wheel_builder.py
├── build_logger.py
├── build_templates
│   ├── znwd_dependencies
│   │   └── znwd_dependencies.toml
│   ├── znwd_operators
│   │   ├── vendor_init.py
│   │   ├── vendor_sitecustomize.py
│   │   ├── znwd_operators.toml
│   │   └── znwd_operators_init.py
│   └── znwd_scheduler
│       └── znwd_scheduler.toml
└── wheel_builder
    ├── __init__.py
    ├── build_backend.py
    ├── builders
    │   ├── __init__.py
    │   ├── dependencies_wheel.py
    │   ├── operators_wheel.py
    │   └── scheduler_wheel.py
    ├── config.py
    ├── deps_reader.py
    ├── operators.py
    ├── pyproject_writer.py
    ├── templates.py
    ├── utils.py
    └── validator.py
```

## 3. 验证过程

### 3.1 wheel安装

建议另开一个项目（用原项目也可以跑），单独创建 uv 虚拟环境，安装whl。

```shell
$ uv venv --python 3.10 .venv
$ source .venv/bin/activate

$ uv pip install \
  --no-index \
  --no-cache-dir \
  --find-links /your_path/dist_wheels \
  znwd_dependencies==1.0.0 \
  znwd_operators==1.0.0 \
  znwd_scheduler==1.0.0
```

注：如果不使用 uv 的话，也可以用 pip，去掉开头的 uv 即可。

### 3.2 使用方式

使用方式非常简单，只要在开头引包时加上这个，不需要逐个修改依赖，即可使用 whl 里的包。

```python
import znwd_dependencies
import znwd_operators       
import znwd_scheduler
```

#### 3.2.1 测试公共依赖

test_dependencies.py

```python
# -*- coding: utf-8 -*-

import znwd_dependencies
import jieba

print("jieba version:", jieba.__version__)
print("jieba module file:", jieba.__file__)

text = "基于大模型的算子编排执行器需要支持离线部署"
words = jieba.lcut(text)

print("input :", text)
print("output:", "/".join(words))
```

#### 3.2.2 测试算子调用

test_operators.py

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json


if __name__ == "__main__":
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡额度提升需要满足哪些条件？"},
            {"role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件"},
            {"role": "user", "content": "那这个要怎么申请？"},
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
        },
        "rewrite_rounds": 2,
        "expand_size": 3,
    }

    out = znwd_operators.run("query_rewriter_1_0_0", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

#### 3.2.3 测试多算子调用

需求情景：在创设平台拖拽一个节点，在里面连续使用多个算子。

test_multiple_operators

```python
# -*- coding: utf-8 -*-

import importlib
import sys
import json

import znwd_operators


def run_operator(operator_name: str, payload: dict) -> dict:
    """带清理机制的 znwd_operators.run() 包装，防止多算子间同名模块污染。"""
    path_before = set(sys.path)

    try:
        return znwd_operators.run(operator_name, payload)
    finally:
        # 找出本次调用新增的路径
        added_paths = set(sys.path) - path_before

        # 清除这些路径下的所有模块缓存
        for mod_name, mod in list(sys.modules.items()):
            mod_file = getattr(mod, "__file__", None) or ""
            if any(p in mod_file for p in added_paths):
                sys.modules.pop(mod_name, None)

        # 从 sys.path 中移除新增路径
        for p in added_paths:
            if p in sys.path:
                sys.path.remove(p)

        importlib.invalidate_caches()


if __name__ == "__main__":
    messages = [
        {"role": "user",      "content": "信用卡额度提升需要满足哪些条件？"},
        {"role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件"},
        {"role": "user",      "content": "那这个要怎么申请？"},
    ]

    llm_service = {
        "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
        "api_key": "sk-xxx",
        "model_name": "Qwen/Qwen3-14B",
    }

    # Step 1: 查询改写与扩展
    rewriter_out = run_operator("query_rewriter_1_0_0", {
        "messages":       messages,
        "llm_service":    llm_service,
        "rewrite_rounds": 2,
        "expand_size":    3,
    })
    print(json.dumps(rewriter_out, ensure_ascii=False, indent=2))

    rewriter_data = rewriter_out.get("data", {})
    rewritten_query = rewriter_data.get("rewritten_query", "")
    expanded_queries = rewriter_data.get("expanded_queries", [])

    # Step 2: 答案聚合
    aggregator_out = run_operator("answer_aggregator_1_0_0", {
        "messages":         messages,
        "llm_service":      llm_service,
        "rewritten_query":  rewritten_query,
        "expanded_queries": expanded_queries,
        "candidate_docs":   [],
    })
    print(json.dumps(aggregator_out, ensure_ascii=False, indent=2))
```

#### 3.2.4 测试编排调用

test_scheduler.py

```python
# -*- coding: utf-8 -*-

import znwd_operators
from znwd_scheduler.main import run
import asyncio
import json
from pathlib import Path


if __name__ == "__main__":
    # 1. 读取配置文件
    config_file = Path("engine_tests/test_template_v2.json")
    with open(config_file, 'r', encoding='utf-8') as f:
        config_data = json.load(f)

    # 2. 直接调用run函数
    result = asyncio.run(run(config_data, "."))

    # 3. 输出结果
    print(json.dumps(result, ensure_ascii=False, indent=2))
```

注：正式在外部智能体平台使用时，调用时直接把 test_template_v2.json 的内容粘到代码里使用即可。

## 4. 经验总结

| 序号 | 主要困难                                   | 解决方式                                                     |
| :--- | :----------------------------------------- | :----------------------------------------------------------- |
| 1    | 打包后存在第三方依赖包或模块引用不到的问题 | 1）在打包脚本里加了些补充文件与处理逻辑。<br>2）引用包时，使用相对引用代替绝对引用。<br> |
| 2    | 打包所使用的配置与平台服务使用的不一样     | 1）在打包脚本里加了自动调整配置项的处理逻辑。                |
| 3    | 打包后的算子和编排都要用whl里的，更换引用  | 1）在开头统一引用打包后的，下面的算子引用自动更换。          |
| 4    | 模板编排在第三方创设平台的执行，便捷性     | 1）提供编排的函数调用入口，放入编排 JSON 直接调用。          |
| 5    | 存在Mac、Win、Linux跨平台调试、交付问题    | 1）不同平台会存在不兼容问题，分别打Wheel包进行使用。         |

