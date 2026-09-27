"""在官方验证集上做结构和标签基线评测。

这不是主办方最终评分器，而是用于每周汇报前发现格式错误、情绪标签和
画像标签回归的本地评测。默认只跑前 100 条 prediction point，可用 --limit 调整。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.official_adapter import predict_record, validate_submission_record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("val_jsonl", type=Path)
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    total = valid = emotion_hits = profile_hits = memory_overlap = nonempty = 0
    for line in args.val_jsonl.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        for point in row.get("prediction_points", []):
            if total >= args.limit:
                break
            target_id = point["target_user_turn_id"]
            history = [turn for turn in row["turns"] if turn["turn_id"] <= target_id]
            item = {"id": f"test_{total + 1:06d}_t{target_id}", "conversation_id": row["conversation_id"], "history": history}
            prediction = predict_record(item); target = point["target"]
            valid += not bool(validate_submission_record(prediction))
            emotion_hits += prediction["emotion_label"] == target["emotion_label"]
            profile_hits += prediction["user_profile"] == target["user_profile"]
            memory_overlap += bool(set(prediction["memory_refs"]) & set(target["memory_refs"]))
            nonempty += bool(prediction["response_text"])
            total += 1
        if total >= args.limit:
            break
    result = {"prediction_points": total, "schema_valid_rate": round(valid / total, 4) if total else 0, "emotion_exact_rate": round(emotion_hits / total, 4) if total else 0, "profile_exact_rate": round(profile_hits / total, 4) if total else 0, "memory_overlap_rate": round(memory_overlap / total, 4) if total else 0, "nonempty_response_rate": round(nonempty / total, 4) if total else 0}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
