# 评测岗目录（docs/eval）

本目录是评测岗（郑若林）的全部交付物，对应分工文档中「固定样例与标注说明 / 基线评测表 / 错误案例清单 / 评测汇总 / 评测报告 / 优化建议」。

## 配套脚本与结果

- 评测全流程脚本位于仓库根目录 `src/eval/`（`prepare_eval.py` / `baseline_rule.py` / `eval_metrics.py`），用法见 `src/eval/README.md`。
- 规则基线 v0.1 的中间产物与指标结果位于仓库根目录 `results/v0.1/`。

## 目录结构

```
docs/eval/
├── README.md                       # 本说明
├── sample_set/                     # 固定评测集
│   ├── eval_set_v1.jsonl           # 固定评测样例集 v1（32 条对话，覆盖全部 16 类情感）
│   └── annotation_guide_v1.md      # 标注说明 v1（标签定义、画像规则、标注流程、样例清单）
├── baseline/                       # 基线评测
│   ├── baseline_eval_table_v1.md   # 基线评测表 v1（Acc/回复指标/画像/延迟）
│   └── error_cases_v1.md           # 错误案例清单 v1（按错误类型分类，反馈算法/记忆岗）
└── reports/
    ├── eval_report_v1.md           # 评测报告 v1（供专家评审「方案完整性」使用）
    └── optimization_suggestions_v1.md  # 优化建议 v1
```

## 命名规范

- 文件命名：`<内容>_v<版本>.后缀`，如 `eval_set_v2.jsonl`；版本号每次改动 +1，v1 不覆盖历史。
- 重要产物附日期：`eval_report_v1_2026-09-23.md`，与 `docs/version_log` 中的记录对应。
- 每条评测结论必须可回溯：标注来源 conversation_id、模型版本、Prompt 版本、评测命令与日期。

## 数据口径（重要）

- 固定评测集只放**抽样样例**（当前 v1：32 条），**禁止上传完整 train/val 数据集**（比赛资料，不应进仓库）。
- 样例集直接复用训练集字段结构（conversation_id / turns / prediction_points），评测脚本可与训练集同一套解析逻辑。
- 自动评测口径（来自评审细则）：
  - 情感识别准确率 Acc（25 分）：对 `emotion_label` 逐点判对率；
  - 回复质量（20 分）：BLEU-4、ROUGE-L、BERTScore 综合；
  - 用户画像推断（15 分）：personality_traits / interests / style 三维平均准确率；
  - 推理性能（10 分）：端到端延迟，只计前 100 条。

## 上传提醒

- 本目录内容按协作规则「私有仓库保存代码和轻量文档」上传至 `EmoMate` 私有仓库。
- 上传前自检：无完整比赛数据集、无个人敏感信息、无中间临时文件（如解压产物）。
- 每次正式平台测试记录单独放 `docs/version_log`，不与本地样例测试混记。
