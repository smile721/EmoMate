"""比赛交付自检脚本。

运行方式：python3 submission_check.py
这里只检查比赛相关入口、官方字段和 SQLite 接口，不再依赖旧的通用演示文件。
"""

from pathlib import Path

ROOT = Path(__file__).parent

# 检查交付包是否缺少关键文件。
required = ["README.md", "docs/memory_interface_v1.md", "run_official_demo.py", "evaluate_official.py", "submission_check.py", "src/memory/__init__.py", "src/memory/core.py", "src/memory/interface.py", "src/memory/profile.py", "src/official_adapter.py", "src/storage.py", "data/official_input_sample.jsonl", "data/official_submission_sample.json"]
missing = [name for name in required if not (ROOT / name).is_file()]
if missing:
    raise SystemExit(f"missing files: {missing}")
# 正式交付包不应包含 Python 缓存、旧文件标记或演示 Docker 文件。
forbidden = [path for path in ROOT.rglob("*") if path.name == "__pycache__" or path.suffix == ".pyc" or "（删除）" in path.name]
forbidden += [ROOT / name for name in ("Dockerfile", "docker_entrypoint.py", "docker-compose.example.yml") if (ROOT / name).exists()]
if forbidden:
    raise SystemExit(f"forbidden delivery artifacts: {[str(path.relative_to(ROOT)) for path in forbidden]}")

# 完成交付目录清洁检查后再导入实现模块；运行时生成的缓存已由 .gitignore 排除。
from src.memory import MemoryStore, build_memory_context, extract_memories
from src.official_adapter import predict_record, validate_submission_record
from src.storage import SQLiteMemoryStore
# 用最小内联样例检查核心抽取和检索，不再依赖旧的通用 demo 文件。
messages = [
    {"turn_id": 1, "role": "user", "content": "我喜欢清淡的绿茶。"},
    {"turn_id": 2, "role": "assistant", "content": "好的。"},
    {"turn_id": 3, "role": "user", "content": "回复简短点，我喝什么比较合适？"},
]
memories = extract_memories(messages)
assert len(memories) == 1, memories
store = MemoryStore(memories)
hits = store.search("绿茶", top_k=5)
assert hits and hits[0]["memory"]["source_turn_id"] == 1

# 检查统一接口同时返回召回来源和画像证据。
context_result = build_memory_context(messages, "绿茶", conversation_id="check_conv", target_user_turn_id=3)
assert context_result["items"][0]["source"]["turn_id"] == 1
assert context_result["user_profile"]["style"] == ["brief"]
assert context_result["profile_evidence"]["style"][0]["source_turn_id"] == 3

# 检查序列化后能否无损恢复，给未来持久化留出基础。
assert MemoryStore.from_dict(store.to_dict()).memories == store.memories

# 检查官方提交字段和 SQLite 持久化接口。
official_row = {"id": "test_000001_t5", "conversation_id": "test1_conv_000001", "history": messages}
prediction = predict_record(official_row)
assert not validate_submission_record(prediction), validate_submission_record(prediction)
db = ROOT / "data" / "_submission_check_memory.db"
sqlite_store = SQLiteMemoryStore(db)
sqlite_store.add_many(memories, user_id="check_user")
assert sqlite_store.search("绿茶", user_id="check_user")
sqlite_store.close()
db.unlink(missing_ok=True)
print(f"PASS: {len(required)} files, sourced context, profile evidence, official schema and SQLite OK")
