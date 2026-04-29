"""
日志分析智能体 mock - 单文件版
依赖: pip install fastapi uvicorn httpx
"""

import json
import re

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

LLM = {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen3-14B",
}

PORTAL = "https://kep.spdb.com/portal/knowledge-overview"

SYSTEM_PROMPT = f"""你是一个银行知识库日志分析智能体，分析问答系统的负反馈日志，产出知识保鲜建议。

输入字段:
- query: 用户问题
- think: 模型思考
- answer: 模型回答
- feedback: 用户反馈（通常为负反馈）

输出 JSON，字段:
- des: 诊断描述（说明模型依据了什么、问题出在哪里，例如知识冲突/缺失/过时/适用范围错误等）
- dpmt: 建议跟进部门，例如"总行运营管理部"
- sug: 知识保鲜建议，必须包含门户地址 {PORTAL}
- title: 固定格式 "【企业级知识库保鲜】关于xxx知识的更新申请"

只输出 JSON 对象，不要任何额外内容。

示例:
输入:
{{"query":"外包自助设备查库频率是多久一次？","think":"用户询问外包自助设备的查库频率要求。通过知识库检索，命中《宁波分行自助设备外包服务管理办法》。","answer":"根据《宁波分行自助设备外包服务管理办法》，外包自助设备应每周至少查库一次。","feedback":"点踩"}}
输出:
{{"des":"模型检索到宁波分行相关管理办法作为回答依据，但用户反馈回答不准确。诊断发现存在知识冲突问题：模型仅依据单一分行规定（宁波分行）回答全行性问题，缺乏总行层面的统一标准，导致回答适用范围不准确。","dpmt":"总行运营管理部","sug":"请评估是否存在关于外包自助设备查库频率的冲突知识，前往企业级知识门户，地址：{PORTAL} 推进 FAQ 及知识入库","title":"【企业级知识库保鲜】关于外包自助设备查库频率知识的更新申请"}}
"""


class Req(BaseModel):
    query: str = ""
    think: str = ""
    answer: str = ""
    feedback: str = ""


class Resp(BaseModel):
    des: str = ""
    dpmt: str = ""
    sug: str = ""
    title: str = ""


app = FastAPI(title="Log Analysis Agent Mock")


def parse_json(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        s, e = text.find("{"), text.rfind("}")
        return json.loads(text[s:e + 1])


@app.post("/api/v1/log/analyze", response_model=Resp)
async def analyze(req: Req) -> Resp:
    body = {
        "model": LLM["model_name"],
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(req.model_dump(), ensure_ascii=False)},
        ],
        "temperature": 0.3,
        "enable_thinking": False,
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {LLM['api_key']}", "Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            r = await client.post(LLM["base_url"], json=body, headers=headers)
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
        result = parse_json(content)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return Resp(**{k: result.get(k, "") for k in ("des", "dpmt", "sug", "title")})


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)
