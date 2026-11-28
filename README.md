# WinTranslator

Десктопный переводчик для Windows на базе **Python + PySide6** с бесплатным онлайн-переводом без API-ключей (`Google Translate` + резервный `MyMemory`), историей и избранным в локальной базе SQLite.

## Возможности
- Перевод текста с автоопределением языка (19+ языков)
- Автоперевод при наборе и ручной перевод (`Ctrl+Enter`)
- Смена языков местами (`⇄`)
- История переводов и Избранное (поиск, добавление/удаление, сохранение между запусками в `%LOCALAPPDATA%\WinTranslator\history.db`)
- Тёмная и светлая тема интерфейса

## Запуск из исходников
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH = "src"
python -m win_translator.app
```

## Тесты
```powershell
$env:PYTHONPATH = "src"
pytest
```

## Сборка установщика
```powershell
powershell -ExecutionPolicy Bypass -File .\build_installer.ps1
```
Готовый установщик появится в `dist\WinTranslatorSetup.exe`.
