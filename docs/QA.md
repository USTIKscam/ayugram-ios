# Проверка состояния проекта

Обновлено: 2026-12-17

## Локальные проверки

- `python tools/audit_android.py` — успешно, 33 литеральных AyuConfig preference declarations совпадают с ledger на закреплённом Android SHA.
- `python -m pytest tools/tests -q` — 4 теста прошли.
- `python -m json.tool UPSTREAM_LOCK.json` — успешно.
- `git diff --check` — успешно перед последними status-only commits.
- XCTest workflow `49921592825` на iOS overlay commit `cfaf0a534a9b35c2ae158a92369d71d9df9b59ec` — успешно.

## Активные проверки приложения

- Simulator baseline `49922385768` проходит Bazel build на закреплённом Telegram-iOS и overlay commit `cfaf0a5`.
- Device IPA `49922074515` проходит Bazel arm64 build после проверки runner, профилей и private build configuration.
- В последнем UI-снимке live logs Simulator достиг `2,875 / 14,793` Bazel actions, device build — `3,423 / 14,883`. Видимые сообщения относятся к upstream dependency warnings. Это промежуточный прогресс, не успешная сборка.
- Для обоих jobs нужно получить терминальный статус. После этого проверить полный compiler output, package/IPA и artifact metadata.

## Реализация и устройство

- В overlay реализованы account-scoped локальные regex-фильтры и настройка подписи edited-сообщения. Модельный XCTest прошёл, но Swift app compile и функциональный запуск на iPhone ещё не подтверждены.
- Предыдущий IPA с upstream Telegram уже устанавливался пользователем через AltStore, но AyuGram overlay в него не входил. Его нельзя считать портом AyuGram.
- Windows не содержит локальный Xcode. Сборка выполняется бесплатными GitHub-hosted macOS runners, платные runners не подключались.

## Следующие проверки

1. Дождаться окончания текущего device и Simulator Bazel runs.
2. Исправить ошибки overlay/build и повторить сборки до успешной проверки IPA и Simulator package.
3. Скачать и локально расшифровать device artifact, переподписать его AltServer/AltStore, установить на iPhone и проверить AyuGram settings, regex filtering и edited mark.
4. Продолжить code-level аудит Android-функций и лицензий; портировать только допустимые функции с тестами и обновлением `PROGRESS.md` и `BLOCKERS.md`.
