#!/usr/bin/env python3
"""第三周第二轮：同一 103 条回归集上，比较「无分类器 / 全覆盖 / 选择性覆盖」，
并给出逐 ID 错例、兼容性画像指标与分类器覆盖的净收益。

数据来源：
    - submission.jsonl：本轮最终输出（centroid 全覆盖后）
    - raw_predictions.jsonl：含 emotion_classifier.model_emotion_label（模型原始标签）与 classified_label
    - retrieval.jsonl：含 profile_candidates / profile_evidence（画像证据）
    - val_public.jsonl：103 条 ID 全部来自官方 val，据此还原标准答案（同集、无训练重合）

用法:
    python3 round2_regression.py --submission S --raw-predictions R --retrieval T \
        --val-public V --output-dir results/round2
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from eval_metrics import EMOTIONS, PROFILE_DIMS, set_equal


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="第二轮 103 条回归集同集对照")
    p.add_argument("--submission", type=Path, required=True)
    p.add_argument("--raw-predictions", type=Path, required=True)
    p.add_argument("--retrieval", type=Path, required=True)
    p.add_argument("--val-public", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    return p.parse_args()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]


def parse_id(sample_id: str) -> tuple[int, int]:
    import re
    m = re.match(r"test_(\d{6})_t(\d+)", sample_id)
    return int(m.group(1)), int(m.group(2))


def main() -> None:
    args = parse_args()
    subs = read_jsonl(args.submission)
    raws = read_jsonl(args.raw_predictions)
    rets = read_jsonl(args.retrieval)
    val_rows = read_jsonl(args.val_public)

    # 从官方 val 还原标准答案
    val_target: dict[tuple[int, int], dict[str, Any]] = {}
    for row in val_rows:
        num = int(row["conversation_id"].split("_")[-1])
        for pp in row["prediction_points"]:
            val_target[(num, pp["target_user_turn_id"])] = pp["target"]

    gt = {s["id"]: val_target[parse_id(s["id"])] for s in subs}
    sub_by_id = {s["id"]: s for s in subs}
    raw_by_id = {r["id"]: r for r in raws}
    ret_by_id = {r["id"]: r for r in rets}
    ids = [s["id"] for s in subs]

    # 三版情绪标签
    full_labels = {i: sub_by_id[i].get("emotion_label", "") for i in ids}
    orig_labels: dict[str, str] = {}
    for i in ids:
        ec = raw_by_id.get(i, {}).get("emotion_classifier") or {}
        orig_labels[i] = ec.get("model_emotion_label") or full_labels[i]

    def accuracy(labels: dict[str, str]) -> int:
        return sum(1 for i in ids if labels[i] == gt[i].get("emotion_label"))

    n = len(ids)
    metrics: dict[str, Any] = {"samples": n}
    metrics["no_classifier"] = {"correct": accuracy(orig_labels), "accuracy": accuracy(orig_labels) / n}
    metrics["full_override"] = {"correct": accuracy(full_labels), "accuracy": accuracy(full_labels) / n}

    # 覆盖明细
    overridden = [i for i in ids if orig_labels[i] != full_labels[i]]
    w2c = sum(1 for i in overridden if orig_labels[i] != gt[i]["emotion_label"] and full_labels[i] == gt[i]["emotion_label"])
    c2w = sum(1 for i in overridden if orig_labels[i] == gt[i]["emotion_label"] and full_labels[i] != gt[i]["emotion_label"])
    pair_stats: dict[str, Any] = {}
    for i in overridden:
        key = f"{orig_labels[i]}->{full_labels[i]}"
        st = pair_stats.setdefault(key, {"count": 0, "net": 0})
        st["count"] += 1
        st["net"] += int(full_labels[i] == gt[i]["emotion_label"]) - int(orig_labels[i] == gt[i]["emotion_label"])
    metrics["override"] = {
        "total": len(overridden),
        "wrong_to_correct": w2c,
        "correct_to_wrong": c2w,
        "net": w2c - c2w,
        "by_pair": dict(sorted(pair_stats.items(), key=lambda kv: -kv[1]["count"])),
    }

    # 选择性覆盖（示例规则：只在覆盖对净收益为正的类别转移上保留覆盖）
    positive_pairs = {k for k, v in pair_stats.items() if v["net"] > 0}
    selective = {i: (full_labels[i] if f"{orig_labels[i]}->{full_labels[i]}" in positive_pairs else orig_labels[i]) for i in ids}
    metrics["selective_override"] = {
        "rule": "仅保留净收益为正的类别转移 (dev-on-test, 仅供参考)",
        "correct": accuracy(selective),
        "accuracy": accuracy(selective) / n,
    }

    # 画像：精确集合匹配 + 无证据误报
    profile: dict[str, Any] = {}
    for dim in PROFILE_DIMS:
        ne_total = ne_correct = 0
        fp = total_pred = 0
        for i in ids:
            gpred = sub_by_id[i].get("user_profile", {}).get(dim) or []
            gtrue = gt[i].get("user_profile", {}).get(dim) or []
            ev = (ret_by_id.get(i, {}).get("profile_evidence") or {}).get(dim) or []
            ev_labels = {e["label"] for e in ev if isinstance(e, dict) and "label" in e}
            if gtrue:
                ne_total += 1
                ne_correct += int(set_equal(gpred, gtrue))
            total_pred += len(gpred)
            fp += sum(1 for x in gpred if x not in ev_labels)
        profile[dim] = {
            "nonempty_target_count": ne_total,
            "exact_match": ne_correct,
            "exact_match_accuracy": (ne_correct / ne_total if ne_total else None),
            "predicted_total": total_pred,
            "predicted_without_evidence": fp,
            "false_positive_rate": (fp / total_pred if total_pred else None),
        }
    metrics["profile"] = profile

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "compare.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 标准答案 + 逐 ID 错例
    with (args.output_dir / "eval_groundtruth.jsonl").open("w", encoding="utf-8") as f:
        for i in ids:
            f.write(json.dumps({"id": i, "target": gt[i]}, ensure_ascii=False, separators=(",", ":")) + "\n")
    with (args.output_dir / "errors.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "true_label", "no_classifier", "full_override", "selective", "overridden", "no_cls_correct", "full_correct"])
        for i in ids:
            t = gt[i]["emotion_label"]
            w.writerow([i, t, orig_labels[i], full_labels[i], selective[i],
                        int(orig_labels[i] != full_labels[i]),
                        int(orig_labels[i] == t), int(full_labels[i] == t)])

    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"PASS: {args.output_dir / 'compare.json'}")
    print(f"PASS: {args.output_dir / 'errors.csv'}")


if __name__ == "__main__":
    main()
