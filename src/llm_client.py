# -*- coding: utf-8 -*-
"""异步 OpenAI 兼容客户端，带并发控制、指数退避重试与鲁棒 JSON 提取。"""

import asyncio
import json
import os
import re
from typing import Any, Dict, List, Optional
import httpx

DEFAULT_BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:3425/v1").rstrip("/")
DEFAULT_MODEL = os.environ.get("LLM_MODEL", "deepseek-v4.1-flash")
DEFAULT_API_KEY = os.environ.get("LLM_API_KEY", "sk-local-eval")


def strip_thinking(text: str) -> str:
    """剥离可能存在的 <think>...</think> 思考块。"""
    if not text:
        return ""
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE)
    return cleaned.strip()


def _repair_json_str(raw_json: str) -> str:
    """修复大模型 JSON 输出中常见的字符串内裸换行问题。"""
    out = []
    in_str = False
    esc = False
    for ch in raw_json:
        if esc:
            out.append(ch)
            esc = False
            continue
        if ch == "\\":
            out.append(ch)
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            out.append(ch)
            continue
        if in_str and ch == "\n":
            out.append("\\n")
            continue
        if in_str and ch == "\r":
            continue
        if in_str and ch == "\t":
            out.append(" ")
            continue
        out.append(ch)
    return "".join(out)


def extract_json_obj(text: str) -> Dict[str, Any]:
    """从模型输出文本中鲁棒提取完整 JSON 对象。"""
    cleaned = strip_thinking(text)
    fenced = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", cleaned, flags=re.IGNORECASE)
    candidates = []
    if fenced:
        candidates.append(fenced.group(1))

    first_b = cleaned.find("{")
    last_b = cleaned.rfind("}")
    if first_b != -1 and last_b != -1 and last_b > first_b:
        candidates.append(cleaned[first_b : last_b + 1])

    last_err: Optional[Exception] = None
    for cand in candidates:
        for attempt_str in (cand, _repair_json_str(cand)):
            try:
                obj = json.loads(attempt_str)
                if isinstance(obj, dict):
                    return obj
            except Exception as exc:
                last_err = exc

    raise ValueError(f"JSON parse failed ({last_err}): {cleaned[:260]}")


class AsyncLLMClient:
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        api_key: str = DEFAULT_API_KEY,
        max_concurrency: int = 12,
        timeout: float = 120.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.sem = asyncio.Semaphore(max_concurrency)
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            limits=httpx.Limits(max_connections=64, max_keepalive_connections=32),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )

    async def close(self):
        await self.client.aclose()

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 16384,
        reasoning_effort: Optional[str] = "high",
        retries: int = 4,
    ) -> str:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if reasoning_effort:
            payload["reasoning"] = {"effort": reasoning_effort}

        last_err: Optional[Exception] = None
        for attempt in range(retries):
            try:
                async with self.sem:
                    resp = await self.client.post(f"{self.base_url}/chat/completions", json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    msg = data["choices"][0]["message"]
                    content = msg.get("content") or ""
                    return strip_thinking(content)
            except Exception as exc:
                last_err = exc
                await asyncio.sleep(1.5 * (2 ** attempt))
        raise RuntimeError(f"LLM request failed after {retries} retries: {last_err}")

    async def chat_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 8192,
        reasoning_effort: Optional[str] = "high",
        retries: int = 5,
    ) -> Dict[str, Any]:
        last_err: Optional[Exception] = None
        cur_messages = list(messages)
        for attempt in range(retries):
            try:
                raw = await self.chat(
                    cur_messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    reasoning_effort=reasoning_effort,
                    retries=2,
                )
                return extract_json_obj(raw)
            except Exception as exc:
                last_err = exc
                cur_messages = list(messages) + [
                    {
                        "role": "user",
                        "content": (
                            f"上一次输出JSON解析失败（{exc}）。请重新严格只输出一个合法JSON对象："
                            "所有字符串值内部禁止出现未转义的英文双引号（请改用中文书名号或「」或单引号），禁止截断。"
                        ),
                    }
                ]
                await asyncio.sleep(1.0 * (attempt + 1))
        raise RuntimeError(f"Failed to parse JSON after {retries} attempts: {last_err}")


async def _self_test():
    cli = AsyncLLMClient(max_concurrency=4)
    try:
        txt = await cli.chat([{"role": "user", "content": "请用一句话问候。"}], max_tokens=100)
        obj = await cli.chat_json(
            [
                {"role": "system", "content": "只输出合法JSON"},
                {"role": "user", "content": '请输出 {"status": "ok", "val": 42}'},
            ],
            max_tokens=150,
        )
        print("Chat OK:", txt)
        print("JSON OK:", obj)
    finally:
        await cli.close()


if __name__ == "__main__":
    asyncio.run(_self_test())
