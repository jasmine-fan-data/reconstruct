# Text Completer 1.0.0 算子测试

## 测试覆盖范围

### 1. 参数校验测试（15 用例）
- ✅ 缺失必填参数（messages、llm_service）
- ✅ 参数类型错误（非数组、非对象、非字符串）
- ✅ 空值/空白字符串处理
- ✅ messages 数组元素结构校验（缺少 role/content）
- ✅ 不允许的 role 值
- ✅ llm_service 缺少必需字段（base_url、api_key、model_name）
- ✅ complete_prompt 类型校验
- ✅ 支持 `model` 作为 `model_name` 的别名

### 2. 核心逻辑测试（3 用例）
- ✅ 正常文本补全（单轮对话）
- ✅ 多轮对话上下文补全
- ✅ 自定义 complete_prompt / 默认提示词

### 3. 异常处理测试（2 用例）
- ✅ LLM 服务调用失败（网络错误/无效地址）
- ✅ LLM API 返回错误状态码（无效密钥）

### 4. 边界情况测试（6 用例）
- ✅ 包含特殊字符（换行符、标点符号）
- ✅ 超长文本输入（500+ 字）
- ✅ 多轮对话边界（仅 system、混合角色）
- ✅ content 仅空格
- ✅ complete_prompt 为 None

**总计：26 条测试用例**

## 运行测试

### 运行所有测试用例
```bash
cd /Users/mac/Desktop/问答组件/znwd-engine/znwd-engine
uv run pytest -s operators_test/text_completer_1_0_0/test_cases.py
```

### 运行特定分类的测试

**仅参数校验测试：**
```bash
uv run pytest -s operators_test/text_completer_1_0_0/test_cases.py::test_parameter_validation
```

**仅正常场景测试：**
```bash
uv run pytest -s operators_test/text_completer_1_0_0/test_cases.py::test_normal_scenarios
```

**仅异常处理测试：**
```bash
uv run pytest -s operators_test/text_completer_1_0_0/test_cases.py::test_exception_handling
```

**仅边界情况测试：**
```bash
uv run pytest -s operators_test/text_completer_1_0_0/test_cases.py::test_boundary_cases
```

### 运行单个测试用例（按 ID）
```bash
# 查看所有测试用例 ID
uv run pytest --collect-only operators_test/text_completer_1_0_0/test_cases.py

# 运行特定用例（示例）
uv run pytest -s operators_test/text_completer_1_0_0/test_cases.py -k "正常场景_单轮对话补全"
```

## 测试断言说明

### 通用断言（所有用例）
- ✅ 返回值必须包含 `code`、`msg`、`data` 三个字段
- ✅ `code` 必须为整数
- ✅ `msg` 和 `data` 必须存在

### 成功场景断言（code = 200）
- ✅ `data` 必须包含 `completed_text` 字段
- ✅ `completed_text` 必须为字符串类型
- ✅ `completed_text` 不能为空字符串

### 参数校验断言（code = 400）
- ✅ 错误信息应包含"参数校验失败"或 "PARAM_FAIL"

### 业务异常断言（code = 500/501）
- ✅ 错误信息应包含"失败"相关提示

## 注意事项

1. **LLM API 配置**：测试用例使用真实的 SiliconFlow API，请确保网络连接正常
2. **API Key**：测试使用的 API Key 可能需要定期更新
3. **运行时间**：完整测试套件运行时间约 1-2 分钟（包含 LLM 调用）
4. **并行测试**：不建议并行运行，避免 API 限流

## 测试结果示例

```
[text_completer] 正常场景_单轮对话补全: 对用户简短输入进行智能补全，使其成为完整的句子
输入：
{
  "messages": [
    {"role": "user", "content": "我卡丢了，想补"}
  ],
  ...
}
输出：
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "completed_text": "我的银行卡丢失了，想办理补卡手续。"
  }
}
```
