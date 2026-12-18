#!/usr/bin/env python3
"""Apply project-owned Swift additions to the exact pinned Telegram-iOS checkout."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA = json.loads((ROOT / "UPSTREAM_LOCK.json").read_text(encoding="utf-8"))["ios"]["sha"]
ANDROID_SHA = json.loads((ROOT / "UPSTREAM_LOCK.json").read_text(encoding="utf-8"))["android_reference"]["sha"]
OVERLAY = ROOT / "ios-overlay"
DESTINATION = Path("submodules/TelegramUI/Components/Settings/SettingsModel")
FILES = (
    (OVERLAY / "Sources/AyuGramMessageFilter.swift", DESTINATION / "Sources/AyuGramMessageFilter.swift"),
    (OVERLAY / "Tests/AyuGramMessageFilterTests.swift", DESTINATION / "Tests/AyuGramMessageFilterTests.swift"),
)
SCREEN_SOURCE = Path("submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/AyuGramFilterSettingsController.swift")
SCREEN_OVERLAY = OVERLAY / "Sources/AyuGramFilterSettingsController.swift"
HISTORY_SOURCE = Path("submodules/TelegramUI/Sources/ChatHistoryEntriesForView.swift")
PREFETCH_SOURCE = Path("submodules/TelegramUI/Sources/InChatPrefetchManager.swift")
TYPING_SOURCE = Path("submodules/TelegramCore/Sources/State/ManagedLocalInputActivities.swift")
READ_SYNC_SOURCE = Path("submodules/TelegramCore/Sources/State/ManagedSynchronizePeerReadStates.swift")
LEGACY_READ_SOURCE = Path("submodules/TelegramCore/Sources/State/SynchronizePeerReadState.swift")
CORE_READ_SOURCE = Path("submodules/TelegramCore/Sources/State/Core/SyncCoreReadStateExecutors.swift")
PENDING_MESSAGE_SOURCE = Path("submodules/TelegramCore/Sources/State/PendingMessageManager.swift")
MESSAGE_REPLAY_SOURCE = Path("submodules/TelegramCore/Sources/State/Sync/StateReplay+Messages.swift")
CONSUMED_MESSAGE_SOURCE = Path("submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkMessageContentAsConsumedInteractively.swift")
ENGINE_MESSAGES_SOURCE = Path("submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift")
READ_CONSUMERS = (
    (Path("submodules/TelegramCore/Sources/State/ManagedConsumePersonalMessagesActions.swift"), "stateManager.accountPeerId"),
    (Path("submodules/TelegramCore/Sources/State/ManagedSynchronizeConsumeMessageContentsOperations.swift"), "stateManager.accountPeerId"),
    (Path("submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkAllChatsAsRead.swift"), "stateManager.accountPeerId"),
)
HISTORY_IMPORT = "import SettingsModel\n"
HISTORY_FILTER_CALL = """        if let localMessageFilter,
           localMessageFilter.shouldHideMessage(text: message.text, isSponsoredMessage: message.adAttribute != nil, isChatMessage: true) {
            continue loop
        }
"""


def set_main_app_display_name(app_build_text: str) -> str:
    """Set the actual app bundle name in the pinned TelegramInfoPlist fragment."""
    marker = '    name = "TelegramInfoPlist",'
    start = app_build_text.find(marker)
    if start < 0:
        raise SystemExit("Could not find TelegramInfoPlist fragment")
    end = app_build_text.find("\nplist_fragment(", start)
    if end < 0:
        end = len(app_build_text)
    prefix, fragment, suffix = app_build_text[:start], app_build_text[start:end], app_build_text[end:]

    for key in ("CFBundleDisplayName", "CFBundleName"):
        pattern = rf'(<key>{re.escape(key)}</key>\s*<string>)([^<]*)(</string>)'
        matches = list(re.finditer(pattern, fragment))
        if len(matches) != 1:
            raise SystemExit(f"Could not uniquely update {key} in TelegramInfoPlist")
        if matches[0].group(2) == "AyuGram":
            continue
        if matches[0].group(2) != "Telegram":
            raise SystemExit(f"Unexpected {key} in TelegramInfoPlist")
        fragment = re.sub(pattern, rf'\g<1>AyuGram\g<3>', fragment, count=1)

    return prefix + fragment + suffix


def render_about_metadata(source: str, ios_sha: str, android_sha: str) -> str:
    """Embed the pinned public source revisions into the About screen."""
    replacements = (
        ("AYUGRAM_TELEGRAM_SHA_PLACEHOLDER", ios_sha),
        ("AYUGRAM_ANDROID_SHA_PLACEHOLDER", android_sha),
    )
    for placeholder, sha in replacements:
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise SystemExit(f"Invalid pinned SHA for About screen: {sha!r}")
        if source.count(placeholder) != 1:
            raise SystemExit(f"Expected exactly one About placeholder: {placeholder}")
        source = source.replace(placeholder, sha, 1)
    return source


def integrate_in_chat_prefetch(source: str) -> str:
    """Apply account-local regex filters to automatic media prefetch in open chats."""
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique SettingsModel import anchor in InChatPrefetchManager.swift")
        source = source.replace(anchor, anchor + HISTORY_IMPORT, 1)
    if "shouldPreventAutomaticDownload(text: message.text" not in source:
        options_anchor = re.compile(
            r"        guard let options = self\.options else \{\n"
            r"            return\n"
            r"        \}\n"
            r"[ \t]*\n"
            r"        var validIds = Set<MediaId>\(\)\n"
        )
        matches = list(options_anchor.finditer(source))
        if len(matches) != 1:
            raise SystemExit("Could not find unique prefetch options anchor in InChatPrefetchManager.swift")
        replacement = """        guard let options = self.options else {
            return
        }

        let localMessageFilter = AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).loadMessageFilter()
        var validIds = Set<MediaId>()
"""
        match = matches[0]
        source = source[:match.start()] + replacement + source[match.end():]
        message_anchor = """        for (message, media) in self.messages {
            guard let id = media.id else {
"""
        if source.count(message_anchor) != 1:
            raise SystemExit("Could not find unique message iteration anchor in InChatPrefetchManager.swift")
        source = source.replace(
            message_anchor,
            """        for (message, media) in self.messages {
            if let localMessageFilter,
               localMessageFilter.shouldPreventAutomaticDownload(text: message.text, isSponsoredMessage: message.adAttribute != nil) {
                continue
            }
            guard let id = media.id else {
""",
            1,
        )
    return source


def integrate_auto_scheduling(source: str) -> str:
    """Apply AyuGram's opt-in 11-second schedule policy to common chat send paths."""
    if "import SettingsModel\n" not in source:
        anchor = "import Foundation\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique ChatController SettingsModel import anchor")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)

    policy_call = """        let effectiveScheduleTime = AyuGramScheduledMessagePolicy.effectiveScheduleTime(
            requestedTime: scheduleTime,
            enabled: AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().automaticallyScheduleMessages,
            isSecretChat: self.chatLocation.peerId?.namespace == Namespaces.Peer.SecretChat,
            isScheduledMessagesView: self.presentationInterfaceState.subject == .scheduledMessages,
            now: Int32(self.context.account.network.globalTime)
        )
"""
    transform_anchor = "    func transformEnqueueMessages(_ messages: [EnqueueMessage], silentPosting: Bool, scheduleTime: Int32? = nil, repeatPeriod: Int32? = nil, postpone: Bool = false) -> [EnqueueMessage] {\n"
    if "let effectiveScheduleTime = AyuGramScheduledMessagePolicy" not in source:
        if source.count(transform_anchor) != 1:
            raise SystemExit("Could not find unique transformEnqueueMessages anchor")
        source = source.replace(transform_anchor, transform_anchor + policy_call, 1)

    transform_start = source.find(transform_anchor)
    transform_end = source.find("    func shouldDivertMessagesToScheduled", transform_start)
    if transform_start < 0 or transform_end < 0:
        raise SystemExit("Could not delimit transformEnqueueMessages")
    transform = source[transform_start:transform_end]
    transform = transform.replace("if silentPosting || scheduleTime != nil {", "if silentPosting || effectiveScheduleTime != nil {")
    transform = transform.replace("} else if let _ = scheduleTime, attributes[i] is OutgoingScheduleInfoMessageAttribute {", "} else if let _ = effectiveScheduleTime, attributes[i] is OutgoingScheduleInfoMessageAttribute {")
    transform = transform.replace("if let scheduleTime {\n                         attributes.append(OutgoingScheduleInfoMessageAttribute(scheduleTime: scheduleTime, repeatPeriod: repeatPeriod))", "if let effectiveScheduleTime {\n                         attributes.append(OutgoingScheduleInfoMessageAttribute(scheduleTime: effectiveScheduleTime, repeatPeriod: repeatPeriod))")
    source = source[:transform_start] + transform + source[transform_end:]

    context_anchor = """        let sendMessage: (Int32?, Bool) -> Void = { [weak self] scheduleTime, silentPosting in
            guard let self else {
                return
            }
"""
    if "let effectiveContextScheduleTime = AyuGramScheduledMessagePolicy" not in source:
        if source.count(context_anchor) != 1:
            raise SystemExit("Could not find unique inline-result send closure")
        context_policy = context_anchor + """            let effectiveContextScheduleTime = AyuGramScheduledMessagePolicy.effectiveScheduleTime(
                requestedTime: scheduleTime,
                enabled: AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().automaticallyScheduleMessages,
                isSecretChat: peerId.namespace == Namespaces.Peer.SecretChat,
                isScheduledMessagesView: isScheduledMessages,
                now: Int32(self.context.account.network.globalTime)
            )
"""
        source = source.replace(context_anchor, context_policy, 1)

    enqueue_anchor = "hideVia: hideVia, silentPosting: silentPosting, scheduleTime: scheduleTime, sendPaidMessageStars: sendPaidMessageStars, postpone: postpone"
    if "hideVia: hideVia, silentPosting: silentPosting, scheduleTime: effectiveContextScheduleTime" not in source:
        if source.count(enqueue_anchor) != 1:
            raise SystemExit("Could not find unique inline-result enqueue call")
        source = source.replace(enqueue_anchor, enqueue_anchor.replace("scheduleTime: scheduleTime", "scheduleTime: effectiveContextScheduleTime"), 1)

    source = source.replace("now: Int32(Date().timeIntervalSince1970)", "now: Int32(self.context.account.network.globalTime)")

    return source


def integrate_online_presence(source: str) -> str:
    """Apply account-local online presence preference to status updates."""
    model = "\n".join([
        "private struct AyuGramOnlinePresenceSettings: Decodable {",
        "    let sendOnlinePackets: Bool?",
        "}",
        "",
        "private func ayuGramShouldSendOnlineStatus(accountPeerId: Int64) -> Bool {",
        '    let key = "ayugram.localFilters.\\(accountPeerId)"',
        "    guard let data = UserDefaults.standard.data(forKey: key),",
        "          let settings = try? JSONDecoder().decode(AyuGramOnlinePresenceSettings.self, from: data) else {",
        "        return true",
        "    }",
        "    return settings.sendOnlinePackets ?? true",
        "}",
        "",
        "",
    ])
    marker = "private typealias SignalKitTimer = SwiftSignalKit.Timer\n"
    if "private struct AyuGramOnlinePresenceSettings" not in source:
        if source.count(marker) != 1:
            raise SystemExit("Could not find unique online presence settings insertion point")
        source = source.replace(marker, model + marker, 1)

    property_anchor = "    private let network: Network\n"
    if "private let accountPeerId: Int64" not in source:
        if source.count(property_anchor) != 1:
            raise SystemExit("Could not find unique account presence network property")
        source = source.replace(property_anchor, property_anchor + "    private let accountPeerId: Int64\n", 1)
    if "private var currentShouldKeepOnlinePresence: Bool" not in source:
        source = source.replace("    private var wasOnline: Bool = false\n", "    private var wasOnline: Bool = false\n    private var currentShouldKeepOnlinePresence: Bool = false\n    private var ayuGramSettingsObserver: NSObjectProtocol?\n", 1)

    impl_init = "init(queue: Queue, shouldKeepOnlinePresence: Signal<Bool, NoError>, network: Network) {"
    if "init(queue: Queue, accountPeerId: Int64, shouldKeepOnlinePresence:" not in source:
        if source.count(impl_init) != 1:
            raise SystemExit("Could not find unique AccountPresenceManagerImpl initializer")
        source = source.replace(impl_init, "init(queue: Queue, accountPeerId: Int64, shouldKeepOnlinePresence: Signal<Bool, NoError>, network: Network) {", 1)
        source = source.replace("        self.network = network\n", "        self.network = network\n        self.accountPeerId = accountPeerId\n", 1)

    if "AyuGramLocalFilterConfigurationDidChange" not in source:
        anchor = "        self.network = network\n        self.accountPeerId = accountPeerId\n"
        observer = "\n".join([
            '        let configurationKey = "ayugram.localFilters.\\(accountPeerId)"',
            '        self.ayuGramSettingsObserver = NotificationCenter.default.addObserver(forName: Notification.Name("AyuGramLocalFilterConfigurationDidChange"), object: nil, queue: nil) { [weak self] notification in',
            "            guard let self, notification.object as? String == configurationKey else {",
            "                return",
            "            }",
            "            self.queue.async {",
            "                self.updatePresence(self.currentShouldKeepOnlinePresence)",
            "            }",
            "        }",
            "",
        ])
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique AccountPresenceManager observer insertion point")
        source = source.replace(anchor, anchor + observer, 1)

    if "self.currentShouldKeepOnlinePresence = value" not in source:
        source = source.replace(
            "            if self.wasOnline != value {\n                self.wasOnline = value\n                self.updatePresence(value)\n            }\n",
            "            self.currentShouldKeepOnlinePresence = value\n            if self.wasOnline != value {\n                self.wasOnline = value\n                self.updatePresence(value)\n            }\n",
            1,
        )
    if "let shouldBeOnline = isOnline && ayuGramShouldSendOnlineStatus" not in source:
        anchor = "    private func updatePresence(_ isOnline: Bool) {\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique updatePresence method")
        source = source.replace(anchor, anchor + "        let shouldBeOnline = isOnline && ayuGramShouldSendOnlineStatus(accountPeerId: self.accountPeerId)\n", 1)
        start = source.find(anchor)
        end = source.find("    deinit {", start)
        block = source[start:end].replace("        if isOnline {", "        if shouldBeOnline {")
        source = source[:start] + block + source[end:]

    source = source.replace(
        "        self.shouldKeepOnlinePresenceDisposable?.dispose()\n        self.currentRequestDisposable.dispose()\n",
        "        self.shouldKeepOnlinePresenceDisposable?.dispose()\n        if let ayuGramSettingsObserver = self.ayuGramSettingsObserver {\n            NotificationCenter.default.removeObserver(ayuGramSettingsObserver)\n        }\n        self.currentRequestDisposable.dispose()\n",
        1,
    )

    public_init = "init(shouldKeepOnlinePresence: Signal<Bool, NoError>, network: Network) {"
    if "init(accountPeerId: Int64, shouldKeepOnlinePresence:" not in source:
        if source.count(public_init) != 1:
            raise SystemExit("Could not find unique AccountPresenceManager initializer")
        source = source.replace(public_init, "init(accountPeerId: Int64, shouldKeepOnlinePresence: Signal<Bool, NoError>, network: Network) {", 1)
        source = source.replace("AccountPresenceManagerImpl(queue: queue, shouldKeepOnlinePresence: shouldKeepOnlinePresence, network: network)", "AccountPresenceManagerImpl(queue: queue, accountPeerId: accountPeerId, shouldKeepOnlinePresence: shouldKeepOnlinePresence, network: network)", 1)

    return source


def integrate_ghost_typing(source: str) -> str:
    """Suppress outgoing typing activity when the account's AyuGram option is disabled."""
    marker = "private struct AyuGramTypingSettings: Decodable {"
    if marker not in source:
        anchor = "import MtProtoKit\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ManagedLocalInputActivities import anchor")
        helper = '''
private struct AyuGramTypingSettings: Decodable {
    let sendUploadProgress: Bool?
}

private func ayuGramShouldSendTyping(accountPeerId: PeerId) -> Bool {
    let key = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    guard let data = UserDefaults.standard.data(forKey: key),
          let settings = try? JSONDecoder().decode(AyuGramTypingSettings.self, from: data) else {
        return true
    }
    return settings.sendUploadProgress ?? true
}
'''
        source = source.replace(anchor, anchor + helper, 1)

    anchor = "private func requestActivity(postbox: Postbox, network: Network, accountPeerId: PeerId, peerId: PeerId, threadId: Int64?, activity: PeerInputActivity?) -> Signal<Void, NoError> {\n"
    guard = "    guard ayuGramShouldSendTyping(accountPeerId: accountPeerId) else {\n        return .complete()\n    }\n"
    if guard not in source:
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique requestActivity anchor")
        source = source.replace(anchor, anchor + guard, 1)
    return source


def integrate_ghost_read_state(source: str, *, core: bool) -> str:
    """Keep local read state pending while Ghost Mode suppresses server receipts."""
    if core:
        anchor = "        host.readStateInFlight(token).set(signal.start(next: { [weak host] answer in\n"
        replacement = '''        let gatedSignal: Signal<SyncCoreReadStateAnswer, NoError>
        if case .push = request {
            gatedSignal = ayuGramWaitForReadReceipts(accountPeerId: self.accountPeerId)
            |> mapToSignal { _ in signal }
        } else {
            gatedSignal = signal
        }
        host.readStateInFlight(token).set(gatedSignal.start(next: { [weak host] answer in
'''
    else:
        anchor = "        if push {\n            signal = signal\n            |> then(pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate))\n        }\n"
        replacement = '''        if push {
            signal = signal
            |> then(ayuGramWaitForReadReceipts(accountPeerId: stateManager.accountPeerId)
            |> castError(PeerReadStateValidationError.self)
            |> mapToSignal { _ -> Signal<Never, PeerReadStateValidationError> in
                return pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate)
            })
        }
'''
    if replacement not in source:
        if source.count(anchor) != 1:
            raise SystemExit(f"Could not find unique {'core' if core else 'legacy'} read-state gate anchor")
        source = source.replace(anchor, replacement, 1)
    if core:
        source = source.replace("host.readStateInFlight(token).set(signal.start(next: { [weak host] answer in", "host.readStateInFlight(token).set(gatedSignal.start(next: { [weak host] answer in", 1)
    return source


def integrate_read_receipt_gate(source: str) -> str:
    marker = "private struct AyuGramReadReceiptSettings: Decodable {"
    if marker in source and "private let ayuGramOneShotReadReceiptPermits = Atomic" in source and "var updatedPermits = permits" in source:
        return source
    anchor = "import SwiftSignalKit\n"
    if source.count(anchor) != 1:
        raise SystemExit("Could not find read-state settings import anchor")
    helper = '''
private struct AyuGramReadReceiptSettings: Decodable {
    let sendReadPackets: Bool?
}

private let ayuGramOneShotReadReceiptPermits = Atomic(value: [Int64: TimeInterval]())

func ayuGramReadReceiptsEnabled(accountPeerId: PeerId) -> Bool {
    let key = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    guard let data = UserDefaults.standard.data(forKey: key),
          let settings = try? JSONDecoder().decode(AyuGramReadReceiptSettings.self, from: data) else {
        return true
    }
    return settings.sendReadPackets ?? true
}

func ayuGramWaitForReadReceipts(accountPeerId: PeerId) -> Signal<Void, NoError> {
    if ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) {
        return .single(())
    }
    return Signal { subscriber in
        let key = "ayugram.localFilters.\\(accountPeerId.toInt64())"
        let completed = Atomic(value: false)
        let observer = NotificationCenter.default.addObserver(forName: Notification.Name("AyuGramLocalFilterConfigurationDidChange"), object: nil, queue: nil) { notification in
            guard notification.object as? String == key,
                  ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId),
                  !completed.swap(true) else {
                return
            }
            subscriber.putNext(())
            subscriber.putCompletion()
        }
        if ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId), !completed.swap(true) {
            subscriber.putNext(())
            subscriber.putCompletion()
        }
        return ActionDisposable {
            NotificationCenter.default.removeObserver(observer)
        }
    }
}

func ayuGramAllowOneReadReceipt(accountPeerId: PeerId) {
    guard !ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) else {
        return
    }
    let key = accountPeerId.toInt64()
    let _ = ayuGramOneShotReadReceiptPermits.modify { permits in
        var updatedPermits = permits
        updatedPermits[key] = Date().timeIntervalSince1970 + 5.0
        return updatedPermits
    }
    NotificationCenter.default.post(name: Notification.Name("AyuGramLocalFilterConfigurationDidChange"), object: "ayugram.localFilters.\\(key)")
}

func ayuGramConsumeOneShotReadReceipt(accountPeerId: PeerId) -> Bool {
    let key = accountPeerId.toInt64()
    let now = Date().timeIntervalSince1970
    var consumed = false
    let _ = ayuGramOneShotReadReceiptPermits.modify { permits in
        var updatedPermits = permits
        if let expiry = updatedPermits.removeValue(forKey: key) {
            consumed = expiry >= now
        }
        return updatedPermits
    }
    return consumed
}
'''
    if marker in source:
        existing_start = source.index(marker)
        existing_end = source.find("private final class SynchronizePeerReadStatesContextImpl", existing_start)
        if existing_end < 0:
            raise SystemExit("Could not find end of existing read-state helper block")
        return source[:existing_start] + helper.lstrip("\n") + "\n" + source[existing_end:]
    return source.replace(anchor, anchor + helper, 1)


def integrate_ttl_read_receipt_api(source: str) -> str:
    marker = "public func allowAyuGramReadReceiptOnce()"
    if marker in source:
        return source
    anchor = "        public func markMessageContentAsConsumedInteractively(messageId: MessageId) -> Signal<Void, NoError> {\n"
    method = '''        public func allowAyuGramReadReceiptOnce() {
            ayuGramAllowOneReadReceipt(accountPeerId: self.account.peerId)
        }

'''
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique API insertion point for one-shot TTL read receipt")
    source = source.replace(anchor, method + anchor, 1)
    original_call = "return _internal_markMessageContentAsConsumedInteractively(postbox: self.account.postbox, messageId: messageId)"
    replacement_call = "return _internal_markMessageContentAsConsumedInteractively(postbox: self.account.postbox, messageId: messageId, accountPeerId: self.account.peerId)"
    if original_call in source:
        source = source.replace(original_call, replacement_call, 1)
    elif replacement_call not in source:
        raise SystemExit("Could not find consumed-message call for TTL read-receipt gate")
    return source


def integrate_ttl_context_menu_action(source: str) -> str:
    marker = "Start TTL timer now"
    if marker in source:
        return source
    anchor = "        if data.messageActions.options.contains(.forward) {\n"
    action = '''        if message.id.peerId.namespace == Namespaces.Peer.SecretChat,
           message.flags.contains(.Incoming),
           let ttlAttribute = message.attributes.compactMap({ $0 as? AutoremoveTimeoutMessageAttribute }).first,
           ttlAttribute.countdownBeginTime == nil {
            let title = Locale.preferredLanguages.first?.hasPrefix("ru") == true ? "Запустить таймер TTL (\\(ttlAttribute.timeout) с)" : "Start TTL timer now (\\(ttlAttribute.timeout)s)"
            actions.append(.action(ContextMenuActionItem(text: title, icon: { theme in
                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Clock"), color: theme.actionSheet.primaryTextColor)
            }, action: { _, f in
                f(.dismissWithoutContent)
                context.engine.messages.allowAyuGramReadReceiptOnce()
                let _ = context.engine.messages.markMessageContentAsConsumedInteractively(messageId: message.id).startStandalone()
            })))
        }

'''
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique context menu insertion point for TTL timer action")
    return source.replace(anchor, action + anchor, 1)


def integrate_ttl_secret_read_gate(source: str) -> str:
    marker = "let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId)"
    if marker in source:
        return source
    signature = "func _internal_markMessageContentAsConsumedInteractively(postbox: Postbox, messageId: MessageId) -> Signal<Void, NoError> {"
    replacement = "func _internal_markMessageContentAsConsumedInteractively(postbox: Postbox, messageId: MessageId, accountPeerId: PeerId) -> Signal<Void, NoError> {"
    if source.count(signature) != 1:
        raise SystemExit("Could not find unique consumed-message function for TTL read gate")
    source = source.replace(signature, replacement, 1)
    function_start = source.index(replacement)
    transaction_start = source.find("    return postbox.transaction { transaction -> Void in\n", function_start)
    message_guard = "        if let message = transaction.getMessage(messageId), message.flags.contains(.Incoming) {"
    if transaction_start < 0 or source.find(message_guard, transaction_start) != transaction_start + len("    return postbox.transaction { transaction -> Void in\n"):
        raise SystemExit("Could not find consumed-message incoming-message transaction")
    source = source[:transaction_start] + "    let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) || ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId)\n" + source[transaction_start:]
    source = source.replace("if let globallyUniqueId = message.globallyUniqueId {", "if allowSecretReadReceipt, let globallyUniqueId = message.globallyUniqueId {", 1)
    source = source.replace("if let state = state, let layer = layer, let globallyUniqueId = message.globallyUniqueId {", "if allowSecretReadReceipt, let state = state, let layer = layer, let globallyUniqueId = message.globallyUniqueId {", 1)
    return source


def integrate_read_consumer(source: str, account_expression: str, calls: tuple[str, ...]) -> str:
    for call in calls:
        wait = f"ayuGramWaitForReadReceipts(accountPeerId: {account_expression})"
        gated = f"{wait}\n                |> castError(MTRpcError.self)\n                |> mapToSignal {{ _ in {call} }}"
        legacy_gated = f"{wait}\n                |> mapToSignal {{ _ in {call} }}"
        if gated not in source:
            if legacy_gated in source:
                source = source.replace(legacy_gated, gated, 1)
            elif call in source:
                source = source.replace(call, gated, 1)
    return source


def integrate_legacy_thread_read_gate(source: str) -> str:
    original = "private func pushThreadRead(postbox: Postbox, network: Network, item: PendingThreadReads.Item) -> Signal<Never, NoError> {"
    enabled = "private func pushThreadReadEnabled(postbox: Postbox, network: Network, item: PendingThreadReads.Item) -> Signal<Never, NoError> {"
    if enabled not in source:
        if source.count(original) != 1:
            raise SystemExit("Could not find unique legacy pending-thread-read function")
        wrapper = '''private func pushThreadRead(postbox: Postbox, network: Network, item: PendingThreadReads.Item, accountPeerId: PeerId?) -> Signal<Never, NoError> {
    guard let accountPeerId else {
        return pushThreadReadEnabled(postbox: postbox, network: network, item: item)
    }
    return ayuGramWaitForReadReceipts(accountPeerId: accountPeerId)
    |> mapToSignal { _ in
        return pushThreadReadEnabled(postbox: postbox, network: network, item: item)
    }
}

'''
        source = source.replace(original, wrapper + enabled, 1)
    source = source.replace("pushThreadRead(postbox: self.postbox, network: self.network, item: item)", "pushThreadRead(postbox: self.postbox, network: self.network, item: item, accountPeerId: self.accountPeerId)")
    if "private let accountPeerId: PeerId?" not in source:
        anchor = "    private let network: Network\n    private var pushes: [Key: Push] = [:]\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find pending-thread-read account property anchor")
        source = source.replace(anchor, "    private let network: Network\n    private let accountPeerId: PeerId?\n    private var pushes: [Key: Push] = [:]\n", 1)
    if "init(queue: Queue, postbox: Postbox, network: Network, accountPeerId: PeerId?)" not in source:
        source = source.replace(
            "init(queue: Queue, postbox: Postbox, network: Network) {\n        self.queue = queue\n        self.postbox = postbox\n        self.network = network\n",
            "init(queue: Queue, postbox: Postbox, network: Network, accountPeerId: PeerId?) {\n        self.queue = queue\n        self.postbox = postbox\n        self.network = network\n        self.accountPeerId = accountPeerId\n",
            1,
        )
    source = source.replace(
        "return ManagedThreadReadPushesContext(queue: queue, postbox: postbox, network: network)",
        "return ManagedThreadReadPushesContext(queue: queue, postbox: postbox, network: network, accountPeerId: stateManager?.accountPeerId)",
        1,
    )
    return source


def integrate_mark_read_after_send(source: str) -> str:
    settings_marker = "private struct AyuGramMarkReadAfterSendSettings: Decodable {"
    if settings_marker not in source:
        anchor = "import MtProtoKit\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find PendingMessageManager import anchor")
        settings = '''
private struct AyuGramMarkReadAfterSendSettings: Decodable {
    let sendReadPackets: Bool?
    let markReadAfterSend: Bool?
}

private func ayuGramShouldMarkReadAfterSend(accountPeerId: PeerId) -> Bool {
    let key = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    guard let data = UserDefaults.standard.data(forKey: key),
          let settings = try? JSONDecoder().decode(AyuGramMarkReadAfterSendSettings.self, from: data) else {
        return false
    }
    return (settings.sendReadPackets ?? true) == false && (settings.markReadAfterSend ?? true)
}
'''
        source = source.replace(anchor, anchor + settings, 1)

    method_marker = "private func ayuGramSendReadAfterSuccessfulMessage"
    if method_marker not in source:
        anchor = "    private func applySentGroupMessages(postbox: Postbox, stateManager: AccountStateManager, messages: [Message], result: Api.Updates) -> Signal<Void, NoError> {\n"
        method = '''    private func ayuGramSendReadAfterSuccessfulMessage(postbox: Postbox, stateManager: AccountStateManager, messages: [Message]) -> Signal<Void, NoError> {
        guard ayuGramShouldMarkReadAfterSend(accountPeerId: self.accountPeerId),
              let firstMessage = messages.first,
              !messages.contains(where: { $0.attributes.contains(where: { $0 is ForwardSourceInfoAttribute }) }),
              (firstMessage.id.peerId.namespace == Namespaces.Peer.CloudUser || firstMessage.id.peerId.namespace == Namespaces.Peer.CloudGroup || firstMessage.id.peerId.namespace == Namespaces.Peer.CloudChannel) else {
            return .complete()
        }
        let peerId = firstMessage.id.peerId
        return postbox.transaction { transaction -> (Api.InputPeer, Int32)? in
            guard let peer = transaction.getPeer(peerId),
                  let inputPeer = apiInputPeer(peer),
                  let topIndex = transaction.getTopPeerMessageIndex(peerId: peerId, namespace: Namespaces.Message.Cloud) else {
                return nil
            }
            return (inputPeer, topIndex.id.id)
        }
        |> mapToSignal { target -> Signal<Void, NoError> in
            guard let (inputPeer, maxId) = target else {
                return .complete()
            }
            switch inputPeer {
            case let .inputPeerChannel(channel):
                let inputChannel = Api.InputChannel.inputChannel(.init(channelId: channel.channelId, accessHash: channel.accessHash))
                return self.network.request(Api.functions.channels.readHistory(channel: inputChannel, maxId: maxId))
                |> map { _ -> Void in
                    return ()
                }
                |> `catch` { _ -> Signal<Void, NoError> in
                    return .complete()
                }
            default:
                return self.network.request(Api.functions.messages.readHistory(peer: inputPeer, maxId: maxId))
                |> map(Optional.init)
                |> `catch` { _ -> Signal<Api.messages.AffectedMessages?, NoError> in
                    return .single(nil)
                }
                |> mapToSignal { maybeResult -> Signal<Void, NoError> in
                    if let result = maybeResult, case let .affectedMessages(data) = result {
                        stateManager.addUpdateGroups([.updatePts(pts: data.pts, ptsCount: data.ptsCount)])
                    }
                    return .complete()
                }
            }
        }
    }

'''
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique applySentGroupMessages anchor")
        source = source.replace(anchor, method + anchor, 1)

    if "ayuGramSendReadAfterSuccessfulMessage(postbox: postbox, stateManager: stateManager, messages: messages)" in source:
        return source

    apply_anchor = '''        return applyUpdateGroupMessages(postbox: postbox, stateManager: stateManager, messages: messages, result: result, pendingMessageEvents: { [weak self] pendingMessagesDelivered in
            queue.async {
                if let strongSelf = self {
                    if let message = messages.first, let context = strongSelf.peerSummaryContexts[message.id.peerId], !pendingMessagesDelivered.isEmpty {
                        for subscriber in context.messageDeliveredSubscribers.copyItems() {
                            subscriber(pendingMessagesDelivered)
                        }
                    }
                }
            }
        })
'''
    replacement = apply_anchor.replace("        return applyUpdateGroupMessages", "        let applied = applyUpdateGroupMessages") + '''        guard namespace == Namespaces.Message.Cloud else {
            return applied
        }
        return applied
        |> then(self.ayuGramSendReadAfterSuccessfulMessage(postbox: postbox, stateManager: stateManager, messages: messages))
'''
    if replacement not in source:
        if source.count(apply_anchor) != 1:
            raise SystemExit("Could not find unique sent-message completion block")
        source = source.replace(apply_anchor, replacement, 1)
    return source


def integrate_message_text_history(source: str) -> str:
    """Store bounded prior text revisions for ordinary, non-expiring cloud messages."""
    declarations = '''private struct AyuGramMessageTextRevision: Codable {
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
}

private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
    let saveForBots: Bool?
    let saveDeletedMessages: Bool?
    let saveFormatting: Bool?
    let saveReactions: Bool?
}

private func ayuGramSavePreviousMessageText(transaction: Transaction, accountPeerId: PeerId, message: Message) {
    guard message.id.namespace == Namespaces.Message.Cloud,
          message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel,
          !message.flags.contains(.CopyProtected),
          !message.text.isEmpty,
          message.text.utf16.count <= 16384,
          !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) else {
        return
    }

    let configurationKey = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    if settings?.saveMessagesHistory == false || settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil {
        return
    }

    let key = NoticeEntryKey(namespace: ValueBoxKey("ayugram.messageTextHistory.v1"), key: ValueBoxKey(message.id.description))
    let now = Int64(Date().timeIntervalSince1970)
    let cutoff = now - 30 * 24 * 60 * 60
    var revisions = transaction.getNoticeEntry(key: key)?.get([AyuGramMessageTextRevision].self)?.filter { $0.savedAt >= cutoff } ?? []
    let entities: [MessageTextEntity] = settings?.saveFormatting == false ? [] : Array(message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }.flatMap { $0 }.prefix(256))
    if let latest = revisions.last,
       latest.text == message.text,
       (settings?.saveFormatting == false || (latest.entities ?? []) == entities) {
        return
    }
    revisions.append(AyuGramMessageTextRevision(timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities))
    if revisions.count > 20 {
        revisions.removeFirst(revisions.count - 20)
    }
    transaction.setNoticeEntry(key: key, value: CodableEntry(revisions))
}

private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
}

private func ayuGramSaveDeletedMessageText(transaction: Transaction, accountPeerId: PeerId, message: Message) {
    guard message.id.namespace == Namespaces.Message.Cloud,
          message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel,
          !message.flags.contains(.CopyProtected),
          !message.text.isEmpty,
          message.text.utf16.count <= 16384,
          !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) else {
        return
    }

    let configurationKey = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    guard settings?.saveDeletedMessages != false,
          !(settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil) else {
        return
    }

    let peerTitle: String
    if let user = message.peers[message.id.peerId] as? TelegramUser {
        peerTitle = user.nameOrPhone
    } else if let group = message.peers[message.id.peerId] as? TelegramGroup {
        peerTitle = group.title
    } else if let channel = message.peers[message.id.peerId] as? TelegramChannel {
        peerTitle = channel.title
    } else {
        peerTitle = message.id.peerId.description
    }
    let key = NoticeEntryKey(namespace: ValueBoxKey("ayugram.deletedText.v1"), key: ValueBoxKey("records"))
    let now = Int64(Date().timeIntervalSince1970)
    let cutoff = now - 30 * 24 * 60 * 60
    var records = transaction.getNoticeEntry(key: key)?.get([AyuGramDeletedMessageTextRecord].self)?.filter { $0.savedAt >= cutoff } ?? []
    guard !records.contains(where: { $0.messageId == message.id.description }) else {
        return
    }
    let entities = settings?.saveFormatting == false ? [] : Array(message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }.flatMap { $0 }.prefix(256))
    let reactions = settings?.saveReactions == false ? nil : message.attributes.compactMap { ($0 as? ReactionsMessageAttribute)?.reactions }.first
    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities, reactions: reactions))
    records.sort { $0.savedAt < $1.savedAt }
    if records.count > 100 {
        records.removeFirst(records.count - 100)
    }
    transaction.setNoticeEntry(key: key, value: CodableEntry(records))
}

'''
    anchor = "extension ReplayContext {\n"
    if "private func ayuGramSavePreviousMessageText" not in source:
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique ReplayContext edit-history insertion point")
        source = source.replace(anchor, declarations + anchor, 1)
    elif "private struct AyuGramDeletedMessageTextRecord" not in source:
        deleted_start = declarations.index("private struct AyuGramDeletedMessageTextRecord")
        deleted_declarations = declarations[deleted_start:]
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique ReplayContext deleted-history insertion point")
        source = source.replace(anchor, deleted_declarations + anchor, 1)

    legacy_settings = '''private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
}'''
    formatted_settings = '''private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
    let saveForBots: Bool?
    let saveDeletedMessages: Bool?
    let saveFormatting: Bool?
}'''
    updated_settings = '''private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
    let saveForBots: Bool?
    let saveDeletedMessages: Bool?
    let saveFormatting: Bool?
    let saveReactions: Bool?
}'''
    prior_settings = '''private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
    let saveForBots: Bool?
    let saveDeletedMessages: Bool?
}'''
    if legacy_settings in source:
        source = source.replace(legacy_settings, updated_settings, 1)
    elif prior_settings in source:
        source = source.replace(prior_settings, updated_settings, 1)
    elif formatted_settings in source:
        source = source.replace(formatted_settings, updated_settings, 1)
    elif updated_settings not in source:
        raise SystemExit("Could not verify message history settings decoder")

    legacy_deleted_record = '''private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let timestamp: Int32
    let savedAt: Int64
    let text: String
}'''
    old_deleted_record = '''private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
}'''
    new_deleted_record = '''private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
}'''
    if legacy_deleted_record in source:
        source = source.replace(legacy_deleted_record, new_deleted_record, 1)
    elif old_deleted_record in source:
        source = source.replace(old_deleted_record, new_deleted_record, 1)
    elif new_deleted_record not in source:
        raise SystemExit("Could not migrate deleted-message record for reaction history")

    legacy_deleted_append = "    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text))"
    old_deleted_append = "    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities))"
    new_deleted_append = "    let entities = settings?.saveFormatting == false ? [] : Array(message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }.flatMap { $0 }.prefix(256))\n    let reactions = settings?.saveReactions == false ? nil : message.attributes.compactMap { ($0 as? ReactionsMessageAttribute)?.reactions }.first\n    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities, reactions: reactions))"
    updated_deleted_append = "    let reactions = settings?.saveReactions == false ? nil : message.attributes.compactMap { ($0 as? ReactionsMessageAttribute)?.reactions }.first\n" + old_deleted_append
    if legacy_deleted_append in source:
        source = source.replace(legacy_deleted_append, new_deleted_append, 1)
    elif old_deleted_append in source:
        source = source.replace(old_deleted_append, updated_deleted_append, 1)
    elif new_deleted_append not in source and updated_deleted_append not in source:
        raise SystemExit("Could not find deleted-message record insertion for reaction history")

    legacy_save_guard = '''    if let data = UserDefaults.standard.data(forKey: configurationKey),
       let settings = try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: data),
       settings.saveMessagesHistory == false {
        return
    }
'''
    prior_save_guard = '''    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    guard settings?.saveDeletedMessages != false, !(settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil) else { return }
'''
    updated_save_guard = '''    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    if settings?.saveMessagesHistory == false || settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil {
        return
    }
'''
    if legacy_save_guard in source:
        source = source.replace(legacy_save_guard, updated_save_guard, 1)
    elif prior_save_guard in source:
        source = source.replace(prior_save_guard, updated_save_guard, 1)
    elif updated_save_guard not in source:
        raise SystemExit("Could not verify message history settings guard")

    function_anchor = "    func applyEditMessage(_ id: MessageId, _ message: StoreMessage) {\n"
    if "            ayuGramSavePreviousMessageText(transaction:" not in source:
        if source.count(function_anchor) != 1:
            raise SystemExit("Could not find unique applyEditMessage history call site")
        source = source.replace(function_anchor, function_anchor + "        let previousMessage = transaction.getMessage(id)\n", 1)
        function_start = source.find(function_anchor)
        function_end = source.find("    func ", function_start + len(function_anchor))
        if function_end < 0:
            function_end = len(source)
        function_text = source[function_start:function_end]
        record_anchor = "        transaction.recordMessageEdit(message)\n"
        if function_text.count(record_anchor) != 1:
            raise SystemExit("Could not find unique applyEditMessage recent-edit record")
        function_text = function_text.replace(record_anchor, record_anchor + "        if let previousMessage {\n            ayuGramSavePreviousMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: previousMessage)\n        }\n", 1)
        source = source[:function_start] + function_text + source[function_end:]

    legacy_edit_snapshot_call = '''        if let previousMessage, previousMessage.text != message.text {
            ayuGramSavePreviousMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: previousMessage)
        }
'''
    updated_edit_snapshot_call = '''        if let previousMessage {
            ayuGramSavePreviousMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: previousMessage)
        }
'''
    if legacy_edit_snapshot_call in source:
        source = source.replace(legacy_edit_snapshot_call, updated_edit_snapshot_call, 1)
    elif updated_edit_snapshot_call not in source:
        raise SystemExit("Could not verify edit-history capture condition")

    delete_anchor = "    func applyDeleteMessages(_ ids: [MessageId]) {\n"
    if "ayuGramSaveDeletedMessageText(transaction: transaction" not in source:
        if source.count(delete_anchor) != 1:
            raise SystemExit("Could not find unique applyDeleteMessages history call site")
        delete_call = '''        for id in ids {
            if let deletedMessage = transaction.getMessage(id) {
                ayuGramSaveDeletedMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: deletedMessage)
            }
        }
'''
        source = source.replace(delete_anchor, delete_anchor + delete_call, 1)

    global_delete_anchor = "        let attributed = transaction.messageIdsForGlobalIds(ids).count\n"
    global_delete_call = '''        for id in transaction.messageIdsForGlobalIds(ids) {
            if let deletedMessage = transaction.getMessage(id) {
                ayuGramSaveDeletedMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: deletedMessage)
            }
        }
'''
    if "for id in transaction.messageIdsForGlobalIds(ids)" not in source:
        if source.count(global_delete_anchor) != 1:
            raise SystemExit("Could not find unique global delete history call site")
        source = source.replace(global_delete_anchor, global_delete_anchor + global_delete_call, 1)
    return source


def integrate_message_history_viewer(source: str) -> str:
    """Expose stored text revisions from an ordinary cloud message context menu."""
    if "import Postbox\n" not in source:
        anchor = "import TelegramCore\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique Postbox import insertion point for message history viewer")
        source = source.replace(anchor, anchor + "import Postbox\n", 1)
    if "import PeerInfoScreen\n" not in source:
        anchor = "import TelegramPresentationData\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique archived text viewer import point")
        source = source.replace(anchor, anchor + "import PeerInfoScreen\n", 1)

    declaration = '''private struct AyuGramDisplayedMessageTextRevision: Codable {
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
}

'''
    if "private struct AyuGramDisplayedMessageTextRevision" not in source:
        anchor = "private struct MessageContextMenuData {\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique message context-menu data declaration")
        source = source.replace(anchor, declaration + anchor, 1)
    legacy_revision = '''private struct AyuGramDisplayedMessageTextRevision: Codable {
    let timestamp: Int32
    let savedAt: Int64
    let text: String
}'''
    legacy_decodable_revision = '''private struct AyuGramDisplayedMessageTextRevision: Decodable {
    let timestamp: Int32
    let savedAt: Int64
    let text: String
}'''
    updated_revision = '''private struct AyuGramDisplayedMessageTextRevision: Codable {
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
}'''
    if legacy_revision in source:
        source = source.replace(legacy_revision, updated_revision, 1)
    elif legacy_decodable_revision in source:
        source = source.replace(legacy_decodable_revision, updated_revision, 1)
    elif updated_revision not in source:
        raise SystemExit("Could not verify message history display model")

    anchor = "        if data.messageActions.options.contains(.forward) {\n"
    if "Message edit history" not in source:
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique message history menu insertion point")
        action = '''        if message.id.namespace == Namespaces.Message.Cloud,
           message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel,
           !isCopyProtected,
           message.attributes.contains(where: { $0 is EditedMessageAttribute }),
           !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) {
            actions.append(.action(ContextMenuActionItem(text: "Message edit history", icon: { theme in
                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Clock"), color: theme.actionSheet.primaryTextColor)
            }, action: { c, _ in
                c?.dismiss(completion: {
                    let key = NoticeEntryKey(namespace: ValueBoxKey("ayugram.messageTextHistory.v1"), key: ValueBoxKey(message.id.description))
                    let signal = context.account.postbox.transaction { transaction -> [AyuGramDisplayedMessageTextRevision] in
                        let cutoff = Int64(Date().timeIntervalSince1970) - 30 * 24 * 60 * 60
                        let revisions = (transaction.getNoticeEntry(key: key)?.get([AyuGramDisplayedMessageTextRevision].self) ?? []).filter { $0.savedAt >= cutoff }
                        transaction.setNoticeEntry(key: key, value: CodableEntry(revisions))
                        return revisions
                    }
                    |> deliverOnMainQueue
                    let _ = signal.start(next: { revisions in
                        guard let navigationController = controllerInteraction.navigationController(), let presenter = navigationController.topViewController else {
                            return
                        }
                        guard !revisions.isEmpty else {
                            let alert = UIAlertController(title: "Message edit history", message: "No saved text revisions are available.", preferredStyle: .alert)
                            alert.addAction(UIAlertAction(title: "OK", style: .default))
                            presenter.present(alert, animated: true)
                            return
                        }
                        let alert = UIAlertController(title: "Message edit history", message: nil, preferredStyle: .actionSheet)
                        for revision in revisions.reversed() {
                            let date = Date(timeIntervalSince1970: TimeInterval(revision.savedAt))
                            let formatter = DateFormatter()
                            formatter.dateStyle = .medium
                            formatter.timeStyle = .short
                            alert.addAction(UIAlertAction(title: formatter.string(from: date), style: .default, handler: { _ in
                                let detail = AyuGramArchivedMessageTextController(title: "Saved message text", text: revision.text, entities: revision.entities ?? [])
                                let viewer = UINavigationController(rootViewController: detail)
                                viewer.modalPresentationStyle = .pageSheet
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                                    navigationController.topViewController?.present(viewer, animated: true)
                                }
                            }))
                        }
                        alert.addAction(UIAlertAction(title: "Cancel", style: .cancel))
                        if let popover = alert.popoverPresentationController {
                            popover.sourceView = presenter.view
                            popover.sourceRect = CGRect(x: presenter.view.bounds.midX, y: presenter.view.bounds.midY, width: 1, height: 1)
                        }
                        presenter.present(alert, animated: true)
                    })
                })
            })))
        }

'''
        source = source.replace(anchor, action + anchor, 1)

    legacy_detail = '''                                let detail = UIAlertController(title: "Saved message text", message: revision.text, preferredStyle: .alert)
                                detail.addAction(UIAlertAction(title: "OK", style: .default))
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                                    navigationController.topViewController?.present(detail, animated: true)
                                }
'''
    actual_legacy_detail = '''                                let detail = UIAlertController(title: "Saved message text", message: revision.text, preferredStyle: .alert)
                                detail.addAction(UIAlertAction(title: "OK", style: .default))
                                navigationController.topViewController?.present(detail, animated: true)
'''
    updated_detail = '''                                let detail = AyuGramArchivedMessageTextController(title: "Saved message text", text: revision.text, entities: revision.entities ?? [])
                                let viewer = UINavigationController(rootViewController: detail)
                                viewer.modalPresentationStyle = .pageSheet
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                                    navigationController.topViewController?.present(viewer, animated: true)
                                }
'''
    if legacy_detail in source:
        source = source.replace(legacy_detail, updated_detail, 1)
    elif actual_legacy_detail in source:
        source = source.replace(actual_legacy_detail, updated_detail, 1)
    elif updated_detail not in source:
        raise SystemExit("Could not verify rich message history viewer")
    return source


def integrate_peer_info_settings_dependencies(source: str) -> str:
    """Keep direct Bazel dependencies aligned with AyuGram settings imports."""
    dependencies = (
        ('        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n', '        "//submodules/SettingsUI",\n'),
        ('        "//submodules/Postbox",\n', '        "//submodules/TelegramCore",\n'),
    )
    for dependency, anchor in dependencies:
        if dependency not in source:
            if source.count(anchor) != 1:
                raise SystemExit(f"Could not find unique PeerInfoScreen dependency anchor: {anchor.strip()}")
            source = source.replace(anchor, dependency + anchor, 1)
    return source


def integrate_profile_presence_indicator(source: str) -> str:
    """Show AyuGram's likely-offline label in the account's own profile."""
    import_anchor = "import TelegramUIPreferences\n"
    settings_import = "import SettingsModel\n"
    if settings_import not in source:
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find unique PeerInfoHeaderNode SettingsModel import anchor")
        source = source.replace(import_anchor, import_anchor + settings_import, 1)

    legacy = "                subtitleStringText = presentationData.strings.Presence_online\n"
    updated = (
        "                let localConfiguration = AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load()\n"
        "                if localConfiguration.isLikelyOfflineInProfile {\n"
        "                    subtitleStringText = ayuGramFilterString(\"offline ?\", \"\\u{043E}\\u{0444}\\u{043B}\\u{0430}\\u{0439}\\u{043D} ?\")\n"
        "                } else {\n"
        "                    subtitleStringText = presentationData.strings.Presence_online\n"
        "                }\n"
    )
    if updated in source:
        return source
    if legacy in source:
        source = source.replace(legacy, updated, 1)
    else:
        raise SystemExit("Could not find unique own-profile presence label")
    return source


def integrate_local_premium_context(source: str) -> str:
    """Apply account-local Premium UI limits while leaving server entitlement untouched."""
    import_anchor = "import SettingsModel\n"
    if import_anchor not in source:
        raise SystemExit("Could not find AccountContext SettingsModel import")
    legacy = '''        self.userLimitsConfigurationDisposable = (self.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: account.peerId))
        |> mapToSignal { peer -> Signal<(Bool, EngineConfiguration.UserLimits), NoError> in
            let isPremium = peer?.isPremium ?? false
            return self.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: isPremium))
            |> map { userLimits in
                return (isPremium, userLimits)
            }
        }
        |> deliverOnMainQueue).startStrict(next: { [weak self] isPremium, userLimits in
'''
    updated = '''        self.userLimitsConfigurationDisposable = (combineLatest(
            self.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: account.peerId)),
            ayuGramLocalPremiumSignal(accountPeerId: account.peerId.toInt64())
        )
        |> mapToSignal { peer, localPremium -> Signal<(Bool, EngineConfiguration.UserLimits), NoError> in
            let isPremium = (peer?.isPremium ?? false) || localPremium
            return self.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: isPremium))
            |> map { userLimits in
                return (isPremium, userLimits)
            }
        }
        |> deliverOnMainQueue).startStrict(next: { [weak self] isPremium, userLimits in
'''
    if updated in source:
        source = source.replace("private func ayuGramLocalPremiumSignal(", "public func ayuGramLocalPremiumSignal(", 1)
        source = source.replace("\nfunc ayuGramLocalPremiumSignal(", "\npublic func ayuGramLocalPremiumSignal(", 1)
        return integrate_local_premium_audio_trial(source)
    if source.count(legacy) != 1:
        raise SystemExit("Could not find unique AccountContext user-limit subscription")
    source = source.replace(legacy, updated, 1)
    helper_marker = "private final class DeviceSpecificContactImportContext {"
    helper = '''public func ayuGramLocalPremiumSignal(accountPeerId: Int64) -> Signal<Bool, NoError> {
    return Signal { subscriber in
        let store = AyuGramLocalFilterStore(accountPeerId: accountPeerId)
        let configurationKey = "ayugram.localFilters.\\(accountPeerId)"
        subscriber.putNext(store.load().localPremium)
        let observer = NotificationCenter.default.addObserver(forName: .ayuGramLocalFilterConfigurationDidChange, object: nil, queue: .main) { notification in
            guard notification.object as? String == configurationKey else {
                return
            }
            subscriber.putNext(store.load().localPremium)
        }
        return ActionDisposable {
            NotificationCenter.default.removeObserver(observer)
        }
    }
}

'''
    if helper not in source:
        if source.count(helper_marker) != 1:
            raise SystemExit("Could not find AccountContext helper insertion point")
        source = source.replace(helper_marker, helper + helper_marker, 1)
    return integrate_local_premium_audio_trial(source)


def integrate_local_premium_audio_trial(source: str) -> str:
    """Use account-local Premium for the UI's unlimited transcription trial state."""
    legacy = '''        self.audioTranscriptionTrialDisposable = (self.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: account.peerId))
        |> mapToSignal { peer -> Signal<AudioTranscription.TrialState, NoError> in
            let isPremium = peer?.isPremium ?? false
'''
    updated = '''        self.audioTranscriptionTrialDisposable = (combineLatest(
            self.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: account.peerId)),
            ayuGramLocalPremiumSignal(accountPeerId: account.peerId.toInt64())
        )
        |> mapToSignal { peer, localPremium -> Signal<AudioTranscription.TrialState, NoError> in
            let isPremium = (peer?.isPremium ?? false) || localPremium
'''
    if updated in source:
        return source
    if source.count(legacy) != 1:
        raise SystemExit("Could not find unique AccountContext transcription trial subscription")
    return source.replace(legacy, updated, 1)


def integrate_local_premium_speech_to_text_settings(source: str) -> str:
    """Use account-local Premium for speech-to-text settings UI limits."""
    legacy = '''                self.premiumDisposable = (component.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId))
                |> map { peer -> Bool in
                    return peer?.isPremium ?? false
                }
'''
    updated = '''                self.premiumDisposable = (combineLatest(
                    component.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)),
                    ayuGramLocalPremiumSignal(accountPeerId: component.context.account.peerId.toInt64())
                )
                |> map { peer, localPremium -> Bool in
                    return (peer?.isPremium ?? false) || localPremium
                }
'''
    if updated in source:
        return source
    if source.count(legacy) != 1:
        raise SystemExit("Could not find unique speech-to-text Premium UI subscription")
    return source.replace(legacy, updated, 1)


def integrate_local_premium_quick_reaction_settings(source: str) -> str:
    """Use account-local Premium for quick-reaction settings UI limits."""
    legacy_combine = '''        context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
    )
    |> deliverOnMainQueue
    |> map { presentationData, state, availableReactions, settings, accountPeer -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let isPremium = accountPeer?.isPremium ?? false
'''
    updated_combine = '''        context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
    )
    |> deliverOnMainQueue
    |> map { presentationData, state, availableReactions, settings, accountPeer, localPremium -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let isPremium = (accountPeer?.isPremium ?? false) || localPremium
'''
    if updated_combine in source:
        return source
    if source.count(legacy_combine) != 1:
        raise SystemExit("Could not find unique quick-reaction Premium settings gate")
    return source.replace(legacy_combine, updated_combine, 1)


def integrate_local_premium_chat_state(source: str) -> str:
    """Apply local Premium to the account-level premium state used by chat UI gates."""
    legacy = '''        self.accountPeerDisposable = (context.account.postbox.peerView(id: context.account.peerId)
        |> deliverOnMainQueue).startStrict(next: { [weak self] peerView in
            if let strongSelf = self {
                let isPremium = peerView.peers[peerView.peerId]?.isPremium ?? false
'''
    updated = '''        self.accountPeerDisposable = (combineLatest(
            context.account.postbox.peerView(id: context.account.peerId),
            ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
        )
        |> deliverOnMainQueue).startStrict(next: { [weak self] peerView, localPremium in
            if let strongSelf = self {
                let isPremium = (peerView.peers[peerView.peerId]?.isPremium ?? false) || localPremium
'''
    if updated in source:
        return source
    if source.count(legacy) != 1:
        raise SystemExit("Could not find unique ChatController premium-state subscription")
    return source.replace(legacy, updated, 1)


def integrate_local_premium_chat_ui_gates(source: str) -> str:
    """Use account-local Premium for chat reaction suggestions and sticker UI gates."""
    old_history_gate = '''                var isPremium = false
                if case let .user(user) = accountPeer, user.isPremium {
                    isPremium = true
                }
'''
    new_history_gate = '''                var isPremium = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium
                if case let .user(user) = accountPeer, user.isPremium {
                    isPremium = true
                }
'''
    if new_history_gate not in source and old_history_gate in source:
        if source.count(old_history_gate) != 1:
            raise SystemExit("Could not find unique chat history Premium gate")
        source = source.replace(old_history_gate, new_history_gate, 1)

    old_story_gate = '''        let preferredStoryHighQuality: Signal<Bool, NoError> = combineLatest(
            context.sharedContext.automaticMediaDownloadSettings
            |> map { settings in
                return settings.highQualityStories
            }
            |> distinctUntilChanged,
            context.engine.data.subscribe(
                TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
            )
        )
        |> map { setting, peer -> Bool in
            let isPremium = peer?.isPremium ?? false
            return setting && isPremium
        }
'''
    new_story_gate = '''        let preferredStoryHighQuality: Signal<Bool, NoError> = combineLatest(
            context.sharedContext.automaticMediaDownloadSettings
            |> map { settings in
                return settings.highQualityStories
            }
            |> distinctUntilChanged,
            context.engine.data.subscribe(
                TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
            ),
            ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
        )
        |> map { setting, peer, localPremium -> Bool in
            let isPremium = (peer?.isPremium ?? false) || localPremium
            return setting && isPremium
        }
'''
    if new_story_gate not in source and old_story_gate in source:
        if source.count(old_story_gate) != 1:
            raise SystemExit("Could not find unique high-quality stories Premium gate")
        source = source.replace(old_story_gate, new_story_gate, 1)

    legacy_reaction = '''        let defaultReaction: Signal<(MessageReaction.Reaction?, Bool), NoError> = combineLatest(
            self.context.engine.data.subscribe(
                TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
            ),
            peerReactionSettings,
            self.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.ApplicationSpecificPreference(key: PreferencesKeys.reactionSettings))
        )
        |> map { peer, peerReactionSettings, preferencesView -> (MessageReaction.Reaction?, Bool) in
'''
    updated_reaction = '''        let defaultReaction: Signal<(MessageReaction.Reaction?, Bool), NoError> = combineLatest(
            self.context.engine.data.subscribe(
                TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
            ),
            peerReactionSettings,
            self.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.ApplicationSpecificPreference(key: PreferencesKeys.reactionSettings)),
            ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
        )
        |> map { peer, peerReactionSettings, preferencesView, localPremium -> (MessageReaction.Reaction?, Bool) in
'''
    if updated_reaction not in source and legacy_reaction in source:
        if source.count(legacy_reaction) != 1:
            raise SystemExit("Could not find unique default reaction settings signal")
        source = source.replace(legacy_reaction, updated_reaction, 1)
    old_premium = '''            var hasPremium = false
            if case let .user(user) = peer {
                hasPremium = user.isPremium
            }
'''
    new_premium = '''            var hasPremium = localPremium
            if case let .user(user) = peer {
                hasPremium = user.isPremium || localPremium
            }
'''
    if new_premium not in source and old_premium in source:
        if source.count(old_premium) != 1:
            raise SystemExit("Could not find unique default reaction Premium check")
        source = source.replace(old_premium, new_premium, 1)
    old_context_gate = "        let isPremium = accountPeer?.isPremium ?? false" + "\n"
    new_context_gate = "        let isPremium = chatPresentationInterfaceState.isPremium" + "\n"
    if new_context_gate not in source and old_context_gate in source:
        if source.count(old_context_gate) != 1:
            raise SystemExit("Could not find unique message context-menu Premium gate")
        source = source.replace(old_context_gate, new_context_gate, 1)
    return source


def integrate_local_premium_profile_story_gates(source: str) -> str:
    """Use account-local Premium for self-profile story posting presentation gates."""
    old = '''            let accountIsPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                return peer?.isPremium ?? false
            }
            |> distinctUntilChanged
'''
    new = '''            let accountIsPremium = combineLatest(
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
            )
            |> map { peer, localPremium -> Bool in
                return (peer?.isPremium ?? false) || localPremium
            }
            |> distinctUntilChanged
'''
    if new in source:
        return source
    count = source.count(old)
    if count < 1:
        raise SystemExit("Could not find account Premium subscriptions in PeerInfoData.swift")
    return source.replace(old, new)


def integrate_local_premium_entity_keyboard(source: str) -> str:
    """Apply account-local Premium to native emoji/sticker picker availability gates."""
    old = '''            hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
            |> distinctUntilChanged
'''
    new = '''            hasPremium = combineLatest(
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
            )
            |> map { peer, localPremium -> Bool in
                guard case let .user(user) = peer else {
                    return localPremium
                }
                return user.isPremium || localPremium
            }
            |> distinctUntilChanged
'''
    if new in source:
        return source
    if source.count(old) != 1:
        raise SystemExit("Could not find unique ChatEntityKeyboardInputNode Premium signal")
    return source.replace(old, new, 1)


def integrate_local_premium_settings_facts(source: str) -> str:
    """Use account-local Premium for the UI-only fields in the main Settings page."""
    legacy = '''func settingsFacts(data: PeerInfoScreenData, context: AccountContext) -> SettingsFacts {
    var f = SettingsFacts()
    if case let .user(user) = data.peer {
        f.isPremium = user.isPremium
'''
    updated = '''func settingsFacts(data: PeerInfoScreenData, context: AccountContext, localPremium: Bool = false) -> SettingsFacts {
    var f = SettingsFacts()
    if case let .user(user) = data.peer {
        f.isPremium = user.isPremium || localPremium
'''
    if legacy in source:
        source = source.replace(legacy, updated, 1)
    elif updated not in source:
        raise SystemExit("Could not find unique settings facts Premium entry point")

    legacy_account_premium = "    var isAccountPremium = context.isPremium\n"
    updated_account_premium = "    var isAccountPremium = context.isPremium || localPremium\n"
    if legacy_account_premium in source:
        source = source.replace(legacy_account_premium, updated_account_premium, 1)
    elif updated_account_premium not in source:
        raise SystemExit("Could not find settings news-feed Premium gate")
    old_user_premium = "        isAccountPremium = user.isPremium\n"
    new_user_premium = "        isAccountPremium = user.isPremium || localPremium\n"
    if old_user_premium in source:
        source = source.replace(old_user_premium, new_user_premium, 1)
    elif new_user_premium not in source:
        raise SystemExit("Could not find settings account-peer Premium override")

    legacy_context_premium = "    f.contextIsPremium = context.isPremium\n"
    updated_context_premium = "    f.contextIsPremium = context.isPremium || localPremium\n"
    if legacy_context_premium in source:
        source = source.replace(legacy_context_premium, updated_context_premium, 1)
    elif updated_context_premium not in source:
        raise SystemExit("Could not find settings payment-row Premium value")
    return source


def integrate_local_premium_add_account_limit(source: str) -> str:
    """Apply local Premium to the device-only four-account limit calculation."""
    legacy_current = "            let current = SettingsAccountKind(isPremium: accountAndPeer?.1.isPremium == true, isTest: context.account.testingEnvironment)"
    updated_current = '''            let currentLocalPremium = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium
            let current = SettingsAccountKind(isPremium: accountAndPeer?.1.isPremium == true || currentLocalPremium, isTest: context.account.testingEnvironment)'''
    if legacy_current in source:
        source = source.replace(legacy_current, updated_current, 1)
    elif updated_current not in source:
        raise SystemExit("Could not find unique current-account add limit")
    legacy_others = "            let others = accountsAndPeers.map { SettingsAccountKind(isPremium: $0.1.isPremium, isTest: $0.0.account.testingEnvironment) }"
    updated_others = '''            let others = accountsAndPeers.map { account, peer, _ in
                let localPremium = AyuGramLocalFilterStore(accountPeerId: account.account.peerId.toInt64()).load().localPremium
                return SettingsAccountKind(isPremium: peer.isPremium || localPremium, isTest: account.account.testingEnvironment)
            }'''
    if legacy_others in source:
        source = source.replace(legacy_others, updated_others, 1)
    elif updated_others not in source:
        raise SystemExit("Could not find unique other-account add limit")
    return source


def integrate_local_premium_settings_screen_component(source: str) -> str:
    """Pass the account-local Premium state through the live Settings screen."""
    legacy_init = "    let presentationData: PresentationData\n\n    init(context: AccountContext, data: PeerInfoScreenData?, presentationData: PresentationData) {\n        self.context = context\n        self.data = data\n        self.presentationData = presentationData\n    }\n"
    updated_init = "    let presentationData: PresentationData\n    let localPremium: Bool\n\n    init(context: AccountContext, data: PeerInfoScreenData?, presentationData: PresentationData, localPremium: Bool = false) {\n        self.context = context\n        self.data = data\n        self.presentationData = presentationData\n        self.localPremium = localPremium\n    }\n"
    if legacy_init in source:
        source = source.replace(legacy_init, updated_init, 1)
    elif updated_init not in source:
        raise SystemExit("Could not find SettingsScreenComponent initializer")
    equality = "return lhs.context === rhs.context && lhs.data === rhs.data && lhs.presentationData === rhs.presentationData"
    local_equality = equality + " && lhs.localPremium == rhs.localPremium"
    if local_equality not in source and equality in source:
        source = source.replace(equality, local_equality, 1)
    elif local_equality not in source:
        raise SystemExit("Could not find SettingsScreenComponent equality")
    old_facts = "settingsFacts(data: data, context: component.context)"
    new_facts = "settingsFacts(data: data, context: component.context, localPremium: component.localPremium)"
    if old_facts in source:
        source = source.replace(old_facts, new_facts, 1)
    elif new_facts not in source:
        raise SystemExit("Could not find SettingsScreenComponent settings facts call")
    return source


def integrate_local_premium_settings_subscription(source: str) -> str:
    """Refresh settings rows when the current account's local Premium flag changes."""
    old_signal = "        self.dataDisposable = (combineLatest(queue: .mainQueue(), data, context.sharedContext.presentationData)\n"
    new_signal = "        let localPremiumSignal = ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n        self.dataDisposable = (combineLatest(queue: .mainQueue(), data, context.sharedContext.presentationData, localPremiumSignal)\n"
    if old_signal in source:
        source = source.replace(old_signal, new_signal, 1)
    elif new_signal not in source:
        raise SystemExit("Could not find unique SettingsScreen data subscription")
    old_callback = ").startStrict(next: { [weak self] data, presentationData in\n"
    new_callback = ").startStrict(next: { [weak self] data, presentationData, localPremium in\n"
    if old_callback in source:
        source = source.replace(old_callback, new_callback, 1)
    elif new_callback not in source:
        raise SystemExit("Could not find unique SettingsScreen data callback")
    old_facts = "settingsSections(settingsFacts(data: data, context: context))"
    new_facts = "settingsSections(settingsFacts(data: data, context: context, localPremium: localPremium))"
    if old_facts in source:
        source = source.replace(old_facts, new_facts, 1)
    elif new_facts not in source:
        raise SystemExit("Could not find SettingsScreen settings facts calculation")
    old_component = "SettingsScreenComponent(context: context, data: data, presentationData: presentationData)"
    new_component = "SettingsScreenComponent(context: context, data: data, presentationData: presentationData, localPremium: localPremium)"
    if old_component in source:
        source = source.replace(old_component, new_component, 1)
    elif new_component not in source:
        raise SystemExit("Could not find SettingsScreen component creation")
    return source


def integrate_postbox_allowlists(allowed_importers: str, allowed_access: str) -> tuple[str, str]:
    """Record the deliberate Postbox bridge needed by local message archive viewers/settings."""
    archive_paths = (
        "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/AyuGramFilterSettingsController.swift",
        "submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift",
    )

    def add_sorted(source: str, paths: tuple[str, ...]) -> str:
        lines = source.splitlines()
        comments = [line for line in lines if line.startswith("#")]
        entries = {line for line in lines if line and not line.startswith("#")}
        entries.update(paths)
        return "\n".join(comments + sorted(entries)) + "\n"

    return add_sorted(allowed_importers, archive_paths), add_sorted(allowed_access, archive_paths)


def integrate_postbox_client_visibility(build_file: str) -> str:
    """Allow the AyuGram settings package to use the local Postbox archive."""
    entry = '        "//submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen",\n'
    if entry in build_file:
        return build_file
    anchor = '        "//submodules/TelegramUI/Components/MediaEditorScreen",\n'
    if build_file.count(anchor) != 1:
        raise SystemExit("Could not find unique Postbox clients visibility insertion point")
    return build_file.replace(anchor, anchor + entry, 1)


def integrate_ghost_mode_chat_list_shortcut(header_source: str, screen_source: str, build_file: str) -> tuple[str, str, str]:
    """Expose the account-local Ghost Mode toggle from the chat-list edit button context menu."""
    import_anchor = "import AccountContext\n"
    settings_import = "import SettingsModel\n"
    if settings_import not in screen_source:
        if screen_source.count(import_anchor) != 1:
            raise SystemExit("Could not find unique ChatListV2Screen SettingsModel import point")
        screen_source = screen_source.replace(import_anchor, import_anchor + settings_import, 1)

    method_anchor = "    func openArchiveMoreMenu(sourceView: UIView, gesture: ContextGesture?) {\n"
    method = '''    func openGhostModeQuickActionMenu(sourceView: UIView, gesture: ContextGesture?) {
        guard case .chatList(.root) = self.location else {
            return
        }
        let store = AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64())
        let configuration = store.load()
        guard configuration.showGhostToggleInDrawer else {
            return
        }
        let presentationData = self.context.sharedContext.currentPresentationData.with { $0 }
        let isRussian = presentationData.strings.baseLanguageCode.hasPrefix("ru")
        let title: String
        if configuration.isGhostModeActive {
            title = isRussian ? "Выключить Ghost Mode" : "Turn off Ghost Mode"
        } else {
            title = isRussian ? "Включить Ghost Mode" : "Turn on Ghost Mode"
        }
        let item = ContextMenuActionItem(text: title, icon: { _ in
            return nil
        }, action: { [weak self] _, action in
            action(.default)
            guard let self else {
                return
            }
            let accountStore = AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64())
            var updated = accountStore.load()
            updated.setGhostMode(!updated.isGhostModeActive)
            accountStore.save(updated)
        })
        let contextController = makeContextController(presentationData: presentationData, source: .reference(ChatListV2HeaderContextReferenceContentSource(controller: self, sourceView: self.headerMenuSourceView(sourceView))), items: .single(ContextController.Items(content: .list([.action(item)]))), gesture: gesture)
        self.presentInGlobalOverlay(contextController)
    }

'''
    if "func openGhostModeQuickActionMenu(" not in screen_source:
        if screen_source.count(method_anchor) != 1:
            raise SystemExit("Could not find unique ChatListV2Screen archive menu insertion point")
        screen_source = screen_source.replace(method_anchor, method + method_anchor, 1)
    archive_comment = re.search(r'    // The archive[^\n]*\n', screen_source)
    ghost_method_index = screen_source.find("    func openGhostModeQuickActionMenu(")
    archive_method_index = screen_source.find(method_anchor)
    if archive_comment and archive_comment.start() < ghost_method_index < archive_method_index:
        comment = archive_comment.group(0)
        screen_source = screen_source[:archive_comment.start()] + screen_source[archive_comment.end():]
        archive_method_index = screen_source.find(method_anchor)
        screen_source = screen_source[:archive_method_index] + comment + screen_source[archive_method_index:]

    button_anchor = '''                        self.leftButton = NavigationBarComponent.Button(id: "edit",
                            content: .text(title: presentationData.strings.Common_Edit, isBold: false),
                            action: { [weak self] _ in
                                self?.screen?.editPressed()
                            }
                        )'''
    button_replacement = '''                        self.leftButton = NavigationBarComponent.Button(id: "edit",
                            content: .text(title: presentationData.strings.Common_Edit, isBold: false),
                            action: { [weak self] _ in
                                self?.screen?.editPressed()
                            },
                            contextAction: { [weak self] sourceView, gesture in
                                self?.screen?.openGhostModeQuickActionMenu(sourceView: sourceView, gesture: gesture)
                            }
                        )'''
    if "openGhostModeQuickActionMenu(sourceView:" not in header_source:
        if header_source.count(button_anchor) != 1:
            raise SystemExit("Could not find unique root edit-button insertion point for Ghost Mode shortcut")
        header_source = header_source.replace(button_anchor, button_replacement, 1)

    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build_file:
        dependency_anchor = '        "//submodules/TelegramUIPreferences:TelegramUIPreferences",\n'
        if build_file.count(dependency_anchor) != 1:
            raise SystemExit("Could not find unique ChatListV2Screen SettingsModel Bazel dependency point")
        build_file = build_file.replace(dependency_anchor, dependency_anchor + dependency, 1)

    return header_source, screen_source, build_file


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ios-dir", type=Path, required=True)
    parser.add_argument("--force", action="store_true", help="replace previously applied project overlay files")
    args = parser.parse_args()
    checkout = args.ios_dir.resolve()

    actual_sha = subprocess.check_output(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual_sha != EXPECTED_SHA:
        raise SystemExit(f"Expected Telegram-iOS {EXPECTED_SHA}, found {actual_sha}")

    account_context_path = checkout / "submodules/TelegramUI/Sources/AccountContext.swift"
    account_context = integrate_local_premium_context(account_context_path.read_text(encoding="utf-8"))
    account_context_path.write_text(account_context, encoding="utf-8", newline="\n")
    print("Integrated account-scoped local Premium interface limits")

    speech_to_text_path = checkout / "submodules/TelegramUI/Components/Settings/SpeechToTextSettingsScreen/Sources/SpeechToTextSettingsScreen.swift"
    speech_to_text_text = integrate_local_premium_speech_to_text_settings(speech_to_text_path.read_text(encoding="utf-8"))
    speech_to_text_path.write_text(speech_to_text_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into speech-to-text settings")

    quick_reaction_path = checkout / "submodules/TelegramUI/Components/Settings/QuickReactionSetupController/Sources/QuickReactionSetupController.swift"
    quick_reaction_text = integrate_local_premium_quick_reaction_settings(quick_reaction_path.read_text(encoding="utf-8"))
    quick_reaction_path.write_text(quick_reaction_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into quick-reaction settings")

    peer_info_data_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoData/Sources/PeerInfoData.swift"
    peer_info_data_text = integrate_local_premium_profile_story_gates(peer_info_data_path.read_text(encoding="utf-8"))
    peer_info_data_path.write_text(peer_info_data_text, encoding="utf-8", newline="\n")
    peer_info_build_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoData/BUILD"
    peer_info_build_text = peer_info_build_path.read_text(encoding="utf-8")
    settings_model_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if settings_model_dependency not in peer_info_build_text:
        dependency_anchor = '        "//submodules/TelegramCore",\n'
        if peer_info_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find PeerInfoData SettingsModel dependency insertion point")
        peer_info_build_path.write_text(peer_info_build_text.replace(dependency_anchor, dependency_anchor + settings_model_dependency, 1), encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into profile story-posting gates")

    chat_list_header_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2HeaderModel.swift"
    chat_list_screen_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2Screen.swift"
    chat_list_build_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/BUILD"
    chat_list_header_text, chat_list_screen_text, chat_list_build_text = integrate_ghost_mode_chat_list_shortcut(
        chat_list_header_path.read_text(encoding="utf-8"),
        chat_list_screen_path.read_text(encoding="utf-8"),
        chat_list_build_path.read_text(encoding="utf-8"),
    )
    chat_list_header_path.write_text(chat_list_header_text, encoding="utf-8", newline="\n")
    chat_list_screen_path.write_text(chat_list_screen_text, encoding="utf-8", newline="\n")
    chat_list_build_path.write_text(chat_list_build_text, encoding="utf-8", newline="\n")
    print("Integrated account-scoped Ghost Mode shortcut in the chat-list context menu")

    keyboard_path = checkout / "submodules/TelegramUI/Components/ChatEntityKeyboardInputNode/Sources/ChatEntityKeyboardInputNode.swift"
    keyboard_text = integrate_local_premium_entity_keyboard(keyboard_path.read_text(encoding="utf-8"))
    if "import SettingsModel\n" not in keyboard_text:
        import_anchor = "import AccountContext\n"
        if keyboard_text.count(import_anchor) != 1:
            raise SystemExit("Could not find ChatEntityKeyboardInputNode SettingsModel import point")
        keyboard_text = keyboard_text.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    keyboard_path.write_text(keyboard_text, encoding="utf-8", newline="\n")
    keyboard_build_path = checkout / "submodules/TelegramUI/Components/ChatEntityKeyboardInputNode/BUILD"
    keyboard_build_text = keyboard_build_path.read_text(encoding="utf-8")
    if settings_model_dependency not in keyboard_build_text:
        dependency_anchor = '        "//submodules/AccountContext:AccountContext",\n'
        if keyboard_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find ChatEntityKeyboardInputNode Bazel dependency insertion point")
        keyboard_build_path.write_text(keyboard_build_text.replace(dependency_anchor, dependency_anchor + settings_model_dependency, 1), encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into emoji and sticker picker gates")

    settings_rows_path = checkout / "submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsRowViews.swift"
    settings_rows_text = integrate_local_premium_settings_facts(settings_rows_path.read_text(encoding="utf-8"))
    settings_rows_path.write_text(settings_rows_text, encoding="utf-8", newline="\n")
    settings_component_path = checkout / "submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsScreenComponent.swift"
    settings_component_text = integrate_local_premium_settings_screen_component(settings_component_path.read_text(encoding="utf-8"))
    settings_component_path.write_text(settings_component_text, encoding="utf-8", newline="\n")
    settings_screen_path = checkout / "submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsScreen.swift"
    settings_screen_text = integrate_local_premium_settings_subscription(settings_screen_path.read_text(encoding="utf-8"))
    settings_screen_path.write_text(settings_screen_text, encoding="utf-8", newline="\n")
    settings_actions_path = checkout / "submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsActions.swift"
    settings_actions_text = integrate_local_premium_add_account_limit(settings_actions_path.read_text(encoding="utf-8"))
    settings_actions_path.write_text(settings_actions_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into settings rows and account-count limits")

    allowed_importers_path = checkout / "submodules/Postbox/AllowedImporters.txt"
    allowed_access_path = checkout / "submodules/Postbox/AllowedPostboxAccess.txt"
    allowed_importers, allowed_access = integrate_postbox_allowlists(
        allowed_importers_path.read_text(encoding="utf-8"),
        allowed_access_path.read_text(encoding="utf-8"),
    )
    allowed_importers_path.write_text(allowed_importers, encoding="utf-8", newline="\n")
    allowed_access_path.write_text(allowed_access, encoding="utf-8", newline="\n")
    postbox_build_path = checkout / "submodules/Postbox/BUILD"
    postbox_build = integrate_postbox_client_visibility(postbox_build_path.read_text(encoding="utf-8"))
    postbox_build_path.write_text(postbox_build, encoding="utf-8", newline="\n")
    print("Recorded explicit Postbox allowances for the local archive paths")

    for source, relative_destination in FILES:
        if not source.is_file():
            raise SystemExit(f"Missing overlay file: {source}")
        destination = checkout / relative_destination
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.read_bytes() != source.read_bytes() and not args.force:
            raise SystemExit(f"Refusing to overwrite differing source: {destination}")
        shutil.copyfile(source, destination)
        print(f"Applied {source.relative_to(ROOT)} -> {relative_destination}")

    history_path = checkout / HISTORY_SOURCE
    history = history_path.read_text(encoding="utf-8")
    if HISTORY_IMPORT.strip() not in history:
        anchor = "import TelegramStringFormatting\n"
        if anchor not in history:
            raise SystemExit(f"Could not find import anchor in {HISTORY_SOURCE}")
        history = history.replace(anchor, anchor + HISTORY_IMPORT, 1)

    signature_anchor = "    pinToTopStableId: EngineMessage.StableId?\n) -> ([ChatHistoryEntry], ChatHistoryEntriesForViewState) {\n"
    if "localMessageFilter: AyuGramMessageFilter?" not in history:
        if history.count(signature_anchor) != 1:
            raise SystemExit(f"Could not find function signature anchor in {HISTORY_SOURCE}")
        history = history.replace(signature_anchor, "    pinToTopStableId: EngineMessage.StableId?,\n    localMessageFilter: AyuGramMessageFilter?\n) -> ([ChatHistoryEntry], ChatHistoryEntriesForViewState) {\n", 1)

    if "localMessageFilter.shouldHideMessage" not in history:
        anchor = "        if pendingRemovedMessages.contains(message.id) {\n            continue\n        }\n"
        if history.count(anchor) != 1:
            raise SystemExit(f"Expected one pending-removal anchor in {HISTORY_SOURCE}")
        history = history.replace(anchor, HISTORY_FILTER_CALL + "\n" + anchor, 1)
    elif "isSponsoredMessage: message.adAttribute != nil) {" in history:
        history = history.replace(
            "isSponsoredMessage: message.adAttribute != nil) {",
            "isSponsoredMessage: message.adAttribute != nil, isChatMessage: true) {",
            1,
        )

    history_path.write_text(history, encoding="utf-8", newline="\n")
    print(f"Integrated local message filtering in {HISTORY_SOURCE}")

    prefetch_path = checkout / PREFETCH_SOURCE
    prefetch_text = integrate_in_chat_prefetch(prefetch_path.read_text(encoding="utf-8"))
    prefetch_path.write_text(prefetch_text, encoding="utf-8", newline="\n")
    print(f"Integrated regex-aware in-chat media prefetch in {PREFETCH_SOURCE}")

    chat_list_item = checkout / "submodules/ChatListUI/Sources/Node/ChatListItem.swift"
    chat_list_text = chat_list_item.read_text(encoding="utf-8")
    if "import SettingsModel\n" not in chat_list_text:
        anchor = "import ShimmerEffect\n"
        if chat_list_text.count(anchor) != 1:
            raise SystemExit("Could not find unique ChatListItem SettingsModel import anchor")
        chat_list_text = chat_list_text.replace(anchor, anchor + "import SettingsModel\n", 1)
    preview_filter = '''                    var isPromotionalPreview = false
                    if case let .psa(_, maybePsaText) = promoInfo {
                        isPromotionalPreview = true
                        if let psaText = maybePsaText {
                            initialHideAuthor = true
                            messageText = psaText
                            richTextPreview = nil
                        }
                    }

                    if !isPromotionalPreview,
                       let lastMessage = messages.first,
                       let messageFilter = AyuGramLocalFilterStore(accountPeerId: item.context.account.peerId.toInt64()).loadMessageFilter(),
                       messageFilter.shouldHideMessage(text: lastMessage.text, isSponsoredMessage: lastMessage._asMessage().adAttribute != nil) {
                        messageText = Locale.preferredLanguages.first?.hasPrefix("ru") == true ? "Сообщение скрыто фильтром" : "Message hidden by filter"
                        messageEntities = []
                        spoilers = nil
                        customEmojiRanges = nil
                        richTextPreview = nil
                    }
'''
    if "loadMessageFilter()" not in chat_list_text:
        anchor = '''                    if case let .psa(_, maybePsaText) = promoInfo, let psaText = maybePsaText {
                        initialHideAuthor = true
                        messageText = psaText
                        richTextPreview = nil
                    }
'''
        if chat_list_text.count(anchor) != 1:
            raise SystemExit("Could not find unique chat-list promotional preview block")
        chat_list_text = chat_list_text.replace(anchor, preview_filter, 1)
    chat_list_item.write_text(chat_list_text, encoding="utf-8", newline="\n")

    chat_list_build = checkout / "submodules/ChatListUI/BUILD"
    chat_list_build_text = chat_list_build.read_text(encoding="utf-8")
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in chat_list_build_text:
        anchor = '        "//submodules/AccountContext:AccountContext",\n'
        if anchor not in chat_list_build_text:
            raise SystemExit("Could not find ChatListUI SettingsModel dependency insertion point")
        chat_list_build.write_text(chat_list_build_text.replace(anchor, dependency + anchor, 1), encoding="utf-8", newline="\n")
    print("Integrated regex-filtered chat-list previews while preserving promotional messages")

    history_node = checkout / "submodules/TelegramUI/Sources/ChatHistoryListNode.swift"
    history_node_text = history_node.read_text(encoding="utf-8")
    if "import SettingsModel\n" not in history_node_text:
        anchor = "import Postbox\n"
        if history_node_text.count(anchor) != 1:
            raise SystemExit("Could not find unique ChatHistoryListNode import anchor")
        history_node_text = history_node_text.replace(anchor, anchor + "import SettingsModel\n", 1)
    if "AyuGramLocalFilterStore(accountPeerId:" not in history_node_text:
        anchor = "        let startTime = CFAbsoluteTimeGetCurrent()\n"
        if history_node_text.count(anchor) != 1:
            raise SystemExit("Could not find unique history update setup anchor")
        setup = """        let localFilterStore = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64())
        let localMessageFilter: Signal<AyuGramMessageFilter?, NoError> = Signal { subscriber in
            subscriber.putNext(try? AyuGramMessageFilter(configuration: localFilterStore.load()))
            let observer = NotificationCenter.default.addObserver(forName: .ayuGramLocalFilterConfigurationDidChange, object: nil, queue: nil) { _ in
                subscriber.putNext(try? AyuGramMessageFilter(configuration: localFilterStore.load()))
            }
            return ActionDisposable {
                NotificationCenter.default.removeObserver(observer)
            }
        }

"""
        history_node_text = history_node_text.replace(anchor, setup + anchor, 1)

    # Migrate checkouts produced by the earlier overlay, which appended this
    # signal to Telegram's already-large combineLatest closure.
    history_node_text = history_node_text.replace(
        '            localMessageFilter |> debug_measureTimeToFirstEvent(label: "chatHistoryNode_ayuGramFilters"),\n',
        "",
    )
    history_node_text = history_node_text.replace(
        "update, localMessageFilter, chatPresentationData,",
        "update, chatPresentationData,",
    )
    history_node_text = history_node_text.replace(
        "            let ayuGramMessageFilter = localMessageFilter\n", ""
    )

    refresh_anchor = "        let startTime = CFAbsoluteTimeGetCurrent()\n"
    refresh_code = """        let historyViewUpdateForLocalFilters = historyViewUpdate
        historyViewUpdate = combineLatest(historyViewUpdateForLocalFilters, localMessageFilter)
        |> map { update, _ in
            return update
        }

"""
    if "historyViewUpdateForLocalFilters" not in history_node_text:
        if history_node_text.count(refresh_anchor) != 1:
            raise SystemExit("Could not find unique history update refresh insertion point")
        history_node_text = history_node_text.replace(refresh_anchor, refresh_code + refresh_anchor, 1)

    filter_binding = "            let ayuGramMessageFilter = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).loadMessageFilter()\n"
    closure_anchor = "        ) |> debug_measureTimeToFirstEvent(label: \"chatHistoryNode_firstChatHistoryTransition\")).startStrict(next: { [weak self] update, chatPresentationData,"
    if "let ayuGramMessageFilter = AyuGramLocalFilterStore" not in history_node_text:
        if history_node_text.count(closure_anchor) != 1:
            raise SystemExit("Could not find unique transition closure entry")
        closure_body_anchor = " in\n            let (animatedEmojiStickers, premiumGiftStickers, tonGiftStickers) = animatedEmojiAndGiftStickers"
        if history_node_text.count(closure_body_anchor) != 1:
            raise SystemExit("Could not find unique transition closure body")
        history_node_text = history_node_text.replace(closure_body_anchor, " in\n" + filter_binding + "            let (animatedEmojiStickers, premiumGiftStickers, tonGiftStickers) = animatedEmojiAndGiftStickers", 1)

    if "localMessageFilter: ayuGramMessageFilter" not in history_node_text:
        anchor = "                    pinToTopStableId: pinToTopStableId\n                )\n"
        if history_node_text.count(anchor) != 1:
            raise SystemExit("Could not find unique chat history filter call")
        history_node_text = history_node_text.replace(anchor, "                    pinToTopStableId: pinToTopStableId,\n                    localMessageFilter: ayuGramMessageFilter\n                )\n", 1)

    history_node_text = integrate_local_premium_chat_ui_gates(history_node_text)
    history_node.write_text(history_node_text, encoding="utf-8", newline="\n")

    chat_controller = checkout / "submodules/TelegramUI/Sources/ChatController.swift"
    chat_controller_text = integrate_auto_scheduling(chat_controller.read_text(encoding="utf-8"))
    chat_controller_text = integrate_local_premium_chat_state(chat_controller_text)
    chat_controller.write_text(chat_controller_text, encoding="utf-8", newline="\n")
    print("Integrated opt-in automatic scheduling in common chat send paths")

    presence_manager = checkout / "submodules/TelegramCore/Sources/State/ManagedAccountPresence.swift"
    presence_text = integrate_online_presence(presence_manager.read_text(encoding="utf-8"))
    presence_manager.write_text(presence_text, encoding="utf-8", newline="\n")
    typing_path = checkout / TYPING_SOURCE
    typing_text = integrate_ghost_typing(typing_path.read_text(encoding="utf-8"))
    typing_path.write_text(typing_text, encoding="utf-8", newline="\n")
    print("Integrated account-scoped Ghost Mode typing suppression")
    read_sync_path = checkout / READ_SYNC_SOURCE
    read_sync_text = integrate_read_receipt_gate(read_sync_path.read_text(encoding="utf-8"))
    read_sync_path.write_text(read_sync_text, encoding="utf-8", newline="\n")
    engine_messages_path = checkout / ENGINE_MESSAGES_SOURCE
    engine_messages_text = integrate_ttl_read_receipt_api(engine_messages_path.read_text(encoding="utf-8"))
    engine_messages_path.write_text(engine_messages_text, encoding="utf-8", newline="\n")
    consumed_message_path = checkout / CONSUMED_MESSAGE_SOURCE
    consumed_message_text = integrate_ttl_secret_read_gate(consumed_message_path.read_text(encoding="utf-8"))
    consumed_message_path.write_text(consumed_message_text, encoding="utf-8", newline="\n")
    legacy_read_path = checkout / LEGACY_READ_SOURCE
    legacy_read_text = integrate_ghost_read_state(legacy_read_path.read_text(encoding="utf-8"), core=False)
    legacy_read_path.write_text(legacy_read_text, encoding="utf-8", newline="\n")
    core_read_path = checkout / CORE_READ_SOURCE
    core_read_text = integrate_ghost_read_state(core_read_path.read_text(encoding="utf-8"), core=True)
    core_read_path.write_text(core_read_text, encoding="utf-8", newline="\n")
    pending_message_path = checkout / PENDING_MESSAGE_SOURCE
    pending_message_text = integrate_mark_read_after_send(pending_message_path.read_text(encoding="utf-8"))
    pending_message_path.write_text(pending_message_text, encoding="utf-8", newline="\n")
    message_replay_path = checkout / MESSAGE_REPLAY_SOURCE
    message_replay_text = integrate_message_text_history(message_replay_path.read_text(encoding="utf-8"))
    message_replay_path.write_text(message_replay_text, encoding="utf-8", newline="\n")
    context_menu_path = checkout / "submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift"
    context_menu_text = integrate_message_history_viewer(context_menu_path.read_text(encoding="utf-8"))
    context_menu_text = integrate_ttl_context_menu_action(context_menu_text)
    context_menu_text = integrate_local_premium_chat_ui_gates(context_menu_text)
    context_menu_path.write_text(context_menu_text, encoding="utf-8", newline="\n")
    print("Integrated local message text revision viewer")
    read_calls = {
        READ_CONSUMERS[0][0]: (
            "network.request(Api.functions.messages.readMessageContents(id: [id.id]))",
            "network.request(Api.functions.channels.readMessageContents(channel: inputChannel, id: [id.id]))",
        ),
        READ_CONSUMERS[1][0]: (
            "network.request(Api.functions.messages.readMessageContents(id: operation.messageIds.map { $0.id }))",
            "network.request(Api.functions.channels.readMessageContents(channel: inputChannel, id: operation.messageIds.map { $0.id }))",
        ),
        READ_CONSUMERS[2][0]: (
            "network.request(Api.functions.channels.readHistory(channel: inputChannel, maxId: Int32.max - 1))",
            "network.request(Api.functions.messages.readHistory(peer: inputPeer, maxId: Int32.max - 1))",
        ),
    }
    for relative_path, account_expression in READ_CONSUMERS:
        source_path = checkout / relative_path
        source_text = integrate_read_consumer(source_path.read_text(encoding="utf-8"), account_expression, read_calls[relative_path])
        source_path.write_text(source_text, encoding="utf-8", newline="\n")
    account_view_tracker = checkout / "submodules/TelegramCore/Sources/State/AccountViewTracker.swift"
    account_view_text = integrate_read_consumer(
        account_view_tracker.read_text(encoding="utf-8"),
        "account.peerId",
        (
            "account.network.request(Api.functions.messages.readMessageContents(id: messageIds.map { $0.id }))",
            "account.network.request(Api.functions.channels.readMessageContents(channel: .inputChannel(.init(channelId: channelId, accessHash: accessHash)), id: messageIds.map { $0.id }))",
        ),
    )
    account_view_tracker.write_text(account_view_text, encoding="utf-8", newline="\n")
    pending_thread_reads = checkout / "submodules/TelegramCore/Sources/State/PendingThreadReads.swift"
    pending_thread_text = integrate_legacy_thread_read_gate(pending_thread_reads.read_text(encoding="utf-8"))
    pending_thread_reads.write_text(pending_thread_text, encoding="utf-8", newline="\n")
    print("Integrated read-receipt hold/resume in legacy and Lean sync paths")
    account_source = checkout / "submodules/TelegramCore/Sources/Account/Account.swift"
    account_text = account_source.read_text(encoding="utf-8")
    presence_call = "AccountPresenceManager(shouldKeepOnlinePresence: self.shouldKeepOnlinePresence.get(), network: network)"
    account_call = "AccountPresenceManager(accountPeerId: self.peerId.toInt64(), shouldKeepOnlinePresence: self.shouldKeepOnlinePresence.get(), network: network)"
    if account_call not in account_text:
        if account_text.count(presence_call) != 1:
            raise SystemExit("Could not find unique AccountPresenceManager call site")
        account_text = account_text.replace(presence_call, account_call, 1)
    account_source.write_text(account_text, encoding="utf-8", newline="\n")
    print("Integrated account-local online status preference")

    date_status = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageDateAndStatusNode/Sources/ChatMessageDateAndStatusNode.swift"
    date_status_text = date_status.read_text(encoding="utf-8")
    if "import SettingsModel\n" not in date_status_text:
        anchor = "import AccountContext\n"
        if date_status_text.count(anchor) != 1:
            raise SystemExit("Could not find unique ChatMessageDateAndStatusNode import anchor")
        date_status_text = date_status_text.replace(anchor, anchor + "import SettingsModel\n", 1)
    old_edited_label = 'updatedDateText = "\\(arguments.presentationData.strings.Conversation_MessageEditedLabel) \\(updatedDateText)"'
    new_edited_label = '''let customLabel = AyuGramLocalFilterStore(accountPeerId: arguments.context.account.peerId.toInt64()).loadEditedMessageLabel()?.trimmingCharacters(in: .whitespacesAndNewlines)
                    if let customLabel, !customLabel.isEmpty {
                        updatedDateText = "\\(customLabel) \\(updatedDateText)"
                    } else {
                        updatedDateText = "\\(arguments.presentationData.strings.Conversation_MessageEditedLabel) \\(updatedDateText)"
                    }'''
    if "AyuGramLocalFilterStore(accountPeerId: arguments.context.account.peerId.toInt64()).loadEditedMessageLabel()" not in date_status_text:
        previous_overlay_label = '''let customLabel = AyuGramLocalFilterStore(accountPeerId: arguments.context.account.peerId.toInt64()).load().editedMessageLabel
                    let label = customLabel?.trimmingCharacters(in: .whitespacesAndNewlines)
                    updatedDateText = "\\(label?.isEmpty == false ? label! : arguments.presentationData.strings.Conversation_MessageEditedLabel) \\(updatedDateText)"'''
        if date_status_text.count(previous_overlay_label) == 1:
            date_status_text = date_status_text.replace(previous_overlay_label, new_edited_label, 1)
        elif date_status_text.count(old_edited_label) == 1:
            date_status_text = date_status_text.replace(old_edited_label, new_edited_label, 1)
        else:
            raise SystemExit("Could not find unique edited-message label insertion point")
    date_status.write_text(date_status_text, encoding="utf-8", newline="\n")

    date_status_build = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageDateAndStatusNode/BUILD"
    date_status_build_text = date_status_build.read_text(encoding="utf-8")
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in date_status_build_text:
        anchor = '        "//submodules/AccountContext",\n'
        if date_status_build_text.count(anchor) != 1:
            raise SystemExit("Could not find unique date/status SettingsModel dependency insertion point")
        date_status_build.write_text(date_status_build_text.replace(anchor, anchor + dependency, 1), encoding="utf-8", newline="\n")

    if not SCREEN_OVERLAY.is_file():
        raise SystemExit(f"Missing overlay file: {SCREEN_OVERLAY}")
    screen_path = checkout / SCREEN_SOURCE
    screen_path.parent.mkdir(parents=True, exist_ok=True)
    screen_text = SCREEN_OVERLAY.read_text(encoding="utf-8")
    rendered_screen = render_about_metadata(screen_text, EXPECTED_SHA, ANDROID_SHA)
    current_screen = screen_path.read_bytes() if screen_path.exists() else None
    allowed_screen_versions = {SCREEN_OVERLAY.read_bytes(), rendered_screen.encode("utf-8")}
    if current_screen is not None and current_screen not in allowed_screen_versions and not args.force:
        raise SystemExit(f"Refusing to overwrite differing source: {screen_path}")
    if current_screen != rendered_screen.encode("utf-8"):
        screen_path.write_text(rendered_screen, encoding="utf-8", newline="\n")

    profile_header = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoHeaderNode.swift"
    profile_header_text = integrate_profile_presence_indicator(profile_header.read_text(encoding="utf-8"))
    profile_header.write_text(profile_header_text, encoding="utf-8", newline="\n")
    print("Integrated account-scoped likely-offline profile indicator")

    peer_info = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift"
    peer_info_text = peer_info.read_text(encoding="utf-8")
    if "    case ayuGramFilters\n" not in peer_info_text:
        anchor = "    case dataAndStorage\n"
        if peer_info_text.count(anchor) != 1:
            raise SystemExit("Could not find unique PeerInfoSettingsSection insertion point")
        peer_info_text = peer_info_text.replace(anchor, anchor + "    case ayuGramFilters\n", 1)
        peer_info.write_text(peer_info_text, encoding="utf-8", newline="\n")

    actions = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenSettingsActions.swift"
    actions_text = actions.read_text(encoding="utf-8")
    if "case .ayuGramFilters:" not in actions_text:
        anchor = "        case .dataAndStorage:\n            push(dataAndStorageController(context: self.context))\n"
        if actions_text.count(anchor) != 1:
            raise SystemExit("Could not find unique settings action insertion point")
        actions_text = actions_text.replace(anchor, anchor + "        case .ayuGramFilters:\n            push(ayuGramFilterSettingsController(context: self.context))\n", 1)
        actions.write_text(actions_text, encoding="utf-8", newline="\n")

    settings_items = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsItems.swift"
    settings_text = settings_items.read_text(encoding="utf-8")
    if "interaction.openSettings(.ayuGramFilters)" not in settings_text:
        anchor = "    items[.advanced]!.append(PeerInfoScreenDisclosureItem(id: 2, text: presentationData.strings.Settings_ChatSettings, icon: PresentationResourcesSettings.dataAndStorage, action: {\n        interaction.openSettings(.dataAndStorage)\n    }))\n"
        if settings_text.count(anchor) != 1:
            raise SystemExit("Could not find unique legacy Settings row insertion point")
        row = "    items[.advanced]!.append(PeerInfoScreenDisclosureItem(id: 7, text: ayuGramFilterString(\"AyuGram\", \"AyuGram\"), icon: PresentationResourcesSettings.security, action: {\n        interaction.openSettings(.ayuGramFilters)\n    }))\n"
        settings_items.write_text(settings_text.replace(anchor, anchor + row, 1), encoding="utf-8", newline="\n")
    elif "AyuGram Filters\", \"Фильтры AyuGram" in settings_text:
        settings_items.write_text(settings_text.replace("AyuGram Filters\", \"Фильтры AyuGram", "AyuGram\", \"AyuGram"), encoding="utf-8", newline="\n")

    build = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/BUILD"
    build_text = build.read_text(encoding="utf-8")
    updated_build_text = integrate_peer_info_settings_dependencies(build_text)
    if updated_build_text != build_text:
        build.write_text(updated_build_text, encoding="utf-8", newline="\n")

    print(f"Added AyuGram filter settings screen in {SCREEN_SOURCE}")

    app_build = checkout / "Telegram/BUILD"
    app_build_text = app_build.read_text(encoding="utf-8")
    app_name_fragment = '''    name = "AppNameInfoPlist",
    extension = "plist",
    template =
    """
    <key>CFBundleDisplayName</key>
    <string>Telegram</string>
    """
)'''
    if app_build_text.count(app_name_fragment) == 1:
        app_build_text = app_build_text.replace(app_name_fragment, app_name_fragment.replace("<string>Telegram</string>", "<string>AyuGram</string>"), 1)
    elif 'name = "AppNameInfoPlist"' not in app_build_text or app_build_text.count("<string>AyuGram</string>") < 1:
        raise SystemExit("Could not find unique AppNameInfoPlist display-name fragment")
    app_build_text = set_main_app_display_name(app_build_text)
    app_build.write_text(app_build_text, encoding="utf-8", newline="\n")

    for locale in ("ar", "ko"):
        localized_info = checkout / f"Telegram/Telegram-iOS/{locale}.lproj/InfoPlist.strings"
        if not localized_info.exists():
            continue
        localized_text = localized_info.read_text(encoding="utf-8")
        if '"CFBundleDisplayName" = "AyuGram";' not in localized_text:
            localized_text, count = re.subn(r'"CFBundleDisplayName"\s*=\s*"[^"]*";', '"CFBundleDisplayName" = "AyuGram";', localized_text, count=1)
            if count != 1:
                raise SystemExit(f"Could not update localized display name: {localized_info}")
            localized_info.write_text(localized_text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
