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
    assert entry.is_favorite is False

    items = store.list_entries()
    assert len(items) == 1
    assert items[0].source_text == "Hello world"
    assert items[0].translated_text == "Привет мир"


def test_toggle_favorite_and_clear_history_keeps_favorites(tmp_path: Path) -> None:
    store = HistoryStore(db_path=tmp_path / "test.db")
    first = store.add_entry("One", "Один", "en", "ru", "Google Translate")
    second = store.add_entry("Two", "Два", "en", "ru", "Google Translate")

    new_state = store.toggle_favorite(first.id)
    assert new_state is True

    favs = store.list_entries(favorites_only=True)
    assert [e.id for e in favs] == [first.id]

    store.clear_history(keep_favorites=True)
    remaining = store.list_entries()
    assert [e.id for e in remaining] == [first.id]
    assert second.id not in [e.id for e in remaining]


def test_search_filters_source_and_target(tmp_path: Path) -> None:
    store = HistoryStore(db_path=tmp_path / "test.db")
    store.add_entry("Apple", "Яблоко", "en", "ru", "Google Translate")
    store.add_entry("Car", "Машина", "en", "ru", "Google Translate")

    assert len(store.list_entries(search="Яблоко")) == 1
    assert len(store.list_entries(search="car")) == 1
    assert len(store.list_entries(search="missing")) == 0
