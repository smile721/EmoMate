#!/usr/bin/env python3
"""按 conversation_id 从官方训练集生成固定「开发/复核」会话划分，写 data/splits/*.txt。

用途：128 点 holdout 已用于错例诊断，需要一套干净的、按会话隔离的新划分。
原则：
    - 按 conversation_id 划分，同一会话的所有 prediction_points 一定在同一侧；
    - 以会话的主导情绪做分层，尽量保留类别分布；
    - 固定随机种子，结果可复现；
    - 复核集（review）不用于调参。

用法:
    python3 make_splits.py TRAIN_JSONL OUTPUT_DIR [--review-frac 0.10] [--seed 42]

输出:
    OUTPUT_DIR/data/splits/dev.txt     开发会话 conversation_id（每行一个）
    OUTPUT_DIR/data/splits/review.txt  复核会话 conversation_id（每行一个）
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="生成固定 dev/review 会话划分")
    p.add_argument("train_jsonl", type=Path, help="官方 train_public.jsonl")
    p.add_argument("output_dir", type=Path, help="输出根目录")
    p.add_argument("--review-frac", type=float, default=0.10, help="复核集会话占比（默认 0.10）")
    p.add_argument("--seed", type=int, default=42, help="随机种子")
    return p.parse_args()


def dominant_emotion(row: dict[str, Any]) -> str:
    counts: Counter[str] = Counter()
    for pp in row.get("prediction_points", []):
        counts[pp.get("target", {}).get("emotion_label", "")] += 1
    return counts.most_common(1)[0][0] if counts else "unknown"


def main() -> None:
    args = parse_args()
    rows: list[dict[str, Any]] = []
    with args.train_jsonl.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))

    by_emotion: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        by_emotion[dominant_emotion(r)].append(r["conversation_id"])

    rng = random.Random(args.seed)
    review: list[str] = []
    for emotion, convs in by_emotion.items():
        shuffled = convs[:]
        rng.shuffle(shuffled)
        n_review = max(1, round(len(shuffled) * args.review_frac))
        review.extend(shuffled[:n_review])

    review_set = set(review)
    dev = [r["conversation_id"] for r in rows if r["conversation_id"] not in review_set]

    out_dir = args.output_dir / "data" / "splits"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "review.txt").write_text("\n".join(sorted(review_set)) + "\n", encoding="utf-8")
    (out_dir / "dev.txt").write_text("\n".join(dev) + "\n", encoding="utf-8")

    print(f"会话总数: {len(rows)}")
    print(f"复核集会话: {len(review_set)}（{len(review_set)/len(rows)*100:.1f}%）")
    print(f"开发集会话: {len(dev)}")
    print(f"PASS: {out_dir / 'dev.txt'}")
    print(f"PASS: {out_dir / 'review.txt'}")


if __name__ == "__main__":
    main()
