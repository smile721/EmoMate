#!/usr/bin/env python3
"""独立复核官方 train 18,657 点上的 style 证据规则 precision（legacy vs V2）。"""
import importlib.util
import json
import re
from pathlib import Path


TRAIN = Path("/Users/zhengruolin/Documents/Codex/2026-09-26/j/work/dataset_pkg/训练-验证-数据集/train/train_public.jsonl")
V2_DIR = Path("/Users/zhengruolin/Documents/Codex/2026-09-26/j/work/stylev2/round2_candidate_StyleSoftV2_20261102")

# 与 memory_code/memory/profile.py 中 style 部分一致
HISTORY_STYLE_RULES = {
    "brief": re.compile(r"回复简短|简短点|别太长|少说一点"),
    "detailed": re.compile(r"详细一点|具体一点|展开说"),
    "colloquial": re.compile(r"随便聊聊|像朋友一样|轻松聊"),
    "direct": re.compile(r"直接说|直说|给个具体"),
    "rational": re.compile(r"理性分析|分析原因|讲逻辑"),
    "emoji_user": re.compile(r"[😀-🙏🌀-🫿]"),
}
UNRELIABLE = {"emoji_user", "low_emotional_expression", "high_emotional_expression"}


def load_gate():
    spec = importlib.util.spec_from_file_location("gate", V2_DIR / "participant/src/profile_gate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    gate = load_gate()
    current_rules = dict(gate.CURRENT_TEXT_RULES["style"])

    stats = {
        "legacy": {"kept": 0, "tp": 0},
        "v2": {"kept": 0, "tp": 0},
    }
    label_stats = {label: {"kept": 0, "tp": 0} for label in UNRELIABLE}
    points = 0

    with TRAIN.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            turns = row.get("turns", [])
            for pp in row.get("prediction_points", []):
                target = pp["target_user_turn_id"]
                gold = set((pp.get("target", {}).get("user_profile") or {}).get("style") or [])
                current_text = next(
                    (t["content"] for t in turns if t.get("turn_id") == target and t.get("role") == "user"),
                    "",
                )
                # A_history: 历史用户轮（含目标轮）的 memory 规则
                extracted = set()
                for t in turns:
                    if t.get("turn_id", 0) > target or t.get("role") != "user":
                        continue
                    for label, pat in HISTORY_STYLE_RULES.items():
                        if pat.search(t["content"]):
                            extracted.add(label)
                # B_current: 当前用户轮的 gate 规则
                for label, pat in current_rules.items():
                    if pat.search(current_text):
                        extracted.add(label)

                points += 1
                for label in extracted:
                    tp = int(label in gold)
                    stats["legacy"]["kept"] += 1
                    stats["legacy"]["tp"] += tp
                    if label in label_stats:
                        label_stats[label]["kept"] += 1
                        label_stats[label]["tp"] += tp
                    if label not in UNRELIABLE:
                        stats["v2"]["kept"] += 1
                        stats["v2"]["tp"] += tp

    out = {
        "points": points,
        "legacy": {**stats["legacy"], "precision": stats["legacy"]["tp"] / stats["legacy"]["kept"]},
        "v2": {**stats["v2"], "precision": stats["v2"]["tp"] / stats["v2"]["kept"]},
        "suppressed_label_precision": {
            label: {"kept": v["kept"], "tp": v["tp"], "precision": (v["tp"] / v["kept"] if v["kept"] else None)}
            for label, v in label_stats.items()
        },
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
