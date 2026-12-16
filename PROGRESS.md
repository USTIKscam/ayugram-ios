# AyuGram iOS — текущий статус

Обновлено: 2026-12-16

## Baseline и инфраструктура

- Закреплённые версии подтверждены через `git ls-remote`: Telegram-iOS `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` (`master`) и AyuGram4A `7013145676d36d82ee13c02a89f72097b7490dcd` (`rewrite`). SHA совпадают с HEAD соответствующих веток.
- Публичный репозиторий проекта: https://github.com/USTIKscam/ayugram-ios. Исходники upstream в проектный репозиторий не добавляются, они загружаются workflow по закреплённым SHA.
- Linux workflow `Source audit` успешно завершился, run `49756053630`. Проверены закреплённый AyuGram4A checkout и все 33 объявления настроек `AyuConfig` против `docs/ANDROID_FEATURES.csv`.
- Simulator workflow `iOS Simulator baseline` запущен, run `49757160194`. macOS runner фактически подтвердил `arm64`, macOS 27.0.1, Xcode 27.1 и Simulator SDK 27.1. На последней проверке выполнялась загрузка Telegram-iOS и подмодулей. Генерация конфигурации и компиляция ещё не начались.
- `TG_API_ID` и `TG_API_HASH` внесены в GitHub Actions Secrets по прямому разрешению владельца. В аккаунте Telegram уже было API-приложение. `APP_BUNDLE_ID=com.ustikscam.ayugram` и `APP_URL_SCHEME=ayugram` сохранены как Actions variables. Bundle ID выбран по GitHub-имени владельца как временное уникальное значение.
- Симуляторный и физический workflows разделены. IPA, simulator install, запуск на iPhone и AltStore импорт пока не подтверждены.

## Аудит Android

- В закреплённом AyuGram4A найдены 33 литеральных ключа настроек в `AyuConfig.java`; автоматическая сверка проходит.
- Аудит экранов, потребителей настроек и third-party licenses продолжается. Proprietary submodule не включён в checkout и портирование.
- Кросс-платформенные функции приложения ещё не портировались. Базовая сборка Telegram-iOS должна пройти до начала портирования.

## Следующие этапы

1. Дождаться завершения run `49757160194`; разобрать логи загрузки, Bazel и сборки, исправить workflow при первой ошибке.
2. При успешной сборке проверить Simulator IPA и артефакт. Затем выполнить первый ограниченный порт функций.
3. Уточнить допустимый путь получения device IPA для подписи AltStore. Собственные сертификаты Apple и provisioning profiles пользователя пока отсутствуют.
4. Обновлять этот файл и `BLOCKERS.md` после каждого проверенного этапа.
