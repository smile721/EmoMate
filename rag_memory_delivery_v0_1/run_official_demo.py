"""按官方测试输入运行可提交格式的本地基线。

用法：
python3 run_official_demo.py /path/to/test_inference_data.jsonl ./official_result
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.official_adapter import predict_record, validate_submission_record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_jsonl", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.input_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    predictions = [predict_record(row) for row in rows]
    errors = [error for prediction in predictions for error in validate_submission_record(prediction)]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "submission.jsonl").write_text("\n".join(json.dumps(p, ensure_ascii=False) for p in predictions) + "\n", encoding="utf-8")
    report = {"rows": len(predictions), "schema_errors": errors, "status": "PASS" if not errors else "FAIL"}
    (args.output_dir / "performance_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
