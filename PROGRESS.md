# AyuGram iOS — текущий статус

Обновлено: 2026-12-16

## Baseline и инфраструктура

- Закреплённые версии подтверждены через `git ls-remote`: Telegram-iOS `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` (`master`) и AyuGram4A `7013145676d36d82ee13c02a89f72097b7490dcd` (`rewrite`). SHA совпадают с HEAD соответствующих веток.
- Публичный репозиторий проекта: https://github.com/USTIKscam/ayugram-ios. Исходники upstream в проектный репозиторий не добавляются, они загружаются workflow по закреплённым SHA.
- Linux workflow `Source audit` успешно завершился, run `49756053630`. Проверены закреплённый AyuGram4A checkout и все 33 объявления настроек `AyuConfig` против `docs/ANDROID_FEATURES.csv`.
- Simulator workflow run `49757160194` подтвердил runner и конфигурацию, затем завершился ошибкой Bazel: upstream Make.py для `build` не передавал флаг отключения provisioning profiles для Simulator, поэтому Bazel искал отсутствующий `NotificationContent.mobileprovision`. В `.github/workflows/ios-simulator.yml` добавлен точечный runner-only патч, который вызывает предусмотренный upstream setter только для `debug_sim_arm64` и `release_sim_arm64`. Сам SHA исходников не меняется.
- Запуск `49758792841` завершился ошибкой Bazel через 33 минуты после успешного preflight и анализа графа. Лог показал `error: unexpected input file: "-j"` и `"2"` в генерации `WidgetItems_iOS14`: workflow активировал `--enableParallelSwiftmoduleGeneration`, а upstream `Make.py` добавил эти параметры как отдельные Swift входные пути. Опция убрана из Simulator workflow, YAML и diff проверены.
- Исправленный запуск `49788732606` на коммите `43c332b` прошёл preflight, полный checkout submodules и Bazel-анализ (1,412 пакетов, 95,352 цели). В live-потоке достигал `8,349 / 14,793` actions, после чего был остановлен до проверки и upload, чтобы не публиковать IPA с embedded API hash в публичном artifact. Это не ошибка Bazel. Simulator workflow теперь проверяет IPA на runner и удаляет временный файл без загрузки. Запуск baseline нужно повторить на обновлённом workflow.
- Privacy workflow changes were published in commits `3fe356f` and `efae237`. Simulator runs `49804533307` (#4, `efae237`) and `49807503265` (#5, `d707208`) each ended about 15 minutes after dispatch without a runner or job steps. For #5, GitHub confirms the `build` job had no runner (`runner_id=0`), no logs, no steps, and no artifacts. Duplicate runs #6 and #7 were cancelled before execution. Thus the Simulator baseline has not been built or verified. The workflow is configured to verify then delete the IPA without uploading it.
- Device workflow шифрует IPA per-run AES-256-CBC и оборачивает ключ RSA-OAEP публичным workstation key перед artifact upload. Локальный decrypt helper проверен round-trip на случайном файле и сверяет оба SHA-256. Device IPA и AltStore импорт на телефоне пока не проверены. Workflow всё ещё ожидает signing assets, путь к IPA для последующей AltStore переподписи исследуется. Pinned upstream fake profile на commit `4334a025` проверен через CMS parsing: expiry `2026-10-30`, bundle `ph.telegra.Telegraph`, Team `C67CF9S4VU`; для AyuGram он непригоден.
- Добавлен отдельный `.github/workflows/ios-altstore-device.yml`: он использует публичный fake signing cert upstream, переписывает профили для временной сборки и шифрует device IPA для локальной переподписи AltStore. Две unit-проверки преобразования профилей и синтетическая проверка всех девяти профилей прошли. CMS-подпись на macOS, сборка IPA и переподпись AltStore пока не проверены.
- AltStore source audit: re-sign implementation requires a matching provisioning profile for the app and each embedded extension. Pinned Telegram target declares six iOS extensions plus the app, with WidgetRuntime conditional. AltStore documents the free-account limit of 10 App IDs per 7 days and 3 active apps. Required App Group entitlement is used by Telegram and Share, while Wallet/Passcode paths also consult group/keychain access. Personal Team signing compatibility and actual phone install remain unverified.
- `TG_API_ID` и `TG_API_HASH` внесены в GitHub Actions Secrets по прямому разрешению владельца. В аккаунте Telegram уже было API-приложение. `APP_BUNDLE_ID=com.ustikscam.ayugram` и `APP_URL_SCHEME=ayugram` сохранены как Actions variables. Bundle ID выбран по GitHub-имени владельца как временное уникальное значение.
- Симуляторный и физический workflows разделены. IPA, simulator install, запуск на iPhone и AltStore импорт пока не подтверждены.

## Аудит Android

- В закреплённом AyuGram4A найдены 33 литеральных ключа настроек в `AyuConfig.java`; автоматическая сверка проходит.
- Проверен поиск всех 28 объявленных boolean-полей `AyuConfig` по Java-коду: у каждого найдено хотя бы одно внешнее квалифицированное использование. Трассировка экрана настроек выявила баг ключа WAL: экран сохраняет `WALMode`, загрузчик читает `walMode`. Это отмечено в `docs/ANDROID_FEATURES.csv`.
- Проверены взаимодействия основных экранов настроек. Уточнены взаимные ограничения Ghost Mode, очистка флагов AyuState, пять областей сохранения медиа, destructive debug-действия базы и раздел AyuSync. Трассировка AyuFilter подтвердила call sites в диалогах, чате и DownloadController. Для каналов фильтр применяется даже при выключенном regexFiltersInChats, отдельного исключения рекламных сообщений в predicate не найдено. Подробности записаны в docs/SCREEN_MAP.md и docs/ANDROID_SOURCE_AUDIT.md.
- Пути всех 52 Android-файлов LICENSE/NOTICE/COPYING сверены с деревом. По заголовкам исправлены ошибочные метки AyuGram4A LICENSE и FFmpeg COPYING.GPLv2 на GPL-2.0, ExoPlayer COPYING.FDL — на GFDL-1.2. Для G.722 сохранён ручной разбор компонента CMU 1993. Proprietary submodule не включён в checkout и портирование.
- Кросс-платформенные функции приложения ещё не портировались. Базовая сборка Telegram-iOS должна пройти до начала портирования.

## Следующие этапы

1. Запустить новый AltStore device workflow на бесплатном публичном `xcode-27` runner и исправлять ошибки до получения зашифрованного IPA.
2. Импортировать IPA через AltStore Classic на целевой iPhone и проверить подпись, запуск и базовый вход.
3. После прохождения baseline начать ограниченное портирование, учитывая выводы Android-аудита.
4. Обновлять этот файл и `BLOCKERS.md` после каждого проверенного этапа.
