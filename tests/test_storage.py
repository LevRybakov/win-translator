"""Unit tests for SQLite HistoryStore."""

from pathlib import Path

from win_translator.storage import HistoryStore


def test_add_and_list_entries(tmp_path: Path) -> None:
    store = HistoryStore(db_path=tmp_path / "test.db")
    entry = store.add_entry(
        source_text="Hello world",
        translated_text="Привет мир",
        source_lang="en",
        target_lang="ru",
        engine="Google Translate",
    )

    assert entry.id > 0
    assert not hasattr(entry, "is_favorite")

    items = store.list_entries()
    assert len(items) == 1
    assert items[0].source_text == "Hello world"
    assert items[0].translated_text == "Привет мир"


def test_delete_entry_and_clear_history(tmp_path: Path) -> None:
    store = HistoryStore(db_path=tmp_path / "test.db")
    first = store.add_entry("One", "Один", "en", "ru", "Google Translate")
    second = store.add_entry("Two", "Два", "en", "ru", "Google Translate")

    store.delete_entry(first.id)
    remaining = store.list_entries()
    assert [e.id for e in remaining] == [second.id]

    store.clear_history()
    assert store.list_entries() == []


def test_search_filters_source_and_target(tmp_path: Path) -> None:
    store = HistoryStore(db_path=tmp_path / "test.db")
    store.add_entry("Apple", "Яблоко", "en", "ru", "Google Translate")
    store.add_entry("Car", "Машина", "en", "ru", "Google Translate")

    assert len(store.list_entries(search="Яблоко")) == 1
    assert len(store.list_entries(search="car")) == 1
    assert len(store.list_entries(search="missing")) == 0
