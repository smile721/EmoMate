"""官方比赛格式适配器。

官方提交每行必须包含 id、response_text、emotion_label、user_profile 和
memory_refs。本文件提供一个不依赖大模型的可运行基线，目的是先验证格式、
数据流和评测流程；后续可以只替换 predict_record，不改变提交入口。
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from .memory_module import extract_memories

EMOTIONS = {
    "joy", "gratitude", "relaxed", "care", "pride", "neutral", "surprise",
    "mixed", "sadness", "loneliness", "anxiety", "anger", "fear", "disgust",
    "shame", "helplessness",
}
TRAITS = {"extroverted", "introverted", "open", "conservative", "high_conscientiousness", "casual", "agreeable", "assertive", "emotionally_stable", "sensitive"}
INTERESTS = {"study_exam", "programming_technology", "reading_writing", "film_animation", "music", "games", "sports_fitness", "travel_outdoor", "pets", "social", "career_development", "art_design"}
STYLES = {"brief", "detailed", "colloquial", "formal", "direct", "indirect", "humorous", "rational", "high_emotional_expression", "low_emotional_expression", "emoji_user"}


def _official_ref(conversation_id: str, turn_id: int, text: str) -> str:
    """生成符合官方正则的稳定引用 ID。"""
    raw = f"{conversation_id}:{turn_id}:{text}".encode("utf-8")
    number = int(hashlib.sha1(raw).hexdigest()[:10], 16) % 1_000_000
    return f"mem_{number:06d}"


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
    text = " ".join(str(item.get("content", "")) for item in history if item.get("role") == "user")
    traits: set[str] = set()
    interests: set[str] = set()
    styles: set[str] = set()
    if re.search(r"一个人|安静|不太想说|内向", text): traits.add("introverted")
    if re.search(r"敏感|容易想多|在意|担心", text): traits.add("sensitive")
    if re.search(r"聚会|朋友|聊天|社交", text): traits.add("agreeable")
    if re.search(r"学习|考试|面试|复习", text): interests.add("study_exam")
    if re.search(r"代码|编程|技术|程序", text): interests.add("programming_technology")
    if re.search(r"书|阅读|写作", text): interests.add("reading_writing")
    if re.search(r"音乐|乐器|钢琴|吉他|尤克里里", text): interests.add("music")
    if re.search(r"游戏", text): interests.add("games")
    if re.search(r"请简短|简短点|别太长", text): styles.add("brief")
    if re.search(r"详细|具体|展开", text): styles.add("detailed")
    if re.search(r"哈哈|嘿嘿|随便聊", text): styles.add("colloquial")
    if re.search(r"理性|分析|原因", text): styles.add("rational")
    return {"personality_traits": sorted(traits & TRAITS), "interests": sorted(interests & INTERESTS), "style": sorted(styles & STYLES)}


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
    memories = extract_memories(history)
    refs = [_official_ref(conversation_id, int(m.get("source_index", turn_id)), m["text"]) for m in memories[-5:]]
    return {"id": row["id"], "response_text": response_prefix, "emotion_label": emotion, "user_profile": infer_profile(history), "memory_refs": sorted(set(refs))}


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
