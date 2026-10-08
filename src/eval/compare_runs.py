#!/usr/bin/env python3
"""多版本同集对照评测：按 ID 对齐，输出准确率、逐类召回/精确/F1、混淆矩阵、
回复与画像指标、合法标签率，以及跨版本的错例迁移（错变对 / 对变错）。

用法:
    python3 compare_runs.py GROUNDTRUTH_JSONL OUTPUT_DIR \
        --run original:results/v1_original/submission.jsonl \
        --run prompt:results/v2_prompt/submission.jsonl \
        --run memory:results/v3_memory/submission.jsonl \
        [--perf original:results/v1_original/performance_report.json ...]

输出:
    OUTPUT_DIR/compare.json        汇总指标（含逐类与混淆矩阵）
    OUTPUT_DIR/emotion_errors.csv  逐样本情绪错误清单（id / 真值 / 各版预测与对错）

口径（与评审细则对齐）:
    - 情感 Acc：emotion_label 逐点判对率；空串/非法标签一律判错。
    - 合法标签率：emotion_label 落在 16 类枚举内的比例。
    - 逐类 P/R/F1/support + macro-F1；support=0 的类 F1 记为 null，不参与 macro-F1 平均。
    - 回复质量：BLEU-4 / ROUGE-L / BERTScore*（本机为字符 2-gram F1 代理）。
    - 画像：三维「预测集合 == 标准集合」准确率，同时报告「非空目标准确率」。
    - 错例迁移：以 --baseline 指定版本为基准，统计「错变对 / 对变错 / 一直对 / 一直错」。
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from eval_metrics import (
    EMOTIONS,
    PROFILE_DIMS,
    read_jsonl,
    index_by_id,
    bleu_sentence,
    rouge_l,
    char_bigram_f1,
    real_bertscore_f1,
    set_equal,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="多版本同集对照评测")
    p.add_argument("groundtruth", type=Path, help="标准答案 eval_groundtruth.jsonl")
    p.add_argument("output_dir", type=Path, help="输出目录")
    p.add_argument("--run", nargs=1, action="append", metavar="NAME:SUBMISSION", required=True,
                   help="版本名:submission.jsonl 路径，可重复")
    p.add_argument("--perf", nargs=1, action="append", metavar="NAME:PERF", default=[],
                   help="版本名:performance_report.json 路径，可重复")
    p.add_argument("--baseline", default=None, help="错例迁移的基准版本名（默认取第一个 --run）")
    return p.parse_args()


def split_pair(arg: str) -> tuple[str, str]:
    name, _, path = arg.partition(":")
    if not name or not path:
        raise ValueError(f"--run/--perf 需要 NAME:PATH 格式: {arg}")
    return name, path


def per_class_metrics(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    classes = sorted(EMOTIONS)
    tp = Counter()
    fp = Counter()
    fn = Counter()
    support = Counter()
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for t, pr in zip(y_true, y_pred):
        support[t] += 1
        if pr not in EMOTIONS:
            pr = "<invalid>"
        confusion[t][pr] += 1
        if t == pr:
            tp[t] += 1
        else:
            fp[pr] += 1
            fn[t] += 1
    per_class: dict[str, Any] = {}
    macro_f1_values: list[float] = []
    for c in classes:
        sup = support[c]
        p_ = tp[c] / (tp[c] + fp[c]) if (tp[c] + fp[c]) else None
        r_ = tp[c] / (tp[c] + fn[c]) if (tp[c] + fn[c]) else None
        f1 = (2 * p_ * r_ / (p_ + r_)) if (p_ is not None and r_ is not None and (p_ + r_) > 0) else None
        per_class[c] = {"precision": p_, "recall": r_, "f1": f1, "support": sup}
        if f1 is not None:
            macro_f1_values.append(f1)
    macro_f1 = statistics.fmean(macro_f1_values) if macro_f1_values else None
    return {
        "per_class": per_class,
        "macro_f1": macro_f1,
        "confusion": {k: dict(v) for k, v in sorted(confusion.items())},
    }


def compute_run_metrics(preds: list[dict[str, Any]], gts: list[dict[str, Any]],
                        performance: dict[str, Any] | None) -> dict[str, Any]:
    refs = [g.get("response_text", "") for g in gts]
    cands = [p.get("response_text", "") or "" for p in preds]
    bleu = [bleu_sentence(c, [r]) for c, r in zip(cands, refs)]
    rouge = [rouge_l(c, r)["f1"] for c, r in zip(cands, refs)]
    try:
        bert = real_bertscore_f1(cands, refs)
        bert_is_proxy = False
    except RuntimeError:
        bert = [char_bigram_f1(c, r)["f1"] for c, r in zip(cands, refs)]
        bert_is_proxy = True

    y_true = [g.get("emotion_label", "") for g in gts]
    y_pred = [p.get("emotion_label", "") or "" for p in preds]
    acc = sum(1 for t, pr in zip(y_true, y_pred) if t == pr) / len(y_true)
    valid_rate = sum(1 for pr in y_pred if pr in EMOTIONS) / len(y_pred)

    profile_acc = {d: [] for d in PROFILE_DIMS}
    profile_ne_correct = {d: 0 for d in PROFILE_DIMS}
    profile_ne_total = {d: 0 for d in PROFILE_DIMS}
    for p, g in zip(preds, gts):
        pp = p.get("user_profile") or {}
        gp = g.get("user_profile") or {}
        for d in PROFILE_DIMS:
            ok = set_equal(pp.get(d), gp.get(d))
            profile_acc[d].append(ok)
            if isinstance(gp.get(d), list) and gp[d]:
                profile_ne_total[d] += 1
                profile_ne_correct[d] += int(ok)
    profile = {
        d: sum(v) / len(v) if v else 0.0 for d, v in profile_acc.items()
    }
    profile_nonempty = {
        d: (profile_ne_correct[d] / profile_ne_total[d] if profile_ne_total[d] else None)
        for d in PROFILE_DIMS
    }
    mem_acc = sum(1 for p, g in zip(preds, gts) if set_equal(p.get("memory_refs"), g.get("memory_refs"))) / len(preds)

    return {
        "samples": len(preds),
        "emotion_acc": round(acc, 6),
        "valid_label_rate": round(valid_rate, 6),
        "emotion": per_class_metrics(y_true, y_pred),
        "reply_quality": {
            "bleu4_mean": round(statistics.fmean(bleu), 6) if bleu else 0.0,
            "rouge_l_f1_mean": round(statistics.fmean(rouge), 6) if rouge else 0.0,
            "bertscore_f1_mean": round(statistics.fmean(bert), 6) if bert else 0.0,
            "bertscore_is_proxy": bert_is_proxy,
        },
        "user_profile": {
            "accuracy_by_dim": {d: round(profile[d], 6) for d in PROFILE_DIMS},
            "accuracy_nonempty_target_by_dim": {d: (round(v, 6) if v is not None else None) for d, v in profile_nonempty.items()},
            "accuracy_avg": round(statistics.fmean([profile[d] for d in PROFILE_DIMS]), 6),
        },
        "memory_refs_acc": round(mem_acc, 6),
        "average_latency_ms": performance.get("average_latency_ms") if performance else None,
        "parse_failure_count": performance.get("parse_failure_count") if performance else None,
    }


def main() -> None:
    args = parse_args()
    gts = read_jsonl(args.groundtruth.resolve())
    gt_by_id = index_by_id(gts, "target")

    runs: list[tuple[str, Path]] = [(n, Path(pth)) for n, pth in (split_pair(a[0]) for a in args.run)]
    perfs = {n: json.loads(Path(pth).read_text(encoding="utf-8")) for n, pth in (split_pair(a[0]) for a in args.perf)}

    results: dict[str, Any] = {}
    per_run_preds: dict[str, dict[str, dict[str, Any]]] = {}
    for name, path in runs:
        preds = read_jsonl(path.resolve())
        sub_by_id = index_by_id(preds, None)
        missing = set(gt_by_id) - set(sub_by_id)
        extra = set(sub_by_id) - set(gt_by_id)
        ids = sorted(gt_by_id)
        aligned_preds = [sub_by_id[i] for i in ids if i in sub_by_id]
        aligned_gts = [gt_by_id[i] for i in ids if i in sub_by_id]
        results[name] = compute_run_metrics(aligned_preds, aligned_gts, perfs.get(name))
        results[name]["id_alignment"] = {"missing": sorted(missing), "extra": sorted(extra)}
        per_run_preds[name] = {i: sub_by_id[i] for i in ids if i in sub_by_id}

    # 错例迁移（以 baseline 为基准）
    baseline = args.baseline or runs[0][0]
    if baseline in per_run_preds:
        base_preds = per_run_preds[baseline]
        migration: dict[str, Any] = {}
        for name in per_run_preds:
            if name == baseline:
                continue
            base_correct = {i: (p.get("emotion_label") == gt_by_id[i].get("emotion_label")) for i, p in base_preds.items()}
            this_correct = {i: (p.get("emotion_label") == gt_by_id[i].get("emotion_label")) for i, p in per_run_preds[name].items()}
            common = set(base_correct) & set(this_correct)
            stats = Counter()
            for i in common:
                stats[(base_correct[i], this_correct[i])] += 1
            migration[name] = {
                "baseline": baseline,
                "wrong_to_correct": stats[(False, True)],
                "correct_to_wrong": stats[(True, False)],
                "both_correct": stats[(True, True)],
                "both_wrong": stats[(False, False)],
                "net_change": stats[(False, True)] - stats[(True, False)],
            }
        results["_migration"] = migration

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "compare.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # emotion_errors.csv
    ids = sorted(gt_by_id)
    with (args.output_dir / "emotion_errors.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        header = ["id", "true_label"]
        for name, _ in runs:
            header += [f"{name}_pred", f"{name}_correct"]
        writer.writerow(header)
        for i in ids:
            row = [i, gt_by_id[i].get("emotion_label", "")]
            for name, _ in runs:
                pr = per_run_preds[name].get(i, {})
                pred = pr.get("emotion_label", "") or ""
                row += [pred, 1 if pred == gt_by_id[i].get("emotion_label") else 0]
            writer.writerow(row)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"PASS: {args.output_dir / 'compare.json'}")
    print(f"PASS: {args.output_dir / 'emotion_errors.csv'}")


if __name__ == "__main__":
    main()
