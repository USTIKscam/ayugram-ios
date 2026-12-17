# Текущие блокеры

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
- **Аудит и ограничения портирования.** В Android найдены 33 настройки. 5 ключей, относящихся к regex-фильтрам и edited label, помечены `IMPLEMENTED_UNVERIFIED`; функциональная матрица остальных функций ещё не закрыта. Read/presence spoofing, удаление официальных sponsored messages, удержание удалённых/TTL/защищённых сообщений и premium entitlement spoofing исключены правилами ТЗ. AyuSync/backend и proprietary submodule не проверены и не будут подключаться. Для G.722 остаётся ручная проверка условий CMU 1993 и применимости к реально собираемому продукту.
- **Swift/iOS-проверки.** Swift package tests прошли на Xcode 27.1 в runs `49877624662` и `49881562167`; оба были до кеша и списка предпросмотров. Актуальный XCTest `49885062488` на SHA `0823e8df7ad4f5e80c8be55defc931041c5c72b1` ещё queued. Simulator run `49882308701` выполняет pinned checkout; свежий device IPA run `49885182173` также queued. Новым кодом пока не завершён ни XCTest, ни app Bazel compile. После этих проверок нужна установка и проверка на iPhone.
- **Конфиденциальность API hash.** Ранее технический accessibility-вывод страницы GitHub случайно содержал значение API hash. Оно не попадало в Git, публичный репозиторий или Actions logs и было сохранено в Actions Secrets с разрешения владельца. Не выводить и не повторять секрет; перед дальнейшим распространением проверить возможность его ротации в Telegram.
- **Лицензии.** Для G.722 остаётся ручная проверка условий CMU 1993 и того, включается ли этот код в продуктовую сборку. Proprietary submodule исключён из checkout и портирования.

- Матрица содержит 50 строк, включая 33 ключа настроек и 17 функций README. Только 5 ключей и README-фильтр сейчас помечены `IMPLEMENTED_UNVERIFIED`, одна функция `PARTIAL`. Это не функциональный паритет. README-функции остаются в основном source-level claim, пока для каждой не найдены code consumers/runtime evidence.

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
