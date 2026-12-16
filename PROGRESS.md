# AyuGram iOS — текущий статус

Обновлено: 2026-12-16

## Baseline и инфраструктура

- Закреплённые версии подтверждены через `git ls-remote`: Telegram-iOS `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` (`master`) и AyuGram4A `7013145676d36d82ee13c02a89f72097b7490dcd` (`rewrite`). SHA совпадают с HEAD соответствующих веток.
- Публичный репозиторий проекта: https://github.com/USTIKscam/ayugram-ios. Исходники upstream в проектный репозиторий не добавляются, они загружаются workflow по закреплённым SHA.
- Linux workflow `Source audit` успешно завершился, run `49756053630`. Проверены закреплённый AyuGram4A checkout и все 33 объявления настроек `AyuConfig` против `docs/ANDROID_FEATURES.csv`.
- Simulator workflow run `49757160194` подтвердил runner и конфигурацию, затем завершился ошибкой Bazel: upstream Make.py для `build` не передавал флаг отключения provisioning profiles для Simulator, поэтому Bazel искал отсутствующий `NotificationContent.mobileprovision`. В `.github/workflows/ios-simulator.yml` добавлен точечный runner-only патч, который вызывает предусмотренный upstream setter только для `debug_sim_arm64` и `release_sim_arm64`. Сам SHA исходников не меняется.
- Запуск `49758792841` завершился ошибкой Bazel через 33 минуты после успешного preflight и анализа графа. Лог показал `error: unexpected input file: "-j"` и `"2"` в генерации `WidgetItems_iOS14`: workflow активировал `--enableParallelSwiftmoduleGeneration`, а upstream `Make.py` добавил эти параметры как отдельные Swift входные пути. Опция убрана из Simulator workflow, YAML и diff проверены.
- Исправленный запуск `49788732606` на коммите `43c332b` прошёл preflight, полный checkout submodules и Bazel-анализ (1,412 пакетов, 95,352 цели). В live-потоке достигал `8,349 / 14,793` actions, после чего был остановлен до проверки и upload, чтобы не публиковать IPA с embedded API hash в публичном artifact. Это не ошибка Bazel. Simulator workflow теперь проверяет IPA на runner и удаляет временный файл без загрузки. Запуск baseline нужно повторить на обновлённом workflow.
- Workflow updates for public artifact privacy were published in commits `3fe356f` and `efae237`. New Simulator baseline run `49804533307` was dispatched from `main` and remains queued. After repeated checks, the GitHub Actions API still reports `queued` with no assigned runner, logs, or steps. Repository settings show no self-hosted runners. The public GitHub status page reports Actions operational. GitHub later cancelled the queued run after no runner was assigned. The run has no logs, build steps, or artifacts. A retry through the web form did not create a new run, so no additional queue was created. It verifies the package on the hosted runner, then deletes the IPA without upload. No artifact should be available from this simulator run.
- Device workflow шифрует IPA per-run AES-256-CBC и оборачивает ключ RSA-OAEP публичным workstation key перед artifact upload. Локальный decrypt helper проверен round-trip на случайном файле и сверяет оба SHA-256. Device IPA и AltStore импорт на телефоне пока не проверены. Workflow всё ещё ожидает signing assets, путь к IPA для последующей AltStore переподписи исследуется.
- `TG_API_ID` и `TG_API_HASH` внесены в GitHub Actions Secrets по прямому разрешению владельца. В аккаунте Telegram уже было API-приложение. `APP_BUNDLE_ID=com.ustikscam.ayugram` и `APP_URL_SCHEME=ayugram` сохранены как Actions variables. Bundle ID выбран по GitHub-имени владельца как временное уникальное значение.
- Симуляторный и физический workflows разделены. IPA, simulator install, запуск на iPhone и AltStore импорт пока не подтверждены.

## Аудит Android

- В закреплённом AyuGram4A найдены 33 литеральных ключа настроек в `AyuConfig.java`; автоматическая сверка проходит.
- Проверен поиск всех 28 объявленных boolean-полей `AyuConfig` по Java-коду: у каждого найдено хотя бы одно внешнее квалифицированное использование. Трассировка экрана настроек выявила баг ключа WAL: экран сохраняет `WALMode`, загрузчик читает `walMode`. Это отмечено в `docs/ANDROID_FEATURES.csv`.
- Проверены взаимодействия основных экранов настроек. Уточнены взаимные ограничения Ghost Mode, очистка флагов AyuState, пять областей сохранения медиа, destructive debug-действия базы и раздел AyuSync. Трассировка AyuFilter подтвердила call sites в диалогах, чате и DownloadController. Для каналов фильтр применяется даже при выключенном regexFiltersInChats, отдельного исключения рекламных сообщений в predicate не найдено. Подробности записаны в docs/SCREEN_MAP.md и docs/ANDROID_SOURCE_AUDIT.md.
- Пути всех 52 Android-файлов LICENSE/NOTICE/COPYING сверены с деревом. По заголовкам исправлены ошибочные метки AyuGram4A LICENSE и FFmpeg COPYING.GPLv2 на GPL-2.0, ExoPlayer COPYING.FDL — на GFDL-1.2. Для G.722 сохранён ручной разбор компонента CMU 1993. Proprietary submodule не включён в checkout и портирование.
- Кросс-платформенные функции приложения ещё не портировались. Базовая сборка Telegram-iOS должна пройти до начала портирования.

## Следующие этапы

1. Повторить simulator baseline после публикации защищённых workflow изменений, проверить итоговые логи и IPA-инспекцию на runner.
2. Разобрать upstream-путь к device IPA, совместимой с локальной AltStore подписью, без публикации секретов подписи.
3. После прохождения baseline начать ограниченное портирование, учитывая выводы Android-аудита.
4. Обновлять этот файл и `BLOCKERS.md` после каждого проверенного этапа.
