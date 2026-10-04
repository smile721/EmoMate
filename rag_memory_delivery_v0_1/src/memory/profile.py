"""从官方 history 生成带原文证据的 user_profile 候选。"""

from __future__ import annotations
import re
from typing import Any
from .core import normalize_history

PROFILE_RULES = {
    "personality_traits": (
        ("introverted", re.compile(r"内向|喜欢一个人|更喜欢独处")),
        ("sensitive", re.compile(r"敏感|容易想多|特别怕被否定")),
        ("casual", re.compile(r"随便聊聊|轻松聊聊|不用分析得太透")),
        ("assertive", re.compile(r"我坚持|我明确要求|我决定")),
    ),
    "interests": (
        ("study_exam", re.compile(r"学习|考试|复习|论文|答辩")),
        ("career_development", re.compile(r"工作|求职|面试|职业|离职")),
        ("programming_technology", re.compile(r"代码|编程|程序|技术开发")),
        ("reading_writing", re.compile(r"阅读|读书|写作|写文章")),
        ("film_animation", re.compile(r"电影|动漫|动画|追剧")),
        ("music", re.compile(r"音乐|乐器|钢琴|吉他|尤克里里")),
        ("games", re.compile(r"游戏|电竞")),
        ("sports_fitness", re.compile(r"运动|健身|跑步|游泳|篮球|足球")),
        ("travel_outdoor", re.compile(r"旅行|旅游|露营|徒步|户外")),
        ("pets", re.compile(r"宠物|猫|狗")),
        ("social", re.compile(r"社交|聚会|交朋友")),
        ("art_design", re.compile(r"摄影|画画|绘画|设计|晚霞")),
    ),
    "style": (
        ("brief", re.compile(r"回复简短|简短点|别太长|少说一点")),
        ("detailed", re.compile(r"详细一点|具体一点|展开说")),
        ("colloquial", re.compile(r"随便聊聊|像朋友一样|轻松聊")),
        ("direct", re.compile(r"直接说|直说|给个具体")),
        ("rational", re.compile(r"理性分析|分析原因|讲逻辑")),
        ("emoji_user", re.compile(r"[😀-🙏🌀-🫿]")),
    ),
}


def infer_user_profile(history: list[dict[str, Any]]) -> dict[str, Any]:
    """返回官方 user_profile 与每个标签对应的原始用户轮次。"""
    profile = {"personality_traits": [], "interests": [], "style": []}
    evidence = {key: [] for key in profile}
    seen = {key: set() for key in profile}
    for turn in normalize_history(history):
        if turn["role"] != "user":
            continue
        for category, rules in PROFILE_RULES.items():
            for label, pattern in rules:
                match = pattern.search(turn["content"])
                if not match or label in seen[category]:
                    continue
                seen[category].add(label)
                profile[category].append(label)
                evidence[category].append({
                    "label": label,
                    "source_turn_id": turn["turn_id"],
                    "source_text": turn["content"],
                    "matched_text": match.group(0),
                })
    for values in profile.values():
        values.sort()
    return {"user_profile": profile, "evidence": evidence}
