# 基线评测表 v1

- 维护人：郑若林（评测岗）
- 版本：v1（数据版）
- 日期：2026-09-26
- 评测集：`sample_set/eval_set_v1.jsonl`（32 条对话，87 个预测点，16 类情感全覆盖）
- 使用说明：**每次跑基线填一行**，指标口径见文末；错误明细同步记入 `error_cases_v1.md`。

## 1. 评测环境

| 项 | 值 |
|---|---|
| 评测机 / 硬件 | macOS 本地（无 GPU；规则基线无需算力） |
| 推理后端 | `baseline_rule.py`（关键词规则，非模型） |
| 模型（目录名或服务名） | 无（规则基线，用于验证管线并给出地板分） |
| Prompt 版本 | 无（规则基线不走 Prompt） |
| 记忆模块版本 | 无 |
| 代码提交号（git） | 待推送到 GitHub 后补 |
| 评测命令 | `python3 src/eval/prepare_eval.py … && python3 src/eval/baseline_rule.py … && python3 src/eval/eval_metrics.py …` |
| 评测日期 | 2026-09-26 |

## 2. 各版本基线结果

| 版本 | 日期 | 模型 / Prompt 版本 | Acc（情感，25 分口径） | 回复质量（20 分口径） | 画像准确率（15 分口径） | 延迟 ms/样本（前 100 条） | 备注 |
|---|---|---|---|---|---|---|---|
| rule_v0.1 | 2026-09-26 | 关键词规则基线（无模型） | 20.7% | BLEU-4 1.4% / ROUGE-L 11.4% / BERTScore* 2.9% | personality 59.8% / interests 51.7% / style 36.8%（三维平均 49.4%） | 不适用（无模型推理） | 管线验证地板分；画像整体虚高来自「全空预测匹配空目标」，非空目标准确率为 0 |

> `*`：BERTScore 为「字符 2-gram F1 代理」，本机无 `bert-score` 依赖；正式评分需核对口径并安装该包。

## 3. 画像分维度明细（v1 评测集，87 个预测点）

| 维度 | 样例数 | 判对数 | 准确率（整体） | 非空目标判对 / 非空目标数 | 主要失分原因 |
|---|---|---|---|---|---|
| personality_traits | 87 | 52 | 59.8% | 0 / 35 | 规则基线全空预测，非空目标全部漏判 |
| interests | 87 | 45 | 51.7% | 0 / 42 | 同上 |
| style | 87 | 32 | 36.8% | 0 / 55 | 同上 |

> 说明：规则基线不抽画像，`整体准确率` 的虚高完全来自「目标为空时全空预测即判对」；
> 真实模型必须看 `非空目标准确率`，不能只看整体值。

## 4. 情感类别混淆明细（v1 评测集，87 个预测点）

| 真实标签 | 样例数 | 判对数 | 主要误判为 |
|---|---|---|---|
| anxiety | 17 | 4 | mixed(6)、neutral(5)、shame(1)、relaxed(1) |
| relaxed | 9 | 0 | anxiety(4)、mixed(2)、fear(2)、neutral(1) |
| helplessness | 10 | 0 | neutral(4)、mixed(3)、loneliness(2)、anxiety(1) |
| fear | 7 | 1 | anxiety(4)、mixed(2) |
| sadness | 9 | 3 | neutral(1)、mixed(1)、gratitude(1)、loneliness(1)、fear(1)、anxiety(1) |
| mixed | 4 | 1 | neutral(1)、helplessness(1)、anxiety(1) |
| loneliness | 3 | 1 | mixed(1)、neutral(1) |
| anger | 4 | 2 | neutral(2) |
| shame | 5 | 1 | neutral(3)、mixed(1) |
| gratitude | 3 | 2 | mixed(1) |
| neutral | 2 | 2 | — |
| pride | 4 | 0 | sadness(1)、anxiety(1)、surprise(1)、neutral(1) |
| joy | 3 | 0 | neutral(2)、relaxed(1) |
| disgust | 2 | 0 | neutral(2) |
| care | 3 | 0 | anxiety(1)、neutral(1)、loneliness(1) |
| surprise | 2 | 1 | mixed(1) |
| **合计** | **87** | **18** | — |

## 5. 指标口径（与评审细则对齐）

- **Acc（情感）**：`emotion_label` 判对数 / 预测点总数；空串视为判错。
- **BLEU-4 / ROUGE-L / BERTScore**：模型 `response_text` 对标准答案的文本相似度；中文按字符 n-gram 计算。
- **画像准确率**：三维各自 `预测集合 == 标准集合`（集合一致），最后取三维平均；同时报告非空目标准确率。
- **延迟**：端到端平均延迟，只计测试文件前 100 条；规则基线无模型，不适用。

## 6. 版本记录

| 版本 | 日期 | 变更 | 负责人 |
|---|---|---|---|
| v1（模板） | 2026-09-23 | 初始模板 | 郑若林 |
| v1（数据版） | 2026-09-26 | 填入规则基线 v0.1 实测数据，修正画像样例数 92→87 | 郑若林 |
