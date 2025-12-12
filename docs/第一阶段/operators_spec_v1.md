## 算子规范

以 query_rewriter 算子包的开发为例，阐述基本开发要求：Python版本要求为3.10.16，依赖只能使用镜像预装提供的。

## 1. 算子目录结构

```ini
query_rewriter
├── core.py        // 核心实现逻辑【可以是多个文件，名称随意】
├── main.py        // 主程序，里面提供 run() 函数作为入口【文件名固定为 main.py，入口函数统一为run()】
└── operator.yml   // 算子描述文件，里面是算子基本信息以及输入输出的描述【需要与run()的实际输入输出一致】
```

## 2. 算子描述文件

```yml
name: "query_rewriter"
version: "1.0.0"
description: "查询重写算子，对多轮对话进行查询改写和扩展，提升检索效果"

inputs:
  messages:
    type: "array"
    required: true
    description: "用户输入消息历史，含上下文对话"
    items:
      type: "object"
      properties:
        role: "string"
        content: "string"

  llm_service:
    type: "object"
    required: true
    description: "LLM服务配置"
    configurable: true
    properties:
      base_url:
        type: "string"
        default: "https://api.siliconflow.cn/v1"
        description: "LLM服务地址"
        configurable: true
      api_key:
        type: "string"
        default: "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm"
        description: "API密钥"
        configurable: true
      model_name:
        type: "string"
        default: "Qwen/Qwen3-14B"
        description: "模型名称"
        configurable: true

  rewrite_rounds:
    type: "integer"
    required: false
    default: 3
    range: "1-10"
    description: "重写轮次"
    configurable: true

  expand_size:
    type: "integer"
    required: false
    default: 5
    range: "1-20"
    description: "扩展查询数量"
    configurable: true

outputs:
  rewritten_query:
    type: "string"
    description: "改写后的主查询"

  expanded_queries:
    type: "array"
    description: "扩展查询列表"
    items: "string"
```