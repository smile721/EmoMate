#!/usr/bin/env python3
"""三版对比：对多份 submission 计算同一口径指标，输出对比表（markdown + json）。

用法:
    python version_comparison.py GROUNDTRUTH_JSONL OUTPUT_DIR \
        --version v1_original results/v1/submission.jsonl \
        --version v2_prompt   results/v2/submission.jsonl \
        --version v3_memory   results/v3/submission.jsonl \
        --performance v1_original results/v1/performance_report.json \
        --performance v2_prompt   results/v2/performance_report.json \
        --performance v3_memory   results/v3/performance_report.json

输出:
    OUTPUT_DIR/version_comparison.json
    OUTPUT_DIR/version_comparison.md
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

from eval_metrics import (
    read_jsonl,
    index_by_id,
    bleu_sentence,
    rouge_l,
    char_bigram_f1,
    real_bertscore_f1,
    set_equal,
    compute_profile,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="多版本自动评测对比")
    parser.add_argument("groundtruth", type=Path, help="标准答案 eval_groundtruth.jsonl")
    parser.add_argument("output_dir", type=Path, help="输出目录")
    parser.add_argument("--version", nargs=2, action="append", metavar=("NAME", "SUBMISSION"),
                        required=True, help="版本名 + submission.jsonl 路径，可重复")
    parser.add_argument("--performance", nargs=2, action="append", metavar=("NAME", "PERF"),
                        default=[], help="版本名 + performance_report.json 路径，可重复")
    return parser.parse_args()


def compute_summary(preds: list[dict[str, Any]], gts: list[dict[str, Any]],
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
    emotion_correct = sum(1 for p, g in zip(preds, gts) if p.get("emotion_label") == g.get("emotion_label"))
    profile = compute_profile(preds, gts)
    mem_acc = sum(1 for p, g in zip(preds, gts) if set_equal(p.get("memory_refs"), g.get("memory_refs"))) / len(preds)
    latency = performance.get("average_latency_ms") if performance else None
    parse_fail = performance.get("parse_failure_count") if performance else None
    return {
        "emotion_acc": round(emotion_correct / len(preds), 6),
        "bleu4_mean": round(statistics.fmean(bleu), 6) if bleu else 0.0,
        "rouge_l_f1_mean": round(statistics.fmean(rouge), 6) if rouge else 0.0,
        "bertscore_f1_mean": round(statistics.fmean(bert), 6) if bert else 0.0,
        "bertscore_is_proxy": bert_is_proxy,
        "profile_avg": round(profile["accuracy_avg"], 6),
        "profile_nonempty": {k: (round(v, 6) if v is not None else None) for k, v in profile["accuracy_nonempty_target_by_dim"].items()},
        "memory_refs_acc": round(mem_acc, 6),
        "parse_failure_count": parse_fail,
        "average_latency_ms": latency,
    }


def main() -> None:
    args = parse_args()
    gts = read_jsonl(args.groundtruth.resolve())
    gt_by_id = index_by_id(gts, "target")
    perf_map = {name: json.loads(Path(path).read_text(encoding="utf-8"))
                for name, path in args.performance}

    results: dict[str, dict[str, Any]] = {}
    for name, submission_path in args.version:
        preds = read_jsonl(Path(submission_path).resolve())
        sub_by_id = index_by_id(preds, None)
        if set(sub_by_id) != set(gt_by_id):
            raise ValueError(f"版本 {name} 的 id 与标准答案不一致")
        ids = sorted(gt_by_id)
        results[name] = compute_summary(
            [sub_by_id[i] for i in ids],
            [gt_by_id[i] for i in ids],
            perf_map.get(name),
        )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "version_comparison.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    header = ["版本", "情感Acc", "BLEU-4", "ROUGE-L", "BERTScore*", "画像平均", "画像非空(平均)", "memory_refs", "解析失败", "延迟ms"]
    rows = []
    for name, r in results.items():
        ne = r["profile_nonempty"]
        ne_vals = [v for v in ne.values() if v is not None]
        ne_avg = round(statistics.fmean(ne_vals), 4) if ne_vals else None
        rows.append([
            name,
            f"{r['emotion_acc']*100:.1f}%",
            f"{r['bleu4_mean']*100:.1f}%",
            f"{r['rouge_l_f1_mean']*100:.1f}%",
            f"{r['bertscore_f1_mean']*100:.1f}%",
            f"{r['profile_avg']*100:.1f}%",
            (f"{ne_avg*100:.1f}%" if ne_avg is not None else "—"),
            f"{r['memory_refs_acc']*100:.1f}%",
            str(r["parse_failure_count"] if r["parse_failure_count"] is not None else "—"),
            (f"{r['average_latency_ms']:.1f}" if r["average_latency_ms"] is not None else "—"),
        ])
    md_lines = ["# 三版对比 v1", "",
                "| " + " | ".join(header) + " |",
                "|" + "|".join(["---"] * len(header)) + "|"]
    for row in rows:
        md_lines.append("| " + " | ".join(row) + " |")
    md_lines += ["", "> `*` BERTScore 为字符 2-gram F1 代理（本机无 bert-score），正式评分需核对口径。"]
    (args.output_dir / "version_comparison.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
