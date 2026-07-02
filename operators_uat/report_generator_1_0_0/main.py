# -*- coding: utf-8 -*-

import json
from log import logger

from response import ResponseCode, ResponseMessage
from core import LLMResponseParser, RichTextFormatter


def run(inputs):
    """
    富文本输出算子统一入口
    :param args: 平台传入的参数字典，通常包含上游节点的输出

    Returns:
        Dict: 标准响应结构
            {
                "code": 200,
                "msg": "请求成功",
                "data": {
                }
            }
    """
    try:
        # 1. 获取输入文本 (适配不同平台的字段命名，这里假设入参叫 raw_text)
        # 如果平台用的是 args.input.text 或其他结构，请相应调整
        raw_text = inputs.get("raw_text", "")
        metadata = inputs.get("", {})

        if not raw_text:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：raw_text 必须是字符串类型",
                "data": {}
            }

        # 参数校验
        if not isinstance(raw_text, str):
            logger.error("参数校验失败：raw_text 必须是字符串类型")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：raw_text 必须是字符串类型",
                "data": {}
            }
        if not isinstance(metadata, dict):
            logger.error("参数校验失败：metadata 必须是字符串类型")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：metadata 必须是字符串类型",
                "data": {}
            }

        # 打印输入日志
        logger.info(f"result_formatter 输入参数 ===> 数据场景数: {len(inputs)}")

        # 2. 实例化解析器与格式化器
        parser = LLMResponseParser()
        formatter = RichTextFormatter()

        # 3. 执行：纯文本 -> 结构化字典
        structured_data = parser.parse(raw_text)

        # 4. 合并显式传入的其他字段 (统一转换为标准的 Block 结构)
        structured_metadata = parser.parse_metadata(metadata, structured_data)
        # 5. 执行：结构化字典 -> 富文本 Markdown
        rich_markdown = formatter.process(structured_metadata)

        print(f'structured_metadata:{structured_metadata}')
        print(f'rich_markdown:{rich_markdown}')


        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": rich_markdown
        }

    except Exception as e:
        logger.exception("rich_text_aggregator 执行异常")

        # 异常时返回错误信息
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
            }
        }


if __name__ == '__main__':
    # 测试用例：多个算子的综合输出
    mock_input_1 = {
        "raw_text": """<think>
分析用户需求并生成报表和卡片。
</think>
这里是报表：
| 月份 | 数据 |
| --- | --- |
| 1月 | 100 |
---
以下是用于分析这些数据的基础 Python 脚本：
```python
import pandas as pd

data = {'Month': ['Oct', 'Nov', 'Dec'], 'Sales': [120.5, 145.2, 160.0]}
df = pd.DataFrame(data)
print(f'本季度总销售额: {df["Sales"].sum()} 万元')```
---
    ```
graph TD
    A[客户申请] --> B{资质审核}
    B -->|通过| C[额度审批]
    B -->|拒绝| D[补充材料]
    C --> E[签订合同]
    D --> B
    E --> F[放款]
                   ```
<card title="点击操作" desc="调用接口">{"action": "test"}</card>

您可以通过下方卡片直接一键生成详细的 PDF 报告：
    <card title="生成并下载 PDF 报告" desc="调用 reporting_service 接口生成文件">
    {
    "function_name": "generate_pdf",
    "parameters": {"report_type": "sales_q4", "format": "pdf"}
    }
    </card>
""",
        "metadata": {
            # 2. image 字段: 上游画图节点显式传入的图片
            "image": {"url": "https://api.example.com/explicit-banner.jpg", "alt": "画图节点生成的头图"},

            # 3. card 字段: 上游插件节点显式传入的卡片
            "card": {"title": "一键发送邮件", "desc": "将上述报表发送给领导", "action_payload": {"action": "send_email"}},

            # 4. table 字段: 上游数据库查询节点直接传过来的结构化表格
            "table": {"headers": [
                {"column":"指标"},
                {"column":"数值"}
            ],
                      "rows": [
                          {"row":[ {"data":"DAU"}, {"data":"50w"}]},
                          {"row":[ {"data":"MAU"}, {"data":"200w"}]}
                      ]
            },

            # 5. code 字段: 上游代码解释器生成的代码片段
            "code": {"language": "python", "content": "print('Hello from explicit code node!')"}
}
}

#     mock_input = {
#   "raw_text": "<thinking>\n1. 首先分析用户需求：需要生成一份包含所有富文本组件的综合测试报告\n2. 规划内容结构：确保覆盖文本、代码、表格、图片、卡片、流程图六大类型\n3. 设计边界情况：包含特殊字符、多行内容、嵌套格式等复杂场景\n4. 验证解析逻辑：确保正则表达式能正确识别各种标签和占位符\n</thinking>\n\n# 🧪 富文本格式化功能综合测试报告\n\n## 1. 基础文本块测试\n\n这是一段**纯文本**内容，用于测试基础文本解析能力。包含特殊字符：<>\"'& [表情][表情][表情]。\n\n多行文本测试：\n第一行内容。\n第二行内容，包含数字 123 和符号 #@$%。\n第三行引用：> 这是一个引用块测试。\n\n## 2. 代码块多语言测试\n\n### 2.1 Python 数据分析代码\n```python\nimport pandas as pd\nimport numpy as np\n\ndef complex_analysis(data):\n    # 处理缺失值\n    df = pd.DataFrame(data)\n    cleaned = df.dropna().reset_index(drop=True)\n    \n    # 计算统计指标\n    stats = {\n        'mean': cleaned.mean(),\n        'std': cleaned.std(),\n        'corr': cleaned.corr().to_dict()\n    }\n    return stats\n\n# 测试数据\ntest_data = {'A': [1, 2, None, 4], 'B': [5, None, 7, 8]}\nresult = complex_analysis(test_data)\nprint(f\"分析结果: {result}\")\n```\n\n### 2.2 JavaScript 前端交互代码\n```javascript\n// 处理富文本交互逻辑\nclass RichTextInteraction {\n  constructor(container) {\n    this.container = document.querySelector(container);\n    this.init();\n  }\n\n  init() {\n    // 绑定图片点击事件\n    this.container.querySelectorAll('.interactive-image').forEach(img => {\n      img.addEventListener('click', (e) => this.handleImageClick(e));\n    });\n  }\n\n  handleImageClick(event) {\n    const action = event.target.dataset.action;\n    if (action === 'preview_image') {\n      this.openImageModal(event.target.src);\n    }\n  }\n\n  openImageModal(src) {\n    console.log(`打开图片预览: ${src}`);\n    // 模态框逻辑...\n  }\n}\n\n// 初始化\nconst richText = new RichTextInteraction('#content');\n```\n\n### 2.3 SQL 数据库查询\n```sql\nSELECT \n    u.username,\n    COUNT(o.id) as order_count,\n    SUM(o.amount) as total_amount,\n    MAX(o.created_at) as last_order_time\nFROM users u\nLEFT JOIN orders o ON u.id = o.user_id\nWHERE u.status = 'active'\n    AND o.created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)\nGROUP BY u.id\nHAVING total_amount > 1000\nORDER BY total_amount DESC\nLIMIT 10;\n```\n\n### 2.4 Shell/Bash 脚本\n```bash\n#!/bin/bash\n# 系统监控脚本\n\necho \"开始系统健康检查...\"\n\n# 检查磁盘空间\nDISK_USAGE=$(df -h / | awk 'NR==2 {print $5}' | tr -d '%')\nif [ \"$DISK_USAGE\" -gt 80 ]; then\n    echo \" [表情]️ 警告：磁盘使用率 ${DISK_USAGE}% 超过阈值\"\nelse\n    echo \" [表情] 磁盘空间充足: ${DISK_USAGE}%\"\nfi\n\n# 检查内存\nMEMORY_INFO=$(free -h | grep Mem)\necho \"内存状态: $MEMORY_INFO\"\n\necho \"检查完成时间: $(date)\"\n```\n\n## 3. Markdown 表格测试\n\n### 3.1 标准数据表格\n| 产品名称 | 第一季度 | 第二季度 | 第三季度 | 第四季度 | 年度总计 |\n|---------|---------|---------|---------|---------|---------|\n| 企业版SaaS | ¥120万 | ¥150万 | ¥180万 | ¥220万 | **¥670万** |\n| 个人版Pro | ¥45万 | ¥52万 | ¥48万 | ¥65万 | **¥210万** |\n| 教育优惠版 | ¥20万 | ¥25万 | ¥30万 | ¥35万 | **¥110万** |\n| 总计 | ¥185万 | ¥227万 | ¥258万 | ¥320万 | **¥990万** |\n\n### 3.2 包含特殊字符的表格\n| 功能模块 | 状态 | 负责人 | 备注说明 |\n|---------|------|-------|---------|\n| 用户认证系统 | 🟢 已完成 | 张三 | 支持OAuth2.0、SSO单点登录 |\n| 支付网关 | 🟡 测试中 | 李四 | 需适配<支付宝>和[微信支付] |\n| 数据报表 |  [表情] 开发中 | 王五 | 包含`复杂SQL`查询优化 |\n| 文件存储 | 🟢 已上线 | 赵六 | 支持CDN加速&防盗链 |\n\n## 4. 图片格式兼容性测试\n\n### 4.1 标准 Markdown 图片格式\n以下是季度增长趋势图（Markdown语法）：\n![Q1-Q4营收增长趋势折线图](https://picsum.photos/800/300?random=1)\n\n### 4.2 HTML 图片标签格式\n以下是用户画像分布图（HTML语法）：\n< img src=\"https://picsum.photos/800/300?random=2\" alt=\"用户年龄分布饼图\" />\n\n### 4.3 连续多张图片测试\n产品界面预览：\n![产品截图1-仪表盘](https://picsum.photos/400/250?random=3)\n![产品截图2-数据页](https://picsum.photos/400/250?random=4)\n\n## 5. Mermaid 流程图测试\n\n### 5.1 复杂业务流程图\n```mermaid\ngraph TB\n    Start([用户访问]) --> Auth{权限检查}\n    Auth -- 未登录 --> Login[登录页面]\n    Login --> Verify[验证身份]\n    Verify -- 失败 --> Login\n    Verify -- 成功 --> Auth\n    Auth -- 已登录 --> CheckRole{角色判断}\n    \n    CheckRole -- 管理员 --> AdminDash[管理员仪表盘]\n    CheckRole -- 普通用户 --> UserDash[用户中心]\n    CheckRole -- VIP用户 --> VIPDash[VIP专属界面]\n    \n    AdminDash --> Operations[系统操作]\n    UserDash --> Functions[功能使用]\n    VIPDash --> Premium[高级功能]\n    \n    Operations --> Log[记录日志]\n    Functions --> Log\n    Premium --> Log\n    \n    Log --> End([结束])\n    \n    style Start fill:#e1f5fe\n    style End fill:#ffebee\n    style VIPDash fill:#fff3e0\n```\n\n### 5.2 时序图测试\n```mermaid\nsequenceDiagram\n    participant U as 用户\n    participant C as 客户端App\n    participant A as API网关\n    participant S as 业务服务\n    participant D as 数据库\n\n    U->>C: 点击提交按钮\n    C->>A: POST /api/v1/order\n    Note over A: 身份验证&限流检查\n    A->>S: 转发请求\n    S->>D: 查询库存\n    D-->>S: 返回库存状态\n    \n    alt 库存充足\n        S->>D: 创建订单记录\n        D-->>S: 确认创建\n        S->>A: 返回成功响应\n        A->>C: 200 OK + 订单数据\n        C->>U: 显示支付页面\n    else 库存不足\n        S->>A: 返回错误信息\n        A->>C: 400 Bad Request\n        C->>U: 提示\"库存不足\"\n    end\n```\n\n## 6. 交互式卡片测试\n\n### 6.1 标准操作卡片\n<card title=\" [表情] 生成详细数据分析报告\" desc=\"自动汇总全平台数据，生成PDF格式的季度总结报告，包含图表和关键指标\">\n{\n  \"action\": \"generate_report\",\n  \"report_type\": \"quarterly_summary\",\n  \"format\": \"pdf\",\n  \"options\": {\n    \"include_charts\": true,\n    \"include_raw_data\": false,\n    \"email_notification\": true\n  }\n}\n</card>\n\n### 6.2 带复杂参数的卡片\n<card title=\" [表情] 配置智能告警规则\" desc=\"设置当系统负载超过阈值时的自动通知策略\">\n{\n  \"action\": \"set_alert_rule\",\n  \"rule_id\": \"alert_001\",\n  \"conditions\": [\n    {\"metric\": \"cpu_usage\", \"operator\": \">\", \"threshold\": 85},\n    {\"metric\": \"memory_usage\", \"operator\": \">\", \"threshold\": 90}\n  ],\n  \"notifications\": {\n    \"channels\": [\"email\", \"sms\", \"webhook\"],\n    \"contacts\": [\"admin@company.com\", \"+86-138-xxxx-xxxx\"],\n    \"cooldown_minutes\": 15\n  }\n}\n</card>\n\n### 6.3 嵌套特殊字符的卡片\n<card title=\"[表情]️ 安全策略配置\" desc=\"配置XSS防护和SQL注入检测规则\">\n{\n  \"action\": \"update_security_policy\",\n  \"policy_name\": \"strict_mode\",\n  \"rules\": {\n    \"xss_filter\": true,\n    \"sql_injection_check\": true,\n    \"allowed_tags\": [\"<p>\", \"<br>\", \"<strong>\"],\n    \"blocked_keywords\": [\"DROP\", \"DELETE\", \"<script>\"]\n  }\n}\n</card>\n\n## 7. 混合内容测试\n\n这段文字后紧跟代码块，测试边界解析：\n```json\n{\"key\": \"value\", \"number\": 123, \"boolean\": true}\n```\n代码块后又紧跟表格，测试连续解析：\n| 测试项 | 结果 |\n|-------|------|\n| 边界1 | 通过 |\n| 边界2 | 通过 |\n\n表格后又紧跟图片：\n![边界测试图片](https://picsum.photos/600/200?random=5)\n\n最后是卡片：\n<card title=\"🧹 清理缓存数据\" desc=\"一键清理系统临时文件和过期缓存\">\n{\"action\": \"clear_cache\", \"targets\": [\"redis\", \"cdn\", \"local_temp\"], \"backup_first\": true}\n</card>\n\n---\n**测试结束标识**：以上内容应被完整解析为独立的结构化区块。",
#
#   "metadata": {
#       "image": {
#           "url": "https://picsum.photos/1200/400?random=banner",
#           "alt": "测试用例Banner图 - 显式传入的图片字段",
#           "action": "preview_image"
#       },
#
#       "card": {
#           "title": " [表情] 执行全量测试套件",
#           "desc": "显式传入的卡片：运行完整的单元测试、集成测试和E2E测试，生成覆盖率报告",
#           "action_payload": {
#               "action": "run_test_suite",
#               "test_types": ["unit", "integration", "e2e"],
#               "coverage_threshold": 80,
#               "parallel": True,
#               "environments": ["staging", "production"]
#           }
#       },
#
#       "table": {
#           "headers": ["测试模块", "测试用例数", "通过数", "失败数", "耗时(ms)", "状态"],
#           "rows": [
#               ["LLMResponseParser", "24", "24", "0", "145", " [表情] 通过"],
#               ["RichTextFormatter", "18", "18", "0", "89", " [表情] 通过"],
#               ["Regex Patterns", "32", "31", "1", "203", " [表情]️ 警告"],
#               ["HTML Generator", "15", "15", "0", "67", " [表情] 通过"],
#               ["Integration Test", "8", "7", "1", "1200", " [表情] 失败"]
#           ]
#       },
#
#       "code": {
#           "language": "yaml",
#           "content": "# 显式传入的代码块：测试配置文件\nversion: '3.8'\nservices:\n  test_runner:\n    image: python:3.9-slim\n    volumes:\n      - ./tests:/app/tests\n      - ./src:/app/src\n    command: pytest -v --cov=src --cov-report=html\n    environment:\n      - TEST_ENV=staging\n      - DEBUG=true\n      - LOG_LEVEL=INFO"
#       }
#   }
# }

    print("=" * 60)
    print("结构化数据自动转换:")
    print("=" * 60)
    print(json.dumps(run(mock_input_1), ensure_ascii=False, indent=2))
    print("\n")




