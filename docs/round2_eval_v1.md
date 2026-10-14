# 第三周第二轮评测结果（103 条回归集 · 同集对照）

- 维护人：郑若林（评测岗）
- 日期：2026-10-13
- 脚本：`src/eval/round2_regression.py`；结果：`results/round2/compare.json`、`errors.csv`

## 一、关键前提：103 条全部来自官方 val，可还原标注

103 条 ID（`test_XXXXXX_tN`）与官方 `val_public.jsonl` 的（会话号, 目标轮）**100% 命中**，
且还原出的标签分布与闫立霖 `metrics_week3_local.json` 的 per-class support **完全一致**
（anxiety 33、relaxed 19、neutral 11…）。因此：

- 标准答案可从 val 还原，**无训练重合**（正式模型用 train 训练），可作为独立评测；
- 不再卡在「等 regression_103.jsonl 标注」这一环。

## 二、情绪：四种覆盖策略（103 条）

| 版本 | 判对 | Accuracy | Macro-F1 |
|---|---|---|---|
| 不覆盖（模型原始标签，从 raw_predictions 恢复） | 53/103 | 51.46% | 0.519 |
| 全覆盖（centroid 覆盖后，即本轮 submission） | 54/103 | 52.43% | 0.542 |
| 阈值覆盖 | — | 阻塞 | 阻塞 |
| 转换白名单（仅保留净收益为正的转移） | 73/103 | 70.87%* | 0.679* |

> 阈值覆盖：缺分类器逐样本置信度，需闫立霖补 classifier confidence 后才能算。
> `*` 白名单规则在**同一 103 条**上按净收益挑选，属「dev-on-test」上界，不可当正式成绩；
> 只能说明「选择性覆盖有潜力」，正式落地需在 dev 上设计白名单、到 val 上验证。

**71 次覆盖的净收益：错变对 26、对变错 25，净 +1 —— 全覆盖基本中性。**

净收益为负的覆盖对（主要伤分来源）：

| 覆盖对 | 条数 | 净 |
|---|---|---|
| relaxed→gratitude | 5 | −4 |
| anxiety→gratitude | 4 | −2 |
| relaxed→neutral | 3 | −2 |
| relaxed→anxiety | 2 | −2 |

净收益为正的覆盖对（主要收益来源）：

| 覆盖对 | 条数 | 净 |
|---|---|---|
| sadness→helplessness | 4 | +4 |
| anxiety→neutral | 6 | +3 |
| care→anxiety | 2 | +2 |
| care→gratitude | 2 | +2 |
| mixed→anxiety | 2 | +2 |

## 三、画像：三个口径（空目标误报 / 非空召回 / 精确集合匹配）

| 维度 | 空目标误报率 | 非空目标精确匹配 | 非空目标元素召回 | 无证据预测率 |
|---|---|---|---|---|
| personality_traits | 36/41 = **87.8%** | 4/62 = 6.5% | 37.1% | 94.6% |
| interests | 19/50 = 38.0% | 24/53 = 45.3% | 46.9% | 8.0% |
| style | 19/23 = **82.6%** | 2/80 = 2.5% | 9.4% | 88.2% |

结论：`personality_traits`、`style` 两个维度**在目标为空时也大量输出**（误报 88%/83%），
且非空目标精确匹配只有 6.5%/2.5%——既多报又报不准。`interests` 相对健康（空目标误报 38%、非空精确 45%）。
建议丁琳月对性格/风格加证据门控（有证据才输出），**先做证据门控单改**再谈其他；评估时三个口径一起看，
不能只看删了多少无证据标签（会把真阳性一起删掉）。

## 四、结论与建议

1. **分类器全覆盖不值得保留**：净 +1，基本中性；且 `relaxed→gratitude / anxiety→gratitude / relaxed→*` 明显伤分。
2. **改为选择性覆盖**：优先「不覆盖 relaxed→*、anxiety→gratitude」，保留「sadness→helplessness、anxiety→neutral、care→*」。
   因置信度未随包提供，阈值方案待闫立霖补 `classifier_confidence` 后再做。
3. **画像证据门控优先级最高**：性格/风格无证据输出 88~95%，是当前最大的确定性失分点。
4. **回复**：本轮未做人工盲评（缺同 ID 的有/无记忆配对输出），待闫立霖给出配对输出后补。

## 五、待补文件（阻塞项）

- 实际运行源码：`run_inference.py`、`structured_retry.py`、`src/emotion_classifier.py`、`prompts/system_v3.txt`
- 正式（全量 train）centroid 权重：`models/emotion_centroid_v1.npz`
- 分类器逐样本置信度（用于置信阈值方案）
- 同 ID 的「有记忆 / 无记忆」配对输出（用于回复盲评）
