# STYLE_SOFT_V2 重放与口径复核

- 维护人：郑若林（评测岗）
- 日期：2026-11-02
- 候选包：`EmoMate_round2_candidate_StyleSoftV2_20261102.zip`
- 复核方式：用上一轮已复核的 B 原始输出 + 官方 2354 条 val 独立重放

## 一、复核结论

| 复核项 | 结论 |
|---|---|
| 重放是否确定性可复现 | ✅ 是（legacy replay mismatch = 0） |
| 是否改动 personality / interests | ✅ 否（各 0 条变化） |
| 指标口径是否成立 | ✅ 是（整体/非空/空目标误报三项定义正确） |
| 声称的 style 指标 | ✅ 完全复现：1153/2354 = 48.98%、27/1136 = 2.38%、92/1218 = 7.55% |
| 声称的 train 规则 precision | ✅ 完全复现：legacy 645/6994 = 9.22%、V2 438/2366 = 18.51% |
| 门控是否读取 ground truth | ✅ 否（只读输入、history、模型候选、记忆证据） |

## 二、重放复现明细

- 输入 SHA256：`6d633165…`；标准答案 SHA256：`d22ea850…`（与历次一致）。
- 用 B 的 2354 条原始输出 + `profile_evidence` + 当前用户文本，调用候选包的
  `apply_profile_gate(mode="style_soft_v2")`：
  - `legacy_style_soft_replay_mismatch_count = 0`
  - `personality_changed_from_b = 0`
  - `interests_changed_from_b = 0`
  - style 整体：1153/2354 = 48.9805%
  - style 非空：27/1136 = 2.3768%
  - style 空目标误报：92/1218 = 7.5534%

## 三、train 规则 precision 复现

在官方 train 18,657 个预测点上独立重算（历史规则 + 当前文本规则，与候选代码一致）：

| 版本 | 保留 | 真阳 | precision |
|---|---|---|---|
| legacy | 6994 | 645 | 9.2219% |
| STYLE_SOFT_V2 | 2366 | 438 | 18.5123% |

被压制标签的旧规则 precision：`high_emotional_expression 7.0039%`、
`low_emotional_expression 0%`、`emoji_user 1.6875%`——与 validation_summary 完全一致。

## 四、必须知道的三点风险

1. **41 条非空风格目标在 V2 中结构上永远无法命中**
   1136 个非空 style 目标里，有 41 个只包含被压制的三个标签
   （emoji_user / low_emotional_expression / high_emotional_expression）。
   V2 一律删除这三类，所以这 41 条不可能命中。非空精确 2.38% 里存在这个硬上限，
   距 2% 验收线仅 0.38 个点，比较脆弱。
2. **48.98% 不是完全盲测**
   README 明确说明 `high_emotional_expression` 的压制也参考了「上一轮完整 val」的表现。
   因此 48.98% 属于「规则设计后验证」，不是完全未触碰的独立验证。
   train 上的 precision 提升（9.22%→18.51%）是独立的、支持该改动的证据。
3. **保留集合 precision 仍只有约 19%**
   val 重放中保留 173 个标签、其中真阳 33（19.1%）；删除 3267 个、其中真阳 65。
   整体 exact 提升主要来自「空目标正确输出空」（1126/1218），而不是非空预测变准。
   非空精确 2.38% 仍远低于理想水平。

## 五、验收线核对

| 指标 | 结果 | 验收线 | 是否达标 |
|---|---|---|---|
| style 整体精确 | 48.98% | ≥45% | ✅ |
| style 非空精确 | 2.38% | ≥2% | ✅（仅高 0.38 点） |
| style 空目标误报 | 7.55% | ≤20% | ✅ |
| personality / interests 与 B 一致 | 0 变化 | 必须 | ✅ |

## 六、建议

1. **重放逻辑与口径成立**，可以进入下一步。
2. 建议按 README 再做一次**同输入、同模型、同 Prompt 的正式 GPU 运行**，产出正式
   `submission.jsonl / profile_trace.jsonl / performance_report.json / run_manifest.json / run.log`，
   用于留档与最终复核；重放结果不能替代正式运行结果。
3. 正式运行后重点复核：41 条不可达样本、非空 2.38% 是否保持、以及是否有新的解析/结构失败。
4. 性格证据抽取继续单独实验，不混入本轮。
