# Проверка состояния проекта

Обновлено: 2026-12-22

## Локальные проверки

- `python tools/audit_android.py` — PASS, 33/33 литеральных AyuConfig keys и 53 строки feature matrix совпадают с проверяемой схемой и ID master README.
- `python -m pytest tools/tests -q` — 187 passed на последней завершённой проверке.
- `python tools/apply_ios_overlay.py --ios-dir ios-client --force`, затем повторный обычный запуск — оба прошли.
- Преобразования ChatListController и ChatListFilterPresetListController проверены на чистых pinned upstream-файлах и на повторное применение.
- `git diff --check` — прошёл перед последними публикациями.
- `git ls-remote` на 2026-12-19 подтвердил актуальность Telegram-iOS и AyuGram4A SHA в lock.

## Активные проверки приложения

- Device run `50921908864` (#15) выполняет Bazel arm64 compile для SHA `e00b3f0`; Simulator run #67 также активен. Последняя надёжная device progress строка — 8,368/14,882 actions. Шаги проверки IPA, шифрования и загрузки ещё не начались, артефактов нет.
- Полный Telegram app target на macOS, проверенный device IPA и AltStore установка текущего порта пока не подтверждены.

## Реализация и устройство

- AyuGram iOS overlay продолжает переносить Ghost Mode, filters, deleted-message history и account-local Premium/UI parity. Текущие folder-list, folder-member add, suggested/manual creation, tag-display и reorder paths используют account-local Premium для локального UI, не меняя серверные права.
- История сообщений теперь архивирует также завершённые кэшированные фото/файлы и Telegram webpage media при включённых account-local scope-настройках. Сетевой fetch не выполняется. Защищённые, секретные, TTL и ephemeral сообщения исключены. Swift/Bazel compile и поведение на устройстве ещё не подтверждены.
- Последняя ранее установленная сборка, которую пользователь описал как обычный Telegram, не включала или не подтверждала текущий завершённый port. Новую сборку на iPhone не устанавливать до завершения портирования и проверки.
- Репозиторий публичный. Используются только стандартные GitHub-hosted public runners. Платные runner-ы не подключались.
- Лицензионный аудит WebRTC G.722 уточнил, что код находится в call-stack build graph. Статус и причины приведены в `docs/LICENSE_AUDIT.md`. Это требует отдельного source/rights review до распространения.

## Следующие проверки

1. Получить терминальные результаты активных Simulator и device workflows.
2. Исправлять Swift/Bazel compile failures и повторять workflow на актуальном `main`.
3. Продолжить аудит и реализацию всех Android A–Z функций, отмечая точные iOS адаптации и недоступные backend/source части.
4. После полного порта собрать актуальный device IPA, локально расшифровать и проверить артефакт, установить через AltStore и пройти функциональные сценарии на iPhone.
