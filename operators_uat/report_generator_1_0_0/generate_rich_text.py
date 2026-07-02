import re
import json
from typing import Dict, Any, List, Union


# ==========================================
# 1. 解析器：从原始文本提取结构化区块
# ==========================================
class LLMResponseParser:
    def parse(self, text: str) -> Dict[str, Any]:
        result = {"thought_process": "", "blocks": []}
        if not text or not isinstance(text, str):
            return result

        # 1. 提取并移除 <think> 标签内容
        think_pattern = re.compile(r'<think>\s*(.*?)\s*</think>', re.DOTALL | re.IGNORECASE)
        think_match = think_pattern.search(text)
        if think_match:
            result["thought_process"] = think_match.group(1).strip()
            text = think_pattern.sub('', text).strip()

        # 2. 依次提取各类特殊 Block (为了保证顺序，我们采用按块切割的策略)
        # 这里使用占位符策略：先用正则把特殊块替换为占位符，再还原，保证顺序不出错
        patterns = {
            'code': r'```(?P<lang>[\w\-]*)\n(?P<code>.*?)```',
            'card': r'<card\s+title="(?P<title>[^"]+)"\s+desc="(?P<desc>[^"]+)">(?P<payload>.*?)</card>',
            'image': r'!\[(?P<alt>[^\]]*)\]\((?P<url>[^\)]+)\)',
            # 匹配 Markdown 表格 (至少两行且包含 | 字符的连续块)
            'table': r'(?:^[ \t]*\|.*\|[ \t]*(?:\n|$)){2,}',
            'html_image': r'<(?:image|img)\s+(?:[^>]*?)src=["\'](?P<url>[^"\']+)["\'](?:[^>]*?)alt=["\'](?P<alt>[^"\']*)["\'](?:[^>]*?)>'
        }


        # 1. 定义兼容多种格式的图片正则表达式
        image_patterns = {
            # 匹配 Markdown 图片格式: ![alt](url)
            'md_image': r'!\[(?P<alt>[^\]]*)\]\((?P<url>[^\)]+)\)',

            # 匹配 HTML/XML 图片格式: <image src="url" alt="alt" /> 或 <img src="url" ...>
            'html_image': r'<(?:image|img)\s+(?:[^>]*?)src=["\'](?P<url>[^"\']+)["\'](?:[^>]*?)alt=["\'](?P<alt>[^"\']*)["\'](?:[^>]*?)>'
        }

        def parse_images_from_text(text):
            blocks_map = {}
            counter = 0

            def replace_image(match, is_md=True):
                nonlocal counter
                placeholder = f"__IMG_PLACEHOLDER_{counter}__"

                # 提取 URL 和 Alt 信息
                url = match.group('url')
                # 处理 HTML 正则中可能不存在 alt 的情况
                alt = match.group('alt') if 'alt' in match.groupdict() and match.group('alt') else "图片"

                # 将图片信息结构化存入字典
                blocks_map[placeholder] = {
                    "type": "image",
                    "url": url,
                    "alt": alt,
                    "action": "preview_image"  # 默认赋予预览动作
                }
                counter += 1
                return f"\n\n{placeholder}\n\n"

            # 替换 Markdown 图片
            text = re.sub(image_patterns['md_image'], lambda m: replace_image(m, True), text)
            # 替换 HTML/XML 图片
            text = re.sub(image_patterns['html_image'], lambda m: replace_image(m, False), text)

            return text, blocks_map

        blocks_map = {}
        counter = 0

        # 替换特殊块为占位符
        def replace_match(match, block_type):
            nonlocal counter
            placeholder = f"__BLOCK_PLACEHOLDER_{counter}__"

            if block_type == 'code':
                lang = match.group('lang').strip() if match.group('lang') else ""
                content = match.group('code').strip()
                b_type = "flowchart" if lang.lower() == "mermaid" else "code"
                blocks_map[placeholder] = {"type": b_type, "language": lang, "content": content}

            elif block_type == 'card':
                try:
                    payload = json.loads(match.group('payload').strip())
                except:
                    payload = {"raw": match.group('payload').strip()}
                blocks_map[placeholder] = {
                    "type": "card", "title": match.group('title'),
                    "desc": match.group('desc'), "action_payload": payload
                }
            elif block_type in ['image', 'html_image']:

                alt = match.group('alt') if 'alt' in match.groupdict() and match.group('alt') else "图片"

                blocks_map[placeholder] = {"type": "image", "url": match.group('url'), "alt": alt,

                                           "action": "preview_image"}

            counter += 1
            return f"\n\n{placeholder}\n\n"

        for b_type, p in patterns.items():
            text = re.sub(p, lambda m: replace_match(m, b_type), text, flags=re.DOTALL)

        # 3. 处理剩下的普通文本和表格
        raw_blocks = [b.strip() for b in text.split('\n\n') if b.strip()]

        for block_str in raw_blocks:
            if block_str.startswith("__BLOCK_PLACEHOLDER_"):
                # 如果是占位符，直接把提取好的结构化块放进去
                result["blocks"].append(blocks_map.get(block_str))
            elif '|' in block_str and '\n' in block_str and '---' in block_str:
                # 简单试探是否为 Markdown 表格
                table_parsed = self._parse_markdown_table(block_str)
                result["blocks"].append(table_parsed)
            else:
                # 普通纯文本
                result["blocks"].append({"type": "text", "content": block_str})

        return result

    def _parse_markdown_table(self, table_str: str) -> Dict[str, Any]:
        lines = [line.strip() for line in table_str.strip().split('\n') if line.strip()]
        if len(lines) < 2:
            return {"type": "text", "content": table_str}
        try:
            headers = [col.strip() for col in lines[0].strip('|').split('|')]
            rows = []
            for line in lines[2:]:
                if '|' in line:
                    cols = [col.strip() for col in line.strip('|').split('|')]
                    rows.append(cols)
            return {"type": "table", "headers": headers, "rows": rows}
        except:
            return {"type": "text", "content": table_str}


# ==========================================
# 2. 格式化器：将结构化数据转为增强 Markdown
# ==========================================
class RichTextFormatter:
    def __init__(self):
        self.emoji_map = {
            "info": "💡",
            "warning": "⚠️",
            "success": "✅",
            "error": "❌",
            "thought": "🤔",
            "link": "🔗",
            "action": "⚡"
        }

    def process(self, input_data: Dict[str, Any]) -> str:
        markdown_parts = []

        if input_data.get("thought_process"):
            markdown_parts.append(self._format_thought(input_data["thought_process"]))

        for block in input_data.get("blocks", []):
            b_type = block.get("type", "text")
            if b_type == "text":
                markdown_parts.append(block.get("content", ""))
            elif b_type == "table":
                markdown_parts.append(self._format_table(block.get("headers", []), block.get("rows", [])))
            elif b_type == "code":
                markdown_parts.append(f"```{block.get('language', '')}\n{block.get('content', '')}\n```")
            elif b_type == "image":
                markdown_parts.append(
                    f'<img src="{block.get("url", "")}" alt="{block.get("alt", "")}" class="interactive-image" data-action="{block.get("action", "")}" style="cursor: pointer; max-width: 100%; border-radius: 8px;" />')
            elif b_type == "flowchart":
                markdown_parts.append(f"```mermaid\n{block.get('content', '')}\n```")
            elif b_type == "card":
                markdown_parts.append(
                    self._format_card(block.get("title", ""), block.get("desc", ""), block.get("action_payload", {})))
            markdown_parts.append("\n\n")

        return "".join(markdown_parts).strip()

    def _format_thought(self, text: str) -> str:
        """格式化思考过程（使用 HTML details 标签实现折叠）"""
        # 将多行文本转换为引用格式，每行前都添加 >
        quoted_lines = [f"> {line}" for line in text.split('\n')]
        quoted_text = '\n'.join(quoted_lines)

        return (
            f"<details>\n"
            f"<summary>{self.emoji_map['thought']} <b>思考过程</b> (点击展开)</summary>\n\n"
            f"{quoted_text}\n\n"
            f"</details>\n"
        )

    def _format_table(self, headers: List[str], rows: List[List[str]]) -> str:
        if not headers or not rows: return ""
        table_md = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
        for row in rows:
            safe_row = ([str(item) for item in row] + [""] * len(headers))[:len(headers)]
            table_md.append("| " + " | ".join(safe_row) + " |")
        return "\n".join(table_md)

    def _format_code(self, language: str, content: str) -> str:
        """格式化代码块"""
        return f"```{language}\n{content}\n```"

    def _format_image(self, url: str, alt: str, action: str = "") -> str:
        """
        格式化图片。如果传入了 action，可以通过 HTML 注入 class/data 属性
        以便前端拦截点击事件（如放大预览、下载等）
        """
        if action:
            # 使用 HTML 格式，方便前端 React/Vue 组件拦截交互
            return f'<img src="{url}" alt="{alt}" class="interactive-image" data-action="{action}" style="cursor: pointer; max-width: 100%; border-radius: 8px;" />'
        # 默认 Markdown 格式
        return f"![{alt}]({url})"

    def _format_flowchart(self, content: str) -> str:
        """格式化流程图 (使用 Mermaid 语法)"""
        return f"```mermaid\n{content}\n```"

    def _format_card(self, title: str, desc: str, payload: Dict) -> str:
        payload_str = json.dumps(payload).replace('"', '&quot;')
        return f"""<div class="action-card" data-payload="{payload_str}" style="border: 1px solid #e0e0e0; border-radius: 8px; padding: 12px; margin: 10px 0; cursor: pointer; background-color: #f9f9f9; display: flex; align-items: center; gap: 10px;">
    <div style="font-size: 24px;">{self.emoji_map['action']}</div>
    <div><h4 style="margin: 0; color: #333;">{title}</h4><p style="margin: 4px 0 0 0; font-size: 13px; color: #666;">{desc}</p></div>
</div>"""

    def format_image(image_block: dict) -> str:
        """
        将图片结构化数据嵌入为支持交互的富文本 HTML
        """
        url = image_block.get("url", "")
        alt = image_block.get("alt", "")
        action = image_block.get("action", "preview")

        # 构建增强版 HTML 图片标签
        html_template = f"""
    <div class="rich-image-container" style="margin: 16px 0; text-align: center;">
        <img 
            src="{url}" 
            alt="{alt}" 
            title="点击放大预览"
            class="interactive-image" 
            data-action="{action}" 
            data-zoom-src="{url}" 
            style="
                max-width: 100%; 
                border-radius: 8px; 
                box-shadow: 0 4px 6px rgba(0,0,0,0.1); 
                cursor: zoom-in; 
                transition: transform 0.2s ease;
            "
            onmouseover="this.style.transform='scale(1.02)'"
            onmouseout="this.style.transform='scale(1)'"
            onerror="this.src='https://via.placeholder.com/400x200?text=Image+Load+Failed'; this.style.cursor='default';"
        />
        <div style="color: #888; font-size: 12px; margin-top: 8px;">{alt}</div>
    </div>
    """
        return html_template.strip()


# ==========================================
# 3. 平台标准入口函数 (Coze/Dify 算子入口)
# ==========================================
def main(args: Dict[str, Any]) -> Dict[str, Any]:
    """
    算子主入口函数
    :param args: 平台传入的参数字典，通常包含上游节点的输出
    :return: 处理后的结果字典
    """
    # 1. 获取输入文本 (适配不同平台的字段命名，这里假设入参叫 raw_text)
    # 如果平台用的是 args.input.text 或其他结构，请相应调整
    explicit_image = args.get("image")
    explicit_card = args.get("card")
    explicit_table = args.get("table")
    explicit_code = args.get("code")
    raw_text = args.get("raw_text", "")

    if not raw_text:
        return {"rich_markdown": "", "structured_data": {}}

    # 2. 实例化解析器与格式化器
    parser = LLMResponseParser()
    formatter = RichTextFormatter()

    # 3. 执行：纯文本 -> 结构化字典
    structured_data = parser.parse(raw_text)

    # 4. 合并显式传入的其他字段 (统一转换为标准的 Block 结构)
    # 处理显式传入的图片
    if explicit_image:
        if isinstance(explicit_image, str):  # 如果只传了 URL
            structured_data["blocks"].append(
                {"type": "image", "url": explicit_image, "alt": "附图", "action": "preview"})
        elif isinstance(explicit_image, dict):
            explicit_image["type"] = "image"
            structured_data["blocks"].append(explicit_image)

    # 处理显式传入的表格
    if explicit_table and isinstance(explicit_table, dict):
        explicit_table["type"] = "table"
        structured_data["blocks"].append(explicit_table)

    # 处理显式传入的代码块
    if explicit_code:
        if isinstance(explicit_code, str):
            structured_data["blocks"].append({"type": "code", "language": "", "content": explicit_code})
        elif isinstance(explicit_code, dict):
            explicit_code["type"] = "code"
            structured_data["blocks"].append(explicit_code)

    # 处理显式传入的卡片
    if explicit_card and isinstance(explicit_card, dict):
        explicit_card["type"] = "card"
        structured_data["blocks"].append(explicit_card)

    # 5. 执行：结构化字典 -> 富文本 Markdown
    rich_markdown = formatter.process(structured_data)

    # 6. 返回结果 (结构化数据和最终 Markdown 一并返回，方便下游节点按需取用)
    return {
        "rich_markdown": rich_markdown,
        "structured_data": structured_data
    }


# ==========================================
# 4. 本地测试验证 (在平台部署时这一块可以删除)
# ==========================================
if __name__ == "__main__":
    # 模拟上游节点的输入
    mock_args = {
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
        # 2. image 字段: 上游画图节点显式传入的图片
        "image": {"url": "https://api.example.com/explicit-banner.jpg", "alt": "画图节点生成的头图"},

        # 3. card 字段: 上游插件节点显式传入的卡片
        "card": {"title": "一键发送邮件", "desc": "将上述报表发送给领导", "action_payload": {"action": "send_email"}},

        # 4. table 字段: 上游数据库查询节点直接传过来的结构化表格
        "table": {"headers": ["指标", "数值"], "rows": [["DAU", "50w"], ["MAU", "200w"]]},

        # 5. code 字段: 上游代码解释器生成的代码片段
        "code": {"language": "python", "content": "print('Hello from explicit code node!')"}

    }

    # 调用入口函数
    result = main(mock_args)

    print("=== 1. 解析出的结构化数据 ===")
    print(json.dumps(result["structured_data"], ensure_ascii=False, indent=2))

    print("\n=== 2. 最终输出的富文本 Markdown ===")
    print(result["rich_markdown"])