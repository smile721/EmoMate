# EmoMate 正式比赛情绪分类候选

本目录只保留需要交给测试/推理岗接入正式比赛工程的运行文件，不包含训练集、
测试结果、评测脚本、SQLite、Demo、旧 RAG 文件或缓存。

## 文件

- `src/emotion_classifier.py`：16 类独立情绪分类器及开关。
- `src/__init__.py`：公共导入入口。
- `models/emotion_centroid_v1.npz`：使用官方 18,657 个训练点生成的参数文件。
- `requirements.txt`：新增运行依赖；PyTorch 环境通常已经包含 NumPy。

模型文件约 5.9MB，只包含数值数组；推理时不重新训练、不联网、不连接数据库。

## 正式入口接入

将本目录的 `src/` 和 `models/` 放入最终 `participant/`，在大模型 JSON 解析完成后、
写入 `submission.jsonl` 前执行：

```python
from src.emotion_classifier import classify_emotion

candidate = classify_emotion(
    sample["history"],
    sample.get("target_user_turn_id"),
    mode=config.get("emotion_classifier", "centroid_balanced"),
)
if candidate is not None:
    prediction["emotion_label"] = candidate
```

分类器只覆盖 `emotion_label`，不得修改 `response_text`、`user_profile` 和
`memory_refs`。分类耗时需要计入端到端时间。

## 开关

- `centroid_balanced`：本周默认候选，适合类别均衡评测集。
- `centroid`：自然分布候选。
- `off`：不覆盖原模型标签，用于完整回滚。

## 已验证指标

| 数据 | 模式 | Accuracy | Macro-F1 |
|---|---|---:|---:|
| 官方公开验证集 2,354 条 | `centroid_balanced` | 57.14% | 50.04% |
| 未参与训练的均衡验证子集 128 条 | `centroid_balanced` | 53.91%（69/128） | 51.86% |
| 官方公开验证集 2,354 条 | `centroid` | 58.62% | 50.55% |

团队上一候选在同一 128 条集合上为 18.75%（24/128）。上述是分类模块独立结果，
最终成绩以全队代码合并后的周测为准。

## 测试岗检查项

1. 最终镜像同时包含 `emotion_classifier.py`、模型文件和 NumPy。
2. 配置实际使用预期模式，且 `off` 可以恢复旧输出。
3. 覆盖发生在 JSON 解析后，之后没有代码再次覆盖 `emotion_label`。
4. 测试输入不会读取 groundtruth；分类器只使用目标用户发言。
5. `start.sh TEST_FILE RESULT_DIR` 的两参数形式保持不变。
