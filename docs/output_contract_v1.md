# 提交输出契约与格式自检 v1

- 维护人：郑若林（评测岗）
- 版本：v1
- 日期：2026-10-03
- 对应第二周问题：「memory_refs 固定 []、样例 ID 与提交 Schema 正则冲突」→ 提交字段与 ID 按官方实际校验确认，输入 ID 不自行改写。

## 1. 提交对象（每行一个 JSON）

必需字段（缺一则该行按失败处理）：

| 字段 | 类型 | 约束 |
|---|---|---|
| id | string | **透传输入 id，不自行改写** |
| response_text | string | 非空中文回复；空串判失败 |
| emotion_label | string | 16 枚举之一；枚举外/空串判空（判错） |
| user_profile | object | 含 personality_traits / interests / style 三个数组 |
| memory_refs | array | 元素 `mem_XXXXXX`；无 bank 时固定 `[]` |

## 2. 枚举清单

- emotion_label（16）：joy, gratitude, relaxed, care, pride, neutral, surprise, mixed, sadness, loneliness, anxiety, anger, fear, disgust, shame, helplessness
- personality_traits（10）：extroverted, introverted, open, conservative, high_conscientiousness, casual, agreeable, assertive, emotionally_stable, sensitive
- interests（12）：study_exam, programming_technology, reading_writing, film_animation, music, games, sports_fitness, travel_outdoor, pets, social, career_development, art_design
- style（11）：brief, detailed, colloquial, formal, direct, indirect, humorous, rational, high_emotional_expression, low_emotional_expression, emoji_user

## 3. ID 规则（重要）

- 官方 `submission_schema.json` 的 id 正则：`^test_[0-9]{6}_t[0-9]+$`。
- 赛方样例 `test_inference_data.jsonl` 的 id 形如 `test1_000001_t5`（多了 `1` 段），**与 Schema 正则冲突**。
- 结论：**输入 id 原样透传，不做任何改写**；正式校验以组委会实际脚本为准，若组委会要求严格 `test_XXXXXX_tN` 格式，由脚本岗在入口统一对齐，评测侧只核对「id 一一对应、无重复、无遗漏」。

## 4. 字段校验规则（与 run_inference.py 的 normalize 对齐）

| 情况 | 处理 |
|---|---|
| response_text 缺失/空 | 置空串，判失败 |
| emotion_label 不在 16 枚举内 | 置空串，判错 |
| user_profile 某维不是合法去重数组 | 该维置空数组 |
| memory_refs 含非法格式/重复 | 置空数组 |
| 模型输出无法解析出 JSON object | 尝试提取 response_text，其余字段置空，计入 parse_failure |

## 5. 格式自检结果（本地口径）

- 开发集 87 点：转 `eval_test.jsonl` 后 id 均唯一、无重复。
- 保留集 128 点：同规则，id 唯一。
- 画像「非空目标」计数：dev 集 personality 35 / interests 42 / style 55（用于防全空虚高）。
- 待接正式模型后，用 `parse_failure_count` 与 `parse_failure_ids` 复核解析失败是否归零。

## 6. 版本记录

| 版本 | 日期 | 变更 | 负责人 |
|---|---|---|---|
| v1 | 2026-10-03 | 初始：字段契约 + ID 规则 + 校验规则 + 自检结果 | 郑若林 |
