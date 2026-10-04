"""供 Prompt 岗与推理岗调用的统一有来源记忆上下文接口。"""

from __future__ import annotations
import hashlib
import time
from typing import Any
from .core import MemoryStore, extract_memories, normalize_history
from .profile import infer_user_profile


def _official_ref(conversation_id: str, turn_id: int, text: str) -> str:
    raw = f"{conversation_id}:{turn_id}:{text}".encode("utf-8")
    number = int(hashlib.sha1(raw).hexdigest()[:10], 16) % 1_000_000
    return f"mem_{number:06d}"


def build_memory_context(
    history: list[dict[str, Any]], query: str, *,
    conversation_id: str = "unknown_conv",
    target_user_turn_id: int | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    """返回 context、memory_refs、来源、画像证据和耗时。

    提供 target_user_turn_id 时，只召回此前轮次，避免把当前问题重复作为历史记忆。
    """
    started = time.perf_counter()
    normalized = normalize_history(history)
    memory_history = [turn for turn in normalized if target_user_turn_id is None or turn["turn_id"] < int(target_user_turn_id)]
    store = MemoryStore(extract_memories(memory_history))
    items = []
    for hit in store.search(query, top_k=top_k):
        memory = hit["memory"]
        ref = _official_ref(conversation_id, int(memory["source_turn_id"]), memory["text"])
        items.append({
            "memory_ref": ref, "kind": memory["kind"], "text": memory["text"], "score": hit["score"],
            "source": {"conversation_id": conversation_id, "turn_id": memory["source_turn_id"],
                       "role": memory["source_role"], "content": memory["source"]},
        })
    profile_result = infer_user_profile(normalized)
    context = "\n".join(
        f"[memory:{item['memory_ref']}][turn:{item['source']['turn_id']}] {item['text']}" for item in items
    )
    return {
        "context": context,
        "memory_refs": [item["memory_ref"] for item in items],
        "items": items,
        "user_profile": profile_result["user_profile"],
        "profile_evidence": profile_result["evidence"],
        "meta": {"history_turns": len(normalized), "candidate_memories": len(store.memories),
                 "hit_count": len(items), "top_k": top_k,
                 "latency_ms": round((time.perf_counter() - started) * 1000, 3)},
    }
