# API

`src.memory_module` 提供基础记忆接口，`src.official_adapter` 提供比赛输出适配，`src.storage` 提供 SQLite 持久化：

```python
from src.memory_module import MemoryStore, extract_memories
from src.official_adapter import predict_record, validate_submission_record
from src.storage import SQLiteMemoryStore
```

## `extract_memories(messages)`

从形如 `{"role": "user", "content": "..."}` 的消息列表提取轻量记忆。当前识别偏好、计划、身份和明确的否定信息，并保留来源消息索引。

## `MemoryStore`

- `add(memory)`：加入一条记忆，自动生成稳定 ID。
- `add_many(memories)`：批量加入。
- `search(query, top_k=5)`：按关键词重叠度召回记忆，结果包含 `score` 和 `memory`。
- `build_context(query, top_k=5)`：生成可直接拼入提示词的上下文文本。
- `to_dict()` / `from_dict(payload)`：JSON 友好的序列化。

实现是确定性的基线版本；后续可以将 `search` 替换为向量索引而不改变调用层。

## 官方格式接口

- `predict_record(row)`：接收官方测试行，返回 `id`、`response_text`、`emotion_label`、`user_profile`、`memory_refs`。
- `validate_submission_record(item)`：检查官方字段、枚举值、ID 和数组唯一性。

## SQLite

`SQLiteMemoryStore(db_path)` 将记忆写入本地 `.db` 文件，支持 `add`、`add_many`、`search`、`delete`。
`user_id` 是必要的隔离字段；当前检索仍是可解释的关键词基线，后续可以替换为 Embedding 检索。
