# 数据划分与评测口径 v1

- 维护人：郑若林（评测岗）
- 版本：v1
- 日期：2026-10-03
- 对应第二周分工：「以同一 87 点开发集比较三版，保留未用于调参的样例，区分代理指标和真实官方指标」

## 1. 数据划分

| 集合 | 来源 | 规模 | 用途 | 是否可调参 |
|---|---|---|---|---|
| 开发集（dev） | train_public.jsonl 分层抽样（seed 42） | 32 对话 / 87 预测点 / 16 类全覆盖 | 三版对比（原始 / Prompt / +记忆），定位错例、迭代 Prompt 与记忆 | 可反复使用 |
| 保留集（holdout） | val_public.jsonl 分层抽样（seed 42，每类 8 点） | 120 对话 / 128 预测点 / 16 类×8 | 最终无偏评测，只跑一次或极少数次 | 不用于调参 |

- 文件：开发集 `docs/eval/sample_set/eval_set_v1.jsonl`；保留集 `docs/eval/sample_set/eval_holdout_v1.jsonl`。
- 原则：所有调参、选 Prompt、改记忆都在 dev 上做；holdout 只在版本基本稳定后跑最终成绩，避免「调参调到测试集上」。
- 抽样方式：按 `emotion_label` 分层，随机种子 42，优先取不同对话（保留集每类 8 点、共 128 点）。

## 2. 指标口径（代理 vs 官方）

| 指标 | 官方口径 | 本地代理口径（无网络/依赖时的替代） | 备注 |
|---|---|---|---|
| 情感 Acc | emotion_label 判对数 / 预测点总数 | 同左 | 空串/枚举外判错 |
| BLEU-4 | 官方 BLEU-4 | 字符 n-gram BLEU（add-1 平滑） | 中文按字符算 |
| ROUGE-L | 官方 ROUGE-L | 字符级 LCS F1 | 同左 |
| BERTScore | bert-score 包（需模型） | 字符 2-gram F1 代理 | 代理值不可与官方值直接比较，务必在报告标注口径 |
| 画像准确率 | 三维「预测集合 == 标准集合」取平均 | 同左 | 同时报告「非空目标准确率」，防全空虚高 |
| memory_refs | 集合一致 | 同左 | 无公开 memory bank 时固定 [] |
| 延迟 | 前 100 条端到端平均 | 同左 | 来自 performance_report.json |
| 解析失败 | 未计入（单列） | parse_failure_count / parse_failure_ids | 报告单独列出 |

## 3. 三版对比方法（每次只改一个变量）

| 版本 | 变量 | 组合 |
|---|---|---|
| v1 原始模型 | 赛方原 SYSTEM_PROMPT | 模型 + 原 Prompt |
| v2 Prompt 版 | 换 prompts/system_v2.txt | 模型 + system_v2 |
| v3 +记忆版 | 接 src/memory/ | 模型 + system_v2 + 记忆上下文 |

- 三版都在同一 dev 集上跑，ID 一一对应、字段合法，记录延迟与解析失败数。
- 指标填 `reports/version_comparison_v1.md` 三版表，错例进 `reports/error_cases_v2.md`。

## 4. 版本记录

| 版本 | 日期 | 变更 | 负责人 |
|---|---|---|---|
| v1 | 2026-10-03 | 初始：dev/holdout 划分 + 代理/官方口径 | 郑若林 |
