"""比赛平台 Docker 自动运行入口。

容器启动后无需人工操作：从 INPUT_DIR 读取测试 JSONL，生成 OUTPUT_DIR/submission.jsonl。
平台若使用不同挂载目录，可通过环境变量 INPUT_DIR、OUTPUT_DIR 覆盖默认值。
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from src.official_adapter import predict_record, validate_submission_record


def find_input(input_dir: Path) -> Path:
    configured = os.environ.get("INPUT_FILE")
    if configured:
        return Path(configured)
    preferred = input_dir / "test_inference_data.jsonl"
    if preferred.exists():
        return preferred
    candidates = sorted(input_dir.glob("*.jsonl"))
    if not candidates:
        raise FileNotFoundError(f"no JSONL test file found in {input_dir}")
    return candidates[0]


def main() -> None:
    input_dir = Path(os.environ.get("INPUT_DIR", "/input"))
    output_dir = Path(os.environ.get("OUTPUT_DIR", "/output"))
    input_file = find_input(input_dir)
    rows = [
        json.loads(line)
        for line in input_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    predictions = [predict_record(row) for row in rows]
    errors = [error for item in predictions for error in validate_submission_record(item)]
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "submission.jsonl").write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in predictions) + "\n",
        encoding="utf-8",
    )
    report = {"input_file": str(input_file), "rows": len(predictions), "schema_errors": errors,
              "status": "PASS" if not errors else "FAIL"}
    (output_dir / "performance_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False))
    if errors:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
