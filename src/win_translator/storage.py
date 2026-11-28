"""SQLite persistence for translation history and favorites."""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class HistoryEntry:
    id: int
    source_text: str
    translated_text: str
    source_lang: str
    target_lang: str
    engine: str
    is_favorite: bool
    created_at: str


def default_db_path() -> Path:
    """Return default SQLite database path under %LOCALAPPDATA%."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    base_dir = Path(local_app_data) if local_app_data else Path.home() / ".win_translator"
    return base_dir / "WinTranslator" / "history.db"


class HistoryStore:
    """Manages translation history and favorites in SQLite."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS translations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_text TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    source_lang TEXT NOT NULL,
                    target_lang TEXT NOT NULL,
                    engine TEXT NOT NULL,
                    is_favorite INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_translations_created_at
                ON translations(created_at DESC)
                """
            )
            conn.commit()

    @staticmethod
    def _row_to_entry(row: sqlite3.Row) -> HistoryEntry:
        return HistoryEntry(
            id=int(row["id"]),
            source_text=str(row["source_text"]),
            translated_text=str(row["translated_text"]),
            source_lang=str(row["source_lang"]),
            target_lang=str(row["target_lang"]),
            engine=str(row["engine"]),
            is_favorite=bool(row["is_favorite"]),
            created_at=str(row["created_at"]),
        )

    def add_entry(
        self,
        source_text: str,
        translated_text: str,
        source_lang: str,
        target_lang: str,
        engine: str,
    ) -> HistoryEntry:
        """Insert a translation record, or return existing recent duplicate."""
        clean_source = source_text.strip()
        clean_target = translated_text.strip()
        now_iso = datetime.now(timezone.utc).isoformat()

        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT * FROM translations
                WHERE source_text = ? AND translated_text = ?
                  AND source_lang = ? AND target_lang = ?
                ORDER BY id DESC LIMIT 1
                """,
                (clean_source, clean_target, source_lang, target_lang),
            ).fetchone()
            if existing is not None:
                conn.execute(
                    "UPDATE translations SET created_at = ?, engine = ? WHERE id = ?",
                    (now_iso, engine, existing["id"]),
                )
                conn.commit()
                updated = conn.execute(
                    "SELECT * FROM translations WHERE id = ?",
                    (existing["id"],),
                ).fetchone()
                return self._row_to_entry(updated)

            cursor = conn.execute(
                """
                INSERT INTO translations (
                    source_text, translated_text, source_lang, target_lang,
                    engine, is_favorite, created_at
                ) VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (clean_source, clean_target, source_lang, target_lang, engine, now_iso),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM translations WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
            return self._row_to_entry(row)

    def list_entries(
        self,
        favorites_only: bool = False,
        search: str = "",
        limit: int = 100,
    ) -> list[HistoryEntry]:
        """Return history or favorite entries, optionally filtered by search text."""
        clauses: list[str] = []
        params: list[object] = []

        if favorites_only:
            clauses.append("is_favorite = 1")

        clean_search = search.strip()
        if clean_search:
            clauses.append("(source_text LIKE ? OR translated_text LIKE ?)")
            pattern = f"%{clean_search}%"
            params.extend([pattern, pattern])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT * FROM translations
            {where_sql}
            ORDER BY created_at DESC, id DESC
            LIMIT ?
        """
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_entry(row) for row in rows]

    def toggle_favorite(self, entry_id: int) -> bool:
        """Toggle favorite status for an entry and return the new state."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT is_favorite FROM translations WHERE id = ?",
                (entry_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Entry {entry_id} not found")
            new_state = 0 if row["is_favorite"] else 1
            conn.execute(
                "UPDATE translations SET is_favorite = ? WHERE id = ?",
                (new_state, entry_id),
            )
            conn.commit()
            return bool(new_state)

    def delete_entry(self, entry_id: int) -> None:
        """Delete a single entry by ID."""
        with self._connect() as conn:
            conn.execute("DELETE FROM translations WHERE id = ?", (entry_id,))
            conn.commit()

    def clear_history(self, keep_favorites: bool = True) -> None:
        """Clear translation history, optionally preserving favorites."""
        with self._connect() as conn:
            if keep_favorites:
                conn.execute("DELETE FROM translations WHERE is_favorite = 0")
            else:
                conn.execute("DELETE FROM translations")
            conn.commit()
