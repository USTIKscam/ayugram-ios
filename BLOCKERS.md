# Текущие блокеры
- 2026-12-20: Simulator run `50624029823` terminated on `NoUsage` for unused `accountUser` in the Stories owner action. The overlay patcher now normalizes the binding on repeat application; regression and full local suite pass. This fix has not yet been compiled by a new Actions run.
- 2026-12-20 12:18 UTC: Model workflow `50624029975` passed. Simulator `50624029823` is progressing through pinned source/submodule checkout after successful runner preflight. No new compile result yet.
- 2026-12-20 12:20 UTC: Исправление импорта опубликовано в `3546ca0`. Новый simulator run `50624029823` стартовал и пока проходит `Runner preflight`; результат Swift/Bazel ещё неизвестен. Поэтому baseline gate и device IPA остаются непроверенными.
- 2026-12-20 12:16 UTC: Simulator run `50615399497` завершился compile failure, не завис. Bazel обработал 11,736/14,792 действий и показал `cannot find 'AyuGramLocalFilterStore' in scope` в `StateReplay+Messages.swift`. Исправление добавляет `import SettingsModel`; upstream `TelegramCore/BUILD` уже содержит прямую зависимость от SettingsModel. Force overlay и профильные тесты проходят. Ошибка ещё не проверена новым Bazel run, поэтому simulator baseline и device IPA не готовы.
- 2026-12-20 12:14 UTC: Simulator run `50615399497` remains `in_progress` in GitHub Actions, but its latest retrievable Bazel log is stale at 11:51 UTC and `[8,274 / 14,792]`. The job has not reached simulator package verification; no IPA exists from this run. Recheck the same live job before deciding whether a retry is justified. Device IPA workflow is still pending baseline evidence.
- 2026-12-19: Обнаружена и исправлена Swift compile ошибка в `ChatEntityKeyboardInputNode`: преобразование Premium-гейта делало `accountPeerId` неиспользуемым (`Swift NoUsage`). Фикс и regression test готовы локально, `164` Python tests и source audit проходят. Текущие runs `50501309646` и `50504505334` не содержат исправления; требуется новый Simulator run.
- 2026-12-19: Новейший run `50504505334` успешно прошёл setup/preflight/source fetch/overlay/config и выполняет Bazel; предел 360 минут. Для старого `50487975590` последний лог от 14:30 UTC — `5,285 / 14,792`, та же Lean proof-check activity; точных компиляторных ошибок в полученной части лога нет. Текущий результат и устройство ещё не проверены.
- 2026-12-19: GitHub job `50487975590` still showed `in_progress` at 15:21 UTC, but its last available Bazel log remained `5,285 / 14,792` at 14:30 UTC. Current-source run `50501309646` also remained active without downloadable logs. Simulator and owner-device timeouts are now 360 minutes, and Simulator is triggered by pushes to `main`. The old runs still do not prove a successful app compile.
- 2026-12-19: Текущая проверка источников подтвердила закреплённые Telegram-iOS/AyuGram4A SHA. Главный blocker — полная Bazel-сборка `50501309646`: API показывает активный job без изменений с 14:52 UTC, endpoint логов отвечает `BlobNotFound`, поэтому причина/результат не видны. Нужен свежий доступный результат macOS build до device IPA и проверки AltStore.
- 2026-12-19: Исправлены account-local Premium video gates видеоаватара владельца и автора его сообщений, добавлен общий synchronous helper в AccountContext. Локальные source/model проверки проходят. Simulator Bazel run `50485374470` всё ещё собирает более ранний SHA `c9e02bb`, поэтому это исправление ожидает новой полноценной сборки; 159 regression tests и Android audit 33/33 проходят; overlay повторно применён. Simulator run `50487975590` на `a9ceca1` ожидает runner; device IPA и iPhone проверка не выполнялись. Старый macOS run `50485374470` продолжает Bazel-сборку upstream Opus после После 48 минут достигнуто 7,664/14,792 действий; идёт upstream WebRTC + Lean compile, видимых ошибок AyuGram нет.

- 2026-12-18: Отправка выбранного архива в Telegram теперь включает доступные вложения как новые сообщения с локальными файлами, а не только Share Sheet; пути ограничены архивом аккаунта. Нет исходных message IDs, поэтому оригинальные forward metadata/reply headers и альбомы не восстанавливаются. Upload/caption behavior не подтверждены компиляцией и устройством.

- 2026-12-18: В старом GitHub Actions логе на `9131ac0c…` обнаружен compile error `cannot find ayuGramLocalPremiumSignal in scope` в `ChatEntityKeyboardInputNode`. Helper перенесён в общий `AccountContext` Bazel module и dependency graph обновлён; source tests проходят. Исправление ещё не подтверждено компиляцией. Более новый опубликованный simulator run на `7ac95987…` отменён во время Bazel build, текущая workspace ревизия не запускалась на macOS.

- 2026-12-18: Локальное копирование архивных вложений подключено к обработчикам edit/delete и даёт отдельную запись для media-only сообщений. Сохраняются только уже закэшированные завершённые ресурсы до 20 MiB на файл и в заданных 30-дневном/100 MiB лимитах; сетевого скачивания нет. Python проверки проходят. Swift compile, MIME/тип файлов и фактический mediaBox removal lifecycle на iPhone не проверены.

- 2026-12-18: Добавлена account-local Premium поддержка для повторяющихся сообщений в ChatScheduleTimeController, включая реактивное обновление выбора периода. Исходный тест и патчер проходят. Это только UI; серверная проверка Telegram остаётся authoritative, а macOS Bazel compile и интерактивная проверка iPhone отсутствуют. Реестр Premium остаётся PARTIAL, поскольку в остальных экранах ещё есть server-only gates и требуется полный аудит.

- 2026-12-18: В Ghost Mode теперь сохранена отдельная серверная операция `markDialogUnread`, когда локальный cloud read state имеет `markedUnread`; обычная история/read receipts остаются подавленными, а явно разрешённый `markReadAfterSend` проходит отдельно. Source/idempotency тесты и статический Android audit проходят. Не подтверждены компиляция Swift/Bazel, фактическое состояние диалога после этой комбинации на сервере и поведение устройства. Поэтому весь Ghost Mode пока нельзя считать проверенным.

- 2026-12-18: Известные Cloud content read receipts, personal-mention actions, reaction/poll actions, live-location receipts, Mark All Chats, legacy/Core read-state и pending thread reads подавляются без отложенной отправки. `markDialogUnread` сохранён отдельной операцией для `markedUnread`; Android статический audit и 106 Python-тестов проходят. Остались аудит дополнительных updates/state-machine путей, Swift/Bazel compile и runtime/device сценарии. Локальные тесты не заменяют Swift compile.

- 2026-12-18: Lean и legacy read-state pushes, включая thread queue, теперь локально settle-ятся без RPC; `.Push(_, true)` оставлен для явного dialog `markReadAfterSend`. Остались read-reaction/poll, уже существующие pending content receipts и `AccountViewTracker` content receipts, а также проверка `markDialogUnread`/unread state parity. Новые Core Swift изменения не прошли macOS/Bazel compile. Полный Ghost Mode пока не готов к baseline gate.

- 2026-12-18: Cloud `readMessageContents` не ставится в очередь при Ghost Mode; Lean sync core и legacy peer read-state pushes локально settle-ятся без RPC. Сохраняется исключение `markReadAfterSend`. Остались legacy PendingThreadReads, read-reaction/poll receipts, `AccountViewTracker` content receipts и проверка `markDialogUnread`/unread state parity. Ghost Mode пока не прошёл Swift/Bazel compile или устройство.

- 2026-12-18: Ghost Mode read suppression пока устроен как hold/resume: Legacy и Lean sync операции остаются pending и могут быть отправлены после включения read receipts. Android upstream подавляет read RPC и локально завершает соответствующий sync, возвращая synthetic `affectedMessages(pts: -1, pts_count: 0)`. Нельзя просто завершить ожидающий сигнал в общей gate: операции имеют разные postbox/state-machine инварианты; требуется отдельная обработка push операций, Secret Chat one-shot TTL permit и `markDialogUnread`, а также проверка `readMessageContents`/discussion paths. До такого source-level аудита matching Android drop semantics не подтверждён.

- 2026-12-17: Актуальный XCTest прошёл (`49921592825`). Device run `49922074515` теперь выполняет Bazel `release_arm64` после успешных профилей/config; Simulator run `49922385768` проходит pinned checkout. Новая IPA и simulator baseline пока не подтверждены. SHA обеих upstream-веток повторно проверены `git ls-remote` и актуальны. Android feature matrix по-прежнему содержит в основном не реализованные или ограниченные по ТЗ функции.
- 2026-12-17: Оба job сейчас реально исполняют Bazel. REST endpoint логов для текущих незавершённых jobs отвечает `BlobNotFound`, поэтому читаем статус шагов и запросим полные логи после завершения этапа/job. Это ограничение наблюдаемости, не build failure.
- 2026-12-17: Live UI показывает прогресс обоих job: device `3,249/14,883`, Simulator `2,513/14,793`; в последнем срезе нет compiler errors, только upstream warnings. Блокер — длительная чистая Bazel-сборка. Текущих итогов и IPA ещё нет.
- 2026-12-17: Последние значения live Bazel logs — device `3,423/14,883`, Simulator `2,875/14,793`, оба увеличились; пока только upstream dependency warnings. Блокер остаётся временем чистой первой сборки, а не неподвижным процессом.
- 2026-12-17: Live logs двигаются: device `4,082/14,883` (долгий upstream TDLib action), Simulator `3,117/14,793` (Lean proof checks). Compiler errors overlay не видны. Первая чистая Bazel компиляция занимает продолжительное время; build packages не произведены.
- 2026-12-17: Device теперь `5,235/14,883` (Rust/WebP), Simulator `3,182/14,793` (Lean proof-check), оба активны. Нет видимых overlay errors. Основной предел сейчас — длительность upstream чистой сборки.
- 2026-12-17: По live UI device достиг `5,547/14,883` с FFmpeg genrule, Simulator `3,253/14,793` с долгим Lean proof-check. Jobs около 35 минут в Bazel и активны. Ошибок AyuGram пока не видно.
- 2026-12-17: Device теперь примерно `6,106/14,883` (TelegramUI Swift/WebRTC), активен. Simulator сохраняет `3,253/14,793` и около 40 минут проверяет большой Lean target; статус job in_progress, ещё в пределах timeout. Не классифицировать как failure до terminal status.
- 2026-12-17: Simulator вышел из длинного Lean proof-check и собирает upstream `libdav1d`/FFmpeg; device проходит Lean proof warnings. Оба jobs в progress, видимых AyuGram errors нет. До app target/package остаётся ждать.
- 2026-12-17: Live logs показывают device около `9,136/14,883` Bazel actions, Simulator занимается `libdav1d` C compile. Обе сборки активны, статус terminal не получен, IPA отсутствует.
- 2026-12-17: Примерно через час выполнения оба run всё ещё активны. Проверить compile результат можно только после завершения Bazel target; timeout workflow — 180 минут.
- 2026-12-17: Device compile прошёл прежний диапазон медленного Lean stage и выполняет SyncCoreExport bindings около строки 10,908 log. Simulator и device jobs по-прежнему in_progress.
- 2026-12-17: Обновлённая job API проверка подтверждает обе активные Bazel сборки около половины 180-minute timeout. Результатов пока нет; длительность upstream Lean/toolchain — единственный текущий технический барьер.
- 2026-12-17: Device live log после ~1h55 показывает продолжающиеся Swift/Lean/WebRTC VP9 actions, текущий Bazel graph около `8,371/14,883`. Workflow remains active; число действий может относиться к очередному подзапуску Bazel. Simulator также active. Terminal result пока отсутствует.
- 2026-12-17: Device job превышает 2 часа и по-прежнему исполняет Lean/VP9 actions (`8,375/14,883` в текущем графе). Остаётся менее часа до штатного 180m timeout, terminal result нет. Simulator run также ещё активен.
- 2026-12-17: На следующем срезе оба runner jobs всё ещё active после 2h08; device виден в длительном Lean/VP9 участке без новых ошибок. Около 52 минут до workflow timeout. Пока это медленный job, а не установленный failure.
- 2026-12-17: Device live log не изменился за следующие 5 минут, остаётся в Lean/VP9 action; job API всё ещё in_progress. Возможен action stall, но workflow timeout ещё впереди (~41m).

- 2026-12-17: Исправление Swift closure проверено актуальным XCTest `49921592825` (success). Device workflow `49922074515` на SHA `cfaf0a5` сейчас выполняет pinned-source checkout; Simulator baseline `49922385768` queued. Обе app-сборки и gate ещё не завершены, IPA для новой AyuGram-сборки отсутствует.

- **IPA всё ещё baseline Telegram.** В overlay добавлены regex-фильтры и account-scoped подпись изменённого сообщения; последним изменением фильтр расширен на предпросмотры. Установленный IPA собран без этих изменений. Simulator run `49882308701` работает в checkout на более раннем SHA, до изменения предпросмотров. На текущем SHA `0823e8df7ad4f5e80c8be55defc931041c5c72b1` device IPA run `49885182173` ожидает runner. Дальше требуется compile, затем скачать и локально расшифровать IPA и переподписать AltServer.
- **AltServer подпись и устройство.** Установка IPA подтверждена сообщением пользователя, но подпись и cold-launch не проверены системным отчётом. Следующую AyuGram-сборку проверим отдельно. GitHub device artifact содержит временные upstream profiles, поэтому перед установкой его нужно снова локально подписать AltServer.
- **Аудит и ограничения портирования.** В Android найдены 33 настройки. Матрица содержит 50 функций, и большинство ещё не портированы. По уточнению владельца конечная цель включает Ghost Mode, sponsored-message visibility, локальную историю/TTL и local Premium-поведение. Для каждой из этих групп требуется source trace, iOS-реализация и явная фиксация технических/API рисков. Закрытые AyuMessageUtils/AyuHistoryHook не доступны, их поведение нужно реализовывать независимо по публичным callsites. AyuSync backend и лицензии G.722 остаются отдельными незакрытыми аудитами.
- **Swift/iOS-проверки.** Swift package tests прошли на Xcode 27.1 в runs `49877624662` и `49881562167`; оба были до кеша и списка предпросмотров. Актуальный XCTest `49885062488` на SHA `0823e8df7ad4f5e80c8be55defc931041c5c72b1` ещё queued. Simulator run `49882308701` выполняет pinned checkout; свежий device IPA run `49885182173` также queued. Новым кодом пока не завершён ни XCTest, ни app Bazel compile. После этих проверок нужна установка и проверка на iPhone.
- **Конфиденциальность API hash.** Ранее технический accessibility-вывод страницы GitHub случайно содержал значение API hash. Оно не попадало в Git, публичный репозиторий или Actions logs и было сохранено в Actions Secrets с разрешения владельца. Не выводить и не повторять секрет; перед дальнейшим распространением проверить возможность его ротации в Telegram.
- **Лицензии.** Для G.722 остаётся ручная проверка условий CMU 1993 и того, включается ли этот код в продуктовую сборку. Proprietary submodule исключён из checkout и портирования.

- Матрица содержит 50 строк, включая 33 ключа настроек и 17 функций README. Только 5 ключей и README-фильтр сейчас помечены `IMPLEMENTED_UNVERIFIED`, одна функция `PARTIAL`. Это не функциональный паритет. README-функции остаются в основном source-level claim, пока для каждой не найдены code consumers/runtime evidence.

- 2026-12-17 15:54 UTC: Владелец уточнил, что ограничения первой тестовой сборки не должны ограничивать целевой порт. Мастер-промпт обновлён для полного публичного порта AyuGram A–Z с поиском нативных iOS-альтернатив и явной фиксацией рисков/платформенных пределов. Остаются обязательными собственные API credentials, лицензирование и исключение закрытого proprietary-кода. Технический блокер проверки текущего Swift-кода — бесплатный GitHub macOS XCTest job `50091932837` всё ещё queued, локального Swift/Xcode нет. Целевой порт и IPA остаются незавершёнными.
- 2026-12-17 16:00 UTC: Добавлена первая настройка Ghost Mode для текущего foreground online-status update. Остальные части Ghost Mode — read receipts, typing/upload progress и offline-after-online — ещё не реализованы. Новый код пока прошёл только Python overlay/model tests и статические overlay checks; Swift/Bazel compile не подтверждён, так как XCTest job всё ещё queued. Не выпускать или устанавливать IPA с этой функцией до успешной сборки и проверки.
- 2026-12-17 16:02 UTC: XCTest run `50091932837` больше не queued, он `cancelled` до старта шагов; compile результата нет. Текущие изменения ещё не отправлены в GitHub, поэтому нужен новый commit/push для актуальной macOS-проверки. Device run #11 остаётся активным на старом SHA и не содержит online-status switch.

- На момент последней проверки GitHub API simulator run `49882308701` всё ещё выполнял Bazel на старом SHA `e1361d7340a7a499474b2d208ba8c8e38173d54b`, а актуальные XCTest `49885062488` и device IPA `49885182173` ожидали runner без job steps. Требуется доступность GitHub-hosted macOS runner. Платный self-hosted runner не подключается.

- Simulator Bazel baseline `49882308701` получил runner и проходит compilation actions. Последний просмотр GitHub UI показывал `3,049 / 14,793` действий, только upstream/toolchain warnings. Сборка старого source commit `e1361d7`, поэтому не проверяет chat-list preview patch. Актуальные workflow на `0823e8d` ещё queued.

- Simulator job `49882308701` достиг `4,011 / 14,793` actions, сейчас компилирует Rust toolchain dependency `uniffi_bindgen` (108 files). Полная Bazel-цель остаётся в пределах 180-minute job timeout, но длительность этого первого clean build высока. App-target integration и текущий overlay ещё не проверены.

- Live log Bazel run `49882308701`: analyzed `1,412 packages / 95,354 targets`, выполнено `4,363 / 14,793` actions. Сейчас продолжается сборка зависимостей. Показаны upstream warnings, overlay compilation ещё впереди.

- Device IPA run `49885182173` на текущем overlay SHA `0823e8d` завершился без job start из-за недоступного hosted runner (`The job was not acquired by Runner of type hosted even after multiple attempts`). Артефакта и build logs нет. XCTest `49885062488` был cancelled до начала job. Это инфраструктурный статус, не результат компиляции; потребуется повтор после долгого simulator run.

- Simulator Bazel сейчас `5,508 / 14,793` actions. Долгое выполнение third-party multimedia toolchain продолжается без ошибки, но source integration tests не достигнуты.

- Simulator job остаётся активным и прогрессирует: `6,082 / 14,793` actions, текущий этап — upstream FFmpeg. До overlay compile и проверки package ещё не дошёл.

- Bazel перешёл к Swift module compilation после FFmpeg: `//submodules/Display:Display`, `6,673 / 14,793` actions. Пока это upstream module, overlay интеграция ещё ожидает compile.

- Bazel достиг `7,223 / 14,793` actions, уже компилирует TelegramUI Swift modules. Новых ошибок нет; AyuGram integration targets ещё не завершены.

- Bazel упёрся в длительную компиляцию крупного upstream Postbox module, около 231s текущего action при `7,699 / 14,793`. Процесс живой, ошибок пока нет, время job продолжает расходоваться.

- Postbox module завершился, но build продолжает крупные upstream/toolchain targets. Сейчас `7,969 / 14,793`, активна Lean dependency; AyuGram integration compile ещё не началась.

- Simulator Bazel job выполняется более часа и сейчас занят Lean-файлом `TelegramCore/SyncCore/Proofs/History/Safety.lean`; найденные сообщения — linter warnings, не ошибки. До результата приложения ещё не дошёл, поэтому дальнейшая доступность runner зависит от завершения или 180-minute timeout текущего job.

- Bazel продвинулся до `8,465 / 14,793`, компилирует TelegramUI RichTextEditor после Lean dependency. Ошибок в видимой части лога нет, интеграция AyuGram всё ещё не завершена.

- 2026-12-17: GitHub job `49882308701` остаётся active более 1.5 часов в Bazel, без API conclusion. Это длительность free `xcode-27` runner, не платный сервис. Исправления кода пока невозможны без результата compile. Актуальные device/model tests на последнем source commit не прошли из-за отсутствия runner.

- Исправлен статус XCTest `49885062488`: это не cancelled, а `Failure` после 15 минут попыток, вызванный тем же GitHub hosted runner acquisition error, что и device run #3. Ни тестовый, ни build job не стартовал; повторить оба после simulator run.

- Simulator Bazel логи не обновлялись с `2026-12-16T20:51:04Z` (`8,887 / 14,793`), хотя job остаётся `in_progress`. В этот момент шла компиляция Lean `SyncCoreExport` и WebRTC. По состоянию 00:39 MSK тишина длится 48 минут. Ошибок нет, но невозможно проверить, продолжает ли worker исполняться. Ожидаем до штатного 180-minute timeout и затем повторим более узкие тесты/сборку после освобождения runner.

- 00:45 MSK, 2026-12-17: Bazel job #9 не выдаёт новые логи 54 минуты после начала WebRTC `sctp_transport.cc` (`8,887 / 14,793`). Ошибок нет, но action stall вероятен. Продолжаем до job timeout около 01:28 MSK, после чего повторим актуальный model tests/device build. Платные машины не запускались.

- Simulator job #9 сейчас 2h43m из 3h; Bazel не выдаёт logs около 80 минут с WebRTC `sctp_transport.cc`. Job API активен. Ожидается 180-minute timeout примерно в 01:28 MSK; далее потребуется диагностика/повтор на актуальном commit.

- Simulator baseline #9 больше не active. Он завершился с двумя Swift compile errors в AyuGram screen, код исправлен. Повторный XCTest запустится от push overlay file; повторный Simulator/device build требуется на исправленном commit. Предыдущие run #3 и #10 не запускались из-за hosted runner acquisition error. Локальный компьютер не содержит Swift/Xcode.

- 2026-12-17: Исправление ошибки `ChatHistoryListNode.swift` отправлено в `36767ae`; новые device (`49948238909`) и simulator (`49948325721`) jobs запущены. Пока не известно, пройдут ли компиляция и упаковка IPA. Предыдущий simulator `49922385768` отменён из-за заведомо того же дефекта. Ждём вывод свежих сборок.

- 2026-12-17: Device (`49948238909`) и Simulator (`49948325721`) jobs запущены и в Bazel. Активные логи пока недоступны через GitHub API, поэтому вывод компилятора ещё не проверен. Ждём завершения сборок.

- 2026-12-17: Live UI device job `49948238909` прошёл preflight и overlay, Bazel достиг `2,142 / 14,883`; только предупреждения upstream. AyuGram Swift compilation ещё не достигнута. Simulator job `49948325721` тоже собирается. Ошибки/IPA пока не подтверждены.

- 2026-12-17: Device run `49948238909` завершился Swift compile failure: refresh-поток ссылался на `localMessageFilter` до объявления. Поправлен порядок вставки в overlay. Активный simulator run `49948325721` был начат до этой правки и может завершиться той же ошибкой. Следующий device build ещё нужно запустить и проверить.

- 2026-12-17: Device run `49969935843` запущен на исправленном commit `f6b5d2d`. Ждём Swift compile и IPA verification. Simulator `49948325721` всё ещё выполняется на ошибочном commit `36767ae`, затем будет разобран отдельно.

- 2026-12-17: Simulator `49948325721` завершился тем же compile failure на старом commit `36767ae`, что ожидалось. Исправленный device run `49969935843` находится в Bazel step после успешной подготовки. Ждём результата.

- 2026-12-17: Текущий device IPA run 49969935843/job 154025425268 остаётся in_progress спустя ~47 минут. Все setup steps успешны, Bazel выполняет чистую сборку примерно на 7,141/14,883; app verification/upload не начались. Полные job logs пока недоступны (BlobNotFound до завершения). Ожидается результат; ошибок новой AyuGram Swift-компиляции пока не наблюдалось.

- 2026-12-17: Повторная проверка run 49969935843 подтверждает in_progress, нет артефактов, сборочный шаг активен; GitHub REST не отдаёт активные job logs (404/BlobNotFound). Закреплённые upstream SHA повторно сверены и актуальны. Источник Make.py содержит upstream параметры отключения расширений и provisioning profiles, однако фактическое принятие IPA AltStore остаётся непроверенным.

- 2026-12-17: Найден локальный blocker выдачи IPA: приватный ключ для зашифрованного артефакта отсутствовал. Старую RSA public key pair восстановить нельзя. Новая RSA-3072 пара создана и round-trip проверен, приватная часть хранится локально вне репозитория с ограниченным ACL. Коммит обновлённого public key нужен для следующей IPA-сборки. Device run #6 продолжает compile на старом ключе и его encrypted artifact непригоден для этой машины; simulator baseline #12 выполняет pinned checkout.

- 2026-12-17: Simulator baseline #12 49976751323 прошёл preflight/checkout/overlay/config и выполняет Bazel build. Device #6 49969935843 выполняет Bazel build на старом зашифровочном ключе; его артефакт невозможно восстановить локально, поэтому он служит только проверке компиляции. Новая ключевая пара проверена и закоммичена в 3fc1dc0; нужен новый device build после результата текущего compile.

- 2026-12-17: Live UI device #6 49969935843 спустя ~1h14 показывает только [4%] Building C object после анализа графа; Swift overlay ещё не достигнут, IPA нет. В видимом логе ошибок нет. Simulator baseline #12 49976751323 также выполняет Bazel. Device #6 ссылается на отсутствовавший старый private key, поэтому зашифрованный артефакт будет непригоден; ключевая пара восстановлена для следующего device run.

- 2026-12-17: Device run #6 elapsed ~1h35m and remains in upstream SVT-AV1 CMake compilation (visible 2–4% object progress), before AyuGram Swift targets. No sampled compiler error, but substantial work remains within the 180m limit. Simulator baseline #12 is still running Bazel after ~45m. Await terminal outcome; no IPA/artifact exists.

- 2026-12-17: Device run #6 и Simulator #12 всё ещё выполняют Bazel. Live output продвигается (device дошёл до Swift/upstream targets, simulator около 74% текущей C-зависимости), но оба run остаются in_progress. Ошибка проекта пока не наблюдалась в видимых фрагментах, проверка AyuGram compile и выдача IPA впереди. Device #6 создан до замены локального RSA public key, его артефакт нельзя расшифровать этим компьютером даже при успешной сборке. Следующий пригодный device run должен использовать новый ключ.

- 2026-12-17 08:34 MSK: Следующий device run #7 `49984728439` подтверждён в статусе Queued на `main`; текущий #6 всё ещё занимает сериализованную device concurrency group. Артефакта для текущих исправлений пока нет. Успешный IPA из run #1 относится к раннему commit `c186b49` и не является проверенным артефактом актуального портирования. Требуется дождаться run #6 и #7, затем исследовать IPA и проверить установку/запуск на iPhone.

- 2026-12-17: Device #6 продвинулся от SVT-AV1 к Yasm (~88% зависимости), далее к JPEG/TurboJPEG (~48% в новом видимом фрагменте); эти проценты относятся к разным сторонним targets, а не общему проценту приложения. Simulator #12 достиг ~84% WebP DSP targets. Ошибок в видимых фрагментах нет, но общий baseline gate не пройден. Run #7 ожидает сериализованную device очередь; артефакта на актуальном RSA key пока нет.

- 2026-12-17: Свежие live logs подтверждают активные действия, а не только старый статус: device #6 на `3,406 / 14,883` Bazel actions (Abseil compile), simulator #12 на `2,264 / 14,793` (FlatBuffers CMake/genrule). Оба ещё далеко от завершения и не проверили AyuGram targets. Следующий device #7 всё ещё queued. IPA для текущего port и проверка на iPhone отсутствуют.

- 2026-12-17: Device and simulator live logs continue advancing through upstream dependencies. Device output has reached later C/C++ toolchain targets and Swift/iOS availability warnings; simulator is compiling TelegramCore Lean files with non-fatal linter warnings. These observations do not verify project overlay compilation. IPA verification steps are still pending; device #7 remains queued.

- 2026-12-17: Latest device live log reaches ~4,799 lines, compiling VP8/VP9/libvpx sources; simulator log shows ongoing Lean proof checks with lint warnings. No target overlay result yet. GitHub API continues to report #6/#12 in_progress and #7 pending. IPA output and device install test remain absent.

- 2026-12-17: Live logs двигаются дальше: device #6 до ~5,597 (FFmpeg headers), simulator #12 до ~2,400 (Lean proofs). Оба продолжаются, #7 ожидает сериализованную очередь. До окончания build step IPA отсутствует, overlay build result ещё не подтверждён.

- 2026-12-17: Device live output now shows TelegramCore Lean checks; simulator has reached `2,997 / 14,793` actions, also in Lean/Abseil compile. Viewed output contains warnings but no fatal error. Both runs remain incomplete, device #7 queued, IPA and iPhone install verification absent.

- 2026-12-17: Device #6 продолжает длительную сборку зависимостей без подтверждения AyuGram target и IPA. Simulator #12 при повторной проверке всё ещё отображает 2,997/14,793 actions без новых строк, что требует повторного наблюдения для отличения медленного/stalled worker от обновления UI. GitHub REST API запросы сейчас ограничены rate limit, поэтому статус run #7 не перепроверен через API. IPA, установка и запуск на iPhone не подтверждены.
- 2026-12-17 05:43 UTC: Device runner log appears stalled or delayed: the active job API remains in_progress, while its downloadable log's newest event is 68 minutes old at 7,304/14,883 actions. Do not infer completion or restart while API says active. Simulator #12 has newer output through 3,648/14,793 at 05:16 UTC and remains active. Device IPA #7 is still pending behind run #6. Both builds have 180-minute job timeouts; wait for authoritative terminal status or newer log output before deciding recovery. GitHub API calls are available through the connected GitHub integration.
- 2026-12-17: Baseline gate всё ещё не пройден. Параллельный аудит подтверждает 33/33 конфигурационных ключа, но покрытие Android не исчерпывает runtime/navigation; G.722 third-party terms не разрешены, AyuSync backend отсутствует в источнике, proprietary AyuGram module не доступен. Дистрибуционный license review и запуск актуального iOS overlay остаются обязательными.
- 2026-12-17 06:03 UTC: Repeat polling of the same active jobs after 10 minutes returned unchanged log snapshots and unchanged in_progress statuses. Device output has been stale about 88 minutes, simulator about 47 minutes. This could be a long-running Bazel action or delayed log publication, so it is not classified as terminal. Continue monitoring until new output or the configured 180-minute timeout.
- 2026-12-17 06:30 UTC: Device compile/package path has now passed once, including IPA structural/signature verification and successful artifact upload. That artifact cannot be delivered because it was encrypted with a retired public key. Current-key device run #7 is active and is the candidate deliverable. Simulator baseline #12 is still running with no newer published logs. The device build proof is meaningful but the baseline gate and on-phone install remain incomplete until simulator evidence and a decryptable current artifact are obtained.
- 2026-12-17 06:46 UTC: В текущем очередном device workflow обнаружен source-level defect в branding patch: правился AppNameInfoPlist, но основной app target берёт display name из TelegramInfoPlist. Исправление и обязательная IPA plist-проверка внесены после старта #7, поэтому нужен следующий device run на новом commit. Simulator #12 всё ещё не завершён; его baseline доказательство ожидает terminal job outcome.
- 2026-12-17 06:51 UTC: Исправленная branding/device IPA сборка #8 создана и ожидает serial device очередь после #7. #7 собран из исходника до поправки app display name. Simulator #12 всё ещё не завершён. Нужны completion текущих job, выход нового зашифрованного IPA, локальная расшифровка RSA, AltStore-переподпись и тест на телефоне.

- 2026-12-17 10:05 MSK: Проверка браузера и Actions API: simulator baseline прошёл, но актуальная device-сборка #7 ещё выполняет Bazel, её логи GitHub пока не отдаёт. Branding run #8 ожидает serial queue. IPA, расшифрованный текущим локальным ключом, не получен; установка AyuGram на iPhone не подтверждена. Продолжить мониторинг #7, затем #8 и проверить артефакт/запуск.
- 2026-12-17 10:07 MSK: В GitHub Actions UI подтверждён живой прогресс run #7 на ~6,650/14,883 Bazel actions. Это не готовый IPA. Отдельная branded run #8 ожидает очередь. Ждать device build outcome и затем взять артефакт #8 для дешифрования/проверки имени приложения.
- 2026-12-17 10:18 MSK: Live log API снова отдаёт хвост run #7 (UTC 07:14); последний видимый source — Lean SyncCoreExport, только upstream warnings. Job остаётся активным, но опубликованный action counter не сдвинулся с ~6,665/14,883. Повторно проверять job и logs до терминального результата/таймаута; workflow #8 не отменять.
- 2026-12-17 10:28 MSK: Device Bazel run #7 продвинулся с ~6,665 до ~7,454 из 14,883 действий. Сборка продолжается. Артефакта пока нет, #8 ждёт очередь.
- 2026-12-17 10:48 MSK: Device #7 всё ещё in_progress, но последний доступный Bazel log старше 30 минут на 7,454/14,883. Job runtime около 88/180 минут. Продолжить мониторинг того же run; не перезапускать при одном stale log snapshot. Артефакта нет, run #8 в очереди.
- 2026-12-17 11:04 MSK: Повторная проверка не дала нового Bazel output: run #7 активен, logs stale ~50 минут на 7,454/14,883, runtime ~104/180 минут. Это всё ещё наблюдение активного job, не подтверждённый сбой; IPA отсутствует, #8 ждёт очередь.
- 2026-12-17: README-A12 About metadata UI is implemented in source but unverified. It requires the next device build and on-phone display check. The active device run #7 predates this change; #8 is branding-only and queued.
- 2026-12-17 11:22 MSK: Текущий source commit `22b1609` содержит About metadata UI. Device workflow #9 поставлен в очередь на этот SHA. Старый pending #8 отменён GitHub concurrency при добавлении #9, так как группа хранит только одну ожидающую задачу. Model tests #12 тоже queued. Активный device #7 всё ещё без новых логов около 68 минут и близок к 180-минутному timeout; дождаться authoritative outcome.
- 2026-12-17 11:38 MSK: Коррекция предыдущей оценки: 180-минутный лимит действует с начала job, не с начала workflow. UI показывает 2h18m у job, около 42m до лимита. Ничего не отменяли. Run #7 in_progress, Bazel log stale с 7,454/14,883; #9 ожидает.

- 2026-12-17: Для текущей проверки iPhone не обнаружен Windows PnP enumeration, поэтому пока нельзя подтвердить установленное приложение или проверить его экран на устройстве. AltServer запущен, но устройства в списке нет. Повторить проверку после подключения/доверия этому ПК. Основной технический блокер прежний: branded device build #9 активен, IPA ещё не создан.
- 2026-12-17: iPhone подключён и обнаружен Windows PnP, AltServer работает. На данный момент #9 прошёл source fetch, overlay и config, но IPA ещё компилируется. Установку AyuGram нельзя выполнить до появления и проверки IPA.
- 2026-12-17: Run #9 продвигается (live Bazel counter `3,495 / 14,883`, TDLib/OpenSSL CMake configuration), ошибок в просмотренном хвосте нет. Длительная upstream-компиляция продолжается. IPA ещё не сформирована и её локальный путь отсутствует.
- 2026-12-17: Branded run #9 продолжает активную Bazel-компиляцию, около `5,819 / 14,883` действий в Lean proofs. IPA и артефакт пока отсутствуют; ожидать завершения compilation, затем проверить имя/Bundle ID/подпись и передать IPA в AltStore.
- 2026-12-17: Device run #9 активно продвигается, `6,570 / 14,883` Bazel actions, текущая зависимость — arm64 FFmpeg 8.1.2. Ошибок в просмотренном логе нет; IPA пока ещё не существует, поэтому пути для пользователя пока нет.
- 2026-12-17: Run #9 продолжает активную компиляцию, `7,653 / 14,883` actions (TelegramUI Swift, WebRTC). Наблюдаются upstream warnings, фатальная ошибка в последнем фрагменте не выявлена. IPA пока не опубликована.
- 2026-12-17: Уточнено по полному job log API: run #9 дошёл до `8,443 / 14,883`, WebRTC/OPUS. В опубликованных 13,043 строках фатальных/FAILED маркеров нет. IPA ещё не сформирована; продолжается device Bazel build.
- 2026-12-17 10:29 UTC: Последний опубликованный run #9 log stale ~15 минут на 8,443/14,883, однако GitHub job остаётся `in_progress`; job timeout 180 минут. Сборку не отменяли. IPA нет до завершения build and package stages.
- 2026-12-17: Swift filter model tests #12 для целевого SHA прошли успешно. Основная device сборка #9 всё ещё активна, но опубликованный log stale на 8,443/14,883 с 10:14 UTC; IPA не появилась. Требуется дождаться status/log update или configured job timeout.
- 2026-12-17 11:26 UTC: Device runner #9 remains active 138 minutes into the job, with stale build log at 8,443/14,883 for ~72 minutes and zero artifacts. Configured timeout is 180 minutes. Continue waiting for status change; no IPA path yet.
- 2026-12-17 12:12 UTC: Device run #9 conclusively timed out/cancelled at 180 minutes. Full terminal log confirms Bazel reached `14,783 / 14,883`, compiling TelegramUI Swift modules, before GitHub cancelled it. No compiler error and no artifact. The timeout is insufficient for this clean arm64 build. Workflow changed locally to 360 minutes; it must be validated, pushed and dispatched before an IPA path exists.
- 2026-12-17 12:14 UTC: Новый device run #10 (`50050336597`) запущен на commit `a956b5f` с timeout 360 минут. Job подтверждён как `in_progress` на Runner preflight. Требуется пройти повторную сборку, проверку/шифрование IPA и загрузку артефакта, затем расшифровать и установить на iPhone.
- 2026-12-17 12:36 UTC: Run #10 live UI confirms forward motion through TDLib generation and CMake compilation (visible target group ~76%). Upstream script reports `sysctl: command not found`, then continues with `cmake --build`; no terminal build error observed. Still in `Build arm64 device IPA`; package verification and artifact absent.
- 2026-12-17 12:48 UTC: Run #10 remains in the arm64 Bazel build at `5,638 / 14,883`; TelegramCore Lean proof checks are running. This is verified progress from the live Actions UI. No package or artifact yet, so local IPA path and iPhone installation remain outstanding.
- 2026-12-17 12:57 UTC: Device run #10 verified live at `6,864 / 14,883` actions, compiling Lean proof modules. No visible build-stopping error; still no IPA or artifact. Remaining work includes the rest of the Bazel build, IPA verification/decryption, AltStore import, and iPhone launch test.
- 2026-12-17 13:11 UTC: Device run #10 remains active, with live Bazel progress near 7,850/14,883 and no visible fatal error. The workflow has not reached IPA packaging or upload. There is no new IPA to decrypt or install yet. Continue monitoring run #50050336597 rather than starting a duplicate build.
- 2026-12-17 13:22 UTC: GitHub confirms the device run is still active and has no uploaded artifact. A current log snapshot is temporarily unavailable (active logs endpoint 404, Chrome tab refresh timed out). Last confirmed live counter was ~7,850/14,883. Keep the existing run under observation; IPA remains unavailable.
- 2026-12-17 13:25 UTC: Active-job log retrieval works again, though its newest Bazel line is stale at 7,690/14,883 (13:05:31 UTC). The live page had shown ~7,850/14,883 earlier. Job remains in progress, package steps pending, and no artifact exists. No actionable compiler failure is present in the retrieved tail. Waiting for fresh logs or a terminal run result.
- 2026-12-17 13:37:19 UTC: Live Actions log advanced to 7,717/14,883 Bazel actions from 7,690; the same TelegramCore axiom check is still running. No fatal error visible. Build job remains active, no IPA artifact yet.
- 2026-12-17 16:49 MSK: Основной блокер прежний — AyuGram device IPA ещё не собрана. Device workflow #10 активен; live Bazel progress `7,717 / 14,883` (TelegramCore Lean axioms), verification/encryption/upload pending. Артефактов нет. Локальный IPA path пока не существует. Connector logs stale at 7,690, поэтому статус проверен в live GitHub Actions UI.
- 2026-12-17 16:52 MSK: Повторный live-view не показал новых Bazel строк после значения `7,717 / 14,883`. Workflow #10 активен, IPA-steps pending, артефактов нет. Logs API и видимый UI фрагмент повторяют старый диапазон, поэтому текущую скорость продвижения подтвердить нельзя. Путь IPA пока отсутствует.
- 2026-12-17 16:54 MSK: GitHub API подтверждает, что device build продолжается, IPA-артефакт отсутствует. Журналы API застыли около 13:05 UTC на `7,690 / 14,883`, live UI не обновился дальше 7,717. Текущий свежий прогресс не подтверждён. Путь к IPA не существует.
- 2026-12-17 16:58 MSK: Выявлена причина прежнего результата на iPhone. Единственная локальная IPA от 16 декабря имеет display name и bundle name `Telegram` несмотря на кастомный bundle ID. Новый AyuGram build #10 всё ещё компилируется, artifact list пуст. Установка AyuGram по старому IPA не подтверждается и подменять ей новый файл нельзя.
- 2026-12-17 17:08 MSK: Активный device build #10 остаётся единственным путём к новой IPA, GitHub artifact list пуст. Свежего журнала после `7,717 / 14,883` нет, терминального статуса нет. Старый IPA оказался обычным Telegram. Windows в этой проверке не видит iPhone, AltServer не запущен. Для установки AyuGram сначала нужна новая валидированная IPA, затем USB-подключение и AltServer.
- 2026-12-17 17:20 MSK: Новая проверка страницы GitHub Actions: run #10, elapsed около 2ч04м, job active на `Build arm64 device IPA`. Текущий доступный лог заканчивается на `7,717 / 14,883`, TelegramCore Lean axioms. IPA packaging/encryption/upload не начались, артефакта нет. Видимый лог не обновляется, терминального результата нет.
- 2026-12-17 17:20 MSK: Уточнено состояние AltServer: процесс запущен (PID 5972), но Windows PnP сейчас не видит iPhone. Это не влияет на компиляцию. Для AltStore-установки после появления IPA понадобится подтверждённое USB-обнаружение телефона.
- 2026-12-17 14:31 UTC: Device IPA build #10 is still reported active, but run metadata has not updated since 12:14 UTC and downloadable logs are stale at 7,690/14,883 actions. The artifact list is empty. No new IPA is present locally. Existing `AyuGram-iOS-AltStore.ipa` was inspected and is ordinary Telegram. A trustworthy AyuGram IPA path is unavailable until the runner publishes a verified artifact.
- 2026-12-17 14:35 UTC: A decryptable IPA now exists at `C:\Users\ASUS\Downloads\AyuGram-iOS\AyuGram-iOS.ipa`, sourced from successful run #7. SHA-256 checks passed and executable is arm64, but its app display name is still `Telegram`, as this run predates the branding fix. It includes the earlier local filtering code but cannot be treated as the requested branded AyuGram app. The latest branded run #10 remains stuck from the observer's perspective (in_progress metadata unchanged since start; no artifact; stale log). Do not install this fallback as the final AyuGram.
- 2026-12-17 14:44 UTC: Branded run #10 succeeded and the encrypted artifact was downloaded, digest-checked, decrypted, and structurally verified. IPA path: `C:\Users\ASUS\Downloads\AyuGram-iOS\AyuGram-iOS-Branded.ipa`. Display name AyuGram, configured bundle ID, arm64, six extensions, embedded app profile, IPA archive integrity, and both artifact hashes all passed. It is unsigned for Apple distribution and requires AltStore re-signing. Installation cannot yet be attempted because Windows sees no iPhone/Apple USB device and no Apple Mobile Device service; AltServer is running. Full AyuGram Android parity remains unimplemented; this build has only the current iOS overlay features.
- 2026-12-17 14:47 UTC: Local regression checks passed (8/8 Python tests; 33/33 Android preference declarations audited; `git diff --check`). The only immediate install blocker is device connectivity: Windows still has no present Apple/iPhone USB device, although AltServer is running. Branded IPA is ready at `C:\Users\ASUS\Downloads\AyuGram-iOS\AyuGram-iOS-Branded.ipa`. Need unlocked/trusted device detection to sign/import and verify launch. Full feature parity remains incomplete.
- 2026-12-17 14:54 UTC: Windows по-прежнему не перечисляет iPhone/Apple USB device. AltServer active. Apple Devices Store install не завершился, процесс остановлен, пакет не появился; IPA остаётся валидной. Для продолжения нужна физическая USB-сессия с разблокированным/доверенным телефоном либо исправление драйвера/кабеля. Full AyuGram feature parity also remains outstanding.

- 2026-12-17 14:59 UTC: User reports iPhone connected, but a fresh Get-PnpDevice -PresentOnly inventory shows no Apple/iPhone USB device, and Apple Mobile Device Service is absent. AltServer process is present. The previously verified AyuGram-branded IPA is at C:\Users\ASUS\Downloads\AyuGram-iOS\AyuGram-iOS-Branded.ipa, but signing/import and launch are not confirmed until USB detection works. Do not retry Apple Devices installation automatically; the previous Store command was stopped before the package registered.
- 2026-12-17 15:06 UTC: Последний проверенный IPA собран на SHA `a956b5f` и не содержит сегодняшних изменений очистки фильтров и media-prefetch. Новый overlay пока не прошёл Bazel сборку. Пользователь сообщает, что iPhone подключён, однако Windows PnP и Apple Mobile Device Service не обнаруживают его. AltStore установка/запуск не подтверждены.

- 2026-12-17 15:07 UTC: Device run #11 (`50084197231`, commit `6f70f8b`) is queued, while model tests are still running. No new IPA can be claimed until the arm64 job completes its verification and artifact upload. The current previous IPA path exists, but it does not include commit `6f70f8b`.
- 2026-12-17 15:09 UTC: Device run #11 всё ещё queued, поэтому свежая IPA не построена. AltServer теперь запущен, но Windows по-прежнему не обнаруживает подключённый iPhone. Предыдущий IPA остаётся единственным доступным для установки и не содержит коммит `6f70f8b`.
- 2026-12-17 15:14 UTC: Ожидание runner завершилось. Device job #11 выполняет upstream source fetch. Новой IPA ещё нет, AltStore установка всё ещё не доступна. USB-устройство пока не обнаружено Windows.
- 2026-12-17 15:18 UTC: Блокер свежей IPA — ещё не завершившийся Bazel arm64 build в run #11. Source/setup готовы. Для AltStore остаётся отдельный блокер USB-обнаружения телефона. Активный job log API временно возвращает `BlobNotFound`.
- 2026-12-17 15:24 UTC: Повторный опрос run #11 `50084197231` всё ещё показывает `in_progress` на Bazel build, но `updated_at` не менялся с 15:13:34 UTC, артефакта нет, logs API отвечает `BlobNotFound`. Windows не видит Apple USB/iPhone и службу Apple Mobile Device. Нужна проверка доверия/разблокировки устройства и диагностика USB-драйвера; Appx inventory завершилась отказом в доступе.
- 2026-12-17 15:27 UTC: Уточнено, что run #11 не завис: GitHub live UI показывает рост Bazel с ~1,698 до 2,343 из 14,883 actions; build-шаг длится ~10m43s. Ожидается завершение долгой полной компиляции; артефакта пока нет. REST logs временно недоступен (`BlobNotFound`). Отдельный блокер устройства сохраняется: Windows не обнаруживает iPhone/Apple USB или службу Apple Mobile Device.
- 2026-12-17 15:28 UTC: Device run #11 продолжает прогрессировать: live UI показывает `2,881 / 14,883` Bazel actions. Свежего IPA пока нет, исправление конфигурации не требуется по текущим логам. REST logs endpoint не работает, мониторинг идёт через live UI.
- 2026-12-17 15:30 UTC: Run #11 продвинулся до `3,038 / 14,883` actions в live UI. IPA артефакт ещё не создан. Текущие логи не указывают на ошибку overlay; ожидание полного Bazel build продолжается.
- 2026-12-17 15:31 UTC: Блокер USB-обнаружения снят на момент проверки: Windows PnP видит Apple iPhone и USB-интерфейсы со статусом OK. Остаётся дождаться IPA из run #11 и затем проверить её установку и запуск на устройстве. GitHub job пока в Bazel build.
- 2026-12-17 15:33 UTC: Пользователь сообщил об установленной сборке. Устройство доступно по USB, но установленный пакет/запуск пока нельзя подтвердить удалённо. В Downloads есть build 10 с отображаемым именем AyuGram и build 7 с отображаемым именем Telegram. Нужен снимок главного экрана или подтверждение названия, чтобы определить установленный файл. Новая run #11 IPA ещё отсутствует.
- 2026-12-17 15:35 UTC: Пользователь уточнил, что сборка уже установлена. Повторную установку не выполнять. Запуск и фактическое имя приложения на iPhone не подтверждены: доступная сессия не предоставляет экран устройства. Свежий run #11 всё ещё выполняет Bazel, IPA-артефакта пока нет.
- 2026-12-17 15:43 UTC: Новая настройка автозапланированной отправки добавлена в исходники, но Swift unit tests и Bazel device compile пока не проверены. Локально доступен Python 3 и тесты overlay; Swift/Xcode отсутствует. Для iOS-проверки нужен push коммита и macOS GitHub Actions. Установленное приложение не обновлять, пока пользователь не разрешит финальное обновление после завершения портирования. Device run #11 относится к более раннему SHA `6f70f8b` и не включает эту функцию.
- 2026-12-17 16:12 UTC: Закрыта часть Ghost Mode на уровне исходников, но компиляция Swift/Bazel ещё не запускалась. Новые read/typing hooks требуют полного macOS compile и проверки на тестовых аккаунтах. Остаются `sendOfflinePacketAfterOnline`, `markReadAfterSend`, аудит неучтённых RPC и весь остальной backlog AyuGram parity. Последний локальный этап прошёл 17 Python tests, Android ledger audit 33/33 и overlay idempotency; новая IPA не собиралась и на iPhone не ставилась.
- 2026-12-17 16:14 UTC: Ghost Mode теперь имеет четыре значения и composite switch. В публичной Android-ветке `sendOfflinePacketAfterOnline` используется для определения объединённого режима и likely-offline сообщения в профиле; отдельного RPC не найдено. Соответствующий iOS profile indicator пока отсутствует. `markReadAfterSend` также не реализован. Полный Swift compile и runtime проверки отложены до завершения port backlog. Текущее локальное состояние проходит Python overlay suite (17/17), Android literal-key audit (33/33) и idempotent overlay apply.

- 2026-12-17 16:28 UTC: `markReadAfterSend` добавлен в UI/model и successful cloud-send server-ack path, но не скомпилирован Swift/Bazel. Android поведение после failed send не воспроизведено намеренно: iOS пропускает такие случаи, forwards, scheduled messages и Secret Chats. Требуются compile/runtime проверка, проверка всех read RPC и likely-offline профиля. Полный AyuGram A–Z backlog остаётся существенным, включая message saving/history/TTL, локальный Premium, остальные настройки и README функции; baseline gate не пройден и IPA не пересобиралась. Текущие локальные проверки 18 Python tests, Android ledger audit 33/33 и overlay idempotency прошли.

- 2026-12-17 16:29 UTC: Android `markReadAfterSend` hook на неуспешном send запускает `readHistory` через локальный максимум диалога, однако iOS реализация ограничена успешными cloud sends. Сборка не подтверждена компилятором. Ликели-offline индикатор из README пока не локализован в `ProfileActivity`, значит ledger claim о конкретном экране требуется повторно проверить. Остальные 33 настройки и README feature matrix остаются в работе; baseline gate и IPA ещё впереди. Последняя доступная проверка: Android audit 33/33, Python tests 18/18, patcher idempotent, diff checks clean.
\n- 2026-12-17 16:37 UTC: Добавлена локальная sponsored-hiding настройка в AyuGram UI и chat-history filter, но покрытие ограничено history entries и ещё не подтверждено Swift/Bazel или устройством. Главный функциональный блокер message history прежний: Android требует недоступные proprietary hooks, а публичный deleted-content interception включает TTL/Secret Chats; безопасный persistent edits-only viewer ещё не реализован. Local Premium массово не портирован, так как iOS account context/engine использует серверное entitlement и его подмена может менять лимиты/операции. Остальная AyuGram parity не завершена. IPA нет. Локально 19 pytest, Android audit 33/33, overlay idempotency и diff checks passed.\n
- 2026-12-17 16:41 UTC: Новая настройка sponsored hiding реализована только для обычной cloud chat history, по умолчанию выключена, но ждёт Swift/Bazel compile и iPhone проверки; sponsored surfaces вне history остаются. Полная Android message history ещё не портирована: публичный Android edit path опирается на закрытый AyuMessageUtils для сохранения форматирования/медиа, а Postbox transient edit cache не является пользовательским архивом. Требуется полноценный persisted snapshot table, retention/cleanup, media resource ownership и viewer. Deleted-message archive остаётся несовместим с сохранением Secret Chat/TTL гарантий, так как Android public hooks перехватывают Secret Chat deletions. Остаются другие AyuGram-функции и полная сборка IPA. Последние проверки: 20 pytest, Android audit 33/33, overlay idempotency, py_compile, root/iOS diff-check passed.

- 2026-12-17: Добавлен частичный безопасный вариант message history — ограниченные текстовые редакции обычных cloud-сообщений, настройка и просмотр. Компиляция и runtime пока не подтверждены. Медиа и форматирование, полная Android-политика истории и удалённые сообщения не портированы. Secret Chats, protected, TTL и ephemeral содержимое намеренно исключены, сохраняя требование владельца. Текущие проверки: 24 pytest, Android preference audit 33/33, patcher повторяем, py_compile и root/iOS diff-check прошли. Следующий общий macOS build/test всё ещё отложен до завершения остальных групп функций; IPA не пересобиралась.
- 2026-12-17: Добавлен `saveForBots` как фильтр bot-authored текстовых редакций в локальной истории. Android `saveMedia*`, `saveFormatting` и `saveReactions` нельзя считать покрытыми этим изменением: требуется отдельный разбор публичных callsites и безопасного iOS эквивалента. Swift/Bazel compile и поведение на устройстве ещё не подтверждены.
- 2026-12-17: `disableAds` синхронизирован с Android default-on для локального скрытия sponsored элементов в cloud history и chat previews. Серверное получение/mark-as-read поведение Android намеренно не воспроизводилось. Другие sponsored placements, Swift compile и iPhone behavior не проверены. README-A03 остаётся PARTIAL.
- 2026-12-17: В `saveDeletedMessages` добавлен ограниченный текстовый архив стандартных cloud-сообщений перед удалением. Он не включает медиа и форматирование, а просроченные записи удаляются лениво при просмотре/новом сохранении, поэтому не следует считать физическое истечение ровно на 30-й день доказанным. Secret Chats, protected, TTL и ephemeral исключены. Swift/Bazel compile и поведение viewer на устройстве ещё не подтверждены.
- 2026-12-18: В локальный edit/deleted-text архив добавлены bounded Telegram text entities и простой UIKit renderer. Это покрывает распространённые стили, но не медиа, custom emoji или полный rich-text parity. Мигратор ранее сгенерированного context menu обновлён. Python generator tests проходят 27/27 и overlay идемпотентен; Swift/Bazel compile не выполнен из-за отсутствия локального Xcode, следующий общий build цикл остаётся необходим для проверки типов, зависимостей и runtime.
- 2026-12-18: После первого успешного IPA продолжается заявленный владельцем полный порт. Добавлена настраиваемая deleted-message метка в локальном архиве, но это пока приближённое отображение и не Android chat-row hook. Остались крупные группы media/reaction history, TTL, остальные Android preferences и ограниченные платформой функции. Для текущей правки Python suite 28/28 и Android audit 33/33; iOS экранный код всё ещё ждёт Swift/Bazel compile. Публичный workflow XCTest доступен после push; физическую IPA следует собирать после более широкого feature этапа.
- 2026-12-18: Swift/XCTest run `50165109985` обнаружил 2 несоответствующих ожидания тестов по sponsored visibility и auto-download. Исправление разделило локальное скрытие рекламы и regex-prefetch, добавлены assertions. До следующего успешного macOS XCTest нельзя считать модель подтверждённой; полный TelegramUI Bazel compile всё ещё впереди.
- 2026-12-18: New Secret Chat TTL-start action is implemented in the generated source but has not yet passed macOS Swift/XCTest or Bazel compilation. The next push should trigger the free model-test workflow. Device behavior, timer start, and the one-shot read event still require validation on an iPhone. Full AyuGram A-to-Z port and a refreshed IPA remain incomplete.
- 2026-12-18: GitHub Actions run #20 (`50167167635`) поставлен в очередь на commit `ab3d331`, но не содержит последнюю корректировку Atomic closure и пока не стартовал. Следующий push включает актуальный исходник и должен обновить тестовый запуск; Bazel/device validation остаётся открытой.
- 2026-12-18: Previous queued-run note is resolved. Run `50167638823` completed successfully (17 Swift model tests, Xcode 27.1). Full Telegram app Bazel build, TTL runtime verification, broader A-to-Z port, and updated IPA remain pending.
- 2026-12-18: `saveReactions` code is added but awaits the next macOS Swift model run and full TelegramCore/PeerInfoScreen Bazel compile. Custom reaction artwork rendering is not implemented yet; archive retains custom reaction IDs and counts. iPhone behavior and refreshed IPA remain outstanding.
- 2026-12-18: `saveReactions` legacy migration regression now passes locally (pytest 31/31); archived selected reactions are marked. Still unverified by GitHub XCTest, full Bazel compile or iPhone. Custom reaction artwork and user-specific recentPeer metadata remain absent from archive.
- 2026-12-18: Source audit confirms native Telegram-iOS screenshot and recording reporting for visible Secret Chats, triggered after iOS capture notifications. Simulator denial was not found. Both ledger items are `IMPLEMENTED_UNVERIFIED`; physical screenshot/reporting and full Simulator build/launch remain outstanding.
- 2026-12-18: The six pinned Android `saveMedia*` settings have no runtime consumer in AyuGram4A source. They are read/written by the preferences screen only. Telegram iOS auto-download rules control network downloading and media size, which is a different behavior. No feature port can be source-grounded until upstream semantics or an intended user-visible contract is established.
- 2026-12-18: Android `walMode` appears broken in the pinned source: the settings screen writes `WALMode`, AyuConfig loads `walMode`, and storage applies the loaded value to SQLite journal mode. Do not copy this behavior into iOS before resolving the key mismatch and database migration impact.

- 2026-12-18: Revalidation after implementing the local Archive inclusion path is green for Python integration tests (52), Android preference audit (33/33), overlay forced/normal application, and whitespace checks. iOS build/device validation is still outstanding by the port-first requirement. No public backend contract exists for AyuSync, so its client must remain disabled; the `walMode` key mismatch and SQLite migration risk also remain unresolved.

- 2026-12-18: GitHub Actions history shows the latest Simulator baseline was cancelled during `Build simulator baseline` after preflight and overlay setup; no successful simulator package or build result is available. The model tests on the same revision passed. Baseline gate therefore remains open; no new run was started during this port-first stage.

- 2026-12-18: Local Premium audio transcription gating is now consistent across the button-start and in-progress paths in both voice-message players. Static integration tests pass, but macOS Swift/Bazel compilation and a device transcription scenario have not been run. Other Local Premium gates, AyuSync backend, WAL setting behavior, and full localization/license review remain open.

- 2026-12-18: AyuSync is an external dependency gap: the pinned README's linked backend/specification repositories are not available through GitHub (`git ls-remote` returns repository not found), and the current AyuGram FAQ states AyuSync was removed with no return planned. The old pinned Android client is auditable, but the service contract and active server are not verifiable. Do not send read-state metadata to an unknown endpoint.
- 2026-12-18: Crashlytics opt-out mentioned by README is implemented in proprietary exteraGram Preferences, which pinned AyuGram4A says is excluded. No AyuGram-owned iOS telemetry toggle exists to port; no crash-reporting SDK was added. Monet is a theme credit rather than a distinct AyuGram setting.
- 2026-12-18: Latest free hosted macOS model-test run 50170172536 is still queued for commit 653f900. GitHub connector cannot dispatch the manual full Simulator workflow; no complete app/Bazel compile is currently available. Recheck queue before the next code change or use dispatch if a supported route becomes available.
- 2026-12-18: Run 50170172536 subsequently completed successfully with 17/17 SettingsModel XCTest on Xcode 27.1. It does not compile PeerInfoHeaderNode or the Telegram app. A new XCTest run is needed for the likely-offline profile rule; the full manual Simulator workflow remains undispatchable via the available GitHub connector.
- 2026-12-18: AyuSync remains unported pending backend ownership/protocol audit and safer token/TLS contract. Android `keepAliveService` has no iOS indefinite-background equivalent. Public AyuGram4A omits proprietary `AyuMessageUtils` used for media archiving, so media snapshot parity cannot yet be reconstructed from available implementation.

- 2026-12-18: Run 50172336241 завершился success, 18/18 XCTest в model package. Ограничение проверки прежнее: она не компилирует TelegramUI PeerInfoHeaderNode, settings controller или Bazel app target. Simulator workflow доступен только workflow_dispatch, а доступный GitHub connector не предоставляет dispatch. Нужна следующая полная app-сборка для типовой проверки, затем проверка на iPhone и IPA.

- 2026-12-18: Полная Simulator workflow вручную отправлена с commit 7f350f, run 50173004401/job 154725747604 сейчас queued на стандартном бесплатном xcode-27. После старта требуется получить Bazel logs и проверить overlay; последняя 18/18 XCTest проверяла только модель. IPA и iPhone проверка не получены.

- 2026-12-18: `localPremium` partial implementation exists only in working tree and has not passed XCTest/Bazel. `AccountContext` local override covers account-level UI limits; remaining views that inspect server peer premium may retain restrictions. Toggle never changes billing or server subscription. Full Simulator run 50173004401 remains queued at job 154725747604, dispatched from prior commit `a7f350f`, so it will not include this localPremium change.

- 2026-12-18: `localPremium` теперь также формирует `ChatController` premium-state, но версия после этого расширения ещё не прошла model XCTest или app Bazel compile. Run 50173691079 относится к предыдущему SHA и пока queued; полный Simulator run 50173004401 также ожидает стандартного macOS runner.

- 2026-12-18: Разрешено ожидание модельного XCTest 50174065264; job завершился success с 19/19. Это не компиляция AccountContext/ChatController. Актуальный полный Simulator build 50174139812 queued на последнем коде `7bef438`; stale run 50173004401 canceled before runner start. Остались app Bazel compile и устройство/IPA.

- 2026-12-18: README-A03 audit закрыл поиск Android disableAds consumers. Функция локального скрытия реализована на iOS и отмечена IMPLEMENTED_UNVERIFIED; полная проверка блокируется только queued Simulator run 50174139812 (job 154729754302, commit 7bef438) и отсутствием iPhone runtime check. GitHub API всё ещё показывает pending/queued; локальный gh CLI отсутствует. Платные runners не использовались.

- 2026-12-18: Полный TelegramUI localPremium UI-port расширен на реакцию, чат-меню Premium sticker, story quality и translation gate. Python integration suite 35/35, generator force/idempotent pass. Расширение появилось после SHA 7bef438 текущего queued full Simulator run 50174139812, поэтому этот run не валидирует новые изменения. Нужен свежий workflow на новом коммите после завершения сериализованного run; iPhone test отсутствует, локального Xcode нет. Серверные Premium операции не менялись.

- 2026-12-18: Run #14 (50174139812, старый SHA 7bef438) отменён до завершения; новый Simulator build #15 50175662973 на текущем c4c4443 подтверждён GitHub API как queued. Model XCTest run 50175519970 на том же SHA queued. Следующая проверка — получение runner, разбор Bazel / XCTest логов.

- 2026-12-18: Повторно прослежен A07. Android AyuMessageBase показывает схему архивируемых медиа (mediaPath, hqThumbPath, тип документа и TL-атрибуты), но AyuMessageUtils.mapMedia — отсутствующий proprietary helper, которому передаются actual copy decisions. saveMedia* не имеют runtime consumers в доступной AyuGram4A. iOS media history не реализована, только ограниченный текст/entities/reactions. Нужен нативный iOS media archive с хранением файлов и очисткой, опираясь на public Telegram resource API и соблюдая ограничения эфемерного/защищённого контента.
- 2026-12-18: `localPremium` profile Story-posting gate добавлен, но не скомпилирован под Swift/Bazel. Full Simulator run #15 и XCTest #27 зафиксированы на c4c4443 и queued, поэтому не включают новое изменение. Требуется свежая macOS проверка и подтверждение фактического UI. Переключатель остаётся только локальным UI-поведением и не меняет серверную Premium entitlement.
- 2026-12-18: XCTest workflow path filter расширен на PeerInfoData overlay target. Новый commit должен вызвать model-test run; он проверит генератор на macOS, но не компилирует TelegramUI или приложение целиком.
- 2026-12-18: Simulator #15 (`50175662973`) терминально завершился до исполнения job: `The job was not acquired by Runner of type hosted even after multiple attempts`. Исправлять исходники по этой ошибке нечего. Новый актуальный Simulator #16 (`50192757763`, job `154794064312`) отправлен с main и подтверждён как queued; XCTest #29 также queued. Доступность бесплатного hosted macOS runner остаётся внешним блокером, повторная сборка будет анализироваться по первым доступным logs.
- 2026-12-18: Run #16 фактически выполнил macOS/Xcode preflight и overlay, затем остановился на upstream `PostboxImportCheck` из-за отсутствовавших allowlist entries для двух файлов AyuGram message archive. Patcher теперь генерирует узкие entries; локальный upstream checker прошёл. Нужен свежий Simulator run для проверки компиляции Swift/Bazel, особенно новых `localPremium` profile и keyboard gates.

- 2026-12-18: Current full Simulator run #17 is in progress on the free hosted runner. It has only passed preflight and is fetching source. Compilation and latest overlay validation remain unverified. Full feature parity, a fresh device IPA, and iPhone installation/runtime checks remain incomplete.

- 2026-12-18: Run #17 достиг Bazel analysis //Telegram:Telegram (7,133 targets в последнем просмотренном логе). Ошибок пока нет, build не завершён; IPA не собрана.

- 2026-12-18: Simulator #17 выявил missing Bazel package visibility для Postbox из PeerInfoScreen. Узкое разрешение добавлено в generator и проверено повторным overlay + Postbox checker. Новый Simulator run нужен для проверки Bazel target analysis; IPA не собрана.

- 2026-12-18: Свежий Simulator run #18 (50245137718) отправлен с фиксом package visibility. Пока queued; полный Bazel/Swift build, IPA и device проверка ещё не получены.

- 2026-12-18: Run #18 проходит прежний Postbox visibility blocker. Он ещё на Bazel analysis и не дошёл до Swift compile или IPA packaging. Дождаться terminal result.

- 2026-12-18: Simulator #18 прогрессирует в Bazel execution 2,150/14,793. Есть ожидаемые upstream warnings о PNG/Metal/deprecated CPU select; build не завершён, verified IPA отсутствует.

- 2026-12-18: Simulator #18 продолжает сборку 2,412/14,793; завершение third-party C targets началось. Swift source compilation и IPA packaging ещё впереди.

- README-A17 is partial: RU/EN copy and source links exist, while device localization QA and exhaustive credits/notices are pending. Full app build and iPhone runtime remain unverified.
- Simulator #18 failed during Swift compilation after completing 11,737 of 14,793 Bazel actions. First actionable diagnostics were error-type mismatches introduced at read RPC gates. Fix committed locally; this SHA needs a new full simulator build. No simulator package or device IPA exists yet.
- Fix for the #18 Swift signal-type failure is pushed in 76087e6. A fresh full Simulator build has not yet started. Device IPA and iPhone runtime remain unverified.
- Full Simulator validation for signal error-type fix is active/queued as run #19 (50262670571, job 155024956713, commit 9131ac0). The fixed code has 40/40 Python tests and a successful macOS model-test workflow. No IPA until the new full build and package verification succeed.

- Simulator #19 остаётся в сборке, полный job не завершён. Блокер текущего этапа — длительная Bazel-компиляция upstream зависимостей на hosted runner. Пока не известны финальный compile result и наличие package artifact; проверка и дальнейший разбор продолжаются.

- Simulator #19 продолжает длительный полный Bazel build на бесплатном macOS runner. Swift-сигнальная ошибка из run #18 на текущем срезе не повторилась; свежая компиляция приложения и package verification пока не завершены. Device IPA и iPhone runtime остаются pending.

- Simulator #19 остаётся в upstream Lean proof-check на бесплатном runner. Ошибок AyuGram Swift-кода в доступном live tail нет; удалённая сборка и package verification не завершены.

- Live-log Simulator #19 не добавлял новых строк около 10 минут на upstream Lean Proofs.World.LivenessCover; runner/job остаются активными. Возможен длительный или зависший upstream action, но GitHub пока не дал terminal failure. Проверка продолжится до изменения состояния/таймаута.

- Simulator #19 не завершился, но live-log stagnates на Proofs.World.LivenessCover с 10:25 UTC. Hosted job API продолжает in_progress; до настроенного 180-minute timeout остаётся около 76 минут.

- Upstream Lean proof action в Simulator #19 не добавлял log output около 40 минут, хотя job status остаётся in_progress. До полного job timeout около 54 минут. При timeout нужен анализ runner failure и повторный run/конфигурация.

- Run #19 выявил и локально исправлен compile blocker видимости yuGramLocalPremiumSignal в ChatEntityKeyboardInputNode. Simulator baseline пока не пройден; свежий run после public API fix ожидает отправки. До успешной проверки нет актуального simulator artifact, device IPA или установленной обновлённой версии.

- Simulator #20 (50287525521, SHA 46dab114f3c3686e0ad54f501d710402b6e7b905) прошёл checkout, overlay и config. Полная Bazel/Swift-компиляция ещё выполняется; следующая проверяемая точка — compile diagnostics и package verification. Доступность IPA для iPhone зависит от успешного baseline и последующей подписанной device-сборки.

- Локальный Premium UI теперь включает speech-to-text trial state. Это влияет только на отображение/лимит клиента; Telegram может ограничить транскрибацию по серверной подписке. Полный Simulator compile текущего build SHA и UI-проверка ожидаются.

- Последние Premium изменения для transcription UI находятся в commit после checkout Simulator #20, поэтому текущая полная сборка их не проверяет. Нужен свежий полный Simulator compile после освобождения serialized queue; они изменяют только UI-квоту, server entitlement не меняется.

- Quick Reaction setup теперь следует localPremium для доступности UI выбора. RPC-операции всё ещё ограничены серверной подпиской. Полный compile этой правки не запускался; queued Simulator baseline #20 относится к более раннему SHA.

- Simulator #20 (50287525521) remains in Bazel build on earlier source SHA `46dab114`; the last live snapshot showed 2,458/14,793 actions. The build has not reached package verification. Local Premium settings changes on current working tree require their own full macOS build. No new IPA or iPhone install verification is available. Local Premium only changes interface/account-count limits and does not provide Telegram server entitlement.

- Simulator #20 was terminated after remaining at 2,498/14,793 Bazel actions for roughly 24 minutes and blocked the serialized queue for latest code. Latest-source Simulator run #23 (commit 7ac9598) is queued after cancellation. Newly added Ghost drawer preferences are local-only settings controls and require compile/device validation. A native iOS app-exit action has not been implemented because Android process kill semantics do not map cleanly to iOS lifecycle.
- Run #23 has now started on GitHub macOS but has not reached build diagnostics or package verification yet. No installable iPhone IPA is available.

- Полный порт остаётся незавершённым. Simulator #23 отменён по новому порядку владельца, так как был запущен до завершения функций. GitHub подтвердил отмену, runner завершал Bazel action. Сборку не повторять до завершения функционального порта и полного QA. Никакой новый IPA не создавался.

- Ghost Mode quick action только unit/integration-проверен на patcher уровне. Требуется Swift/Bazel compile после полного порта и ручная проверка long-press, account isolation и live-обновления на устройстве. Новый Simulator #23 завершён cancellation до compile validation и не создаёт IPA.

- Портирование продолжается. Последний локальный feature checkpoint — Ghost Mode quick action. Его полный Swift/Bazel compile намеренно отложен до завершения оставшихся функций по уточнённому порядку. GitHub SHA 7ac9598 не содержит последних незакоммиченных изменений.

- 2026-12-18: Local Premium folder-count UI добавлен и покрыт overlay-тестом, но compile/runtime не подтверждены. Лимит участников папки пока остаётся серверным, поскольку точечная интеграция не прошла fixture validation и была удалена. Продолжить только после fixture, основанного на точных строках pinned `ChatListV2ScreenFolderMenus.swift`. Baseline build отложен до завершения функций по требованию владельца, IPA нет.

- 2026-12-18: `markReadAfterSend` остаётся семантически частичным. Android запускает read-history после callback даже при ошибке send RPC; iOS пока делает это только после успешной доставки cloud-сообщения, без forwards и Secret Chats. Нужен отдельный security review, чтобы не отмечать чужую беседу прочитанной после неуспешной отправки. Полный baseline compile остаётся отложен до завершения функций.

- 2026-12-18: Уточнение после предыдущего этапа: folder member-count limit теперь использует account-local Premium только для интерфейса `ChatListV2ScreenFolderMenus`; ledger исправлен. Остаются compile/runtime проверки вместе с полным портом.

- 2026-12-18: README-A04 («Save chats where you were banned/kicked») в pinned AyuGram4A существует только как README-утверждение. Runtime реализации и пользовательской настройки в Android исходниках не найдено. Требуется отдельный source-grounded дизайн локальной retention-политики, прежде чем создавать новое поведение.

- 2026-12-18: About screen now carries the upstream README credits and Crowdin links in RU/EN. AyuGram-specific translations beyond RU/EN and a complete bundled third-party notices inventory remain outstanding.

- 2026-12-18: Latest static/local checks are green (50 Python tests, Android ledger 33/33, overlay force + normal apply, both diff checks). Full Swift/Bazel compile and device behavior remain unverified and are intentionally deferred until feature port completion. No new IPA was built or installed.

- 2026-12-18: README-A04 audit corrected. The earlier statement that only an Android README claim existed was incomplete because AyuGram credits a Telegraher runtime implementation. Telegraher globally suppresses membership and dialog-removal behavior. This is not equivalent to a bounded local archive and must not be copied wholesale. The membership update only removes kicked channels from chat-list inclusion and retains cached history. Manual cloud-group removal clears history, while cloud-channel removal does not. A separate account-local archive and viewer still need implementation.

- 2026-12-18: Media archive source boundary clarified. Public code calls `AyuMessageUtils.mapMedia` for edit/deletion history, but its implementation resides in the excluded proprietary submodule. The previous “no runtime consumer” entry was inaccurate. Porting the helper's exact behavior is blocked by unavailable implementation details; an independent iOS policy can proceed only with explicit media scope, retention, cleanup, and protected/ephemeral safeguards.

- 2026-12-18: Cached attachment archive implementation added for ordinary cloud edited/deleted messages. It intentionally copies only complete MediaBox resources already present and applies per-file/account limits, 30-day expiry, file protection, Android-compatible scope defaults, and Secret/TTL/protected-content exclusions. Remaining checks are macOS Swift/Bazel compilation, iPhone runtime/share-sheet use, and cleanup lifecycle. This is a local adaptation because Android's media-mapping helper is unavailable.

- 2026-12-18: README-A04 implementation is present in `UpdatePeers.swift`: kicked/Removed cached cloud peers move into Telegram's local Archive group, while ordinary left chats stay excluded. Need macOS compilation and device confirmation that cached history displays read-only and membership, join, and send behavior remain unchanged.

- 2026-12-18: markReadAfterSend теперь покрывает iOS success и matching send-error callbacks для cloud text/media/group paths. Патчер мигрирует старое имя успешного helper-а. Не проверены Swift/Bazel compile и устройство; forwarding, scheduled sends и secret chats остаются исключёнными. Полный feature port и IPA не завершены.

- 2026-12-18: README-A10 local Premium теперь также управляет фильтрацией premium emoji в inline search. Это presentation-only gate; Telegram RPC может отклонить отправку без реальной подписки. Остальные непокрытые Premium presentation paths требуют аудита; full compile и устройство не проверены. Тесты патчера 55/55, Android audit 33/33, overlay force/normal и diff checks прошли.

- 2026-12-18: Local Premium own-profile badge перенесён по Android runtime callsite; проверены только fixture/overlay tests. Нужна Swift/Bazel compile и проверка отображения/отключения badge на iPhone. Остальные непокрытые presentation gates сохраняются; сборка отложена до окончания port backlog.

- 2026-12-18: `useScheduledMessages` приведён ближе к Android media delays. Код наложен на checkout и патчер force/normal проверен, но XCTest не запускался — Windows `swift`/`swiftc` не установлены; полного Bazel compile и iPhone runtime нет. Необходимо проверить compile и 11/21/26-second сценарии в macOS workflow после feature-port этапа.

- 2026-12-18: Local Premium root header status завершён в исходниках и overlay tests; требуется Swift/Bazel сборка для проверки `NetworkStatusTitle.Status` callback и запуск на iPhone. Более широкий `localPremium` остаётся частичным, другие экраны требуют аудита.

- 2026-12-18: Android local Premium emoji-status action перенесён в собственный iOS профиль и подтверждён в checkout source. Нужны Bazel compile и устройство; серверное сохранение статуса может отклонить операцию без реальной подписки. Более широкий localPremium порт остаётся частичным.

- 2026-12-18: Settings News/Contacts Premium gate теперь сохраняет локальный статус для активного аккаунта. Исходник проверен напрямую, но Swift/Bazel и runtime настройки ещё не подтверждены. Остальные Premium gates и весь общий port backlog остаются открыты.

- 2026-12-18: Новый gate Voice Messages privacy опирается на существующие iOS privacy model/API и UI; для подтверждения компилируемости требуется macOS/Xcode/Bazel job. Текущий локальный Windows-сеанс не имеет Swift/Xcode toolchain. Полный port и iPhone проверка не завершены.

- 2026-12-18: Voice Messages editor теперь включает селекторы и exceptions для локального Premium через тот же серверный account privacy API. Требуется Xcode/Bazel сборка и серверная проверка сохранения rules на тестовом аккаунте; локально Swift/Xcode toolchain отсутствует.

- 2026-12-18: Локальный Premium перенесён на app-icon picker/action по Android runtime callsite; проверены fixture и patcher, но full Bazel build и фактическое переключение иконки на iPhone не запускались.

- 2026-12-18: Остаточный Premium gate создания папки из Settings search теперь учитывает локальный флаг. Нужна проверка SettingsUI Bazel compile и сценария открытия папки после достижения default limit на iPhone.

- 2026-12-18: Chat translation Premium gate перенесён по Android runtime callsite; требуется SettingsUI Bazel compile и проверка включения/фактической серверной поддержки перевода всего чата с локальным флагом.

- 2026-12-18: Local Premium file upload UI gates перенесены в чаты и Stories. Надо проверить Bazel compile и фактическую отправку файла в верхнем Premium диапазоне; Telegram может отказать upload/network entitlement для локального режима.

- 2026-12-18: Core saved-GIF limit учитывает localPremium в исходниках. Требуются TelegramCore Bazel compile и проверка сохранения GIF за default limit при оставшемся ниже Premium limit; сервер может вернуть ограничение при синхронизации, локальный интерфейс не гарантирует серверный entitlement.

- 2026-12-18: После saved-GIF изменений проверки прошли: 66/66 overlay-тестов, Android audit 33/33, Python byte-compile и `git diff --check` в корневом и iOS checkout. На этом этапе точечный аудит AyuMessagesController не выявил нового конкретного расхождения в сохранении медиа. Swift/Bazel/device validation по-прежнему требуется.

- 2026-12-18: Core-лимит избранных стикеров теперь учитывает локальный Premium по Android runtime-поведению. Нужен TelegramCore Bazel compile и сценарий добавления избранного за обычный лимит до premium-limit. Серверный RPC может отдельно проверить entitlement.

- 2026-12-18: Для найденного Android `AyuForwarder` реализована локальная share-sheet альтернатива из архивного viewer. Остались Android-specific reply routing, mixed forwarding batches и album grouping; никакое сообщение с Secret/TTL/copy-protected флагом в архив не попадает. Нужна проверка Swift/Bazel и на физическом iPhone, но их отложил до завершения портирования функций по запросу.

- 2026-12-18: Android `DeleteKeepLocally` перенесён как отдельное действие контекстного меню «Сохранить в архив AyuGram» для одного или выбранной группы облачных сообщений. Отличие от Android сохранено в ledger: это два последовательных действия, а не checkbox в системном подтверждении удаления. Нужны компиляция и тест удаления после сохранения на iPhone.

- 2026-12-18: Финальная проверка archive action прошла после миграции существующего menu block: 71/71 Python tests, audit 33/33, CSV 52 записей, py_compile и оба diff-check. Полная компиляция Swift/Bazel и runtime на iPhone по-прежнему не выполнены; Android UI semantics переданы через отдельное action, это отличие явно записано в A19.

- 2026-12-18: Для regex-фильтров добавлена Android-паритетная обработка альбомов по всем подписям элементов. Локальные проверки прошли, однако новый Swift XCTest ещё не запускался из-за отсутствия локального Swift/Xcode; полный Bazel build и проверка на iPhone остаются открытыми.

- 2026-12-18: V2 Stories quality-download gate теперь учитывает account-local Premium вместе с серверной подпиской. Проверено исходником checkout и тестом patcher; требуется full TelegramUI Bazel build и проверка качества предварительной загрузки на устройстве.

- 2026-12-18: WAL аудит уточнён по runtime-пути. Android loader/UI используют разные preference keys (`walMode`/`WALMode`), а iOS Postbox требует WAL при открытии БД. Default `true` совпадает; безопасное переключение режима на живой зашифрованной базе требует отдельной миграционной архитектуры и остаётся неподтверждённым.

- 2026-12-18: News-tab Premium signal добавлен и покрыт интеграционным/idempotency test. Проверки исходника проходят. После ошибки восстановления тестового файла добавлены 24 checkout-интеграционных проверки для premium-гейтов; общий набор снова содержит 74 проверки и проходит. Нужно дополнительно вернуть утраченную проверку migration отдельных fixture для message history/read-after-send, которые сейчас заменены текущими checkout идемпотентностными тестами. Полный Swift/Bazel compile и iPhone проверка не выполнялись.

- 2026-12-18: Новые/первично загружаемые аккаунты получают account-local Premium user-limits уже в начальном снимке SharedAccountContext. Проверено исходником checkout и идемпотентностным тестом. Python suite восстановлен до 73 проходящих тестов. Требуются Swift/Bazel compile и runtime проверка переключения локальной настройки на устройстве.

- 2026-12-18: Runtime доступность перевода сообщений теперь учитывает локальный Premium сигнал, согласно Android `TranslateController.isFeatureAvailable()`. UI может показать перевод, но Telegram-сервер всё ещё может требовать реальную подписку; нужен device/network verification и полный Bazel build.

- Premium parity остаётся неполной: audit нашёл дополнительные iOS поверхности с прямым peer.isPremium; этот этап закрыл только incoming paid-message UI. Значение локального переключателя не выдаёт Telegram entitlement, и сервер может отклонить платную операцию. Нужен оставшийся callsite audit и full Bazel/device validation.

- Ручное архивирование перед удалением теперь следует saveDeletedMessages. Остаётся отличие от Android: отдельный action вместо checkbox в подтверждении удаления; это функционально позволяет сохранить сообщение до обычного удаления, но требует проверить UX на iPhone. Компиляция и тест устройства не запускались.

- AyuSync: публичный README AyuGram ссылается на AyuGram/AyuSyncBackend, однако git ls-remote получает Repository not found. Публичный AyuGram FAQ также говорит, что AyuSync удалён. Проверен Android клиентский протокол, но рабочий backend/контракт отсутствует, поэтому удалённую синхронизацию нельзя считать реализуемой или тестируемой сейчас. Не отправлять Telegram user ID, dialog IDs, read positions или bearer token на недоступный/непроверенный endpoint.

- Локальный Premium включает в UI автоматическую архивацию неизвестных контактов в Telegram Privacy Settings. Это только интерфейсный gate. Фактическая запись настройки делает штатный Telegram RPC, который может требовать серверную Premium-подписку и отказать.

- Archive UI теперь поддерживает множественный выбор и пакетный экспорт через share sheet. Требуется проверить UIKit-экран на macOS сборке и физическом iPhone, так как локальный Swift/Xcode toolchain отсутствует. Telegram-native forward / reply / album routing по-прежнему отдельный незакрытый parity пункт.

- About attribution and its source/translation actions now cover all six Android AyuGram locales (EN/RU/BE/ES/PT/UK). Remaining AyuGram UI localization and exhaustive bundled dependency/license notices are still release gaps.

- Local Premium audit extended to the send-message effects menu, which now reacts to the account-local flag as well as server entitlement. This only exposes client UI; the server remains authoritative. Other uncovered Premium UI gates and full Bazel/device validation remain open.

- The in-composer emoji keyword-search gate now follows account-local Premium as well as picker availability. Full TelegramUI Bazel compilation and interactive device verification remain pending.

- Emoji keyword search and custom-emoji/sticker preview gates now share the reactive account-local Premium state. Other uncovered Premium presentation surfaces may remain; full Bazel and device verification are still required.

- Message history `saveForBots` parity corrected to inspect the direct dialog peer, preventing false exclusions for bot-authored group messages. Unit/source checks pass; Swift/Bazel and device verification remain pending.

- Account logout now clears AyuGram's account-scoped filter settings and local media archive from all identified logout flows. Python overlay tests pass. Swift XCTest and Bazel compilation remain unavailable on this Windows host, so compiler validation of the new Foundation cleanup API and execution on a physical iPhone are still required.

- Sponsored messages from TelegramUI's dynamic chat-ad stream now follow the account-local AyuGram hide-ads setting and update reactively. Remaining non-message ad placements are not covered. Swift/Bazel compile and iPhone verification are still pending.

- README-A16 is partially implemented through an independent Postbox history service. The closed Android AyuMessageUtils/AyuHistoryHook source is unavailable, so its exact stored schema and media mapping cannot be matched. The iOS version intentionally uses a separate bounded account-local schema and copies only already-cached eligible media. Compile and device verification remain pending.

- Local Premium presentation gates in selective privacy and installed-sticker quick reactions now merge the local flag with Telegram's server value. This exposes client UI only; Telegram still controls entitlement for paid server operations. Full screen audit, Bazel compilation, and iPhone verification remain open.

- V2 chat-list folder/pin limit display now also consumes account-local Premium state. Server response remains authoritative. Remaining unreviewed Premium surfaces and full TelegramUI Bazel/device validation remain open.
- PeerInfoData now merges account-local Premium into the active account's profile UI limits and accountIsPremium metadata. This is source-tested only; full Bazel compilation and iPhone profile verification are pending.
- CreateBotScreen now consumes the reactive account-local Premium signal alongside Telegram Premium for presentation gating. Source/idempotency test passes; Bazel compilation and iPhone verification are pending.
- MediaEditorScreen story Premium state and the post-intro check now also include the account-local signal. Source/idempotency test passes; full compile and device behavior are pending.
- PeerInfoScreenSettingsActions now uses effective local/server Premium for the add-account UI cap. The integration uses the same tested patch helper; Bazel and iPhone behavior remain unverified.
- SettingsEditPage add-account help text now uses effective Premium for the active and linked accounts. Source test passes; Bazel and iPhone behavior remain unverified.
- ChatTextInputPanelNode premium emoji/sticker preview context menu now merges local and server Premium. Python source test passes; Bazel and iPhone behavior remain unverified.
- StoryChatContent now merges the local Premium signal into five high-quality Stories prefetch/display gates. Python test covers each transformation; Bazel and iPhone story behavior are still unverified.
- SelectivePrivacySettingsController read-time Premium labels now match the effective account flag. UI source test passes; Bazel/device checks and server acceptance behavior remain unknown.
- TextProcessingScreen AI text-style and message-effect UI gates now use effective account Premium. Source tests pass; compile, device behavior, and server rejection paths are unverified.

- Avatar editor: account-local Premium now exposes premium avatar backgrounds and sticker avatars in UI. Telegram upload authorization remains server-owned. Source/patcher tests pass, but Bazel compile and real avatar upload are still unverified.

- Chat attachment menu local Premium gates: quick replies, todo creation/edit UI, and rich-text premium-emoji preservation now honor the local flag. Full Bazel compile and server authorization/runtime behavior remain unverified.

- Local Premium parity expanded to chat todo/rich text, StickerPicker link editing, and profile-note entities. Secret Chat rich-text restrictions stay in place. Python source checks pass; full Bazel compilation, server acceptance, and iPhone interaction remain unverified.

- Additional local Premium UI parity now covers wallpaper, theme accents, profile notes, todo task context actions, name colors, profile sharing/copy protection, sticker-link editing, and collectible gift wear. Server-side Premium and permission checks remain authoritative; Bazel/device validation is still required.

- Local Premium source audit expanded to rich-text forwards, QR theme/emoji, Story viewer actions, AdsInfo removal, message action limits, profile Settings rows, and similar-channel expansion. Python source checks pass. Telegram can still reject Premium-gated RPCs; full Bazel and device verification remain pending.

- The Secret Chat TTL quick action now scopes its one-shot read-receipt permit to the selected `MessageId` and prunes expired permits. Source integration and Python migration/idempotency tests pass. Verify the countdown and single-message receipt on a disposable Secret Chat message after Swift/Bazel compilation; that device test is still pending.

- Ghost Mode now includes the Android-style “Read until” action for a selected incoming cloud message. The operation itself sends a server read-history RPC without mutating local read state, while Telegram may later reconcile local status from its updates. This behavior changes Telegram read signaling and carries the terms/API-access risk recorded in `README-A06`; compiler and disposable-account device verification remain pending.
- 2026-12-18: Реакции в архиве удалённых сообщений сверены с Android-моделью и UI. Количество, selected-state и тип реакции сохраняются/показываются; custom emoji представлены document ID без artwork. Добавлен тест для built-in, custom и Stars. Локальные Python проверки прошли, но Swift/Bazel/iPhone-проверка всё ещё требуется.
- 2026-12-18: CameraScreen Story recheck после Premium intro учитывает локальный account Premium через `context.isPremium`; server authorization остаётся без изменений. Source/idempotency test проходит. Требуется полная Bazel-компиляция и проверка Story upload на устройстве.
- 2026-12-18: PeerInfoRecommendedPeersPane теперь использует server+local Premium stream для отображения рекомендованных peers. Source/idempotency тест и Python suite прошли. Bazel compile и live-device проверка остаются открытыми.
- 2026-12-18: OldChannelsController теперь рассчитывает UI-лимит с учётом локального Premium через реактивный AccountContext signal; backend/server access не менялся. Тесты прошли. Swift/Bazel compile и поведение лимита на iPhone ещё не проверены.
- 2026-12-18: GitHub workflow не стартовал автоматически после push `8764d9a` (API вернул zero runs для push). Репозиторий public, однако workflow jobs закреплены на `xcode-27`; неизвестно подтверждены ли бесплатные минуты для нужного runner. Новых paid runs без разрешения не запускать. GitHub connector token reported pull-only; local `gh` отсутствует. Это не мешает продолжать код и аудит.
- 2026-12-18: CreateBotScreen error fallback для username bot limit теперь учитывает локальный Premium в вычислении `UserLimits`. Unit-level source/idempotency test и полный Python suite проходят. Полная Swift/Bazel сборка и серверный/API ответ на устройстве ещё не проверены.
- 2026-12-18: Story composer send-as selector теперь учитывает локальный Premium аккаунта через реактивный signal. Source/idempotency test проходит; проверка UI и серверной отправки на устройстве не выполнена, Bazel-компиляция ожидает macOS runner.
- 2026-12-18: Локальный Premium badge добавлен в экран collectible gift владельца аккаунта, без изменения чужих peer badge или server state. Source/idempotency test проходит; требуется Bazel и iPhone visual check.
- 2026-12-18: Перенесено native album grouping при повторной отправке локального deleted-message archive: Telegram group ID сохраняется, отправка использует новые local grouping keys с лимитом 10 медиа на альбом; старые записи остаются совместимы. Требуются Swift/Bazel compile и upload тест на устройстве.
- 2026-12-18: Локальная source-проверка порядка сообщений архива добавлена, но сборка Swift/Bazel и проверка отправки на iPhone по-прежнему не выполнены. GitHub Actions ранее дошёл до активного Bazel job (run `49788732606`, 8,349/14,793 actions) и был остановлен до проверки/публикации артефакта; последующие simulator runs `49804533307` и `49807503265` завершились до выдачи runner (runner_id=0). Локального Xcode нет. Не запускать платные runner options без отдельного разрешения.
- 2026-12-19: Для Premium бейджа собственного профиля source/integration проверки прошли; полная Swift/Bazel-компиляция и визуальная проверка на iPhone остаются открытыми. Сборка не запускалась, поскольку локального Xcode нет, а следующий `xcode-27` runner потенциально тарифицируется; ранее доступность runner была непостоянной.
- 2026-12-19: Для local Premium в бейдже и rich-text заметок собственного профиля исходные тесты и overlay прошли. Swift/Bazel-компиляция и визуальная проверка на iPhone не выполнены, поэтому runtime результат не подтверждён.
- 2026-12-19: Own-profile rich-text Premium mapping покрыт source/idempotency test и проверен в сгенерированном Swift-исходнике. Полная компиляция этого Swift-кода и визуальный тест на устройстве остаются открытыми.
- 2026-12-19: Собственные Story viewers теперь учитывают account-local Premium в сгенерированном Swift-исходнике и покрыты source/idempotency test. Bazel compile и проверка списка зрителей/действий на iPhone не запускались.
- 2026-12-19: Premium bio entities собственного профиля интегрированы и проходят source/idempotency tests. Swift/Bazel-компиляция и тест ссылки на устройстве ещё не выполнялись.
- 2026-12-19: Premium-гейт forum topic emoji обновлён на реактивный локальный сигнал. Исходная интеграция, зависимости Bazel и повторный overlay проверены; полная Bazel-компиляция и тест на iPhone ещё не выполнены.
- 2026-12-19: Поиск premium reactions теперь использует реактивный локальный Premium; integration test, Bazel dependency и повторный overlay run проверены. Swift/Bazel compile и поведение в UI на iPhone пока не подтверждены.
- 2026-12-19: RichTextAttachment send-effects menu учитывает account-local Premium; source test и generated source проверены. Swift/Bazel compile и подтверждение UI на iPhone не выполнялись.
- 2026-12-19: Account switcher отображает account-local Premium badge в соответствии с настройкой выбранного account ID. Source/idempotency test и BUILD dependency подтверждены; Swift/Bazel compile и визуальная проверка iPhone pending.
- 2026-12-19: MediaEditorScreen Story privacy now preserves non-24h TTL for local Premium and its caption limit prompt reads local/server state. Source tests and generated Swift pass; full Bazel and device runtime validation remain pending.
- 2026-12-19: Name-color profile preview local Premium badge интегрирован для own account с сохранением глобальной конфигурации Premium. Source tests и overlay прошли; полная Bazel-компиляция и визуальный iPhone test pending.
- 2026-12-19: MediaEditor custom-reaction completion и Premium reaction-limit tooltip теперь учитывают account-local Premium; проверки остаются source-only до полной Bazel-сборки и iPhone interaction.
- 2026-12-19: Premium-required placeholder в ответах на истории скрывается для account-local Premium по эффективному `AccountContext.isPremium`. Серверное разрешение отправлять сообщения и RPC не менялись, поэтому попытку всё ещё может отклонить Telegram. Source/idempotency test и повторное применение всего overlay прошли; Swift/Bazel-компиляция и iPhone-проверка отсутствуют.
- 2026-12-19: Ayu-A19 получил действие «Удалить и сохранить в архиве» с записью в Postbox перед штатным удалением. Это приближает сценарий Android, но пока не встроено как переключатель в подтверждении удаления. Архив всё ещё ограничен подходящими облачными сообщениями, без TTL/Secret/copy-protected. Source/idempotency test добавлен; Swift/Bazel и iPhone не проверены.
- 2026-12-19: Premium-required input panel обычного чата скрывается для локального Premium через account-level presentation state. Клиентский экран разблокирован, Telegram может всё ещё отклонить контакт/отправку сервером. 148 Python tests и source/idempotency test проходят; Swift/Bazel и устройство не проверены.
- 2026-12-19: Действия архива сообщений теперь имеют переводы EN/RU/BE/ES/PT/UK и fallback EN. Проверены source-интеграция и повторное применение, но переводы не просмотрены на устройстве. A17 остаётся частичным до полной локализации экранов и аудита всех лицензий.
- 2026-12-19: В entity keyboard локальный Premium открывает пункт редактирования Premium-стикера. Отправка результата всё ещё проходит обычный Telegram RPC. 148 Python tests и source/idempotency test проходят; Swift/Bazel и iPhone interaction не проверены.\n
- 2026-12-19: Добавлена account-local Premium поддержка в панель поиска сохранённых сообщений по тегам. Условия показа вкладок, promo/paywall и перехода к тегу теперь используют `AccountContext.isPremium` вместе с Premium интерфейсного состояния. Обновлены patcher и regression/idempotency test. Проверки: `python -m pytest tools/tests -q` — 149 passed; Android audit — 33/33; overlay применён дважды; Python compile и `git diff --check` прошли. Сборка macOS для этой ревизии ещё не запускалась, предыдущий simulator run остаётся в работе.
- 2026-12-19: Исправлена повторяемость overlay на чистом закреплённом Telegram-iOS SHA. GitHub run 50412798430 подтвердил macOS xcode-27 runner, секреты TG_API_ID/TG_API_HASH и успешные checkout/preflight, но упал до Bazel: несколько Premium patcher anchors PeerInfoSettingsItems не соответствовали исходнику upstream. Обновлены миграционные варианты helper-ов и тесты на чистой форме upstream. Локально: 150 pytest passed, overlay дважды применён, Android audit 33/33, py_compile и diff-check прошли. Исправление следует отправить и повторить simulator build.
- 2026-12-19: Коммит `d14054f` отправлен в GitHub; `git ls-remote origin main` подтверждает тот же SHA. Повторно запущен бесплатный стандартный `xcode-27` simulator workflow `50413867449` на macOS 27.0.1 / Xcode 27.1. Он ещё выполняется, результат Bazel-сборки не получен.
- 2026-12-19: Run 50413867449 также остановился до компиляции: `ChatEntityKeyboardInputNode/BUILD` в закреплённом upstream использует Bazel label `//submodules/AccountContext:AccountContext`, а патчер искал только label без target name. Исправлен поиск обоих вариантов якоря и проверка обоих допустимых написаний SettingsModel dependency; прежние workflow проверки подтверждают успешные checkout и preflight. После исправления 150 pytest, overlay force+normal, Android audit 33/33, py_compile и diff-check прошли. Следует опубликовать исправление и повторить запуск.
- 2026-12-19: Run 50414513825 остановился в patcher на `StoryContainerScreen/BUILD`: закреплённый upstream использует `//submodules/AccountContext` без target suffix. Patcher теперь распознаёт оба написания AccountContext и SettingsModel labels. Локальные проверки после изменения: 150 pytest passed, overlay force+normal, Android audit 33/33, py_compile и diff-check прошли; Swift/Bazel ещё не запускались.
- 2026-12-19: GitHub simulator run `50415090202` прошёл macOS/Xcode preflight и fetch закреплённого upstream, затем упал при повторном применении Ghost Mode patch к `MarkAllChatsAsRead.swift`. Исправление идемпотентности внесено локально и подтверждено 151 pytest, overlay force/normal, Android audit 33/33. Ожидается публикация исправления и новый запуск; Bazel compile и IPA не подтверждены.
- 2026-12-19: Run `50415694270` снова остановился на чистом `MarkAllChatsAsRead.swift`. Первое исправление покрывало уже изменённый локальный checkout. Исправлен pristine anchor, добавлен regression test, прямой тест на pinned `git show HEAD` проходит. Повторный запуск ещё не выполнен, сборка/IPA отсутствуют.
- 2026-12-19: GitHub simulator run `50416266954` прошёл preflight, pinned fetch, overlay и config, затем Bazel compile остановился в `SynchronizePeerReadState.swift:510`: несовпадение `Signal<Void>`/`Signal<Never>` внутри Ghost Mode `markDialogUnread`. Исправление добавляет `ignoreValues` для подтверждения синхронизации, source regression test проходит. Требуется повторить полный simulator build и после него перейти к device IPA/signing; baseline gate не пройден.
- 2026-12-19: Повторная baseline сборка `50466487415` прошла preflight и все подготовительные этапы, `Build simulator baseline` всё ещё in_progress. До проверки IPA для iPhone и перехода к подписанному device workflow ещё не дошли.
- 2026-12-19: License audit iOS остаётся открытым. Добавлен inventory 60 notice/license paths для pinned checkout и 14 submodules; автоматические hints не являются правовой классификацией, все записи требуют ручной совместимости-проверки. Требуется определить bundled/link scope и завершить review до release.
- 2026-12-19: Swift model CI `50466454856` прошёл, но он не компилирует Telegram app target. Полная release Simulator Bazel-компиляция run `50466487415` остаётся in_progress; baseline gate не пройден.
- 2026-12-19: Simulator run `50466487415` failed in Bazel after 5,433 s at `SynchronizePeerReadState.swift:509`: the inner map operation mixed `Signal<Never, NoError>` from retrying `markDialogUnread` with `Signal<Never, PeerReadStateValidationError>` from local Postbox confirmation. Patcher now uses `mapToSignalPromotingError` and ignores the confirmation value. Source tests and overlay checks pass locally; Swift compile remains unverified until the next macOS run.
- 2026-12-19: Исправление retry/error promotion отправлено в `322ec3b`. Новый simulator run `50476042245` прошёл все подготовительные этапы и сейчас выполняет Bazel compile. До окончания компиляции baseline gate и выдача IPA остаются незавершёнными.
- 2026-12-19: Исправлена некорректная CSV-строка README-A09 и добавлена в `audit_android.py` проверка структуры всей 52-строчной матрицы. Исходная проверка `33/33` не выявляла смещение колонок в matrix. Новый audit проходит, матрица разбирается без лишних/отсутствующих полей. Проверить, что GitHub workflow audit запускается на новом commit.
- 2026-12-19: GitHub Source audit `50480355399` подтвердил исправленную матрицу и pinned AyuGram4A на `2189cc6`. Остаётся блокер полной iOS-компиляции: simulator run `50476042245` выполняет Bazel target.
- 2026-12-19: Master prompt audit обнаружил смещение ID README-функций и отсутствие ledger row для собственных API credentials. IDs и coverage исправлены; старые ссылки в исторических progress/blocker entries соответствуют прежней нумерации, текущая матрица authoritative. Требуется запустить GitHub Source audit для нового schema/ID guard. Simulator Bazel run `50476042245` всё ещё выполняется.
- 2026-12-19: Master-aligned Android ledger прошёл GitHub Source audit `50480780536` (`c812f9c`). Открыт только полный iOS Bazel compile/device gate; run `50476042245` остаётся in_progress.
- 2026-12-19: Уточнён license/build scope G.722: оба codec source включены в pinned WebRTC `webrtc_sources` и объединённую библиотеку `//third-party/webrtc`; `TgVoipWebrtc` зависит от неё. Лицензионный вопрос CMU-derived части остаётся реальным distribution blocker, а не только неопределённостью инвентаря. Bazel compile simulator run `50476042245` ещё выполняется; финальная ссылка/IPA пока не проверены.
- 2026-12-19: Добавлена account-local Premium интеграция `ChatListController.reloadFilters` для папок и вкладок. Source/regression проверки и overlay проходят, но активный macOS build `50476042245` запущен на предшествующем commit и не включает эту последнюю правку. Нужен свежий Bazel run после завершения текущего; IPA/device gate не пройдены.
- 2026-12-19: Локальный Premium добавлен ещё и в legacy Add Chats to Folder. Последний опубликованный build run `50476042245` не включает эту правку, новый workflow пока не запущен. Все 154 локальных теста и аудит матрицы проходят; остаются Bazel compile/device проверки и G.722 license clearance.
- 2026-12-19: Диспетчнут публичный Simulator workflow `50481630714` на последнем source commit `f4849b6`; запуск отмечен GitHub как pending. Старый `50476042245` всё ещё in_progress. На данный момент ни один не дошёл до подтверждённого успешного Telegram app build; device IPA и AltStore-проверка отсутствуют.
- 2026-12-19: Account-local Premium протянут ещё в оба legacy folder-creation flow. Локальные тесты и overlay проходят. Workflow `50481630714` запущен до этой последней правки и поэтому не проверит её; свежий Simulator compile потребуется после текущих очередных runs. iPhone test и IPA отсутствуют.
- 2026-12-19: Simulator run `50481630714` был поставлен в очередь и не получил runner, потому что `50476042245` занимает тот же concurrency group. Так как его checkout commit `f4849b6` устарел относительно текущего `ee5f5ad`, отменил только этот queued run. Активную Bazel-сборку не прерывал. Следующий dispatch после неё должен брать свежий main.
- 2026-12-19: Ещё три folder settings surface добавлены в локальный Premium порт (display tags и reorder, плюс ранее проверенные suggested/manual create). Последний GitHub build runner всё ещё занят сборкой старого source commit; новые изменения ждут следующего свежего simulator run. 156 локальных тестов проходят.
- 2026-12-19: Актуальность source pins подтверждена `git ls-remote`: Telegram-iOS master/HEAD и AyuGram4A rewrite/HEAD совпадают с lock. Активный Bazel job `50476042245` остаётся in_progress более часа; логи будут доступны после завершения шага. Latest source commit `da43038` требует отдельной сборки.
- 2026-12-19: Android source matrix обновлена по ChatListFilterPresetListController display-tags/reorder gates. После проверки pinned git refs никакой актуализации SHA не требуется. Build `50476042245` остаётся in_progress более часа; он использует предыдущий source commit. Нужен свежий workflow на актуальном main после освобождения concurrency group.
- 2026-12-19: CI/QA/GitHub setup документы синхронизированы с фактическим публичным репозиторием и последними workflow status. Полный simulator build и IPA остаются открытыми.
- 2026-12-19: Folder editor presentation gates теперь тоже используют локальный Premium. Изменение вошло в локальные проверки, но не в текущий active build `50476042245`; свежая simulator compilation на актуальном main потребуется.
- 2026-12-19: Add Include Chats внутри редактора папки теперь учитывает account-local Premium. Это latest source change, отсутствующий в `50476042245`; свежая simulator compilation требуется после текущего run.
- 2026-12-19: В свежем доступном логе run `50476042245` найдена ошибка отсутствующего `.git` metadata в sandboxed dav1d при генерации version header. Следующие compile commands продолжились, поэтому не стал патчить workaround до терминального результата. Archive последней части лога отстаёт примерно на десятки минут; actual job по GitHub остаётся in_progress.

- 2026-12-19: Simulator run `50476042245` завершился ошибкой после 5,643 секунд, на 14,000/14,792 Bazel actions. Причина — `ChatEntityKeyboardInputNode.swift:2838`, вызов `Self.hasPremium` внутри gesture-recognizer closure не разрешился к static helper. Исправлен overlay на явный `ChatEntityKeyboardInputNode.hasPremium`; локальные проверки: 157 pytest passed, Android audit PASS (33 keys, 53 rows), overlay force+normal, py_compile и diff-check. Полная macOS сборка этого исправления ещё не запускалась.

- 2026-12-19: Исправление `Self.hasPremium` отправлено в `c9e02bb`; Simulator workflow [50485374470](https://github.com/USTIKscam/ayugram-ios/actions/runs/50485374470) запущен на этом SHA с бесплатным стандартным `xcode-27`. Runner preflight прошёл; workflow сейчас получает закреплённый Telegram-iOS source. Результат Swift/Bazel ещё не получен.

- 2026-12-19: Run `50485374470` завершил preflight, получение pinned source, overlay и config/provisioning setup. Job перешёл к Bazel `Build simulator baseline`; terminal result пока отсутствует.

- 2026-12-19: The newly ported account-owner avatar-video Premium gate is source-tested against the pinned checkout and is in the feature ledger. Full Bazel compile and on-device animation verification remain open; this is included in the outstanding local-Premium presentation review.

- 2026-12-19: Swift model workflow `50485975958` завершился success на commit `371f471`. Полный Telegram app Bazel build `50485374470` ещё выполняется на `c9e02bb`, поэтому ни avatar-video изменение, ни конечный пакет пока не прошли full-app compile.

- 2026-12-19: `git ls-remote` подтвердил без изменений Telegram-iOS master `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` и AyuGram4A rewrite `7013145676d36d82ee13c02a89f72097b7490dcd`. Старый stalled run `50485374470` отменён. Свежий run `50487975590` перешёл к полному Bazel Simulator compile после успешных setup steps; сейчас активен, а GitHub пока возвращает 404 для job-log blob. Ждём фактический compile result. Baseline gate, device IPA и AltStore verification всё ещё не пройдены.

- 2026-12-19: Overlay дополнен local-Premium remove-ad gate для ChatList V2 search. Полная локальная проверка прошла (`160` тестов). Run `50487975590` не содержит этого изменения, так как стартовал раньше. После commit нужен следующий simulator run для проверки нового source вместе с полным app compile. Baseline gate и IPA остаются открытыми.
- 2026-12-19: Новый code commit `080e1f3` отправлен; Simulator run `50496948170` поставлен в очередь за in-progress run `50487975590`. Он должен проверить этот новый gate. Результатов macOS compile пока нет.

- 2026-12-19: После нового source-аудита локальный Premium включён в оставшиеся найденные Story editor controls и GiftViewScreen owned-gift wear UI. Эти изменения ещё не отправлены в GitHub и не входят ни в один активный workflow; старый queued run `50496948170` проверит только V2 search fix и должен быть заменён актуальным commit/run. Полный Swift/Bazel compile остаётся незавершённым.
- 2026-12-19: Story/gift изменения отправлены в commit `f167f04`. Stale queued run `50496948170` отменён до запуска; актуальный Simulator run `50497333317` ожидает concurrency slot за `50487975590`. Текущая Bazel-сборка не включает ни V2 search fix, ни Story/gift изменения; IPA и baseline gate ещё не достигнуты.
- 2026-12-19: Дополнительно исправлены local-Premium checks saved-message search и TextProcessingScreen. Эти правки ещё не включены в активный/queued workflow; queued `50497333317` теперь тоже устарел и будет заменён. Local migration, duplicate cleanup, `160` tests и Android audit проходят; full-app compile остаётся главным blocker.

- 2026-12-19: Code commit 80d0f99 включает local-Premium исправления V2 search, Story editor, GiftViewScreen, saved-message search и TextProcessingScreen. Run 50497333317 отменён как устаревший до старта; актуальный run 50497995576 pending за 50487975590. Никакой full-app compile или IPA ещё не подтверждён.
- 2026-12-19: Добавлена account-local Premium презентация для GiftOptionsScreen, без изменения server purchase authorization. Новые правки ожидают commit и свежий workflow; run `50497995576` не содержит GiftOptions. Полный Swift/Bazel compile остаётся незавершённым.
- 2026-12-19: Local Premium добавлен ещё в V2 story stealth, own-story caption entities и CameraScreen post-intro recheck. Эти исходники ещё не входят в queued run `50498240572`; после commit нужен новый simulator run. Full Bazel compile и IPA не подтверждены.

- 2026-12-19: Latest code commit ad0a7e1 and workflow 50498240572 queued. It replaces 50497995576, canceled before starting because it lacked GiftOptionsScreen changes. Current active compile 50487975590 remains in progress on older source. No baseline or IPA yet.

- 2026-12-19: Commit e6e9d68 pushed with the latest Story Premium gates. Run 50498240572 canceled while pending; run 50499722728 is latest and queued behind 50487975590. No full compile or IPA yet.

- 2026-12-19: Новый gate пересылки rich-text проверен локальными source/idempotency тестами, но полный Swift/Bazel compile ещё не проверил его. Текущий ожидающий workflow 50499722728 собран с e6e9d68 до этого изменения. Активный 50487975590 выполняет старую сборку, его step log пока не возвращается. IPA для физического устройства не собран.

- 2026-12-19: Deleted-message author display metadata was added as an iOS-local enhancement. Full simulator compile, archived-record device decoding, and archive interaction remain unverified. Telegram-native forward attribution still requires a live original message, which deleted-history records do not retain.

- 2026-12-19: Old simulator run `50487975590` has no retrievable log progress after 14:30:52 UTC, though GitHub still reports its Bazel step active. This does not yet prove a build failure. Simulator concurrency is split by source SHA so the current port can compile independently on a standard public macOS runner.

- 2026-12-19: Latest-source simulator validation is in progress in run `50501309646`; preflight passed and pinned-source fetch is running. The stale duplicate queue was canceled. Full Bazel compile/package and physical-device IPA remain unverified.

- 2026-12-19: Путь расшифровки encrypted device artifact на ПК локально проверен на синтетическом payload, ключевая пара совпадает. Это не заменяет проверку настоящей IPA. MacOS CMS profile signing, сборка arm64 device IPA и импорт/переподпись AltStore пока не подтверждены.

- 2026-12-19: Run `50501309646` уже собирает приложение после успешного overlay. До окончания Bazel шага пока нет доступного лога компилятора или артефакта; результат сборки остаётся неизвестным.

- 2026-12-19: Текущий главный блокер — полный Bazel simulator build run [50507974258](https://github.com/USTIKscam/ayugram-ios/actions/runs/50507974258) всё ещё in_progress на Build simulator baseline; job logs API возвращает BlobNotFound, поэтому прогресс действий и compile diagnostics пока недоступны. После успеха требуется device IPA workflow и проверка артефакта/AltStore. Полный feature port также остаётся незавершённым: Android matrix содержит PARTIAL элементы для presentation-only Premium gates, local history parity, локализации и лицензий; см. docs/ANDROID_FEATURES.csv.

- 2026-12-19: Повторно проверен блокер formatting archive: media captions уже используют тот же message text/entity путь, что обычный текст, и передаются в archive viewer вместе с вложениями. Matrix note и регрессия уточнены; source confirms wiring, но Swift/Bazel compile и iPhone rendering ещё не выполнены.

- 2026-12-19: Два Simulator run сейчас параллельно выполняют полный Bazel build на публичных стандартных macOS runner. Новейшая сборка 50509139533 включает актуальный overlay и проверку media-caption entities. Активные job logs пока недоступны (BlobNotFound), terminal result и IPA не получены. После успешного baseline нужен отдельный device IPA workflow.

- 2026-12-19: Local-Premium parity audit confirms iOS must port Android's client UI/limit call sites while preserving owner-only user-status semantics and server authorization. The Android reference centralizes local state in `UserConfig.isPremium`, but iOS intentionally integrates individual scoped gates. Remaining direct gates and device behavior are not fully verified; see `docs/ANDROID_SOURCE_AUDIT.md`.

- 2026-12-19: Public-channel link local-Premium UI/limit gate is now ported and statically checked. The current Simulator baseline run `50509139533` remains in progress at Bazel; there is no compiler result yet. Full feature parity and physical-device IPA remain outstanding, so no reliable completion date can be given.


- Latest source revision `ad673936199df6da059670b5038ebd615b41cef9` has Simulator run `50510574003` queued. Older Bazel runs remain active, so the latest source has not yet been compiled. Device IPA still awaits a successful baseline.

- 2026-12-19: Archived-media clear/logout race is guarded by account generation tokens and serialized writes. The overlay generator now refreshes stale pre-existing media helpers, verified by force/reapply and regression tests (`170 passed`). These Swift changes still lack Xcode compilation. Existing GitHub Simulator run `50513239411` remains in progress at Bazel for older source `d6ac96c`; its job has completed setup and overlay but no terminal compiler result. No IPA exists. A fresh hosted build is intentionally pending feature-port completion.

- 2026-12-19: Local Premium now also covers three reaction context-menu client gates in ChatControllerOpenMessageContextMenu. The pinned source transform and its idempotency test pass; Telegram server authorization is unchanged. Full Swift/Bazel compile and device interaction are still pending. The broad Premium callsite audit and other PARTIAL matrix items remain open.

- 2026-12-19: Saved-message reaction tags and their share-menu entry now account for local Premium in the two remaining client gates found in this path. Source/idempotency checks pass (`172` full Python tests), but Swift compilation and device behavior remain unverified. The broader Premium callsite audit and other PARTIAL matrix items remain open; simulator run `50513239411` still reports Bazel in progress on older source `d6ac96c`.

- 2026-12-19: The saved-message reaction tag editing context menu now also honors account-local Premium. Updated source-level regression coverage and Android feature matrix pass; no fresh Bazel/IPA run was launched because the port remains incomplete. Existing simulator run `50513239411` is still on older source.

- 2026-12-19: `ChatControllerLoadDisplayNode` send-as, quick-reply, and premium-emoji client gates now honor account-local Premium. Pinned-source integration and full Python suite (`173 passed`) pass. Xcode/Bazel and device verification remain outstanding, as do the other PARTIAL feature rows; no IPA yet.

- 2026-12-19: Chat reaction inline layout and client Premium-limit guidance now use effective account Premium, with server count/RPC validation intact. Full Python suite passes (`174`), source overlay idempotency and Android audit pass. Swift compile, iPhone interaction and IPA remain outstanding.

- 2026-12-19: Todo-bubble item interaction now honors account-local Premium, with the direct SettingsModel Bazel dependency declared. Source/idempotency and force/reapply checks plus 175 Python tests pass. No Swift compile, iPhone verification or IPA yet; broad port and other PARTIAL features continue.

- 2026-12-19: Premium emoji rendering in the final ChatControllerNode composition/send path now observes active account-local Premium while preserving peer-specific and Secret Chat conditions. Overlay test suite passes (`175`), but Xcode compile, runtime verification and IPA remain outstanding.

- 2026-12-19: Chat translation banner now receives effective server/local Premium, matching the runtime translator gate. Source and Python checks pass; macOS compile and real translation behavior on iPhone still need verification.

- 2026-12-19: Revalidated pinned source heads with `git ls-remote`; Telegram-iOS and AyuGram4A SHAs in `UPSTREAM_LOCK.json` remain current. The old Simulator run `50513239411` still reports Bazel in progress on commit `d6ac96c`; it does not compile recent local changes. No current-source build or IPA yet.


- 2026-12-19: V2 folder-tab lock checks теперь используют local Premium. Run `50510574003` уже проходит fetch, но собран с предыдущим commit и не проверяет этот последний diff. Нужен свежий Simulator compile после push; device IPA и полный parity остаются неподтверждёнными.


- 2026-12-19: Runtime speech-to-text local-Premium gate добавлен, но пока не прошёл полный overlay+Bazel run. Очередной compile должен включить его и V2 folder-tab fixes; актуального compile result и device IPA по-прежнему нет.


- 2026-12-19: Emoji-status gift-wear tip gate теперь учитывает локальный Premium. Изменение требует полного overlay и macOS Bazel compile; iPhone UI и Telegram RPC не проверены.


- 2026-12-19 16:29 UTC: Latest full-source Simulator run `50511097160` is queued. Older Simulator builds `50510574003` and `50507974258` remain in progress at Bazel; their live logs are unavailable. The current source therefore still lacks compiler verification and no device IPA exists.


- 2026-12-19: Старые Simulator jobs отменены; latest-source run `50511097160` теперь выполняется и завершил preflight, но остаётся на upstream fetch. Нужен Bazel terminal result, затем device IPA workflow и AltStore проверка.


- 2026-12-19 16:34 UTC: Latest-source simulator run `50511097160` has reached Bazel after all setup/overlay steps succeeded; `50511097143` Swift model tests passed. Full app compile remains in progress; device IPA awaits that gate.


- 2026-12-19: News-feed local-Premium client gates are now consistent across root tab, channel membership UI, and chat title. App-config gate remains, and Telegram may reject server operations without actual Premium. Latest-source compile has not included this newest patch; full Bazel and device checks remain pending.


- 2026-12-19 16:36 UTC: Current commit `6fe46a4` has Simulator run `50512006121` queued. Run `50511097160` is still building the previous source revision under Bazel. Neither has a terminal app compile result; the latest patch awaits its own build.


- 2026-12-19 16:40 UTC: Current commit `6fe46a4` passed hosted preflight, upstream fetch, overlay and configuration; full Bazel simulator build is running in `50512006121`. Companion model tests passed. No terminal app compile or device IPA yet.


- 2026-12-19: Profile Note link rendering now honors viewer-side local Premium as well as owner-side state. Source tests pass; the active `50512006121` build predates this patch, so the latest code still needs a macOS compile.


- 2026-12-19 16:45 UTC: Latest-source Simulator run `50512866878` has passed runner preflight and is fetching upstream source. Model test run `50512866884` is queued. No current-revision Bazel terminal result or IPA exists.


- 2026-12-19: Swift model tests `50512866884` passed for the latest source. Simulator run `50512866878` is still fetching pinned upstream; app compile and IPA remain unverified.


- 2026-12-19: Story-reply Premium placeholder now includes account-local Premium. The current active Bazel run predates this patch; no compile or on-device verification of this gate yet.


- 2026-12-19 16:49 UTC: Swift model tests `50513239361` passed. Current-source Simulator run `50513239411` is still fetching pinned Telegram-iOS; no Bazel compile or IPA yet.


- 2026-12-19 16:50 UTC: Latest-source simulator run `50513239411` has reached Bazel after successful setup and overlay; Swift model tests passed. App compile is still in progress and no IPA exists.

- 2026-12-19 16:57 UTC: Небольшой локальный privacy fix добавляет физическое удаление истёкших archived-media файлов при следующем открытии истории, чистит битые UserDefaults-ссылки и применяет прежний 100 MiB total cap без выхода из каталога аккаунта. 168 automated tests pass, Android audit 33/53 pass. Требуется включить этот новый код в следующую macOS compile. Existing Simulator run `50513239411` всё ещё в Bazel, логи недоступны; compile результата и IPA пока нет.

- 2026-12-19 17:03 UTC: Профильная подсказка о Premium-лимите аккаунтов теперь учитывает account-local flag для текущего и связанных аккаунтов. Изменение только в клиентской подсказке и не изменяет Telegram RPC/entitlement. Regression/overlay checks и 168 Python tests passed, Android audit 33/53 passed. Полная компиляция остаётся ожидаемой; запущенный старый Simulator workflow продолжает Bazel и его job logs ещё недоступны.

- 2026-12-19 17:05 UTC: Local Premium в SettingsEditPage теперь отражается в подсказке лимита для текущего и связанных аккаунтов. Patcher migration поддерживает как исходную, так и ранее overlay-изменённую форму; 168 tests, Android audit 33/53 и повторное применение overlay проходят. Новая ревизия пока локальная и не включена в активный Simulator job; IPA и терминальный результат Bazel отсутствуют.

- 2026-12-19: Основные подписи функций AyuGram теперь локализованы для BE/ES/PT/UK по pinned Android `ayu.xml`, с RU и EN fallback. Остальные строки iOS настроек/архива остаются частично английскими; README-Localization по-прежнему PARTIAL. Автотесты 169 passed, локальный Swift/Bazel compile и проверка на iPhone отсутствуют.

- 2026-12-19: `saveMedia` больше не отбрасывает уже-полные локальные Telegram ресурсы только из-за отсутствующего предварительного размера. Проверка полного/фактического ресурса и лимита 20 MiB остаётся перед записью; загрузка сети не инициируется. Source regression test и 169 Python tests проходят; compile/iPhone проверка ожидают macOS job, который всё ещё in_progress на Bazel.

- 2026-12-19: Пinned-source audit подтвердил optional `Int64` размер ресурса; ноль теперь допускается как неизвестная предварительная оценка, итоговые нулевые или чрезмерно большие данные всё ещё отклоняются. 169 tests and source overlay checks pass. Bazel workflow остаётся in progress; device build и IPA отсутствуют.

- 2026-12-19 17:09 UTC: Исправлено покрытие `saveMedia` для cached preview image/file внутри `TelegramMediaWebpage`; раньше учитывались только прямые TelegramMediaImage/File. Сетевой fetch не добавлялся; существующие scope, TTL/Secret/protected exclusions и byte limits сохранены. 169 tests, overlay/idempotency and audit checks pass; build/device verification remain pending.

- 2026-12-19 17:31 UTC: Активный simulator run `50513239411` всё ещё выполняет Bazel job `155861976315`; API шагов показывает прогресс только до `Build simulator baseline`, а запрос логов возвращает `BlobNotFound`. Текущие локальные тесты проходят (175), но они не доказывают Swift/Bazel сборку. Проверенный IPA отсутствует. Device IPA workflow ещё не стартовал.

- 2026-12-19 17:36 UTC: `Ayu-A19` расширен checkbox-адаптацией в штатном iOS подтверждении удаления. Изменение пока source-tested, но не собрано и не проверено на iPhone. Предыдущий simulator run `50513239411` всё ещё выполняет Bazel job `155861976315`; его логи недоступны (`BlobNotFound`), а run не включает новый checkbox-код.

- 2026-12-20 01:36 UTC: Первый полный simulator Bazel run `50513239411` завершился failure после 14,290/14,792 действий с двумя одинаковыми scope errors `isAccountPremium` в Story контекстном меню. Исправление внесено в source overlay и локально source-tested (177 tests, Android audit 33/53, force-reapply и diff-check pass). Нужен следующий сборочный проход после окончания портирования. IPA отсутствует.

- 2026-12-20 01:37 UTC: Исправление двух Story scope errors проверено локально по исходному pinned Telegram source и idempotency-тестом. Предыдущий run всё ещё доказывает только старый compile failure; новый код пока не собран. Открыты device проверки и полноценная сборка.

- 2026-12-20 04:40 MSK: `sendUploadProgress` call-path audit now covers both cloud `messages.setTyping` and Secret Chat `messages.setEncryptedTyping`; the only other direct call in `TypingDraftStop.swift` is the stop-draft action. Source test passes. Device/network behavior remains unverified.

- 2026-12-20 04:45 MSK: Static source audit found exactly two `account.updateStatus` calls, both gated in `ManagedAccountPresence.updatePresence`, with account-scoped live settings refresh. Added a regression test. Runtime and compile verification pending.

- 2026-12-20: Последний опубликованный simulator run `50513239411` завершился compile failure на старом commit до исправления Story Premium scopes. Текущие локальные правки после него не запускались. Исправлен source-level regression test для read-state/Ghost Mode; 180 Python tests и Android audit 33/53 проходят. `gh` в локальной среде отсутствует, поэтому новый Actions run отсюда не инициирован. Проверенного IPA текущего кода нет. В рабочем дереве сохранён пользовательский untracked `tools/ozon-cheapest.js`.

- 2026-12-20: `Ayu-A18` теперь сохраняет авторскую атрибуцию при повторной отправке локального архива через отдельное сообщение с автором, исходным peer и timestamp. Оно не имитирует системный Telegram forward header. Source test и локальная suite проходят; Swift/Bazel compile и iPhone upload behavior не проверены.

- 2026-12-20: Локализация основных AyuGram-переключателей расширена на 12 записей для белорусского, испанского, португальского и украинского. Остальные строки и экранное переполнение на устройстве ещё не проверены. Swift/Bazel сборка не запускалась.

- 2026-12-20 10:37 UTC: Simulator run `50614312132` reached Bazel but failed before compilation in PostboxImportCheck: `ChatControllerAdminBanUsers.swift` uses a transactional `account.postbox` bridge for the opt-in archive-before-delete flow and was missing from the explicit access allowlist. Overlay installer now registers that deliberate bridge and its idempotency test passes. Re-run pending on the corrected commit; no new IPA.

- 2026-12-20 10:46 UTC: Run `50614893935` failed one stage later than the previous run. `ChatControllerAdminBanUsers.swift` requires a deliberate Postbox access exception, but must not be listed as a Postbox importer because its imports do not include Postbox. Overlay generation and test now distinguish the lists. Third run pending.

- 2026-12-20 10:50 UTC: Latest simulator run `50615399497` is actively building the release simulator target after all overlay/Postbox checks passed. Model workflow `50615399483` succeeded. Bazel compile has not reached a terminal result; wait for its logs before diagnosing. No device build or IPA yet.

- 2026-12-20 11:58 UTC: Live job API still reports run `50615399497` in progress. Latest downloadable Bazel tail (11:51 UTC) shows 8,274/14,792 actions, no visible error, then no newer published logs for about seven minutes. Not classified as terminal while GitHub still reports `in_progress`; check same run again for newer output or terminal conclusion.

- 2026-12-20: Повторная проверка: simulator run `50640393558` всё ещё выполняет Bazel job `156259051359`; подготовительные шаги успешны, логи возвращают `BlobNotFound`, артефактов пока нет. Через авторизованный GitHub браузер запрошен device run `50641829456` на ветке `main`; GitHub показал `Workflow run was successfully requested`, run в очереди. `xcode-27` подтверждён как стандартный M1 macOS runner, бесплатный для публичного репозитория. До завершения device workflow проверенного IPA нет.

- 2026-12-20: `git ls-remote` повторно подтвердил закреплённые SHA Telegram-iOS master `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` и AyuGram4A rewrite `7013145676d36d82ee13c02a89f72097b7490dcd`. Simulator run `50640393558` всё ещё на Bazel, лог недоступен (`BlobNotFound`). Device run `50641829456` остаётся queued, job API пока не содержит назначенного runner/job. Проверенного IPA нет.

- 2026-12-20: Расширил BE/ES/PT/UK локализацию экрана удалённых сообщений: заголовок, лимиты, выбор, export, отправка в Telegram, подтверждение очистки, текст ревизии и custom reactions. Добавлены idempotency/source assertions и полная проверка четырёх языков для archive controls. `pytest tools/tests` — 181 passed; `py_compile`, `git diff --check` и Android audit (33 preferences/53 rows) прошли. Swift/Bazel compile и экран на iPhone ещё не проверены.

- 2026-12-20: Завершён source-level аудит локализации экрана AyuGram: каждый ключ `ayuGramFilterString` переведён на BE/ES/PT/UK, включая проверки фильтров, подсказки, локальный Premium, историю сообщений и export. Добавлены тесты полноты для всех используемых ключей. `pytest tools/tests` — 182 passed; Python compile, diff-check и Android audit 33/53 прошли. Swift и визуальное отображение локалей на iPhone пока не подтверждены.

- 2026-12-20: Device run `50641829456` получил runner `156266944833`: preflight, pinned-source checkout, overlay, temporary AltStore profiles и build config завершились успешно. Сейчас активен `Build arm64 device IPA`; шаги verification/encryption/upload ещё pending, IPA не подтверждена. Device job logs пока возвращают `BlobNotFound`. Этот run собирает SHA `1fd41d8`; последующие локальные commits `adaffde` и `52d8745` с локализацией ещё не запушены. Simulator run `50640393558` остаётся на Bazel. Latest local tests: 182 passed, Android audit 33/53.

- 2026-12-20: Повторно проверен AyuSync по закреплённому Android source. Клиентский протокол открыт (`GET /user/v1`, POST registration/force-sync и WSS `/sync/ws/v1`), но backend repo недоступен. Клиент передаёт Telegram user ID, device ID, dialog IDs, read max IDs и unread counts; при подключении проверяется серверное AyuGram MVP. Матрица уточнена: blocker — отсутствующий/неподтверждённый сервер, а не отсутствие Android-клиента. Никакие данные не отправлялись.
- 2026-12-20: IPA ещё не получена. Device workflow `50641829456` остаётся на шаге Bazel-сборки, а текущие локальные коммиты с переводами ещё не вошли в этот run. После завершения сборки потребуется проверить artifact и установить/запустить приложение на iPhone. AyuSync backend остаётся недоступным и неподтверждённым, поэтому read-state metadata к внешнему серверу не отправляется.
- 2026-12-20: Последние локальные исправления и переводы опубликованы в `main` (`dc65a4d`). Активная сборка `50641829456` использует предыдущий SHA `1fd41d8`, поэтому её IPA, если сборка пройдёт, будет устаревшей относительно текущей ветки. После завершения потребуется новая device build на текущем HEAD, затем AltStore install/launch verification.
- 2026-12-20: В локальном Premium найден ещё один presentation-only путь `SharedAccountContext.performAccountSettingsImportIfNecessary`, который по серверному `user.isPremium` выставлял Premium default loopEmoji и игнорировал localPremium. Исправлен в source overlay; серверное право на отправку/платные RPC не меняется. Остались другие Premium UI consumers в матрице, полная компиляция и проверка на устройстве.
- 2026-12-20: Device run `50641829456` завершился после 7,193 секунд. Ошибка точная: Swift `expected pattern` в `ChatListV2ScreenFolderMenus.swift:112`, вызвана malformed `combineLatest` в local Premium patcher. Исправление проверено полным suite (182), audit 33/53, py_compile и diff-check. Нужен свежий device workflow на текущем HEAD и анализ следующих compile diagnostics.

## 2026-12-21 — актуальный device build

- GitHub Actions принял новый device/AltStore workflow на main (`ace8085b4ba4638362557897f9fa25393305071e`). Run выполняется.
- Проверенный IPA пока отсутствует. Прошлая сборка завершилась Swift compile failure в ChatListV2ScreenFolderMenus.swift:112; overlay исправлен и опубликован, теперь нужна проверка новой сборкой.
- Срок заранее неизвестен. Недавние полные device builds занимали около 2–3 часов.

- Текущий blocker — незавершённый Bazel device compile run #13. На момент последней проверки run в статусе In progress, Bazel анализирует target `//Telegram:Telegram`; завершённого IPA/artifact ещё нет. Локальные 182 tests и Android audit зелёные, но они не заменяют Swift compile/device verification.
- На 2026-12-22 device job #13 остаётся активным и продвигается (`1,854 / 14,882` Bazel actions). Это не failure, но до полного `Build arm64 device IPA`, проверки артефакта и AltStore installation gate нельзя утверждать, что IPA готова.
- Последняя проверка device job #13 — `2,629 / 14,882` Bazel actions, in progress. Видимые предупреждения относятся к upstream Metal/libpng; compile failure пока нет.
- Device job #13 находится на `3,173 / 14,882`; видимые compile warnings upstream, ошибок пока нет. Портированные AyuGram targets в live tail ещё не достигнуты.
- Полный DOM tail исправил впечатление о застое: job #13 достиг `5,340 / 14,882` actions и активен. Последний tail содержит продвижение Rust/MessageWidget/BoringSSL/FlatBuffers, compile error не виден; требуется продолжать build до terminal result.
- 2026-12-22: Device job #13 всё ещё `in_progress`, но GitHub job-log API пока не отдаёт записи новее 7,240/14,882 actions (последняя запись 21:32:24 UTC, live status проверен в 21:42 UTC). IPA/artifacts отсутствуют, verify/encrypt/upload ещё не начались. Это не terminal failure; прежний 5,340 progress entry superseded свежим доступным логом, требуется poll того же job.
- 2026-12-22: Новая client-side local Premium messaging-panel интеграция source-tested, но Swift/Bazel compile и iPhone behavior не подтверждены. Device run #13 всё ещё `in_progress`, а latest logs stale на 7,240/14,882 actions с 21:32:24 UTC; проверка и загрузка IPA pending, artifact list пуст.
- 2026-12-22: Проверка в 21:48 UTC подтвердила, что device job #13 всё ещё `in_progress`, но job logs застыли на 7,240/14,882 примерно 16 минут; artifacts отсутствуют. Новая local Premium правка запушена commit `31f48f8` и не входит в старый run. Дождаться terminal result этого run, затем собрать актуальный HEAD; IPA и Swift compile новой правки пока не подтверждены.
- 2026-12-22: Корневой GPL-2.0 notice и upstream credits добавлены и сверены с закреплённым AyuGram4A LICENSE. Это закрывает отсутствие top-level license notice, но не заменяет проверку индивидуальных bundled dependency/asset notices перед распространением IPA.

- 2026-12-22: Device job #13 всё ещё in_progress, логи не обновились после 7,240 / 14,882 Bazel actions, артефактов нет. IPA ETA неизвестна. A10 transient row mark остаётся PARTIAL. Добавлен безопасный post-deletion toast с настроенной меткой и фрагментом архивного текста, без восстановления удалённой Postbox-записи. Нужны Swift/Bazel compile и проверка сценариев удалений на iPhone.

- 2026-12-22 live poll: job #13 продвигается крайне медленно или лог завис на target analysis (3,716 configured targets без новых строк при повторном открытии спустя ~8 минут). Статус GitHub пока `in_progress`, поэтому не считаю run завершённым и не отменяю его. Его SHA `ace8085` старше текущего кода; перед следующей release build дождаться terminal status и собрать обновлённый HEAD.

- 2026-12-22: A02 теперь следует Android source behavior и снимает iOS layer-level screenshot protection в Secret Chats, включая view-once/TTL media. Это позволяет сохранить содержимое вне Telegram и повышает риск; still screenshot остаётся видимым собеседнику, screen recording может оставаться возможной и не отправляет screenshot RPC. До baseline release нужны Swift/Bazel compile и ручные disposable-account сценарии A02/A06 на iPhone.
- 2026-12-22: IPA остаётся неподтверждённой. Полный overlay интегратор и 185 локальных тестов проходят, но это не заменяет Swift/Bazel сборку. Проверенный ранее GitHub Actions device run #13 не имел IPA artifact, остановился в доступном логе на Bazel analysis и собирал старый SHA `ace8085`; свежий Actions статус сейчас нельзя получить через CLI, поскольку `gh` отсутствует. Не обещать дату IPA до появления успешного device workflow, проверки артефакта и AltStore install.
- 2026-12-22: Устаревший device run #13 отменён, артефактов не было. Свежий run #14 для `5591a87` принят GitHub и находится в очереди, ожидая завершения предыдущего serialized run; сборка, IPA и AltStore проверка пока не готовы.
- 2026-12-22: Device run #14 на актуальном `5591a87` всё ещё queued. Актуальный simulator run #66 на том же SHA продвигается, Bazel `1,942 / 14,792`; старые simulator runs отменены и должны освободить часть runner capacity. Это не доказывает device compile и не создаёт IPA.
- 2026-12-22: Свежий просмотр Simulator job #66 показывает продвижение `3,942 / 14,792` Bazel actions на текущем overlay SHA `5591a87`; лог продолжает исполняться. Это подтверждает лишь часть Simulator build. Device #14 остаётся queued и не проверялся компилятором; IPA отсутствует.
- 2026-12-22: Live GitHub Actions status: device workflow #14 `50915678156` remains `Queued` (job `157171584882` not started, no artifacts). Simulator #66 is active at `3,686 / 14,792` Bazel actions. No IPA ETA can be established until the device build starts and completes. Local regression checks passed: 185 tests and Android audit (33 preferences / 53 rows).
- 2026-12-22: Device #14 remains queued and Simulator #66 in progress. GitHub public run API provides no runner queue cause. Simulator cancellation was attempted via Git Credential Manager-backed API request but the local execution policy rejected it before any token or request was sent. No runner was cancelled and no credentials were exposed. Keep monitoring rather than claiming that cancelling the simulator would expedite device allocation.
- 2026-12-22: Simulator #66 remains `in_progress` in live GitHub UI, but accessible Bazel tail is still `3,690 / 14,792`; the job-log download endpoint returned storage 404. Device #14 remains queued. This is not a terminal build result. Continue polling the same runs; no IPA artifact exists yet.
- 2026-12-22: Full overlay re-application passed on pinned Telegram-iOS checkout, local patched diff spans 179 upstream files. 185 Python tests, patcher py_compile, Android audit, and `git -C ios-client diff --check` pass. Swift/Bazel compilation is still unverified. Device run #14 remains queued and Simulator #66 remains in progress with visible tail at 3,690/14,792; no IPA artifact.
- 2026-12-22 22:58 UTC: Two Simulator runs remain in progress. Old run #62 occupies a named hosted runner; its last available Bazel line was 11,537/14,792 at 22:14 UTC. Current #66 has a stale visible tail at 3,690/14,792 and its job-log API returns 404. Device #14 and model tests are queued. Runner capacity pressure is likely, but not confirmed by the API. No artifacts; no workflow was cancelled.

- 2026-12-22: AyuSync теперь PARTIAL: доступен только зашифрованный ручной snapshot import/export для cloud read states. Backend/автоматическая REST-WebSocket синхронизация по-прежнему недоступна и не проверялась. Код требует Swift/Bazel compile и ручного теста на двух устройствах.

- 2026-12-21 23:09 UTC: Device workflow #15 (00b3f0) стартовал после завершения устаревшего #14. Runner preflight passed, checkout upstream in progress. IPA build/encryption/upload pending; job-log endpoint пока 404. Simulator #67 active, model tests #108 passed.

- 2026-12-21 23:11 UTC: Device #15 достиг arm64 IPA build, но compiler output endpoint отвечает BlobNotFound/404. Пока невозможно подтвердить Swift/Bazel compile или определить ошибку из лога. Artifact отсутствует до завершения verify/encrypt/upload.

- 2026-12-21 23:24 UTC: Device #15 live Bazel tail достиг 4,172/14,882. Ошибок пока не видно, но AyuGram settings source ещё не компилировался. Продолжить наблюдение того же run.

- 2026-12-21 23:26 UTC: В device log есть upstream TD warning sysctl: command not found, однако CMake продолжил работу. Это пока не terminal error. AyuGram target ещё не дошёл до compile.

- 2026-12-21 23:29 UTC: Device #15 продвинулся до 5,267/14,882 и продолжает. Swift errors не обнаружены в доступной части live log, AyuGram settings compilation ещё впереди.
- 2026-12-22: Device workflow #15 (`50921908864`, source `e00b3f0`) остаётся в `Build arm64 device IPA`; свежий live log показывает 6,465/14,882 Bazel actions, видимых compiler errors нет, AyuGram target в tail ещё не подтверждён. IPA verification, encryption and upload не начались. RSA key pair was checked locally and matches. IPA is not ready.
- 2026-12-22: AyuSync UI wording now accurately describes encrypted manual file transfer. Local regression checks pass (186 tests, Android audit 33 preferences / 53 features, py_compile, diff-check). This copy/test change is not included in run #15 and has no macOS Swift/Bazel validation yet.

- 2026-12-22 23:38 UTC: Device #15 remains active in arm64 build. Live-log API storage 404 and UI pagination prevent a fresh exact Bazel count; last reliable count is 7,324/14,882. No IPA/artifact yet. Simulator #67 is also building with no artifact. Do not claim baseline gate or ETA.

- 2026-12-22: Новая source regression подтверждает local Premium → V2 folder state → Story posting gate, локальные 187 tests зелёные. Полная Swift/Bazel проверка ещё не получена. Device run #15 всё ещё строится, IPA/artifact отсутствуют.

- 2026-12-21 23:45 UTC: Device #15 active on FFmpeg compilation; latest UI lacks Bazel summary, last reliable count 8,368/14,882. Workflow log API returns BlobNotFound. Verify/encrypt/upload pending and no artifact. Premium source audit confirmed V2 Story posting and CreateBot merged local/server client state, with local source regression in commit e441d76.

- 2026-12-22: Device #15 (`50921908864`, source `e00b3f0`) повторно проверен в GitHub UI после предыдущей записи. Через ~37 минут job остаётся в arm64 Bazel build, без перехода к IPA verification/encryption/upload. Доступный log DOM не показывает новый action count; последний надёжный count остаётся 8,368/14,882. Не считать run зависшим или успешным без терминального состояния. IPA/artifacts отсутствуют.

- 2026-12-22: Лицензионный этап продвинут, но distribution review остаётся blocker. В iOS inventory 60 text-classified notice files, включая Tomorrow trademark variation и mixed FFmpeg/BoringSSL terms. Ни один статус не утверждает linkage review. Для G.722 по-прежнему не разрешены standalone CMU-derived terms; также не доказано, какие license-bearing files входят в device artifact. Device #15 остаётся активным Bazel run, артефакта нет.

- 2026-12-22: Account-local Premium теперь также покрывает ChatEmptyNode Premium-required placeholder в пустом cloud-чате. SettingsModel Bazel dependency и source/idempotency test добавлены, 190 локальных тестов прошли. Это закрывает конкретный найденный UI пропуск, но не подтверждает Telegram server authorization. Текущий device run #15 собирает старый SHA, новая правка туда не входит; свежий полный compile/device verification остаётся обязательным.

- 2026-12-22: Account-local Premium теперь также покрывает ChatEmptyNode Premium-required placeholder в пустом cloud-чате. SettingsModel Bazel dependency и source/idempotency test добавлены, 190 локальных тестов прошли. Это закрывает конкретный найденный UI пропуск, но не подтверждает Telegram server authorization. Текущий device run #15 собирает старый SHA, новая правка туда не входит; свежий полный compile/device verification остаётся обязательным.

- 2026-12-22: Account-local Premium теперь также покрывает ChatEmptyNode Premium-required placeholder в пустом cloud-чате. SettingsModel Bazel dependency и source/idempotency test добавлены, 190 локальных тестов прошли. Это закрывает конкретный найденный UI пропуск, но не подтверждает Telegram server authorization. Текущий device run #15 собирает старый SHA, новая правка туда не входит; свежий полный compile/device verification остаётся обязательным.

- 2026-12-22: Свежий Premium empty-chat gate в commit `a84c5d2` и его последующие documentation commits не входят в старые device/Simulator jobs. Device IPA и simulator baseline всё ещё не завершены. Не запускать второй полный compile, пока эти serialized workflow не завершатся.
- 2026-12-22: Новое изменение custom emoji в просмотрщике архива/истории текста прошло Python source tests (190 passed), patcher re-apply и diff checks. Оно пока не прошло Swift/Bazel compilation или iPhone UI test. Текущий device run #15 собирает старый SHA, artifacts пусты, ETA IPA неизвестна.
- 2026-12-22: После коммита `8aa110c` выполнено уточнение custom emoji overlay (touch-through и TextKit layout), с повторным прохождением 190 source tests и overlay/diff checks. Эти последние правки ещё не отправлены в Git и не включены ни в одну macOS-сборку. Device run #15 продолжается на более старой ревизии без доступного нового лога и без IPA artifact.
- 2026-12-22: Device workflow #16 на HEAD `1abd9a4` создан и подтверждён GitHub API, сейчас pending без назначенного job. Он ожидает свободного runner при активных #15 и Simulator #67. IPA отсутствует.
- 2026-12-22: Свежий Simulator workflow #68 стартовал на `778b38a` и проходит runner preflight; Bazel compile и artifacts пока отсутствуют. Device #16 на `1abd9a4` ещё pending. Текущая сборочная проверка нового emoji overlay не завершена.
- 2026-12-22: Archive subtitle preview добавлен после запуска device #16 и Simulator #68. Оба текущих свежих run не включают эту последнюю правку; очередная полная validation сборка должна быть отправлена после завершения портирования.
- 2026-12-22: Simulator #68 уже на Bazel build step, но connector log payload пустой. Текущий device #16 ожидает runner. Ни один IPA artifact пока не создан; последняя archive-preview правка в #68 и #16 не входит.
- 2026-12-22: Bazel blocker #68 диагностирован и исправлен локально. Новый dependency label подтверждён существующим SettingsModel package; тест покрывает migration/idempotence. Исправление ещё не в GitHub Actions, до новой simulator/device сборки IPA не подтверждена.

- 2026-12-22: Текущие проверочные сборки Simulator #69 и device #17 ожидают GitHub-hosted macOS runner на SHA 744815f. IPA отсутствует. Simulator #68 упал на Bazel analysis из-за несуществующего SettingsModel package; исправление внесено, ожидается подтверждение новой сборкой.

- 2026-12-22: Устаревшие #15/#67 отменены, поскольку собирали SHA e00b3f0. Device #17 на исправленном SHA 744815f назначен runner и сейчас выполняет checkout. Simulator #69 пока queued. IPA ещё отсутствует.

- 2026-12-22: Device #17 дошёл до Bazel/IPA build на SHA 744815f после успешных checkout, overlay и config. Build ещё выполняется, артефакта нет; Simulator #69 всё ещё queued.

- 2026-12-22: Device #17 на SHA 744815f завершился неуспешно в SettingsUI. Swift errors: DeleteAccountOptionsController.swift:210 и LogoutOptionsController.swift:151 — unused peer; IncomingMessagePrivacyScreen.swift:417 — combineLatest closure получает один вложенный tuple; SelectivePrivacySettingsController.swift:1173 — unused peer binding. Все причины исправлены в tools/apply_ios_overlay.py с регрессионным обновлением теста. Следующая сборка должна подтвердить компиляцию. IPA отсутствует.

- 2026-12-22: Свежие device #18 и Simulator #70 на SHA 355823f queued. Предыдущий device #17 упал из-за четырёх Swift diagnostics в SettingsUI; изменения для них отправлены в 355823f. Ожидается повторная Bazel/Simulator проверка. IPA не создана.

- 2026-12-22: Актуальные #18/#70 остаются queued без runner на SHA 355823f. Android audit прошёл (33 preferences, 53 matrix rows). Native forward header для Ayu-A18 недостижим после удаления оригинального сообщения; реализован локальный attribution fallback. Проверенной IPA всё ещё нет.

- 2026-12-22: Device #18 перешёл из очереди в in_progress на runner 1000000225 и загружает pinned Telegram-iOS; Simulator #70 без runner. Новая IPA не создана.

- 2026-12-22: Device #18 на SHA 355823f успешно прошёл подготовительные шаги и сейчас собирает arm64 IPA. Проверка и artifact ещё отсутствуют. Simulator #70 queued.

- 2026-12-22: Device #18 и Simulator #70 получили отдельные macOS runners, подготовительные шаги успешны; оба сейчас в Bazel build. IPA ещё не прошла post-build verify/artifact upload.

- 2026-12-22: Device #18/Simulator #70 продолжают Bazel analysis (около 94k targets каждый). Ошибок предыдущего класса пока не видно. Завершённой компиляции и IPA нет.

- 2026-12-22: Device #18 и Simulator #70 продолжают compile (примерно 1.8k из 14.8k Bazel actions). Swift error из прошлой попытки пока не повторился. IPA ещё не сформирована и не проверена.

- 2026-12-22: Device #18/Simulator #70 продолжают сборку на 355823f; текущий прогресс ~3.2k/14.9k и ~2.7k/14.8k actions. Ошибок Swift пока нет, но IPA и проверка ещё не получены.

- 2026-12-22: Device #18/Simulator #70 still compiling on 355823f (~3.3k and ~2.8k actions). No fresh compile failure, but neither build nor IPA verification is complete.

- 2026-12-22: Device #18 latest progress 3,579/14,882 Bazel actions, still active with no new Swift errors. Simulator #70 also active. IPA not yet produced.

- 2026-12-22: Device #18/Simulator #70 at ~3.6k/~2.9k Bazel actions, compiling dependencies. Neither package verification nor IPA artifact exists yet.

- 2026-12-22: Active Bazel builds #18/#70 at ~3.9k/~3.0k actions. IPA has not yet been built or verified.

- 2026-12-22: Device #18/Simulator #70 remain in Bazel compile at ~3,924/~3,004 actions. No terminal failure; IPA not available yet.

- 2026-12-22: Device #18/Simulator #70 have progressed to ~5.0k/~3.2k Bazel actions. No failure yet; IPA remains unavailable until device build and verification finish.
- 2026-12-22: Актуальный blocker — незавершённые GitHub macOS Bazel jobs #18 и #70 на SHA 355823f. Device build 5,446/14,882 actions, Simulator 3,594/14,792. IPA verification и upload не начались. Функциональный порт также не закрыт: матрица содержит ещё partial/not-implemented и unverified строки, поэтому текущая сборка только проверяет компиляцию overlay и не означает полноту AyuGram parity.
- 2026-12-22: Повторный live poll подтвердил, что #18/#70 продолжают работать, а не зависли в терминальном состоянии. Device: 5,534/14,882, Simulator: 3,810/14,792. Обе IPA/package verification стадии ещё не стартовали.
- 2026-12-22: Device #18 по-прежнему в Bazel build, live log 5,635/14,882; IPA не собрана. Локальные инструментарные тесты проходят (190), однако они не заменяют macOS compile и runtime verification полного приложения.
- 2026-12-22: Новый live poll исключил остановку jobs: device +63 actions, Simulator +182 actions за ~2 минуты. Текущие этапы ещё Bazel compile, IPA отсутствует.
- 2026-12-22: #18/#70 остаются в compile, device 5,751/14,882 и Simulator 4,450/14,792. Сборка ещё не дошла до post-build checks. Артефакт IPA не найден через Actions artifacts API.
- 2026-12-22: Device #18/Simulator #70 продолжают compile на runner; новые counters 5,845/14,882 и 4,540/14,792. Проверенный IPA artifact отсутствует.
- 2026-12-22: Build progress confirmed by live logs: device 6,017/14,882, Simulator 5,039/14,792. IPA artifact still absent and device post-build validation not started.
- 2026-12-22: Current live jobs still compile. Device 6,045/14,882 and Simulator 5,057/14,792. Slow dependency actions continue to increment counters; no successful device IPA artifact yet.
- 2026-12-22: Current live Bazel counters are device 6,361/14,882 and Simulator 5,158/14,792. Local test suite passes, but does not prove app compilation or iPhone runtime. Device IPA still absent.
- 2026-12-22: Both current runners remain active with increasing action counts (6,417 device, 5,170 simulator). IPA not produced yet; local tests passed but runtime app validation still outstanding.
- 2026-12-22: Latest poll confirms device/Simulator runners active, counters 6,471 and 5,187 respectively. Device IPA still not available; current phase remains compile.
- 2026-12-22: #18 and #70 still show active compilation. Fresh counters are device 6,489 and Simulator 5,202, with IPA artifact not yet created.
- 2026-12-22: Долгий Bazel compile продолжается; за 3 минуты device +96 actions и Simulator +134. Текущие этапы Device MediaGrid, Simulator Lean proofs. IPA ещё отсутствует.
- 2026-12-22: Current live counters remain increasing: device 6,800 and Simulator 5,374. Simulator's Lean proof check is unusually slow but has advanced from previous 5,344; no basis to cancel/restart.
- 2026-12-22: Both builds continue incrementing. Device 6,943, Simulator 5,444 after two minutes. Simulator Lean stage slow; still live, no terminal failure. No IPA artifact.
- 2026-12-22: Live runner checks confirm continued but slow progress: 6,966 device, 5,456 simulator. IPA package verification/upload are still pending.
- 2026-12-22: Current live jobs continue. Device 7,118 actions, Simulator 5,541, now compiling Rust after Lean checks. No IPA artifact yet.
- 2026-12-22: Device #18/Simulator #70 still active with counters 7,199 and 5,801. Simulator moved into WebRTC; device remains in Lean toolchain actions. IPA not yet generated.
- 2026-12-22 06:21 UTC: Suspected stall in current macOS builds. Device #18 has no log output for 17 minutes at 7,479/14,882, Simulator #70 has no output for 22 minutes. GitHub still labels both jobs active. Do not treat this as successful compilation or as a completed failure. IPA is absent. Prior successful build took 2h48 total; device job has run ~1h21.
- 2026-12-22 06:33 UTC: Confirmed cancellations for stalled device #18 and Simulator #70 after 27+ / 34+ minutes without logs. Replaced the device attempt with #19 on ca089a4. Runner setup/preflight succeeded; upstream checkout is in progress. IPA still not built. This is a new attempt, not a resolution of the WASM compiler stall.
- 2026-12-22 06:39 UTC: Current device build #19 is actively compiling after successful setup and target analysis. Latest visible Bazel count is 1,144/11,713. The immediate blocker is waiting for compilation and post-build IPA verification/encryption/upload. No IPA exists yet. The workflow build also does not establish feature parity, which remains incomplete in the Android feature matrix.
- 2026-12-22 07:03 UTC: Run #19 is still progressing, latest live counter 3,704/14,882. No IPA exists. Current issue remains the lengthy first macOS Bazel compilation; any later compile errors still need diagnosis and a new run. Feature parity is outstanding.

- 2026-12-22: Device workflow #19 continues compiling at 4,574/14,882 actions in TelegramApi Swift module. This is progress, not an ETA. IPA artifact and verification stages are still pending; full feature parity is not complete.

- 2026-12-22: Device #19 remains an active macOS Bazel compile at 4,651/14,882 actions. It advanced since the last checkpoint, so it is not treated as stalled. IPA artifact remains unavailable pending compile and packaging checks.

- 2026-12-22: Device #19 remains active at 4,892/14,882 Bazel actions while building libvpx. No compile failure is visible in the current tail. IPA artifact is still pending.

- 2026-12-22: Device #19 remains active at 4,952/14,882 Bazel actions. libvpx dependency generation is the current slow action and is still advancing. Build and IPA packaging have not completed.

- 2026-12-22: Rechecked device run #19 (50991352774): build job still in_progress at arm64 Bazel build, all IPA verification/encryption/upload steps pending, and no artifact is listed. Job-log endpoint currently returns GitHub storage BlobNotFound, so exact live Bazel counter cannot be verified. Local test suite passes 190/190. Matching local private decryption key exists and was verified against the committed public key. Await build completion or actionable compile failure; no ETA is supported.

- 2026-12-22: Rechecked device run #19 (50991352774) against commit ca089a46. GitHub still reports Build arm64 device IPA as in_progress; verify/encrypt/upload remain pending and artifacts API is empty. The job-log endpoint returns BlobNotFound and the browser accessibility API times out, so the prior 4,952/14,882 action count is historical, not a current counter. No compile result or ETA can be claimed.

- 2026-12-22: New archive-reaction list presentation is covered by Python source integration regression, but has not been Swift/Bazel compiled because no local Swift toolchain is installed and current Actions run #19 targets older commit ca089a4. That run remains in_progress with logs inaccessible via BlobNotFound and no IPA artifact.

- 2026-12-22: Batch deleted-message toast change is source-tested and applied locally, but the arm64 Swift/Bazel build has not yet been run against the new commit. The old run #19 still targets ca089a4 and its logs remain unavailable via GitHub BlobNotFound; no IPA artifact is listed.

- 2026-12-22: Run #19 remains active at ~41 minutes; historical successful device runs took over two hours. New source changes require a separate workflow dispatch on the updated commit. The repo is public and the workflow uses standard xcode-27, which GitHub currently lists as free/unlimited for public repositories. No current compile log is available.

- 2026-12-22: Authenticated GitHub browser log for device run #19 (50991352774, commit ca089a4) advanced to 6,567/14,882 Bazel actions in Lean module Proofs.World.LivenessCover at ~43m elapsed. Latest log tail has no error or warning lines. Verify/encrypt/upload remain pending; artifacts API is empty. Device run #20 (50998274339) is queued on a9598eb, which includes the batch deleted-message toast patch from 601b63a; GitHub serializes it behind #19.

- 2026-12-22: One-minute live poll via authenticated GitHub Actions page: device #19 advanced 6,567→6,770/14,882 Bazel actions and moved from Proofs.World.LivenessCover to Proofs.World.ChannelLiveness. A Lean linter warning reports an unused simp argument in upstream TelegramCore SyncCore proof code; no compile error in tail. Run #20 remains queued (jobs API returns none), and device IPA artifact is still absent.

- 2026-12-22: Fresh browser log poll for #19 confirms progress at 6,883/14,882 actions, currently compiling Lean Proofs.World.ChannelDecrease after WebRTC codec work. The recent tail contains upstream Lean warnings for deprecated if_pos/if_neg and one unused simp argument; no compiler error. #20 remains queued behind #19 and has no job yet; no IPA artifact.

- 2026-12-22: One-minute live log poll shows device run #19 advanced 6,949→7,182/14,882 Bazel actions. Current work is Lean C runtime and WebRTC Opus compilation. Recent log tail contains Lean unused-binding warnings only, no error diagnostics. Artifact API remains empty. Run #20 is still serialized behind #19.

- 2026-12-22: Live device #19 counter advanced to 7,221/14,882 Bazel actions. Current stage is Proofs.Refresh.Liveness and generated Lean Init.Data.Array.Extract C. Recent tail has only upstream Lean unused-binding and deprecated if_pos/if_neg warnings; no errors. Run #20 remains queued behind #19 and has no job yet.

- 2026-12-22: One-minute live check confirms device #19 advanced 7,322→7,428/14,882 Bazel actions and entered Lean axiom checking. No error or warning in the latest tail. The job remains in the arm64 build step; verification/encryption/upload pending. #20 is still queued behind #19.

- 2026-12-22: One-minute live log poll shows run #19 advanced 7,428→7,567/14,882 while a single Lean axiom-check action remains active. Counter continues to increase, so runner is not considered stalled. Run #20 has no job yet and remains serialized in queue. IPA verification and artifact upload are not reached.

- 2026-12-22: Live GitHub Actions check: device run #19 (50991352774) is still in_progress in Build arm64 device IPA. Authenticated log shows 7,951/14,882 Bazel actions in Lean axiom checking, with progress since the prior 7,567 observation. IPA verify/encrypt/upload steps are pending. Run #20 (50998274339), which includes the latest source changes, remains queued with no job. No defensible completion time or IPA yet.

- 2026-12-22: Verified wait on live device run #19: browser log advanced from 7,951 to 8,042/14,882 Bazel actions in 60 seconds during Lean axiom checking, so the job remains active. Device IPA steps 9–11 are pending. GitHub run #20 has no job yet and remains queued. Additional Android preference audit: all 28 boolean fields declared in AyuConfig are represented in the 53-row iOS feature matrix (including explicitly mapped platform/config names); no untracked boolean preference was found. Job-log REST endpoint still returns BlobNotFound, so the authenticated live browser log is the available progress evidence.

- 2026-12-22: Verified 60-second wait on device run #19 (50991352774): authenticated log advanced 8,099→8,154/14,882 Bazel actions in Lean axiom checking. Job remains in_progress; verify/encrypt/upload are pending. Run #20 (50998274339) remains queued. Matrix audit confirms the only NOT_IMPLEMENTED rows are syncServerURL and syncServerToken, both depend on removed/unavailable AyuSync backend; no server integration was invented. No IPA artifact is available.
