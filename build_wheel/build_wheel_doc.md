## 1. 对外交付

### 1.1 对外交付目标

- 算子、编排模板都可在外部创设平台单独运行。 

### 1.2 尝试平台局限

- 外部智能体平台存在限制：1）不支持配镜像与虚拟环境  2）只能走函数调用，起不了服务  3）没有测试环境，只有生产环境

### 1.3 对外交付形式

3个wheel包（公共依赖1个、所有算子1个、编排执行器1个），配套说明文档，编排模板

- 算子交付：2个wheel包（公共依赖+所有算子），在创设平台拖Python代码组件，根据说明文档直接调用。
- 编排交付：3个wheel包（公共依赖+所有算子），在创设平台拖Python代码组件，根据说明文档写main函数，里面引用编排模板JSON，调用。

## 2. 打包过程

### 2.1 依赖安装

打包需要安装的依赖，没有加到 pyproject.toml 里。

```shell
$ uv pip install build hatchling
```

注：如果不使用 uv 的话，也可以用 pip，去掉开头的 uv 即可。

### 2.2 wheel打包

打包配置文件在 ./build_wheel/wheel_builder/config.py，可按需调整这里的配置。

还有两处暂时需要手动修改，后面会再改进优化：

```
./scheduler/config/config.yaml              // 需要将 cache.operators_dir 的值改为 ./znwd_operators/operators
./scheduler/app/core/operator_loader.py     // 需要换成不带符号链接的版本
```

执行 ./build_wheel/build_wheels.py 即可。

目录结构：

```INI
.
├── build_wheel_doc.md
├── build_wheels.py
├── templates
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

import json
import os
import znwd_dependencies
import znwd_operators


if __name__ == "__main__":    
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡额度提升需要满足哪些条件？"},
            {"role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件"},
            {"role": "user", "content": "那这个要怎么申请？"},
        ],
        "llm_service": {
            "base_url": os.getenv("LLM_BASE_URL", "https://api.siliconflow.cn/v1"),
            "api_key": os.getenv("LLM_API_KEY", "sk-xxx"),
            "model_name": os.getenv("LLM_MODEL_NAME", "Qwen/Qwen3-14B"),
        },
        "rewrite_rounds": 2,
        "expand_size": 3,
    }

    out = znwd_operators.run("query_rewriter", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

#### 3.2.3 测试编排调用

test_scheduler.py

```python
# -*- coding: utf-8 -*-

import asyncio
import json
from pathlib import Path
import znwd_dependencies
import znwd_operators
from znwd_scheduler.main import run


if __name__ == "__main__":
    # 1. 读取配置文件
    config_file = Path("scheduler_tests/langgraph_flow.json")
    with open(config_file, 'r', encoding='utf-8') as f:
        config_data = json.load(f)

    # 2. 直接调用run函数
    result = asyncio.run(run(config_data, "."))

    # 3. 输出结果
    print(json.dumps(result, ensure_ascii=False, indent=2))
```

注意事项：

- 使用编排时，要把 znwd_operators 包也引用上，不然会出错。
- 正式在外部智能体平台使用时，调用时直接把 langgraph_flow.json 的内容粘到代码里使用即可。

## 4. 经验总结

| 序号 | 主要困难                                   | 解决方式                                                     |
| :--- | :----------------------------------------- | :----------------------------------------------------------- |
| 1    | 打包后存在第三方依赖包或模块引用不到的问题 | 1）在打包脚本里加了些补充文件与处理逻辑。<br>2）引用包时，使用相对引用代替绝对引用。<br> |
| 2    | 打包后的算子和编排都要用whl里的，更换引用  | 1）在开头统一引用打包后的。，下面的算子引用自动更换。        |
| 3    | 模板编排在第三方创设平台的执行，便捷性     | 1）提供编排的函数调用入口，放入编排 JSON 直接调用。          |
| 4    | 存在Mac、Win、Linux跨平台调试、交付问题    | 1）不同平台会存在不兼容问题，分别打Wheel包进行使用。         |



