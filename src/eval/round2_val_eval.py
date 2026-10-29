#!/usr/bin/env python3
"""第二轮 val_public 独立评测：B / P / E / PE 四版同集对照。

输出：
    results/round2_val/compare.json   汇总（ID 对齐、情绪、画像、迁移、时延）
    results/round2_val/errors.csv     逐 ID 情绪与画像对比

Macro-F1 口径：
    - gold_present：只对金标准 support>0 的类别取平均；金标准出现但预测为空的类按 0 计入。
    - all_16：对全部 16 类取平均（含金标准 support=0 的类，按 0 计）。
两种都输出，报告里明确使用 gold_present。
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from eval_metrics import EMOTIONS, PROFILE_DIMS, read_jsonl, set_equal


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="B/P/E/PE 四版 val_public 独立评测")
    p.add_argument("--package-dir", type=Path, default=None, help="旧版评测包根目录（B/P/E/PE 布局）")
    p.add_argument("--groundtruth", type=Path, default=None, help="eval_groundtruth.jsonl（灵活模式必填）")
    p.add_argument("--version", nargs=1, action="append", metavar="NAME:PATH", default=None,
                   help="灵活模式：版本名:submission.jsonl 路径，可重复")
    p.add_argument("output_dir", type=Path, help="输出目录")
    return p.parse_args()


def emotion_metrics(gt: dict[str, str], pred: dict[str, str]) -> dict[str, Any]:
    classes = sorted(EMOTIONS)
    tp, fp, fn, sup = Counter(), Counter(), Counter(), Counter()
    for i, t in gt.items():
        p = pred.get(i, "")
        sup[t] += 1
        if p == t:
            tp[t] += 1
        else:
            if p in EMOTIONS:
                fp[p] += 1
            fn[t] += 1
    per_class = {}
    f1_gold, f1_all = [], []
    for c in classes:
        prec = tp[c] / (tp[c] + fp[c]) if (tp[c] + fp[c]) else 0.0
        rec = tp[c] / (tp[c] + fn[c]) if (tp[c] + fn[c]) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per_class[c] = {"support": sup[c], "precision": prec, "recall": rec, "f1": f1}
        if sup[c] > 0:
            f1_gold.append(f1)
        f1_all.append(f1)
    correct = sum(1 for i, t in gt.items() if pred.get(i) == t)
    return {
        "accuracy": correct / len(gt),
        "correct": correct,
        "samples": len(gt),
        "macro_f1_gold_present": statistics.fmean(f1_gold) if f1_gold else None,
        "macro_f1_all_16": statistics.fmean(f1_all),
        "gold_classes": len(f1_gold),
        "per_class": per_class,
    }


def profile_metrics(gt_rows: dict[str, dict], pred_rows: dict[str, dict]) -> dict[str, Any]:
    out = {}
    ids = list(gt_rows)
    for dim in PROFILE_DIMS:
        empty_total = empty_fp = 0
        ne_total = ne_exact = 0
        overall_exact = 0
        elem_recall = []
        for i in ids:
            g = (gt_rows[i].get("user_profile") or {}).get(dim) or []
            p = (pred_rows.get(i, {}).get("user_profile") or {}).get(dim) or []
            overall_exact += int(set_equal(p, g))
            if g:
                ne_total += 1
                ne_exact += int(set_equal(p, g))
                elem_recall.append(len(set(p) & set(g)) / len(set(g)))
            else:
                empty_total += 1
                empty_fp += int(len(p) > 0)
        out[dim] = {
            "overall_exact_match": overall_exact / len(ids),
            "nonempty_target_count": ne_total,
            "nonempty_exact_match": (ne_exact / ne_total if ne_total else None),
            "empty_target_count": empty_total,
            "empty_target_false_positive_rate": (empty_fp / empty_total if empty_total else None),
            "nonempty_element_recall": (statistics.fmean(elem_recall) if elem_recall else None),
        }
    return out


def main() -> None:
    args = parse_args()
    if args.version:
        if not args.groundtruth:
            raise SystemExit("灵活模式需要 --groundtruth")
        gt_rows = {r["id"]: r["target"] for r in read_jsonl(args.groundtruth)}
        version_paths = {}
        for item in args.version:
            name, _, path = item[0].partition(":")
            version_paths[name] = Path(path)
        perf_paths = {name: path.parent / "performance_report.json" for name, path in version_paths.items()}
    else:
        root = args.package_dir
        gt_rows = {r["id"]: r["target"] for r in read_jsonl(root / "input/eval_groundtruth.jsonl")}
        version_paths = {v: root / f"round2_val_public/{v}/submission.jsonl" for v in ["B", "P", "E", "PE"]}
        perf_paths = {v: root / f"round2_val_public/{v}/performance_report.json" for v in version_paths}
    gt_emotion = {i: r.get("emotion_label", "") for i, r in gt_rows.items()}
    versions = list(version_paths)

    result: dict[str, Any] = {"samples_groundtruth": len(gt_rows), "versions": {}}
    preds_by_version: dict[str, dict[str, dict]] = {}
    for v in versions:
        sub = read_jsonl(version_paths[v])
        ids = [r["id"] for r in sub]
        dup = len(ids) - len(set(ids))
        missing = set(gt_rows) - set(ids)
        extra = set(ids) - set(gt_rows)
        pred_by_id = {r["id"]: r for r in sub}
        preds_by_version[v] = pred_by_id
        emo = {i: pred_by_id.get(i, {}).get("emotion_label", "") for i in gt_rows}
        perf = json.loads(perf_paths[v].read_text(encoding="utf-8")) if perf_paths[v].is_file() else {}
        result["versions"][v] = {
            "rows": len(ids),
            "duplicates": dup,
            "missing_ids": len(missing),
            "extra_ids": len(extra),
            "emotion": emotion_metrics(gt_emotion, emo),
            "profile": profile_metrics(gt_rows, pred_by_id),
            "latency": {
                "average_latency_ms": perf.get("average_latency_ms"),
                "p95_latency_ms": perf.get("p95_latency_ms"),
                "complete": perf.get("complete"),
                "parse_failure_count": perf.get("parse_failure_count"),
            },
        }

    # 以 B 为基线的错例迁移
    base_name = "B" if "B" in preds_by_version else versions[0]
    base = preds_by_version[base_name]
    for v in versions:
        if v == base_name:
            continue
        w2c = c2w = 0
        for i, t in gt_emotion.items():
            bc = base.get(i, {}).get("emotion_label") == t
            vc = preds_by_version[v].get(i, {}).get("emotion_label") == t
            if not bc and vc:
                w2c += 1
            elif bc and not vc:
                c2w += 1
        result["versions"][v]["migration_vs_B"] = {
            "wrong_to_correct": w2c,
            "correct_to_wrong": c2w,
            "net": w2c - c2w,
        }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "compare.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with (args.output_dir / "errors.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        header = ["id", "true_label"] + [f"{v}_pred" for v in versions] + [f"{v}_correct" for v in versions]
        w.writerow(header)
        for i, t in gt_emotion.items():
            row = [i, t]
            row += [preds_by_version[v].get(i, {}).get("emotion_label", "") for v in versions]
            row += [int(preds_by_version[v].get(i, {}).get("emotion_label") == t) for v in versions]
            w.writerow(row)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"PASS: {args.output_dir / 'compare.json'}")
    print(f"PASS: {args.output_dir / 'errors.csv'}")


if __name__ == "__main__":
    main()
