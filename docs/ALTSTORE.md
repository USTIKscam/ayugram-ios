# AltStore status and tested path

The target flow is a device `release_arm64` IPA created by Telegram's pinned `Make.py build`, verified as an iOS arm64 app, then signed and installed locally through AltStore Classic/AltServer on the owner's Windows PC. AltServer must receive the owner's Apple ID locally. Those credentials and login codes must never enter GitHub Actions. AltServer's official guidance supports sideloading over USB or the same Wi-Fi network. See [AltServer](https://faq.altstore.io/altstore-classic/altserver) and [Windows installation](https://faq.altstore.io/altstore-classic/how-to-install-altstore-windows).

The current device workflow still needs a signing configuration and expects owner-controlled P12 and provisioning profiles. The pinned upstream fake profile was parsed from the pinned source SHA. It expired on 2026-10-30 and is for `C67CF9S4VU.ph.telegra.Telegraph`, so it cannot sign this app's configured bundle ID. Do not copy it into the device workflow.

AltStore Classic re-signs the app and each embedded extension with the owner's personal development certificate. Its current source looks up a provisioning profile for every app/extension bundle and fails if one is missing. The pinned Telegram `BUILD` declares six iOS extensions (Share, Notification Content, Widget, Intents, Broadcast Upload, Notification Service) plus the main app; WidgetRuntime is conditional. That can consume up to seven App IDs for one install. AltStore documents a limit of 10 App IDs per seven days and up to three active apps for a free account. Existing AltStore apps and other recent sideloads reduce the remaining headroom. See [AltStore App ID limits](https://faq.altstore.io/altstore-classic/app-ids) and [its re-sign implementation](https://github.com/altstoreio/AltStore/blob/main/AltStore/Operations/ResignAppOperation.swift).

The upstream main-app and Share-extension entitlements require `group.<bundle-id>`. Main app initialization also configures the shared group for PasscodeCore, and Wallet keychain access consults the configured private access group. Dropping group capabilities during personal-team signing may therefore affect behavior even if installation succeeds. Apple documents that capability availability depends on program membership and lists a separate App Groups capability. The exact free Personal Team behavior and AltStore's result for this IPA remain unverified. See [Apple's capability matrix](https://developer.apple.com/help/account/reference/supported-capabilities-ios) and [App Groups documentation](https://developer.apple.com/documentation/BundleResources/Entitlements/com.apple.security.application-groups).

A dedicated `ios-altstore-device.yml` workflow and helper are now implemented to test a local AltStore path without sending an owner Apple certificate to GitHub. They retarget the pinned upstream fake profile templates to the configured bundle ID, sign them with Telegram's public fake-codesigning certificate, create a device build, and encrypt the IPA to the workstation's RSA public key. Unit tests cover the profile transformation, but CMS profile signing, the macOS build, decryption of a real build artifact, and AltStore import have not yet been tested. These temporary profiles are for producing a package that AltStore will locally re-sign. They are not Apple-issued profiles and cannot install directly on iPhone.

No paid Apple Developer membership is assumed. The only decisive acceptance check is importing and launching the re-signed app on the owner's iPhone.

GitHub artifacts in this public repository are readable by anyone signed in with repository read access. The simulator workflow therefore no longer uploads its temporary IPA. Device artifacts are AES-256-CBC encrypted with a per-run passphrase, and that passphrase is wrapped using the workstation's RSA public key before upload. The corresponding private key is local-only. The IPA remains encrypted until the owner decrypts it on this PC and passes it to AltServer.

The first simulator build was cancelled before artifact upload to avoid exposing the embedded API hash. No IPA exists yet. `DEVICE_INSTALL_UNVERIFIED` remains the applicable status until the owner installs the device build on the target iPhone. The minimum iOS version must be checked against the actual device before installation.

## Расшифровка артефакта на рабочем компьютере

Приватный RSA-ключ хранится вне репозитория в `%LOCALAPPDATA%\AyuGram\ipa_artifact_encryption_private.pem`; он создан для соответствующего `tools/ipa_artifact_encryption_public.pem`. После скачивания encrypted artifact и распаковки архива выполните из корня проекта:

```powershell
python tools/decrypt_ipa_artifact.py C:\path\to\artifact "$env:LOCALAPPDATA\AyuGram\ipa_artifact_encryption_private.pem" C:\path\to\Telegram.ipa
```

Скрипт сверяет SHA-256 шифротекста и восстановленной IPA и отказывается перезаписывать существующий файл. Не отправляйте приватный ключ в GitHub, чат или Actions Secrets. Run `49969935843` был запущен до восстановления ключевой пары и использует прежний открытый ключ; его возможный артефакт на этом компьютере не расшифровать. Следующий device run должен использовать обновлённый открытый ключ из main.
