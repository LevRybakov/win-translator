# WinTranslator

Десктопный переводчик для Windows на базе Python + PySide6 с бесплатным онлайн-переводом без API-ключей (`Google Translate` + резервный `MyMemory`) и историей в локальной SQLite БД.

## Стек и зависимости
- **Язык / GUI:** Python 3.12, `PySide6>=6.7.0`
- **Перевод:** `deep-translator>=1.11.4` (Google Translate + MyMemory fallback)
- **Хранение данных:** SQLite (`%LOCALAPPDATA%\WinTranslator\history.db`)
- **Тесты:** `pytest>=8.0.0`
- **Сборка:** `pyinstaller>=6.0.0`, Inno Setup 6 (`ISCC.exe`) для инсталлятора
- **Версия пакета:** `1.3.0` (`src/win_translator/__init__.py`)

## Структура проекта
- `src/win_translator/app.py` — точка входа приложения (`python -m win_translator.app`)
- `src/win_translator/translator.py` — логика перевода и провайдеры
- `src/win_translator/languages.py` — поддерживаемые языки и автоопределение
- `src/win_translator/storage.py` — работа с SQLite (история переводов)
- `src/win_translator/settings.py` — настройки приложения (`run_on_startup`, `keep_in_tray`, `auto_check_updates`, `auto_install_updates`, `update_url`)
- `src/win_translator/updater.py` — модуль проверки, атомарного скачивания и тихого запуска обновлений (`/VERYSILENT`, `DEFAULT_UPDATE_URL` / `WIN_TRANSLATOR_UPDATE_URL`)
- `src/win_translator/ui/` — интерфейс PySide6 (`main_window.py`, `history_dialog.py`, `settings_dialog.py`, `styles.py`, `icon.py`)
- `tests/` — автотесты (`test_settings.py`, `test_storage.py`, `test_translator.py`, `test_ui.py`, `test_updater.py`)
- `scripts/generate_icon.py` — генерация иконки `assets/WinTranslator.ico`
- `build_installer.ps1`, `installer/WinTranslator.iss` — сборка установщика `dist/WinTranslatorSetup.exe` (использует `build_exe.ps1` и `WinTranslator.spec` как промежуточный шаг)
- `.github/workflows/release.yml` — CI/CD релиз `WinTranslatorSetup.exe` по тегу `v*` на `windows-latest`

## Команды разработки и проверки
- **Тесты (быстро, ~1.4 с):**
  ```powershell
  $env:PYTHONPATH = "src"
  .\.venv\Scripts\python.exe -m pytest -q
  ```
- **Запуск из исходников:**
  ```powershell
  $env:PYTHONPATH = "src"
  .\.venv\Scripts\python.exe -m win_translator.app
  ```
- **Сборка установщика:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\build_installer.ps1
  ```

## Важные особенности для агента (чтобы не зависать)
1. **Не сканировать `.venv/`, `build/`, `dist/`:** в `.venv` ~9 500 файлов (695 МБ); всегда ограничивать поиск папками `src` и `tests` (настроено в `.geminiignore`).
2. **Не запускать `build_exe.ps1` в офлайн-песочнице:** скрипт каждый раз вызывает `pip install --upgrade pip` и `pip install -r requirements.txt`, что зависает на сетевых таймаутах без интернета. Для запуска тестов и кода используйте уже установленный `.\.venv\Scripts\python.exe`.
3. **GUI (`PySide6`):** запуск `win_translator.app` или `WinTranslator.exe` открывает оконный event loop и не завершается сам — при необходимости запускайте только в фоне/демоне и не ждите завершения синхронно.
4. **Правило релиза после каждого обновления:** после каждого значимого обновления/пуска в `main` обязательно поднимать версию в `src/win_translator/__init__.py` (`__version__`) и `installer/WinTranslator.iss` (`MyAppVersion`), коммитить, пушить `main`, а затем создавать и пушить соответствующий тег `v<версия>` (например, `v1.1.0`), чтобы GitHub Actions собрал и опубликовал `WinTranslatorSetup.exe` для автообновления.
