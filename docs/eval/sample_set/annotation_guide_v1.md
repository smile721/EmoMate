# 固定评测集标注说明 v1

- 维护人：郑若林（评测岗）
- 版本：v1
- 日期：2026-09-23
- 数据来源：`训练-验证-数据集/train/train_public.jsonl`（8338 条对话，18657 个预测点）
- 样例集：`sample_set/eval_set_v1.jsonl`（32 条对话，覆盖全部 16 类情感标签）

## 1. 评测集构成

| 项 | 值 |
|---|---|
| 对话条数 | 32 |
| 覆盖情感类别 | 16 / 16（每类至少 2 条） |
| 预测点总数 | 87（见附录 A） |
| 抽取方式 | 按 emotion_label 分层抽样，随机种子 42，每类取 2 条未重复对话 |
| 字段结构 | 与训练集一致：conversation_id / turns / prediction_points / target |

使用方式：评测脚本读取该 jsonl，对每条 `prediction_points` 的目标轮生成回复，并与 `target` 中标准答案比对。

## 2. 情感标签判定要点（emotion_label，16 类）

判定以「用户在目标轮表达的主导情绪」为准，**依据历史对话证据**，不依据结果倒推：

| 标签 | 判定要点 | 常见误判 |
|---|---|---|
| anxiety | 焦虑、担忧未来、反复盘算、悬着心 | 与 fear 混淆：fear 指向具体威胁，anxiety 更弥散 |
| relaxed | 放松、释然、情绪平稳向好 | 与 neutral 混淆：relaxed 有明显舒缓信号 |
| helplessness | 无力感、想不出办法、卡住 | 与 sadness 混淆：helplessness 核心是「无解」 |
| fear | 害怕、具体的威胁/可怕事件 | 与 anxiety 混淆，见上 |
| sadness | 难过、低落、丧失感 | 与 loneliness 混淆：loneliness 核心是「缺连接」 |
| mixed | 同时有≥2 种明显情绪，且分不出主次 | 只在确实混合时用，其余选主导类 |
| loneliness | 孤独、没人理解、缺陪伴 | 与 sadness 混淆，见上 |
| anger | 愤怒、不满、被冒犯 | 与 disgust 混淆：anger 指向人/事，disgust 指向厌恶 |
| shame | 羞耻、丢脸、自我贬低 | 与 helplessness 混淆：shame 核心是「自我评价受损」 |
| gratitude | 感谢、被帮到、温暖 | 与 care 混淆：gratitude 是回应方 |
| neutral | 平淡、就事论事、无明显情绪 | 易与 relaxed 混淆，见上 |
| pride | 自豪、成就感 | 与 joy 混淆：pride 与具体成就绑定 |
| joy | 开心、愉悦、积极 | 与 pride 混淆，见上 |
| disgust | 厌恶、恶心、反感 | 与 anger 混淆，见上 |
| care | 关心、体贴、牵挂他人 | 与 gratitude 混淆：care 是主动付出方 |
| surprise | 惊讶、意外 | 注意区分积极/消极惊讶的方向 |

> 空字符串 `""` 表示模型未输出该字段，作为预测失败参与评分，不计命中。

## 3. 用户画像判定规则（user_profile，3 个维度）

画像结论**必须有历史对话依据**，标注时须能指出依据轮次（来源轮次记入 `docs/version_log` 或评测表备注）。

- **personality_traits**（10 项）：extroverted / introverted / open / conservative / high_conscientiousness / casual / agreeable / assertive / emotionally_stable / sensitive
  - 每项须有至少 1 条对话证据；无证据不填。
- **interests**（12 项）：study_exam / programming_technology / reading_writing / film_animation / music / games / sports_fitness / travel_outdoor / pets / social / career_development / art_design
  - 只填对话中明确出现或可稳定推断的兴趣。
- **style**（11 项）：brief / detailed / colloquial / formal / direct / indirect / humorous / rational / high_emotional_expression / low_emotional_expression / emoji_user
  - 依据用户的语言习惯判断。

## 4. 标注流程（人工校验用）

1. 通读对话 turns 全文；
2. 定位目标用户轮（target_user_turn_id），先判主导情绪 → 填 emotion_label；
3. 由历史轮抽取画像证据 → 填 user_profile 三个数组（唯一值，顺序不影响评分）；
4. 记忆引用（memory_refs）由记忆岗（丁琳月）接口产出，评测时只核对「引用是否有来源依据」，不人工编造；
5. 每完成一批，在错误案例清单中记录分歧与边界情形。

## 5. 版本记录

| 版本 | 日期 | 变更 | 负责人 |
|---|---|---|---|
| v1 | 2026-09-23 | 初始：32 条对话，16 类全覆盖 | 郑若林 |

---

## 附录 A：样例清单（32 条）

| conversation_id | 覆盖标签 | 预测点 | turns |
|---|---|---|---|
| train_conv_000002 | anxiety, relaxed | 2 | 18 |
| train_conv_000108 | anger, anxiety, relaxed, shame | 6 | 38 |
| train_conv_000480 | gratitude, pride | 2 | 12 |
| train_conv_000598 | neutral | 1 | 14 |
| train_conv_000617 | gratitude | 1 | 20 |
| train_conv_001175 | care | 1 | 10 |
| train_conv_001769 | care, disgust, sadness | 3 | 12 |
| train_conv_002276 | joy | 2 | 20 |
| train_conv_002550 | anxiety, disgust | 2 | 10 |
| train_conv_002586 | helplessness, shame | 2 | 18 |
| train_conv_002715 | helplessness, sadness | 2 | 30 |
| train_conv_003234 | anxiety | 1 | 10 |
| train_conv_003536 | joy | 1 | 16 |
| train_conv_003665 | anger, surprise | 2 | 30 |
| train_conv_003957 | anxiety, neutral | 2 | 6 |
| train_conv_004707 | helplessness, loneliness, sadness, shame | 4 | 20 |
| train_conv_004812 | anxiety, sadness | 3 | 14 |
| train_conv_004837 | fear, helplessness, mixed, relaxed | 5 | 46 |
| train_conv_004912 | fear, helplessness, relaxed | 3 | 20 |
| train_conv_005134 | anxiety, relaxed, shame | 3 | 10 |
| train_conv_005176 | fear, pride, relaxed, shame | 4 | 20 |
| train_conv_005665 | anger, helplessness, loneliness | 3 | 30 |
| train_conv_005805 | fear, helplessness, loneliness, sadness | 4 | 14 |
| train_conv_005997 | anxiety, gratitude | 4 | 12 |
| train_conv_006119 | fear, sadness | 3 | 16 |
| train_conv_006240 | anxiety, mixed | 3 | 12 |
| train_conv_006315 | anxiety, pride, relaxed, surprise | 4 | 20 |
| train_conv_006632 | anger, mixed | 2 | 4 |
| train_conv_006695 | anxiety, helplessness, pride | 4 | 30 |
| train_conv_007393 | care, fear, helplessness | 3 | 30 |
| train_conv_007507 | anxiety, relaxed | 3 | 10 |
| train_conv_008034 | anxiety, sadness | 2 | 12 |

## 附录 B：训练/验证集标签分布（供权重参考，勿上传完整数据）

| 情感 | train 预测点 | val 预测点 |
|---|---|---|
| anxiety | 6340 | 751 |
| relaxed | 2819 | 409 |
| helplessness | 1575 | 142 |
| fear | 1388 | 124 |
| sadness | 1085 | 131 |
| mixed | 945 | 177 |
| loneliness | 876 | 115 |
| anger | 855 | 115 |
| shame | 752 | 118 |
| gratitude | 695 | 118 |
| neutral | 654 | 53 |
| pride | 234 | 40 |
| joy | 171 | 20 |
| disgust | 125 | 21 |
| care | 79 | 11 |
| surprise | 64 | 9 |
| **合计** | **18657** | **2354** |
