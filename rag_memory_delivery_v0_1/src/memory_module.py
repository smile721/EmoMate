"""EmoMate 记忆抽取与检索的最小实现。

这个文件是整个交付中最主要的实现代码，包含四个步骤：
1. 读取历史对话；
2. 从用户发言中抽取值得长期保存的信息；
3. 将记忆放入一个简单的内存仓库；
4. 根据新问题召回相关记忆，并整理成可交给大模型的上下文。

当前版本只使用 Python 标准库，适合说明流程和接口。它还不是生产级 RAG：
没有向量数据库、Embedding 模型、持久化数据库和真正的语义检索。
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable


# 分词规则：每个汉字作为一个词元，英文和数字按连续字符串作为词元。
# 这是为了让示例不依赖 jieba 等第三方库。生产版本应替换成更可靠的
# 中文分词或 Embedding 向量。
_TOKEN_RE = re.compile(r"[\u4e00-\u9fff]|[A-Za-z0-9_]+")

# 记忆抽取规则。每一项由“正则表达式”和“记忆类型”组成。
# 例如“我喜欢清淡的绿茶”会被抽成：
# {"kind": "preference", "text": "清淡的绿茶"}
#
# (?<!不) 表示前面不能是“不”，用于避免把“不喜欢甜食”错误识别成正向偏好。
_PATTERNS = (
    (re.compile(r"(?:我喜欢|我爱|偏好|(?<!不)喜欢)([^。！？!?\n]{1,40})"), "preference"),
    (re.compile(r"(?:我计划|我打算|准备|想要)([^。！？!?\n]{1,60})"), "plan"),
    (re.compile(r"(?:我叫|我是)([^。！？!?\n]{1,30})"), "identity"),
    (re.compile(r"(?:不要|不喜欢|讨厌)([^。！？!?\n]{1,40})"), "negative_preference"),
)


def _tokens(text: str) -> set[str]:
    """把文本转换成用于匹配的词元集合，并统一英文大小写。"""
    return {token.lower() for token in _TOKEN_RE.findall(text)}


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    """读取 JSONL 对话文件。

    JSONL 的每一行都是一条独立 JSON 数据。若某行格式错误，异常信息会指出
    行号，便于定位数据问题。空行会被忽略。
    """
    rows: list[dict[str, Any]] = []
    # enumerate(..., 1) 让第一行的编号从 1 开始，和编辑器显示一致。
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


def extract_memories(messages: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """从历史消息中抽取显式记忆，并保留来源。

    当前只处理用户消息，不会把助手自己说的话当成用户事实。
    返回值中的 source_index 和 source 用于追溯这条记忆来自哪一句原始对话。
    """
    memories: list[dict[str, Any]] = []
    for index, message in enumerate(messages):
        # 跳过 assistant 等非用户消息，降低“模型把自己说的话记成事实”的风险。
        if message.get("role") not in ("user", "human"):
            continue
        text = str(message.get("content", "")).strip()

        # 用四类规则依次扫描一条用户消息。一句话可能得到多条记忆。
        for pattern, kind in _PATTERNS:
            for match in pattern.finditer(text):
                subject = match.group(1).strip(" ，,：:；;")
                if not subject:
                    continue
                # 类型和正文相同的记忆会得到相同 ID，方便后面去重。
                normalized = f"{kind}:{subject}"
                memory_id = hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:12]
                memories.append({
                    "id": memory_id,
                    "kind": kind,
                    "text": subject,
                    "source_index": index,
                    "source": text,
                })
    # 保留首次出现的顺序，同时删除重复记忆。
    unique: dict[str, dict[str, Any]] = {}
    for memory in memories:
        unique.setdefault(memory["id"], memory)
    return list(unique.values())


class MemoryStore:
    """保存记忆并提供关键词检索的内存仓库。

    “内存仓库”表示程序退出后数据不会自动保留。生产系统应把这里替换为
    PostgreSQL、Milvus、Chroma、FAISS 等持久化或向量检索组件。
    """

    def __init__(self, memories: Iterable[dict[str, Any]] | None = None) -> None:
        # 用列表保存记忆，初始化时也允许直接传入已有记忆。
        self.memories: list[dict[str, Any]] = []
        self.add_many(memories or [])

    def add(self, memory: dict[str, Any]) -> dict[str, Any]:
        """添加一条记忆；没有 ID 时自动生成，已有相同 ID 时不重复添加。"""
        # 复制一份，避免在函数内部意外修改调用方原来的字典。
        item = dict(memory)
        item.setdefault("id", hashlib.sha1(item.get("text", "").encode("utf-8")).hexdigest()[:12])
        if not any(existing["id"] == item["id"] for existing in self.memories):
            self.memories.append(item)
        return item

    def add_many(self, memories: Iterable[dict[str, Any]]) -> None:
        """批量添加记忆，内部仍复用 add 的去重逻辑。"""
        for memory in memories:
            self.add(memory)

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """检索与问题相关的记忆，返回得分最高的 top_k 条。

        基础得分 = 问题与记忆共有的词元数 / 问题词元数。
        这能演示召回和排序过程，但不能真正理解同义词和上下文。
        """
        if top_k <= 0:
            return []
        query_tokens = _tokens(query)

        scored: list[dict[str, Any]] = []
        for memory in self.memories:
            # 将记忆类型与正文一起参与匹配。
            memory_tokens = _tokens(f"{memory.get('kind', '')} {memory.get('text', '')}")
            overlap = len(query_tokens & memory_tokens)
            score = overlap / max(len(query_tokens), 1)
            if score > 0:
                scored.append({"score": round(score, 4), "memory": memory})
        # 先按分数降序；分数相同再按 ID 排序，确保每次演示结果稳定。
        scored.sort(key=lambda result: (-result["score"], result["memory"]["id"]))
        return scored[:top_k]

    def build_context(self, query: str, top_k: int = 5) -> str:
        """把召回结果整理成提示词上下文。

        [memory:ID] 用于追溯记忆来源。真实系统会把返回文本拼到大模型的
        system prompt 或 context 中，让回复能够参考用户的长期信息。
        """
        hits = self.search(query, top_k)
        return "\n".join(
            f"[memory:{hit['memory']['id']}] {hit['memory']['text']}"
            for hit in hits
        )

    def to_dict(self) -> dict[str, Any]:
        """转换成可写入 JSON 的字典结构。"""
        return {"version": "0.1", "memories": self.memories}

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "MemoryStore":
        """从字典恢复仓库，为后续接入文件或数据库持久化预留接口。"""
        return cls(payload.get("memories", []))
