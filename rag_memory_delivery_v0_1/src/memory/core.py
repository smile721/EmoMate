"""记忆抽取与轻量召回核心，所有结果保留官方 history 的轮次来源。"""

from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

_TOKEN_RE = re.compile(r"[\u4e00-\u9fff]|[A-Za-z0-9_]+")
_PATTERNS = (
    (re.compile(r"(?:我喜欢|我爱|偏好|(?<!不)喜欢)([^。！？!?\n]{1,40})"), "preference"),
    (re.compile(r"(?:我计划|我打算|准备|想要)([^。！？!?\n]{1,60})"), "plan"),
    (re.compile(r"(?:我叫|我是)([^。！？!?\n]{1,30})"), "identity"),
    (re.compile(r"(?:不要|不喜欢|讨厌)([^。！？!?\n]{1,40})"), "negative_preference"),
)


def tokens(text: str) -> set[str]:
    return {token.lower() for token in _TOKEN_RE.findall(text)}


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON on line {line_no}: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"line {line_no} must contain a JSON object")
        rows.append(value)
    return rows


def normalize_history(history: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """把赛方 history/turns 统一为 turn_id、role、content。"""
    normalized = []
    for index, item in enumerate(history, 1):
        role = str(item.get("role", "")).strip().lower()
        content = str(item.get("content", "")).strip()
        if role not in {"user", "human", "assistant"} or not content:
            continue
        normalized.append({
            "turn_id": int(item.get("turn_id", index)),
            "role": "user" if role == "human" else role,
            "content": content,
        })
    return normalized


def extract_memories(messages: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """从用户消息抽取显式记忆，并保存原始轮次、角色和原文。"""
    memories = []
    for source_index, message in enumerate(normalize_history(messages)):
        if message["role"] != "user":
            continue
        for pattern, kind in _PATTERNS:
            for match in pattern.finditer(message["content"]):
                subject = match.group(1).strip(" ，,：:；;")
                if not subject:
                    continue
                memory_id = hashlib.sha1(f"{kind}:{subject}".encode("utf-8")).hexdigest()[:12]
                memories.append({
                    "id": memory_id, "kind": kind, "text": subject,
                    "source_index": source_index,
                    "source_turn_id": message["turn_id"],
                    "source_role": message["role"],
                    "source": message["content"],
                })
    unique = {}
    for memory in memories:
        unique.setdefault(memory["id"], memory)
    return list(unique.values())


class MemoryStore:
    """内存关键词召回基线；返回结果始终携带原始来源。"""
    def __init__(self, memories: Iterable[dict[str, Any]] | None = None) -> None:
        self.memories = []
        self.add_many(memories or [])

    def add(self, memory: dict[str, Any]) -> dict[str, Any]:
        item = dict(memory)
        item.setdefault("id", hashlib.sha1(item.get("text", "").encode("utf-8")).hexdigest()[:12])
        if not any(existing["id"] == item["id"] for existing in self.memories):
            self.memories.append(item)
        return item

    def add_many(self, memories: Iterable[dict[str, Any]]) -> None:
        for memory in memories:
            self.add(memory)

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        if top_k <= 0:
            return []
        query_tokens = tokens(query)
        if not query_tokens:
            return []
        scored = []
        for memory in self.memories:
            overlap = len(query_tokens & tokens(f"{memory.get('kind', '')} {memory.get('text', '')}"))
            score = overlap / len(query_tokens)
            if score > 0:
                scored.append({"score": round(score, 4), "memory": memory})
        scored.sort(key=lambda result: (-result["score"], result["memory"]["id"]))
        return scored[:top_k]

    def build_context(self, query: str, top_k: int = 5) -> str:
        return "\n".join(
            f"[memory:{hit['memory']['id']}][turn:{hit['memory'].get('source_turn_id', 0)}] {hit['memory']['text']}"
            for hit in self.search(query, top_k)
        )

    def to_dict(self) -> dict[str, Any]:
        return {"version": "1.0", "memories": self.memories}

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "MemoryStore":
        return cls(payload.get("memories", []))
