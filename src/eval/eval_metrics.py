#!/usr/bin/env python3
"""对模型 submission 计算自动评测指标（对齐评审细则口径）。

用法:
    python eval_metrics.py SUBMISSION_JSONL GROUNDTRUTH_JSONL OUTPUT_JSON
                       [--performance PERFORMANCE_JSON]

指标口径（与评审细则 70 分自动评测对齐）:
    - 情感识别 Acc（25 分）：emotion_label 逐点判对率；
    - 回复质量（20 分）：BLEU-4 / ROUGE-L / BERTScore 综合；
    - 用户画像（15 分）：personality_traits / interests / style 三维集合一致准确率取平均；
    - 推理性能（10 分）：平均端到端延迟（来自 performance_report.json，只统计前 100 条）。

说明:
    - 中文文本按「字符 n-gram」计算 BLEU / ROUGE-L；
    - BERTScore 若安装了 `bert-score` 则用真实实现，否则回退到「字符 2-gram F1 代理」，
      并在结果中标注 `bertscore_is_proxy=true`。
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


EMOTIONS = {
    "joy", "gratitude", "relaxed", "care", "pride", "neutral", "surprise",
    "mixed", "sadness", "loneliness", "anxiety", "anger", "fear", "disgust",
    "shame", "helplessness",
}
PROFILE_DIMS = ("personality_traits", "interests", "style")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="自动评测指标计算")
    parser.add_argument("submission", type=Path, help="模型输出 submission.jsonl")
    parser.add_argument("groundtruth", type=Path, help="标准答案 eval_groundtruth.jsonl")
    parser.add_argument("output", type=Path, help="结果 JSON 输出路径")
    parser.add_argument("--performance", type=Path, default=None, help="performance_report.json（可选）")
    return parser.parse_args()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{number}: JSON 解析失败: {exc.msg}") from exc
            rows.append(row)
    return rows


def index_by_id(rows: list[dict[str, Any]], key: str | None) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        sample_id = row.get("id")
        if sample_id in result:
            raise ValueError(f"重复 id: {sample_id}")
        result[sample_id] = row if key is None else row.get(key, {})
    return result


def char_ngrams(text: str, n: int) -> list[str]:
    text = re.sub(r"\s+", "", text)
    if not text:
        return []
    if len(text) < n:
        return [text]
    return [text[i : i + n] for i in range(len(text) - n + 1)]


def bleu_sentence(candidate: str, references: list[str], max_n: int = 4) -> float:
    """平滑句级 BLEU（add-1 平滑），单参考实现。"""
    ref_grams: list[Counter[str]] = []
    for ref in references:
        counter: Counter[str] = Counter()
        for n in range(1, max_n + 1):
            for gram in char_ngrams(ref, n):
                counter[f"{n}:{gram}"] += 1
        ref_grams.append(counter)

    cand_grams: Counter[str] = Counter()
    for n in range(1, max_n + 1):
        for gram in char_ngrams(candidate, n):
            cand_grams[f"{n}:{gram}"] += 1

    cand_len = len(re.sub(r"\s+", "", candidate))
    ref_len = min(
        (len(re.sub(r"\s+", "", ref)) for ref in references),
        key=lambda length: abs(length - cand_len),
    )
    bp = 1.0 if cand_len > ref_len else math.exp(1 - ref_len / cand_len) if cand_len else 0.0

    precisions: list[float] = []
    for n in range(1, max_n + 1):
        num = sum(min(count, max((rg.get(gram, 0) for rg in ref_grams), default=0)) for gram, count in cand_grams.items() if gram.startswith(f"{n}:"))
        denom = sum(count for gram, count in cand_grams.items() if gram.startswith(f"{n}:"))
        # add-1 平滑
        num += 1
        denom += 1
        precisions.append(num / denom if denom else 0.0)

    if any(p == 0 for p in precisions):
        return 0.0
    return bp * math.exp(sum(math.log(p) for p in precisions) / max_n)


def lcs_length(a: str, b: str) -> int:
    a = re.sub(r"\s+", "", a)
    b = re.sub(r"\s+", "", b)
    prev = [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                cur[j] = prev[j - 1] + 1
            else:
                cur[j] = max(prev[j], cur[j - 1])
        prev = cur
    return prev[-1]


def rouge_l(candidate: str, reference: str) -> dict[str, float]:
    cand_len = len(re.sub(r"\s+", "", candidate))
    ref_len = len(re.sub(r"\s+", "", reference))
    if not cand_len or not ref_len:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    lcs = lcs_length(candidate, reference)
    precision = lcs / cand_len
    recall = lcs / ref_len
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def char_bigram_f1(candidate: str, reference: str) -> dict[str, float]:
    cand = Counter(char_ngrams(candidate, 2))
    ref = Counter(char_ngrams(reference, 2))
    if not cand or not ref:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    overlap = sum((cand & ref).values())
    precision = overlap / sum(cand.values())
    recall = overlap / sum(ref.values())
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def real_bertscore_f1(candidates: list[str], references: list[str]) -> list[float]:
    try:
        from bert_score import score
    except ImportError:
        raise RuntimeError("未安装 bert-score")
    _, _, f1 = score(candidates, references, lang="zh", verbose=False)
    return [float(value) for value in f1.tolist()]


def set_equal(pred: Any, target: Any) -> bool:
    pred_set = set(pred) if isinstance(pred, list) else set()
    target_set = set(target) if isinstance(target, list) else set()
    return pred_set == target_set


def compute_profile(preds: list[dict[str, Any]], gts: list[dict[str, Any]]) -> dict[str, Any]:
    per_dim: dict[str, list[bool]] = {dim: [] for dim in PROFILE_DIMS}
    nonempty_correct: dict[str, int] = {dim: 0 for dim in PROFILE_DIMS}
    nonempty_total: dict[str, int] = {dim: 0 for dim in PROFILE_DIMS}
    for pred, gt in zip(preds, gts):
        profile = pred.get("user_profile") or {}
        gt_profile = gt.get("user_profile") or {}
        for dim in PROFILE_DIMS:
            pred_vals = profile.get(dim)
            gt_vals = gt_profile.get(dim)
            is_correct = set_equal(pred_vals, gt_vals)
            per_dim[dim].append(is_correct)
            if isinstance(gt_vals, list) and gt_vals:
                nonempty_total[dim] += 1
                if is_correct:
                    nonempty_correct[dim] += 1
    acc = {dim: sum(v) / len(v) if v else 0.0 for dim, v in per_dim.items()}
    acc_nonempty = {
        dim: (nonempty_correct[dim] / nonempty_total[dim] if nonempty_total[dim] else None)
        for dim in PROFILE_DIMS
    }
    avg = sum(acc.values()) / len(PROFILE_DIMS)
    return {
        "accuracy_by_dim": acc,
        "accuracy_nonempty_target_by_dim": acc_nonempty,
        "nonempty_target_count_by_dim": nonempty_total,
        "accuracy_avg": avg,
    }


def main() -> None:
    args = parse_args()
    submissions = read_jsonl(args.submission.resolve())
    groundtruths = read_jsonl(args.groundtruth.resolve())

    sub_by_id = index_by_id(submissions, None)
    gt_by_id = index_by_id(groundtruths, "target")

    if set(sub_by_id) != set(gt_by_id):
        only_sub = set(sub_by_id) - set(gt_by_id)
        only_gt = set(gt_by_id) - set(sub_by_id)
        raise ValueError(f"submission 与 groundtruth 的 id 不一致（sub 独有 {len(only_sub)}，gt 独有 {len(only_gt)}）")

    ids = sorted(gt_by_id)
    preds = [sub_by_id[sample_id] for sample_id in ids]
    gts = [gt_by_id[sample_id] for sample_id in ids]

    # 情感 Acc + 混淆
    correct_emotion = 0
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for pred, gt in zip(preds, gts):
        pe = pred.get("emotion_label", "")
        te = gt.get("emotion_label", "")
        if pe == te:
            correct_emotion += 1
        else:
            confusion[te][pe or "<空>"] += 1
    emotion_acc = correct_emotion / len(ids) if ids else 0.0

    # 回复质量
    refs_texts = [gt.get("response_text", "") for gt in gts]
    cand_texts = [pred.get("response_text", "") or "" for pred in preds]
    bleu = [bleu_sentence(c, [r]) for c, r in zip(cand_texts, refs_texts)]
    rouge = [rouge_l(c, r)["f1"] for c, r in zip(cand_texts, refs_texts)]

    bertscore_is_proxy = False
    try:
        bertscore = real_bertscore_f1(cand_texts, refs_texts)
    except RuntimeError:
        bertscore = [char_bigram_f1(c, r)["f1"] for c, r in zip(cand_texts, refs_texts)]
        bertscore_is_proxy = True

    # 画像
    profile = compute_profile(preds, gts)

    # memory_refs
    mem_correct = sum(1 for p, g in zip(preds, gts) if set_equal(p.get("memory_refs"), g.get("memory_refs")))
    mem_acc = mem_correct / len(ids) if ids else 0.0

    # 延迟
    latency: dict[str, Any] = {}
    if args.performance and args.performance.is_file():
        perf = json.loads(args.performance.read_text(encoding="utf-8"))
        latency = {
            "average_latency_ms": perf.get("average_latency_ms"),
            "median_latency_ms": perf.get("median_latency_ms"),
            "p95_latency_ms": perf.get("p95_latency_ms"),
        }

    result = {
        "samples": len(ids),
        "emotion_acc": round(emotion_acc, 6),
        "confusion": {k: dict(v) for k, v in sorted(confusion.items())},
        "reply_quality": {
            "bleu4_mean": round(statistics.fmean(bleu), 6) if bleu else 0.0,
            "rouge_l_f1_mean": round(statistics.fmean(rouge), 6) if rouge else 0.0,
            "bertscore_f1_mean": round(statistics.fmean(bertscore), 6) if bertscore else 0.0,
            "bertscore_is_proxy": bertscore_is_proxy,
        },
        "user_profile": {
            "accuracy_by_dim": {k: round(v, 6) for k, v in profile["accuracy_by_dim"].items()},
            "accuracy_nonempty_target_by_dim": {
                k: (round(v, 6) if v is not None else None)
                for k, v in profile["accuracy_nonempty_target_by_dim"].items()
            },
            "nonempty_target_count_by_dim": profile["nonempty_target_count_by_dim"],
            "accuracy_avg": round(profile["accuracy_avg"], 6),
        },
        "memory_refs_acc": round(mem_acc, 6),
        "latency": latency,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
