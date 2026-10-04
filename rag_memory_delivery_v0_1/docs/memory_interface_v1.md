# Memory Context Interface v1

## 1. 本周交付目标

本接口负责把赛方 `history` 映射为可追溯的记忆上下文与 `user_profile` 候选，供 Prompt 岗和推理岗调用。每条召回记忆和每个画像标签都保留原始用户轮次，避免无来源推断。

公共入口：

```python
from src.memory import build_memory_context
```

## 2. 参数

```python
build_memory_context(
    history,
    query,
    conversation_id="unknown_conv",
    target_user_turn_id=None,
    top_k=5,
)
```

| 参数 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `history` | `list[dict]` | 是 | 赛方历史对话；每项包含 `turn_id`、`role`、`content`。 |
| `query` | `str` | 是 | 当前目标用户消息。 |
| `conversation_id` | `str` | 否 | 会话 ID，用于生成稳定 `memory_ref`。 |
| `target_user_turn_id` | `int` | 否 | 当前目标轮次；提供后只从更早轮次召回，避免把当前问题重复当成历史。 |
| `top_k` | `int` | 否 | 最多返回的记忆数量，默认 5。 |

## 3. 返回值

```json
{
  "context": "[memory:mem_123456][turn:1] 清淡的绿茶",
  "memory_refs": ["mem_123456"],
  "items": [
    {
      "memory_ref": "mem_123456",
      "kind": "preference",
      "text": "清淡的绿茶",
      "score": 0.5,
      "source": {
        "conversation_id": "test1_conv_000001",
        "turn_id": 1,
        "role": "user",
        "content": "我喜欢清淡的绿茶。"
      }
    }
  ],
  "user_profile": {
    "personality_traits": [],
    "interests": ["art_design"],
    "style": ["brief"]
  },
  "profile_evidence": {
    "personality_traits": [],
    "interests": [
      {
        "label": "art_design",
        "source_turn_id": 1,
        "source_text": "周末去拍了组晚霞。",
        "matched_text": "晚霞"
      }
    ],
    "style": [
      {
        "label": "brief",
        "source_turn_id": 3,
        "source_text": "回复简短点就好。",
        "matched_text": "回复简短"
      }
    ]
  },
  "meta": {
    "history_turns": 5,
    "candidate_memories": 1,
    "hit_count": 1,
    "top_k": 5,
    "latency_ms": 0.2
  }
}
```

### 字段说明

- `context`：可注入 Prompt 的简短上下文；包含记忆引用和原始轮次。
- `memory_refs`：本次实际召回的引用，不再把所有抽取结果全部返回。
- `items`：结构化召回结果和完整来源，用于调试、评测与日志。
- `user_profile`：符合官方提交 Schema 的三类标签。
- `profile_evidence`：每个画像标签的触发原文；无证据则不输出标签。
- `meta.latency_ms`：本接口内部耗时，不包含大模型调用时间。

## 4. 调用示例

```python
from src.memory import build_memory_context

history = [
    {"turn_id": 1, "role": "user", "content": "我喜欢清淡的绿茶。"},
    {"turn_id": 2, "role": "assistant", "content": "我记住了。"},
    {"turn_id": 3, "role": "user", "content": "喝什么比较合适？"},
]

result = build_memory_context(
    history,
    "喝什么比较合适？",
    conversation_id="conv_001",
    target_user_turn_id=3,
    top_k=3,
)

print(result["context"])
print(result["items"][0]["source"])
```

## 5. 与官方字段的映射

| 赛方字段 | 本模块处理 |
|---|---|
| `history` | `normalize_history` 统一轮次结构，记忆只从用户消息抽取。 |
| `target_user_turn_id` | 区分当前问题和历史记忆，阻止当前轮次重复进入 context。 |
| `user_profile` | 由 `infer_user_profile` 生成，并在 `profile_evidence` 中保留证据。 |
| `memory_refs` | 只返回本次召回结果对应的稳定引用。 |

## 6. 接入约定

Prompt 岗使用 `context`，但不得向用户展示 `memory_ref`、分数和来源元数据。推理岗使用 `user_profile` 和 `memory_refs` 组装官方输出。评测岗可以使用 `items.source` 与 `profile_evidence` 检查画像和记忆是否有依据。

如果 `context` 为空，调用方必须正常处理当前消息，不应为了填充记忆而进行额外大模型调用。这样可避免无依据补全和额外延迟。

## 7. 当前限制

1. 当前召回仍是词元重叠基线，同义词召回能力有限。
2. `mem_######` 是稳定格式引用，不代表已经恢复官方隐藏的记忆 ID 映射。
3. 画像规则只覆盖明确表达；宁可返回空数组，也不从模糊语句推断人格。
4. 后续可替换 Embedding 召回，但应保持本接口参数和返回结构兼容。
