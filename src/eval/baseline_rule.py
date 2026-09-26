#!/usr/bin/env python3
"""规则基线（非模型）：用关键词匹配做情感分类 + 模板回复，产出 submission.jsonl。

用途:
    在正式模型基线交付前，验证评测管线端到端可用，并给出一个可被超越的「地板分」。
    本基线只读取「最新用户消息」做关键词分类，不做多轮建模，也不做画像与记忆抽取。

用法:
    python baseline_rule.py TEST_FILE OUTPUT_SUBMISSION

说明:
    - 情感标签：对最新用户消息做关键词命中计分，取最高分标签；无命中回退 neutral；
    - response_text：按命中情感输出一句固定的共情模板（不具代表性，仅用于跑通管线）；
    - user_profile / memory_refs：一律输出空数组（与组委会「测试集无公开 memory bank」一致）。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


KEYWORDS: dict[str, list[str]] = {
    "anxiety": ["焦虑", "担心", "怕", "悬", "不安", "紧张", "压力", "顾虑", "忧", "慌", "着急", "万一", "没底", "忐忑"],
    "fear": ["害怕", "恐惧", "可怕", "吓", "惊恐", "心惊"],
    "helplessness": ["没办法", "无能为力", "不知道怎么办", "卡住", "无解", "绝望", "迷茫", "束手无策", "没辙"],
    "sadness": ["难过", "伤心", "低落", "失落", "沮丧", "遗憾", "哭", "委屈", "难受", "心酸"],
    "loneliness": ["孤独", "寂寞", "没人陪", "没人理解", "一个人", "孤单"],
    "anger": ["生气", "愤怒", "气死", "烦", "讨厌", "恼火", "冒火", "火大", "气人"],
    "shame": ["羞愧", "丢脸", "羞耻", "不好意思", "自责", "内疚", "惭愧"],
    "gratitude": ["谢谢", "感谢", "感恩", "感激", "多亏"],
    "joy": ["开心", "高兴", "快乐", "兴奋", "太好了", "愉快", "欣喜"],
    "pride": ["自豪", "骄傲", "成就感", "成功", "得意"],
    "care": ["关心", "牵挂", "照顾", "你还好吗", "心疼"],
    "relaxed": ["放松", "释然", "轻松", "平静", "安心", "踏实", "舒服", "舒缓"],
    "surprise": ["惊讶", "意外", "没想到", "居然", "竟然", "吃惊"],
    "disgust": ["恶心", "厌恶", "反感", "嫌弃", "受不了"],
    "mixed": [],  # 混合情绪由多标签命中触发，不单独配关键词
    "neutral": [],
}


RESPONSES: dict[str, str] = {
    "anxiety": "能感觉到你现在心里悬着、有点不安，我们先别急着下结论，慢慢把事情拆开来看会轻松一些。",
    "fear": "那种害怕的感觉很真实，也很消耗人。你愿意的话，可以先跟我说说最让你担心的是哪一点。",
    "helplessness": "卡在这种「不知道该怎么办」的处境里确实很难受。我们可以一起想想，哪怕是先往前走一小步。",
    "sadness": "听起来你心里挺难受的，这种低落不是矫情。我在这儿，你可以放心地说。",
    "loneliness": "这种「只有自己一个人」的感觉很沉重。其实你不是一个人在面对，我会陪着你一起理一理。",
    "anger": "这件事确实让人来气，你的情绪是有原因的。我们先把火气顺一顺，再想想接下来怎么处理。",
    "shame": "你会为此自责，说明你对自己有要求。别太苛责自己，我们来看看这件事里到底有哪些是你能掌控的。",
    "gratitude": "能帮到你我也很开心。你的这份心意我收到了，之后有什么需要随时说。",
    "joy": "真替你高兴！这种开心的时刻值得好好记住，也分享给我听听细节吧。",
    "pride": "这份成就感是你自己挣来的，很不容易，真心为你感到自豪。",
    "care": "看到你惦记着对方，能感受到你的在意。关心别人之前，也别忘了照顾好自己的感受。",
    "relaxed": "能放松下来真好，紧绷了那么久，这会儿就让身体和心情都歇一歇吧。",
    "surprise": "这个确实有点意外，你可以慢慢说，我在听。",
    "disgust": "这种让人反感的感受很不好受。想吐槽就吐槽出来，我陪着你。",
    "mixed": "我感觉到你现在的情绪挺复杂的，好几股劲儿搅在一起。我们可以一种一种慢慢理清楚。",
    "neutral": "嗯，我明白你说的。关于这件事，你想先聊哪一块，或者想听听我的看法？",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="规则基线产出 submission.jsonl")
    parser.add_argument("test_file", type=Path, help="推理测试文件（id / history）")
    parser.add_argument("output", type=Path, help="submission.jsonl 输出路径")
    return parser.parse_args()


def classify_emotion(text: str) -> str:
    scores: dict[str, int] = {label: 0 for label in KEYWORDS}
    for label, words in KEYWORDS.items():
        for word in words:
            if word in text:
                scores[label] += 1
    positive = {label: value for label, value in scores.items() if label not in {"mixed", "neutral"} and value > 0}
    if not positive:
        return "neutral"
    if len(positive) >= 2:
        return "mixed"
    return max(positive, key=positive.get)


def latest_user_message(sample: dict[str, Any]) -> str:
    history = sample.get("history", [])
    for turn in reversed(history):
        if isinstance(turn, dict) and turn.get("role") == "user":
            return str(turn.get("content", ""))
    return ""


def main() -> None:
    args = parse_args()
    samples: list[dict[str, Any]] = []
    with args.test_file.resolve().open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                samples.append(json.loads(line))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        for sample in samples:
            emotion = classify_emotion(latest_user_message(sample))
            prediction = {
                "id": sample["id"],
                "response_text": RESPONSES.get(emotion, RESPONSES["neutral"]),
                "emotion_label": emotion,
                "user_profile": {"personality_traits": [], "interests": [], "style": []},
                "memory_refs": [],
            }
            handle.write(json.dumps(prediction, ensure_ascii=False, separators=(",", ":")) + "\n")

    print(f"PASS: {args.output}（{len(samples)} 条）")


if __name__ == "__main__":
    main()
