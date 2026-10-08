# 评测脚本说明（评测岗）

本目录是评测岗（郑若林）的代码交付物，用于把固定评测集转成推理格式、跑出基线
submission，并计算与评审细则 70 分自动评测对齐的指标。

## 文件

| 文件 | 作用 |
|---|---|
| `prepare_eval.py` | 固定评测集（训练集字段结构）→ 推理测试格式 `eval_test.jsonl` + 标准答案 `eval_groundtruth.jsonl` |
| `baseline_rule.py` | 规则基线（关键词情感分类 + 模板回复），产出 `submission.jsonl`，用于验证管线并给出地板分 |
| `eval_metrics.py` | 计算情感 Acc / BLEU-4 / ROUGE-L / BERTScore / 画像准确率 / memory_refs / 延迟 |
| `version_comparison.py` | 多版本（原始 / Prompt / +记忆）一键对比，输出 `version_comparison.json` + `.md` |
| `compare_runs.py` | 多版本按 ID 同集对照，输出逐类 P/R/F1、混淆矩阵、合法标签率、错例迁移（`compare.json` + `emotion_errors.csv`） |
| `make_splits.py` | 按 conversation_id 生成固定 dev/review 会话划分，写 `data/splits/*.txt` |

## 快速开始

```bash
# 1) 固定评测集 -> 推理格式 + 标准答案
python3 src/eval/prepare_eval.py \
  docs/eval/sample_set/eval_set_v1.jsonl \
  results/v0.1/

# 2) 规则基线（或替换为正式模型的 run_inference.py 输出）
python3 src/eval/baseline_rule.py \
  results/v0.1/eval_test.jsonl \
  results/v0.1/submission_baseline_rule.jsonl

# 3) 计算指标
python3 src/eval/eval_metrics.py \
  results/v0.1/submission_baseline_rule.jsonl \
  results/v0.1/eval_groundtruth.jsonl \
  results/v0.1/metrics_baseline_rule.json

# 4) 三版对比（原始 / Prompt / +记忆）
python3 src/eval/version_comparison.py \
  results/v0.1/eval_groundtruth.jsonl results/compare/ \
  --version v1_original results/v1/submission.jsonl \
  --version v2_prompt   results/v2/submission.jsonl \
  --version v3_memory   results/v3/submission.jsonl

# 5) 第三周：多版本同集对照（逐类指标 + 错例迁移）
python3 src/eval/compare_runs.py results/v0.1/eval_groundtruth.jsonl results/week3/ \
  --run original:results/jsonfix2/original/submission.jsonl \
  --run prompt:results/jsonfix2/prompt/submission.jsonl \
  --run memory:results/jsonfix2/memory/submission.jsonl \
  --baseline original

# 6) 生成固定 dev/review 会话划分
python3 src/eval/make_splits.py 训练-验证-数据集/train/train_public.jsonl .
```

正式模型接入时，把第 2 步换成组委会 `participant/run_inference.py`（或统一入口
`start.sh`）对 `eval_test.jsonl` 的推理结果，再跑第 3 步即可得到同一口径的指标。

## 指标口径（与评审细则对齐）

- 情感识别 Acc（25 分）：`emotion_label` 逐点判对率；空串按判错处理。
- 回复质量（20 分）：BLEU-4 / ROUGE-L / BERTScore 综合。
  - 中文文本按「字符 n-gram」计算 BLEU / ROUGE-L；
  - BERTScore 在安装 `bert-score` 时用真实实现，否则回退到「字符 2-gram F1 代理」，
    结果字段 `bertscore_is_proxy=true` 明确标注。
- 用户画像（15 分）：三维 `personality_traits` / `interests` / `style` 各自
  「预测集合 == 标准集合」，再取三维平均；同时输出「非空标准答案上的准确率」用于
  识别「全空预测」对整体准确率的虚高。
- 推理性能（10 分）：来自 `performance_report.json` 的平均端到端延迟（前 100 条）。

## 已知口径问题（待与评分细则核对）

1. **memory_refs**：固定评测集的 `target` 含有训练集的 `memory_refs`（形如
   `mem_XXXXXX`），但正式测试集没有公开 memory bank，官方系统提示也要求固定输出
   `[]`。因此 memory_refs 的「集合一致准确率」对不接记忆模块的基线偏低，属预期；
   正式口径建议与记忆岗（丁琳月）对齐。
2. **画像全空虚高**：很多 `target` 的画像数组为空，全空预测会匹配这些点，从而
   抬高整体准确率；务必同时看「非空标准答案上的准确率」。
3. **BERTScore 实现**：正式评分若要求用 `bert-score` 包，需在算力平台安装依赖；
   本地无网络时使用字符 2-gram F1 代理，二者不可直接比较。
