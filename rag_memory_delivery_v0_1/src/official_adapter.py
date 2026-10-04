"""官方比赛格式适配器。

官方提交每行必须包含 id、response_text、emotion_label、user_profile 和
memory_refs。本文件提供一个不依赖大模型的可运行基线，目的是先验证格式、
数据流和评测流程；后续可以只替换 predict_record，不改变提交入口。
"""

from __future__ import annotations

import re
from typing import Any

from .memory import build_memory_context, infer_user_profile

EMOTIONS = {
    "joy", "gratitude", "relaxed", "care", "pride", "neutral", "surprise",
    "mixed", "sadness", "loneliness", "anxiety", "anger", "fear", "disgust",
    "shame", "helplessness",
}
TRAITS = {"extroverted", "introverted", "open", "conservative", "high_conscientiousness", "casual", "agreeable", "assertive", "emotionally_stable", "sensitive"}
INTERESTS = {"study_exam", "programming_technology", "reading_writing", "film_animation", "music", "games", "sports_fitness", "travel_outdoor", "pets", "social", "career_development", "art_design"}
STYLES = {"brief", "detailed", "colloquial", "formal", "direct", "indirect", "humorous", "rational", "high_emotional_expression", "low_emotional_expression", "emoji_user"}


def _latest_user(row: dict[str, Any]) -> tuple[int, str]:
    if "history" in row:
        items = row["history"]
    else:
        items = row.get("turns", [])
    # 官方测试集提供 target_user_turn_id；优先按官方指定的目标轮次取消息。
    target_turn = row.get("target_user_turn_id")
    if target_turn is not None:
        for item in items:
            if item.get("role") == "user" and int(item.get("turn_id", -1)) == int(target_turn):
                return int(target_turn), str(item.get("content", "")).strip()
    # 兼容没有 target_user_turn_id 的本地样例和其他输入，回退到最后一条用户消息。
    users = [item for item in items if item.get("role") == "user"]
    if not users:
        return 0, ""
    item = users[-1]
    return int(item.get("turn_id", 0)), str(item.get("content", "")).strip()


def detect_emotion(text: str) -> str:
    rules = [
        ("anxiety", r"焦虑|紧张|担心|悬着|害怕|不安"),
        ("sadness", r"难过|伤心|失落|委屈|烦"),
        ("loneliness", r"孤独|寂寞|没人|被排除"),
        ("anger", r"生气|愤怒|气死|恼火"),
        ("joy", r"开心|高兴|太棒|哈哈|喜欢"),
        ("gratitude", r"谢谢|感谢|多亏"),
        ("fear", r"害怕|恐惧|不敢"),
    ]
    for label, pattern in rules:
        if re.search(pattern, text):
            return label
    return "neutral"


def infer_profile(history: list[dict[str, Any]]) -> dict[str, list[str]]:
    """兼容旧调用；新实现只输出能追溯到用户原文的画像标签。"""
    return infer_user_profile(history)["user_profile"]


def predict_record(row: dict[str, Any]) -> dict[str, Any]:
    history = row.get("history") or row.get("turns", [])
    turn_id, latest = _latest_user(row)
    conversation_id = str(row.get("conversation_id", "unknown_conv"))
    emotion = detect_emotion(latest)
    response_prefix = {
        "anxiety": "听起来这件事让你有些紧绷，先不用急着把所有问题一次想完。",
        "sadness": "听起来你现在确实有些难受，这种感受值得被认真接住。",
        "loneliness": "那种被落下的感觉很不好受，你不需要马上把它解释清楚。",
        "anger": "这件事让你生气是可以理解的，先把这份不舒服说出来也可以。",
        "joy": "听起来这件事让你挺开心的，能有这样的时刻很不错。",
        "gratitude": "不客气，能对你有一点帮助就好。",
        "neutral": "我在听，你可以按照自己的节奏继续说。",
    }.get(emotion, "我在听，你可以按照自己的节奏继续说。")
    memory_result = build_memory_context(
        history,
        latest,
        conversation_id=conversation_id,
        target_user_turn_id=turn_id,
        top_k=5,
    )
    return {
        "id": row["id"],
        "response_text": response_prefix,
        "emotion_label": emotion,
        "user_profile": memory_result["user_profile"],
        "memory_refs": memory_result["memory_refs"],
    }


def validate_submission_record(item: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    # 官方 runner 会原样保留输入 id；提供的本地样例是 test1_000001_t5，
    # Schema 示例则是 test_000001_t5，因此两种官方格式都接受。
    if not re.fullmatch(r"test[0-9]*_[0-9]{6}_t[0-9]+", str(item.get("id", ""))): errors.append("invalid id")
    if not isinstance(item.get("response_text"), str): errors.append("response_text must be string")
    if item.get("emotion_label") not in EMOTIONS | {""}: errors.append("invalid emotion_label")
    profile = item.get("user_profile")
    if not isinstance(profile, dict): errors.append("user_profile must be object")
    else:
        for key, allowed in (("personality_traits", TRAITS), ("interests", INTERESTS), ("style", STYLES)):
            values = profile.get(key)
            if not isinstance(values, list) or not set(values).issubset(allowed) or len(values) != len(set(values)):
                errors.append(f"invalid user_profile.{key}")
    refs = item.get("memory_refs")
    if not isinstance(refs, list) or any(not re.fullmatch(r"mem_[0-9]{6}", str(ref)) for ref in refs) or len(refs) != len(set(refs or [])):
        errors.append("invalid memory_refs")
    return errors
