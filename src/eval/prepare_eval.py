#!/usr/bin/env python3
"""把固定评测集（训练集字段结构）转换成推理脚本可读的测试格式，并产出标准答案文件。

用法:
    python prepare_eval.py EVAL_SET_JSONL OUTPUT_DIR

输入:
    EVAL_SET_JSONL  固定评测集，训练集字段结构
                    （conversation_id / turns / prediction_points）。

输出（写到 OUTPUT_DIR）:
    eval_test.jsonl        推理脚本可直接读取的测试文件（id / history）。
    eval_groundtruth.jsonl 与 eval_test.jsonl 一一对应的标准答案（id / target）。

字段约定:
    id 规则与组委会提交 Schema 对齐，形如 test_000002_t5，由
    conversation_id 的后 6 位数字 + 目标用户轮 target_user_turn_id 拼接得到。
    history 只保留到目标用户轮为止（含该轮），即模型需要据此预测下一轮 Assistant 回复。
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="评测集 -> 推理测试格式 + 标准答案")
    parser.add_argument("eval_set", type=Path, help="固定评测集 jsonl（训练集字段结构）")
    parser.add_argument("output_dir", type=Path, help="输出目录")
    return parser.parse_args()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or not isinstance(row.get("conversation_id"), str):
                raise ValueError(f"{path}:{number}: 缺少 conversation_id")
            if not isinstance(row.get("turns"), list) or not isinstance(row.get("prediction_points"), list):
                raise ValueError(f"{path}:{number}: 缺少 turns / prediction_points")
            rows.append(row)
    if not rows:
        raise ValueError(f"评测集为空: {path}")
    return rows


def to_test_id(conversation_id: str, target_user_turn_id: int) -> str:
    match = re.search(r"(\d{6})$", conversation_id)
    if not match:
        raise ValueError(f"conversation_id 末尾需为 6 位数字: {conversation_id}")
    return f"test_{match.group(1)}_t{target_user_turn_id}"


def build_history_until(turns: list[dict[str, Any]], target_user_turn_id: int) -> list[dict[str, Any]]:
    """返回截止到目标用户轮（含该轮）的对话历史。"""
    history: list[dict[str, Any]] = []
    found = False
    for turn in turns:
        if not isinstance(turn, dict):
            raise ValueError("turns 中存在非法元素")
        history.append(turn)
        if turn.get("turn_id") == target_user_turn_id and turn.get("role") == "user":
            found = True
            break
    if not found:
        raise ValueError(f"未找到目标用户轮 user:{target_user_turn_id}")
    return history


def main() -> None:
    args = parse_args()
    rows = read_jsonl(args.eval_set.resolve())
    args.output_dir.mkdir(parents=True, exist_ok=True)

    test_rows: list[dict[str, Any]] = []
    gt_rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for row in rows:
        conversation_id = row["conversation_id"]
        turns = row["turns"]
        for pp in row["prediction_points"]:
            target_user_turn_id = pp["target_user_turn_id"]
            target = pp["target"]
            sample_id = to_test_id(conversation_id, target_user_turn_id)
            if sample_id in seen_ids:
                raise ValueError(f"id 重复: {sample_id}")
            seen_ids.add(sample_id)

            history = build_history_until(turns, target_user_turn_id)
            test_rows.append(
                {
                    "id": sample_id,
                    "conversation_id": conversation_id,
                    "target_user_turn_id": target_user_turn_id,
                    "history": history,
                }
            )
            gt_rows.append({"id": sample_id, "target": target})

    test_path = args.output_dir / "eval_test.jsonl"
    gt_path = args.output_dir / "eval_groundtruth.jsonl"
    test_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in test_rows) + "\n",
        encoding="utf-8",
    )
    gt_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in gt_rows) + "\n",
        encoding="utf-8",
    )

    print(f"评测集: {len(rows)} 对话 / {len(test_rows)} 预测点")
    print(f"PASS: {test_path}")
    print(f"PASS: {gt_path}")


if __name__ == "__main__":
    main()
