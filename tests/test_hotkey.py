"""Unit tests for global hotkey parsing."""

from __future__ import annotations

import pytest

from win_translator.hotkey import (
    DEFAULT_HOTKEY,
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    parse_hotkey,
)


def test_parse_default_hotkey() -> None:
    modifiers, vk = parse_hotkey(DEFAULT_HOTKEY)
    assert modifiers == (MOD_CONTROL | MOD_ALT)
    assert vk == ord("Q")


def test_parse_hotkey_variants() -> None:
    assert parse_hotkey("ctrl + shift + space") == (MOD_CONTROL | MOD_SHIFT, 0x20)
    assert parse_hotkey("Alt+F12") == (MOD_ALT, 0x7B)


@pytest.mark.parametrize("bad", ["", "Q", "Ctrl", "Ctrl+Alt", "Ctrl+UnknownKey"])
def test_parse_hotkey_rejects_invalid(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_hotkey(bad)
