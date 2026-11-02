#!/usr/bin/env python3
"""独立复核 STYLE_SOFT_V2 的确定性重放与指标口径。"""
import importlib.util
import json
import sys
from pathlib import Path


BASE = Path("/Users/zhengruolin/Documents/Codex/2026-09-26/j/work/style_soft/20261101_125957_94007b")
V2_DIR = Path("/Users/zhengruolin/Documents/Codex/2026-09-26/j/work/stylev2/round2_candidate_StyleSoftV2_20261102")
GT_PATH = Path("/Users/zhengruolin/Desktop/AI+创智计划：综合情感陪伴对话模型/EmoMate_round2_val_public_eval_20261019/input/eval_groundtruth.jsonl")


def load_jsonl(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def load_gate():
    spec = importlib.util.spec_from_file_location("profile_gate_v2", V2_DIR / "participant/src/profile_gate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    gate = load_gate()
    tests = {r["id"]: r for r in load_jsonl(BASE / "input/eval_test.jsonl")}
    gt = {r["id"]: r["target"] for r in load_jsonl(GT_PATH)}
    b_sub = {r["id"]: r for r in load_jsonl(BASE / "B/submission.jsonl")}
    legacy_sub = {r["id"]: r for r in load_jsonl(BASE / "STYLE_SOFT/submission.jsonl")}
    retrieval = {r["id"]: r for r in load_jsonl(next(BASE.glob("B/emomate_diagnostics/*/retrieval.jsonl")))}

    def current_user_text(sample):
        target = sample.get("target_user_turn_id")
        for turn in reversed(sample.get("history", [])):
            if turn.get("turn_id") == target and turn.get("role") == "user":
                return turn.get("content")
        return None

    ids = list(b_sub)
    v2_out = {}
    legacy_mismatch = 0
    personality_changed = interests_changed = 0
    trace_rows = []

    for i in ids:
        sample = tests[i]
        target_turn = sample.get("target_user_turn_id")
        text = current_user_text(sample)
        evidence = (retrieval.get(i, {}).get("profile_evidence") or {})
        candidate = b_sub[i].get("user_profile") or {}

        legacy_style, _ = gate.apply_profile_gate(
            i, candidate, evidence, mode="style_soft",
            target_user_turn_id=target_turn, current_user_text=text,
        )
        v2_profile, trace = gate.apply_profile_gate(
            i, candidate, evidence, mode="style_soft_v2",
            target_user_turn_id=target_turn, current_user_text=text,
        )
        trace_rows.extend(trace)

        if sorted(legacy_style.get("style") or []) != sorted((legacy_sub[i].get("user_profile") or {}).get("style") or []):
            legacy_mismatch += 1

        pred = json.loads(json.dumps(b_sub[i], ensure_ascii=False))
        pred["user_profile"]["style"] = v2_profile.get("style") or []
        if pred["user_profile"].get("personality_traits") != candidate.get("personality_traits"):
            personality_changed += 1
        if pred["user_profile"].get("interests") != candidate.get("interests"):
            interests_changed += 1
        v2_out[i] = pred

    # 指标口径
    overall = ne_ok = ne_total = empty_fp = empty_total = 0
    for i in ids:
        true_style = set((gt[i].get("user_profile") or {}).get("style") or [])
        pred_style = set((v2_out[i].get("user_profile") or {}).get("style") or [])
        if true_style == pred_style:
            overall += 1
        if true_style:
            ne_total += 1
            ne_ok += int(true_style == pred_style)
        else:
            empty_total += 1
            empty_fp += int(len(pred_style) > 0)

    result = {
        "samples": len(ids),
        "legacy_replay_mismatch": legacy_mismatch,
        "personality_changed_from_b": personality_changed,
        "interests_changed_from_b": interests_changed,
        "style_overall_exact": {"correct": overall, "total": len(ids), "rate": overall / len(ids)},
        "style_nonempty_exact": {"correct": ne_ok, "total": ne_total, "rate": ne_ok / ne_total},
        "style_empty_fp": {"count": empty_fp, "total": empty_total, "rate": empty_fp / empty_total},
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # 写回放产物
    out_dir = Path("/Users/zhengruolin/Documents/Codex/2026-09-26/j/work/stylev2/replay")
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "submission.jsonl").open("w", encoding="utf-8") as f:
        for i in ids:
            f.write(json.dumps(v2_out[i], ensure_ascii=False, separators=(",", ":")) + "\n")
    with (out_dir / "profile_trace.jsonl").open("w", encoding="utf-8") as f:
        for t in trace_rows:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print("WROTE", out_dir)


if __name__ == "__main__":
    main()
