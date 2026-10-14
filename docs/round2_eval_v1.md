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

## 二、情绪：无分类器 / 全覆盖 / 选择性覆盖（103 条）

| 版本 | 判对 | 准确率 |
|---|---|---|
| 无分类器（模型原始标签，从 raw_predictions 恢复） | 53/103 | 51.46% |
| 全覆盖（centroid 覆盖后，即本轮 submission） | 54/103 | 52.43% |
| 选择性覆盖（仅保留净收益为正的类别转移） | 73/103 | 70.87%* |

> `*` 选择性覆盖的规则是在**同一 103 条**上按净收益挑的，属「dev-on-test」上界，不可当正式成绩；
> 只能说明「选择性覆盖有潜力」，真正落地需要独立集验证。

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

## 三、画像：严重「无证据泛化」

| 维度 | 非空目标精确匹配 | 预测无证据（误报率） |
|---|---|---|
| personality_traits | 4/62 = 6.45% | 141/149 = **94.6%** |
| interests | 24/53 = 45.28% | 4/50 = 8.0% |
| style | 2/80 = 2.50% | 142/161 = **88.2%** |

结论：`personality_traits` 和 `style` 几乎在**没有同维证据**的情况下成批输出，是画像失分主因；
`interests` 相对健康。建议丁琳月对性格/风格加证据门控（有证据才输出），**先做证据门控单改**再谈其他。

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
