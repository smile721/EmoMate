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

    # 逐类 recall / precision / f1 + macro-F1（对每个情绪版本）
    def per_class(labels: dict[str, str]) -> dict[str, Any]:
        classes = sorted(EMOTIONS)
        tp = Counter(); fp = Counter(); fn = Counter(); sup = Counter()
        for i in ids:
            t = gt[i].get("emotion_label"); p = labels[i]
            sup[t] += 1
            if t == p:
                tp[t] += 1
            else:
                fp[p] += 1; fn[t] += 1
        out = {}
        f1s = []
        for c in classes:
            if sup[c] == 0 and (tp[c] + fp[c]) == 0:
                continue
            prec = tp[c] / (tp[c] + fp[c]) if (tp[c] + fp[c]) else None
            rec = tp[c] / (tp[c] + fn[c]) if (tp[c] + fn[c]) else None
            f1 = (2 * prec * rec / (prec + rec)) if (prec and rec and prec + rec) else None
            out[c] = {"support": sup[c], "precision": prec, "recall": rec, "f1": f1}
            if f1 is not None:
                f1s.append(f1)
        return {"per_class": out, "macro_f1": (statistics.fmean(f1s) if f1s else None)}

    for name, labels in [("no_classifier", orig_labels), ("full_override", full_labels), ("selective_override", selective)]:
        metrics[name].update(per_class(labels))

    metrics["threshold_override"] = {
        "status": "blocked",
        "reason": "缺分类器逐样本置信度，无法计算置信阈值覆盖；需闫立霖补 classifier confidence",
    }

    # 画像：空目标误报率 / 非空目标召回 / 精确集合匹配 / 无证据
    profile: dict[str, Any] = {}
    for dim in PROFILE_DIMS:
        empty_total = empty_fp = 0
        ne_total = ne_exact = 0
        elem_recall = []
        overall_exact = 0
        fp_ev = total_pred = 0
        for i in ids:
            gpred = sub_by_id[i].get("user_profile", {}).get(dim) or []
            gtrue = gt[i].get("user_profile", {}).get(dim) or []
            ev = (ret_by_id.get(i, {}).get("profile_evidence") or {}).get(dim) or []
            ev_labels = {e["label"] for e in ev if isinstance(e, dict) and "label" in e}
            overall_exact += int(set_equal(gpred, gtrue))
            if gtrue:
                ne_total += 1
                ne_exact += int(set_equal(gpred, gtrue))
                elem_recall.append(len(set(gpred) & set(gtrue)) / len(set(gtrue)))
            else:
                empty_total += 1
                empty_fp += int(len(gpred) > 0)
            total_pred += len(gpred)
            fp_ev += sum(1 for x in gpred if x not in ev_labels)
        profile[dim] = {
            "samples": n,
            "overall_exact_match": overall_exact,
            "overall_exact_accuracy": overall_exact / n,
            "empty_target_count": empty_total,
            "empty_target_false_positive": empty_fp,
            "empty_target_false_positive_rate": (empty_fp / empty_total if empty_total else None),
            "nonempty_target_count": ne_total,
            "nonempty_exact_match": ne_exact,
            "nonempty_exact_accuracy": (ne_exact / ne_total if ne_total else None),
            "nonempty_element_recall": (statistics.fmean(elem_recall) if elem_recall else None),
            "predicted_total": total_pred,
            "predicted_without_evidence": fp_ev,
            "no_evidence_rate": (fp_ev / total_pred if total_pred else None),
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
