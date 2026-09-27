"""SQLite 持久化层。

比赛基线使用 SQLite 文件保存记忆。它不依赖数据库服务，程序重启后仍能
读取数据，并且为 user_id、来源消息和 memory_refs 留出字段。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable


class SQLiteMemoryStore:
    """将记忆保存到本地 SQLite 文件，并提供简单的关键词召回。"""

    def __init__(self, db_path: str | Path = "memory.db") -> None:
        self.db_path = str(db_path)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self) -> None:
        self.connection.execute(
            """CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                official_ref TEXT NOT NULL,
                user_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                text TEXT NOT NULL,
                source TEXT NOT NULL,
                source_index INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                is_deleted INTEGER DEFAULT 0
            )"""
        )
        self.connection.commit()

    def add(self, memory: dict[str, Any], user_id: str = "demo_user") -> None:
        """写入一条记忆；同一个内部 id 重复写入时更新正文和来源。"""
        self.connection.execute(
            """INSERT INTO memories
                (id, official_ref, user_id, kind, text, source, source_index)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  text=excluded.text, source=excluded.source,
                  updated_at=CURRENT_TIMESTAMP, is_deleted=0""",
            (
                memory["id"], memory.get("official_ref", memory["id"]), user_id,
                memory.get("kind", "fact"), memory.get("text", ""),
                memory.get("source", ""), memory.get("source_index"),
            ),
        )
        self.connection.commit()

    def add_many(self, memories: Iterable[dict[str, Any]], user_id: str = "demo_user") -> None:
        for memory in memories:
            self.add(memory, user_id=user_id)

    def search(self, query: str, user_id: str = "demo_user", top_k: int = 5) -> list[dict[str, Any]]:
        """用 SQLite LIKE 做可解释基线检索，后续可替换为向量检索。"""
        terms = [char for char in query.strip() if not char.isspace()]
        if not terms:
            return []
        rows = self.connection.execute(
            """SELECT * FROM memories
               WHERE user_id=? AND is_deleted=0
               ORDER BY updated_at DESC""", (user_id,)
        ).fetchall()
        results = []
        for row in rows:
            text = f"{row['kind']} {row['text']}"
            overlap = sum(1 for term in terms if term in text)
            if overlap:
                item = dict(row)
                item["score"] = round(overlap / len(terms), 4)
                results.append(item)
        results.sort(key=lambda item: (-item["score"], item["official_ref"]))
        return results[:top_k]

    def delete(self, memory_id: str, user_id: str = "demo_user") -> None:
        self.connection.execute(
            "UPDATE memories SET is_deleted=1, updated_at=CURRENT_TIMESTAMP WHERE id=? AND user_id=?",
            (memory_id, user_id),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()
