# Проверка состояния проекта

Обновлено: 2026-12-19

## Локальные проверки

- `python tools/audit_android.py` — PASS, 33/33 литеральных AyuConfig keys и 53 строки feature matrix совпадают с проверяемой схемой и ID master README.
- `python -m pytest tools/tests -q` — 156 passed.
- `python tools/apply_ios_overlay.py --ios-dir ios-client --force`, затем повторный обычный запуск — оба прошли.
- Преобразования ChatListController и ChatListFilterPresetListController проверены на чистых pinned upstream-файлах и на повторное применение.
- `git diff --check` — прошёл перед последними публикациями.
- `git ls-remote` на 2026-12-19 подтвердил актуальность Telegram-iOS и AyuGram4A SHA в lock.

## Активные проверки приложения

- Simulator run `50476042245` остаётся `in_progress` на Bazel compile. Все подготовительные этапы прошли. Итог компиляции, package verification и артефакт пока отсутствуют.
- Запуск `50481630714` отменён, пока был в очереди, потому что его исходный commit стал устаревшим относительно дальнейшего порта. После завершения активного run требуется новый dispatch на актуальный `main`.
- Полный Telegram app target, device IPA и AltStore installation не проверены.

## Реализация и устройство

- AyuGram iOS overlay продолжает переносить Ghost Mode, filters, deleted-message history и account-local Premium/UI parity. Текущие folder-list, folder-member add, suggested/manual creation, tag-display и reorder paths используют account-local Premium для локального UI, не меняя серверные права.
- Последняя ранее установленная сборка, которую пользователь описал как обычный Telegram, не включала или не подтверждала текущий завершённый port. Новую сборку на iPhone не устанавливать до завершения портирования и проверки.
- Репозиторий публичный. Используются только стандартные GitHub-hosted public runners. Платные runner-ы не подключались.
- Лицензионный аудит WebRTC G.722 уточнил, что код находится в call-stack build graph. Статус и причины приведены в `docs/LICENSE_AUDIT.md`. Это требует отдельного source/rights review до распространения.

## Следующие проверки

1. Получить терминальный результат simulator run `50476042245`, проанализировать Bazel ошибки и сохранить вывод.
2. После освобождения concurrency group запустить новый Simulator workflow на актуальном `main`.
3. Исправлять compile failures и повторять workflow до зелёного полного app target.
4. Продолжить полный Android A–Z port, сохраняя различие между клиентскими UI-гейтами, серверными правами и platform/source gaps.
5. После завершения feature port пройти baseline и устройство build, расшифровать device artifact локально, установить через AltStore и проверить AyuGram-функции на iPhone.
