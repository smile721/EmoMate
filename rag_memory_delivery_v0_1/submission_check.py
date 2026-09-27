"""比赛交付自检脚本。

运行方式：python3 submission_check.py
这里只检查比赛相关入口、官方字段和 SQLite 接口，不再依赖旧的通用演示文件。
"""

from pathlib import Path

from src.memory_module import MemoryStore, extract_memories, load_jsonl
from src.official_adapter import predict_record, validate_submission_record
from src.storage import SQLiteMemoryStore


ROOT = Path(__file__).parent

# 检查交付包是否缺少关键文件。
required = ["README.md", "interface_document.md", "run_official_demo.py", "evaluate_official.py", "submission_check.py", "src/memory_module.py", "src/official_adapter.py", "src/storage.py", "data/official_submission_sample.json", "docker_entrypoint.py", "Dockerfile"]
missing = [name for name in required if not (ROOT / name).is_file()]
if missing:
    raise SystemExit(f"missing files: {missing}")
# 用最小内联样例检查核心抽取和检索，不再依赖旧的通用 demo 文件。
messages = [
    {"role": "user", "content": "我喜欢清淡的绿茶。"},
    {"role": "user", "content": "我不喜欢太甜的饮料。"},
]
memories = extract_memories(messages)
assert len(memories) == 2, memories
store = MemoryStore(memories)
hits = store.search("绿茶 饮料", top_k=5)
assert hits and "绿茶" in store.build_context("绿茶 饮料") and "太甜" in store.build_context("绿茶 饮料")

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
print(f"PASS: {len(required)} files, {len(memories)} memories, {len(hits)} retrieval hits, official schema and SQLite OK")
