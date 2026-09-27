# EmoMate 记忆模块接口文档 v0.2

## 1. 文档用途

本文件是本周交付的接口文档，供算法 Prompt 优化岗、内容&数据评测岗、自动化工程脚本岗和项目统筹&材料部署岗共同使用。

当前实现是可运行的比赛基础版：

- 输入：用户历史消息和当前问题；
- 处理：抽取记忆、保存记忆、关键词召回；
- 输出：可注入回复模型的 `context`，以及官方要求的提交字段；
- 限制：当前检索不是 Embedding 语义检索，官方 `memory_refs` 仍需后续确认映射。

## 2. 模块入口

```text
src/memory_module.py    基础记忆抽取、内存检索、上下文生成
src/storage.py          SQLite 持久化检索
src/official_adapter.py 官方数据格式适配和 Schema 校验
run_official_demo.py    官方推理文件到 submission.jsonl
evaluate_official.py    官方验证集离线评测
```

## 3. 基础消息格式

### 3.1 输入消息

```json
{
  "role": "user",
  "content": "我喜欢清淡的绿茶。",
  "user_id": "u_001",
  "conversation_id": "c_001",
  "timestamp": "2026-09-27T10:00:00+08:00"
}
```

必填字段：`role`、`content`。`user_id`、`conversation_id` 和 `timestamp` 是接入真实 EmoMate 流程时建议提供的字段。

### 3.2 记忆对象

```json
{
  "id": "b57cb55b0921",
  "kind": "preference",
  "text": "清淡的绿茶",
  "source_index": 0,
  "source": "我喜欢清淡的绿茶。"
}
```

当前 `kind`：`preference`、`negative_preference`、`plan`、`identity`。

## 4. Python 调用接口

### 4.1 抽取记忆

```python
from src.memory_module import extract_memories

memories = extract_memories(messages)
```

输入：`list[dict]` 消息列表。输出：`list[dict]` 记忆列表。只抽取用户明确表达的偏好、计划、身份和否定偏好，并保留来源位置。

### 4.2 内存检索

```python
from src.memory_module import MemoryStore

store = MemoryStore(memories)
hits = store.search("绿茶 饮料", top_k=5)
context = store.build_context("绿茶 饮料", top_k=5)
```

`search` 返回带有 `score` 和 `memory` 的列表；`build_context` 返回可拼入提示词的字符串：

```text
[memory:b57cb55b0921] 清淡的绿茶
```

当前分数只按实际词元重叠计算，不包含某个具体领域的硬编码补丁。

### 4.3 SQLite 持久化

```python
from src.storage import SQLiteMemoryStore

store = SQLiteMemoryStore("memory.db")
store.add(memory, user_id="u_001")
hits = store.search("绿茶", user_id="u_001", top_k=5)
store.delete(memory["id"], user_id="u_001")
store.close()
```

| 方法 | 作用 | 关键参数 |
|---|---|---|
| `add(memory, user_id)` | 新增或更新一条记忆 | `memory.id`、`user_id` |
| `add_many(memories, user_id)` | 批量写入 | 记忆列表、`user_id` |
| `search(query, user_id, top_k)` | 按用户隔离检索 | 查询、用户、数量 |
| `delete(memory_id, user_id)` | 软删除 | 记忆 ID、用户 ID |
| `close()` | 关闭数据库连接 | 无 |

## 5. 官方比赛接口

### 5.1 官方测试输入

`test_inference_data.jsonl` 每行包含：

- `id`：测试样例 ID，例如 `test1_000001_t5`；
- `conversation_id`：会话 ID；
- `target_user_turn_id`：需要生成回复的目标用户轮次；
- `history`：对话数组，每项包含 `turn_id`、`role`、`content`。

适配器会优先使用 `target_user_turn_id` 找到当前用户消息，而不是盲目取最后一条消息。

### 5.2 官方输出

```json
{
  "id": "test1_000001_t5",
  "response_text": "我在听，你可以按照自己的节奏继续说。",
  "emotion_label": "neutral",
  "user_profile": {"personality_traits": [], "interests": [], "style": []},
  "memory_refs": ["mem_123456"]
}
```

`validate_submission_record(item)` 会检查 ID、回复字符串、情绪枚举、画像数组，以及 `memory_refs` 的格式和唯一性。

运行官方推理 Demo：

```bash
python3 run_official_demo.py \
  /path/to/test_inference_data.jsonl \
  ./official_result
```

输出：`official_result/submission.jsonl` 和 `official_result/performance_report.json`。

### 5.4 Docker 自动入口

比赛平台启动容器后不进行人工操作。`docker_entrypoint.py` 默认读取 `/input/test_inference_data.jsonl`，输出 `/output/submission.jsonl` 和 `/output/performance_report.json`。平台目录不同或测试文件名称不同，可设置 `INPUT_DIR`、`OUTPUT_DIR`、`INPUT_FILE` 环境变量。

```bash
docker build -t emomate-rag:latest .
docker run --rm -v "$PWD/docker_input:/input:ro" -v "$PWD/docker_output:/output" emomate-rag:latest
```

组委会提供基础镜像时，通过 `--build-arg BASE_IMAGE=<组委会镜像>` 构建，不自行改变组委会规定的操作系统、CUDA 或运行环境。

## 6. 对话模块接入约定

```text
用户新消息 → 按 user_id 读取历史记忆 → search → build_context
→ 将 context 注入回复模型 → extract_memories → 写入 SQLite
```

失败时建议降级：检索失败不阻断当前回复；写入失败记录日志并重试；没有命中时传入空 context；用户删除后不得再次召回。

## 7. 算法 Prompt 优化岗接入方式

### 7.1 RAG 提供给 Prompt 的输入

Prompt 优化岗不需要直接读取 SQLite，也不需要了解记忆 ID 的生成算法。RAG 模块只提供以下结构：

```json
{
  "query": "用户当前消息",
  "context": "[memory:abc123] 用户喜欢清淡的绿茶",
  "memory_refs": ["mem_123456"],
  "retrieval_meta": {
    "hit_count": 1,
    "top_k": 5
  }
}
```

其中：

- `query`：用户当前问题；
- `context`：已经召回、可以放进 Prompt 的历史信息；
- `memory_refs`：对应的来源引用，用于官方输出和调试；
- `retrieval_meta`：只用于日志和评测，不直接展示给用户。

### 7.2 推荐的 Prompt 注入位置

```text
System Prompt：你是 EmoMate，遵守团队确定的人设、语气和安全规范。

Memory Context（来自 RAG，仅作参考）：
{context}

Current User Message：
{query}

回复要求：
1. 优先回应当前消息；
2. 只有在 context 与当前问题相关时才使用；
3. 不把 context 中的不确定内容说成绝对事实；
4. 不向用户暴露 memory ID、检索分数或内部实现；
5. 遵守安全规范，不因历史记忆绕过拒答规则。
```

### 7.3 Prompt 岗需要返回给 RAG/评测的结果

如果由 Prompt 模块负责最终回复，建议返回：

```json
{
  "response_text": "根据当前对话生成的回复",
  "emotion_label": "neutral",
  "used_memory_refs": ["mem_123456"],
  "safety_flag": false
}
```

`used_memory_refs` 用于检查回复实际使用了哪些记忆；如果没有使用记忆，应返回空数组，不要强行引用。`safety_flag` 用于标记触发安全规则的回复，具体枚举由算法 Prompt 优化岗和内容&数据评测岗共同确定。

### 7.4 双方协作输入和验收

算法 Prompt 优化岗向 RAG 岗提供：人设 Prompt、语气规则、安全规范、典型回复和失败案例。RAG 岗提供：稳定的 `context` 格式、召回示例、`memory_refs` 和命中/未命中日志。

每次 Prompt 优化至少用三类样例验收：相关记忆命中、无关记忆不注入、敏感或冲突记忆不越过安全规则。优化结果应记录回复质量、误用记忆和安全问题，便于回归比较。

## 8. 当前限制与后续变化

1. `search` 当前为关键词基线，后续可在不改变调用参数的情况下替换为 Embedding 检索。
2. `memory_refs` 当前由稳定哈希生成，仅保证格式，需要确认真实官方引用映射。
3. 记忆抽取规则覆盖有限，后续增加模型抽取器时仍保持 `kind/text/source_index` 结构。
4. SQLite 已预留用户、来源、时间和删除状态；并发、权限和生命周期规则需要共同确认。

## 9. 岗位协作边界

| 岗位 | 与 RAG 模块的接口内容 |
|---|---|
| 算法Prompt优化岗 | 提供人设、话术、安全边界和回复效果反馈；RAG 输出 `context` 供 Prompt 注入。 |
| RAG记忆模块开发岗 | 负责记忆抽取、召回、SQLite、接口文档、示例和已知问题。 |
| 内容&数据评测岗 | 提供情感文案、IP 人设、场景样例、标注反馈和体验测试结果。 |
| 自动化工程脚本岗 | 对接批量推理入口、JSONL 格式适配和自动化运行脚本。 |
| 项目统筹&材料部署岗 | 确认提交目录、版本节点、材料汇总和最终部署要求。 |

## 10. 本周验收标准

- `python3 submission_check.py` 输出 `PASS`；
- 官方 3 条推理样例生成合法 `submission.jsonl`；
- 对话模块能根据 `user_id` 读取 `context`；
- SQLite 重启后仍能读取未删除记忆；
- 接口调用失败时不阻断主对话流程。
