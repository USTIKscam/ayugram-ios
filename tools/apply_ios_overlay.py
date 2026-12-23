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
SECRET_DELETE_SOURCE = Path("submodules/TelegramCore/Sources/State/ProcessSecretChatIncomingDecryptedOperations.swift")
AUTOREMOVE_SOURCE = Path("submodules/TelegramCore/Sources/State/ManagedAutoremoveMessageOperations.swift")
INTERACTIVE_DELETE_SOURCE = Path("submodules/TelegramCore/Sources/TelegramEngine/Messages/DeleteMessagesInteractively.swift")
CONSUMED_MESSAGE_SOURCE = Path("submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkMessageContentAsConsumedInteractively.swift")
ENGINE_MESSAGES_SOURCE = Path("submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift")
READ_CONSUMERS = (
    (Path("submodules/TelegramCore/Sources/State/ManagedConsumePersonalMessagesActions.swift"), "stateManager.accountPeerId"),
    (Path("submodules/TelegramCore/Sources/State/ManagedSynchronizeConsumeMessageContentsOperations.swift"), "stateManager.accountPeerId"),
    (Path("submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkAllChatsAsRead.swift"), "stateManager.accountPeerId"),
)
HISTORY_IMPORT = "import SettingsModel\n"
HISTORY_FILTER_CALL = """        let filterTexts = message.groupingKey.flatMap { groupedMessageFilterTexts[$0] } ?? [message.text]
        if let localMessageFilter,
           localMessageFilter.shouldHideMessage(texts: filterTexts, isSponsoredMessage: message.adAttribute != nil, isChatMessage: true) {
            continue loop
        }
"""
HISTORY_LEGACY_FILTER_CALL = """        if let localMessageFilter,
           localMessageFilter.shouldHideMessage(text: message.text, isSponsoredMessage: message.adAttribute != nil, isChatMessage: true) {
            continue loop
        }
"""
HISTORY_GROUP_TEXTS = """    var groupedMessageFilterTexts: [Int64: [String]] = [:]
    for historyEntry in view.entries {
        if let groupingKey = historyEntry.message.groupingKey {
            groupedMessageFilterTexts[groupingKey, default: []].append(historyEntry.message.text)
        }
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

    policy_call = """        let ayuGramScheduleDelay: Int32 = messages.reduce(11) { currentDelay, message in
            switch message {
            case let .message(_, _, _, mediaReference, _, _, _, _, _, _):
                guard let media = mediaReference?.media else {
                    return currentDelay
                }
                if media is TelegramMediaFile {
                    return max(currentDelay, 26)
                } else if media is TelegramMediaImage {
                    return max(currentDelay, 21)
                }
                return currentDelay
            case .forward:
                return currentDelay
            }
        }
        let effectiveScheduleTime = AyuGramScheduledMessagePolicy.effectiveScheduleTime(
            requestedTime: scheduleTime,
            enabled: AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().automaticallyScheduleMessages,
            isSecretChat: self.chatLocation.peerId?.namespace == Namespaces.Peer.SecretChat,
            isScheduledMessagesView: self.presentationInterfaceState.subject == .scheduledMessages,
            now: Int32(self.context.account.network.globalTime),
            delaySeconds: ayuGramScheduleDelay
        )
"""
    transform_anchor = "    func transformEnqueueMessages(_ messages: [EnqueueMessage], silentPosting: Bool, scheduleTime: Int32? = nil, repeatPeriod: Int32? = nil, postpone: Bool = false) -> [EnqueueMessage] {\n"
    legacy_policy_call = """        let effectiveScheduleTime = AyuGramScheduledMessagePolicy.effectiveScheduleTime(
            requestedTime: scheduleTime,
            enabled: AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().automaticallyScheduleMessages,
            isSecretChat: self.chatLocation.peerId?.namespace == Namespaces.Peer.SecretChat,
            isScheduledMessagesView: self.presentationInterfaceState.subject == .scheduledMessages,
            now: Int32(self.context.account.network.globalTime)
        )
"""
    if policy_call not in source and legacy_policy_call in source:
        if source.count(legacy_policy_call) != 1:
            raise SystemExit("Could not find unique legacy automatic scheduling policy")
        source = source.replace(legacy_policy_call, policy_call, 1)
    elif "let effectiveScheduleTime = AyuGramScheduledMessagePolicy" not in source:
        if source.count(transform_anchor) != 1:
            raise SystemExit("Could not find unique transformEnqueueMessages anchor")
        source = source.replace(transform_anchor, transform_anchor + policy_call, 1)
    elif policy_call not in source:
        raise SystemExit("Could not upgrade automatic scheduling policy")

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

func ayuGramShouldSendTyping(accountPeerId: PeerId) -> Bool {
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
    source = source.replace(
        "private func ayuGramShouldSendTyping(accountPeerId: PeerId) -> Bool {",
        "func ayuGramShouldSendTyping(accountPeerId: PeerId) -> Bool {",
        1,
    )
    return source


def integrate_ghost_typing_stop_draft(source: str) -> str:
    """Apply sendUploadProgress to the stop-draft setTyping RPC as Android does."""
    old_signature = "func _internal_stopIncomingTypingDraft(postbox: Postbox, network: Network, peerId: PeerId, threadId: Int64?) -> Signal<Never, NoError> {"
    new_signature = "func _internal_stopIncomingTypingDraft(postbox: Postbox, network: Network, accountPeerId: PeerId, peerId: PeerId, threadId: Int64?) -> Signal<Never, NoError> {"
    if new_signature not in source:
        if source.count(old_signature) != 1:
            raise SystemExit("Could not find unique typing-draft stop signature")
        source = source.replace(old_signature, new_signature, 1)
    anchor = """        guard let (inputPeer, randomId) = result else {
            return .complete()
        }
"""
    gate = """        guard ayuGramShouldSendTyping(accountPeerId: accountPeerId) else {
            return .complete()
        }
"""
    if gate not in source:
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique typing-draft network request gate")
        source = source.replace(anchor, anchor + gate, 1)
    return source


def integrate_ghost_typing_stop_draft_call(source: str) -> str:
    """Pass the active account to the stop-draft request so its gate is scoped."""
    old = "_internal_stopIncomingTypingDraft(postbox: self.account.postbox, network: self.account.network, peerId: peerId, threadId: threadId)"
    new = "_internal_stopIncomingTypingDraft(postbox: self.account.postbox, network: self.account.network, accountPeerId: self.account.peerId, peerId: peerId, threadId: threadId)"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique stopIncomingTypingDraft call")
        source = source.replace(old, new, 1)
    return source


def integrate_ghost_read_state(source: str, *, core: bool) -> str:
    """Suppress read-state RPCs while settling ordinary local synchronization operations."""
    # Migrate the older legacy overlay form before checking for an already
    # integrated block. A queued validation after a push is not permission to
    # send the read receipt while the account has Ghost Mode enabled.
    if not core:
        source = source.replace("if enabled || validate {", "if enabled {")
        source = source.replace("guard !enabled, !validate,", "guard !enabled,")
    if core:
        legacy_gate = '''        let gatedSignal: Signal<SyncCoreReadStateAnswer, NoError>
        if case .push = request {
            gatedSignal = ayuGramWaitForReadReceipts(accountPeerId: self.accountPeerId)
            |> mapToSignal { _ in signal }
        } else {
            gatedSignal = signal
        }
'''
        new_gate = '''        let gatedSignal: Signal<SyncCoreReadStateAnswer, NoError>
        if case let .push(mark) = request {
            gatedSignal = self.postbox.transaction { transaction -> Bool in
                guard !ayuGramReadReceiptsEnabled(accountPeerId: self.accountPeerId) else {
                    return false
                }
                return true
            }
            |> mapToSignal { suppressed -> Signal<SyncCoreReadStateAnswer, NoError> in
                guard suppressed else {
                    return signal
                }
                if slot.threadId != nil {
                    return .single(.pushed(content: SyncCoreReadStateAnswerBox(.threadPushed(maxId: Int32(clamping: mark)))))
                }
                return self.postbox.transaction { transaction -> (SyncCoreReadStateAnswer, Api.InputPeer?) in
                    if let (namespace, state) = syncCoreLocalReadState(transaction: transaction, peerId: slot.peerId) {
                        let answer = SyncCoreReadStateAnswer.pushed(content: SyncCoreReadStateAnswerBox(.pushed(namespace: namespace, state: state)))
                        if case let .idBased(_, _, _, _, markedUnread) = state, markedUnread,
                           let peer = transaction.getPeer(slot.peerId), let inputPeer = apiInputPeer(peer) {
                            return (answer, inputPeer)
                        }
                        return (answer, nil)
                    }
                    return (.pushed(content: SyncCoreReadStateAnswerBox(.nothing)), nil)
                }
                |> mapToSignal { answer, markedUnreadPeer -> Signal<SyncCoreReadStateAnswer, NoError> in
                    guard let markedUnreadPeer else {
                        return .single(answer)
                    }
                    let markUnread = syncCoreReadStateRequest(self.network.request(Api.functions.messages.markDialogUnread(flags: 1 << 0, parentPeer: nil, peer: .inputDialogPeer(.init(peer: markedUnreadPeer)))))
                    return syncCoreReadStateAnswer(markUnread |> map { _ -> SyncCoreReadStateAnswer in
                        return answer
                    })
                }
            }
        } else {
            gatedSignal = signal
        }
'''
        direct_anchor = "        host.readStateInFlight(token).set(signal.start(next: { [weak host] answer in\n"
        if legacy_gate in source:
            source = source.replace(legacy_gate, new_gate, 1)
        elif "if slot.threadId == nil, case .Push(_, true)? = transaction.getIncomingReadStateSynchronizationOperation(slot.peerId)" in source:
            old_start = source.index("        let gatedSignal: Signal<SyncCoreReadStateAnswer, NoError>")
            old_end = source.index("        host.readStateInFlight(token).set(", old_start)
            old_gate = source[old_start:old_end]
            if old_gate.count("if slot.threadId == nil, case .Push(_, true)? = transaction.getIncomingReadStateSynchronizationOperation(slot.peerId)") != 1:
                raise SystemExit("Could not find unique legacy queued-validation read bypass")
            source = source[:old_start] + new_gate + source[old_end:]
        elif "ayuGramReadReceiptsEnabled(accountPeerId: self.accountPeerId)" in source and "return self.postbox.transaction { transaction -> SyncCoreReadStateAnswer in" in source:
            previous_core = '''                return self.postbox.transaction { transaction -> SyncCoreReadStateAnswer in
                    if let (namespace, state) = syncCoreLocalReadState(transaction: transaction, peerId: slot.peerId) {
                        return .pushed(content: SyncCoreReadStateAnswerBox(.pushed(namespace: namespace, state: state)))
                    }
                    return .pushed(content: SyncCoreReadStateAnswerBox(.nothing))
                }
'''
            replacement_core = new_gate[new_gate.index("                return self.postbox.transaction { transaction -> (SyncCoreReadStateAnswer, Api.InputPeer?) in"):new_gate.index("            }\n        } else {")]
            old_start = source.index(previous_core)
            old_end = old_start + len(previous_core)
            source = source[:old_start] + replacement_core + source[old_end:]
        elif new_gate not in source:
            if source.count(direct_anchor) != 1:
                raise SystemExit("Could not find unique core read-state gate anchor")
            source = source.replace(direct_anchor, new_gate + "        host.readStateInFlight(token).set(gatedSignal.start(next: { [weak host] answer in\n", 1)
        return source
    else:
        anchor = "        if push {\n            signal = signal\n            |> then(pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate))\n        }\n"
        replacement = '''        if push {
            signal = signal
            |> then(postbox.transaction { transaction -> (Bool, Api.InputPeer?) in
                let enabled = ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId)
                guard !enabled,
                      let peerReadStates = transaction.getPeerReadStates(peerId),
                      peerReadStates.contains(where: { entry in
                          let (namespace, state) = entry
                          guard namespace == Namespaces.Message.Cloud,
                                case let .idBased(_, _, _, _, markedUnread) = state else {
                              return false
                          }
                          return markedUnread
                      }),
                      let peer = transaction.getPeer(peerId), let inputPeer = apiInputPeer(peer) else {
                    return (enabled, nil)
                }
                return (enabled, inputPeer)
            }
            |> castError(PeerReadStateValidationError.self)
            |> mapToSignal { enabled, markedUnreadPeer -> Signal<Never, PeerReadStateValidationError> in
                if enabled {
                    return pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate)
                }
                if let markedUnreadPeer {
                    return readStateRequestRetryingTransientErrors(network.request(Api.functions.messages.markDialogUnread(flags: 1 << 0, parentPeer: nil, peer: .inputDialogPeer(.init(peer: markedUnreadPeer)))), describe: { "\\(peerId): markDialogUnread (Ghost Mode)" })
                    |> mapToSignalPromotingError { _ -> Signal<Never, PeerReadStateValidationError> in
                        return confirmSynchronized(postbox: postbox, peerId: peerId)
                        |> ignoreValues
                    }
                }
                return confirmSynchronized(postbox: postbox, peerId: peerId)
                |> ignoreValues
            })
        }
'''
        legacy_wait_gate = '''        if push {
            signal = signal
            |> then(ayuGramWaitForReadReceipts(accountPeerId: stateManager.accountPeerId)
            |> castError(PeerReadStateValidationError.self)
            |> mapToSignal { _ -> Signal<Never, PeerReadStateValidationError> in
                return pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate)
            })
        }
'''
        legacy_prior_gate = '''        if push {
            signal = signal
            |> then(postbox.transaction { _ -> Bool in
                return ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId)
            }
            |> castError(PeerReadStateValidationError.self)
            |> mapToSignal { enabled -> Signal<Never, PeerReadStateValidationError> in
                if enabled {
                    return pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate)
                }
                return confirmSynchronized(postbox: postbox, peerId: peerId)
                |> ignoreValues
            })
        }
'''
    if replacement not in source:
        if not core and "markDialogUnread (Ghost Mode)" in source:
            source = source.replace(
                "peerReadStates.contains(where: { namespace, state in",
                "peerReadStates.contains(where: { entry in\n                          let (namespace, state) = entry",
                1,
            )
            return source
        if not core and "peerReadStates.contains(where: { namespace, state in" in source:
            source = source.replace(
                "peerReadStates.contains(where: { namespace, state in",
                "peerReadStates.contains(where: { entry in\n                          let (namespace, state) = entry",
                1,
            )
        if not core and legacy_wait_gate in source:
            source = source.replace(legacy_wait_gate, replacement, 1)
        elif not core and legacy_prior_gate in source:
            source = source.replace(legacy_prior_gate, replacement, 1)
        else:
            if source.count(anchor) != 1:
                raise SystemExit(f"Could not find unique {'core' if core else 'legacy'} read-state gate anchor")
            source = source.replace(anchor, replacement, 1)
    if core:
        source = source.replace("host.readStateInFlight(token).set(signal.start(next: { [weak host] answer in", "host.readStateInFlight(token).set(gatedSignal.start(next: { [weak host] answer in", 1)
    return source


def integrate_read_receipt_gate(source: str) -> str:
    marker = "private struct AyuGramReadReceiptSettings: Decodable {"
    if marker in source and "private let ayuGramOneShotReadReceiptPermits = Atomic(value: [String: TimeInterval]())" in source and "func ayuGramConsumeOneShotReadReceipt(accountPeerId: PeerId, messageId: MessageId)" in source and "func ayuGramReadReceiptRequest<T>" in source and "func ayuGramWaitForReadReceipts" not in source:
        return source
    anchor = "import SwiftSignalKit\n"
    if source.count(anchor) != 1:
        raise SystemExit("Could not find read-state settings import anchor")
    helper = '''
private struct AyuGramReadReceiptSettings: Decodable {
    let sendReadPackets: Bool?
}

private let ayuGramOneShotReadReceiptPermits = Atomic(value: [String: TimeInterval]())

func ayuGramReadReceiptsEnabled(accountPeerId: PeerId) -> Bool {
    let key = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    guard let data = UserDefaults.standard.data(forKey: key),
          let settings = try? JSONDecoder().decode(AyuGramReadReceiptSettings.self, from: data) else {
        return true
    }
    return settings.sendReadPackets ?? true
}

func ayuGramReadReceiptRequest<T>(accountPeerId: PeerId, request: Signal<T, MTRpcError>, once: SyncCoreOutboxAttempt? = nil, logTag: String, describe: @escaping () -> String) -> Signal<T?, NoError> {
    guard ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) else {
        return .single(nil)
    }
    let retried: Signal<T, MTRpcError>
    if let once {
        retried = requestRetryingTransientErrors(request, once: once, logTag: logTag, describe: describe)
    } else {
        retried = requestRetryingTransientErrors(request, logTag: logTag, describe: describe)
    }
    return retried
    |> map(Optional.init)
    |> `catch` { _ -> Signal<T?, NoError> in
        return .single(nil)
    }
}

private func ayuGramReadReceiptPermitKey(accountPeerId: PeerId, messageId: MessageId) -> String {
    return "\\(accountPeerId.toInt64()):\\(messageId.peerId.toInt64()):\\(messageId.namespace):\\(messageId.id)"
}

func ayuGramAllowOneReadReceipt(accountPeerId: PeerId, messageId: MessageId) {
    guard !ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) else {
        return
    }
    let key = ayuGramReadReceiptPermitKey(accountPeerId: accountPeerId, messageId: messageId)
    let expiry = Date().timeIntervalSince1970 + 5.0
    let _ = ayuGramOneShotReadReceiptPermits.modify { permits in
        var updatedPermits = permits.filter { $0.value >= Date().timeIntervalSince1970 }
        updatedPermits[key] = expiry
        return updatedPermits
    }
}

func ayuGramConsumeOneShotReadReceipt(accountPeerId: PeerId, messageId: MessageId) -> Bool {
    let key = ayuGramReadReceiptPermitKey(accountPeerId: accountPeerId, messageId: messageId)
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
        source = source[:existing_start] + helper.lstrip("\n") + "\n" + source[existing_end:]
    else:
        source = source.replace(anchor, anchor + helper, 1)
    if "import MtProtoKit\n" not in source:
        signal_anchor = "import SwiftSignalKit\n"
        if source.count(signal_anchor) != 1:
            raise SystemExit("Could not find read-state MtProtoKit import point")
        source = source.replace(signal_anchor, signal_anchor + "import MtProtoKit\n", 1)
    return source


def integrate_ttl_read_receipt_api(source: str) -> str:
    marker = "public func allowAyuGramReadReceiptOnce(messageId: MessageId)"
    if marker in source:
        return source
    old_method = '''        public func allowAyuGramReadReceiptOnce() {
            ayuGramAllowOneReadReceipt(accountPeerId: self.account.peerId)
        }

'''
    source = source.replace(old_method, "")
    anchor = "        public func markMessageContentAsConsumedInteractively(messageId: MessageId) -> Signal<Void, NoError> {\n"
    method = '''        public func allowAyuGramReadReceiptOnce(messageId: MessageId) {
            ayuGramAllowOneReadReceipt(accountPeerId: self.account.peerId, messageId: messageId)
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


def integrate_manual_read_until_core(source: str) -> str:
    marker = "func _internal_ayuGramMarkMessageReadOnServer(account: Account, messageId: MessageId)"
    if marker in source:
        return source.replace("        return (inputPeer, apiInputChannel(peer))", """        if messageId.peerId.namespace == Namespaces.Peer.CloudChannel {
            guard let inputChannel = apiInputChannel(peer) else {
                return nil
            }
            return (inputPeer, inputChannel)
        }
        return (inputPeer, nil)""")
    anchor = "func _internal_markMessageContentAsConsumedInteractively("
    helper = '''func _internal_ayuGramMarkMessageReadOnServer(account: Account, messageId: MessageId) -> Signal<Void, NoError> {
    return account.postbox.transaction { transaction -> (Api.InputPeer, Api.InputChannel?)? in
        guard messageId.peerId.namespace == Namespaces.Peer.CloudUser || messageId.peerId.namespace == Namespaces.Peer.CloudGroup || messageId.peerId.namespace == Namespaces.Peer.CloudChannel,
              let message = transaction.getMessage(messageId), message.flags.contains(.Incoming),
              let peer = transaction.getPeer(messageId.peerId),
              let inputPeer = apiInputPeer(peer) else {
            return nil
        }
        if messageId.peerId.namespace == Namespaces.Peer.CloudChannel {
            guard let inputChannel = apiInputChannel(peer) else {
                return nil
            }
            return (inputPeer, inputChannel)
        }
        return (inputPeer, nil)
    }
    |> mapToSignal { input -> Signal<Void, NoError> in
        guard let input else {
            return .complete()
        }
        if let inputChannel = input.1 {
            return account.network.request(Api.functions.channels.readHistory(channel: inputChannel, maxId: messageId.id))
            |> `catch` { _ -> Signal<Api.Bool, NoError> in
                return .single(.boolFalse)
            }
            |> mapToSignal { _ -> Signal<Void, NoError> in
                return .complete()
            }
        } else {
            return account.network.request(Api.functions.messages.readHistory(peer: input.0, maxId: messageId.id))
            |> map(Optional.init)
            |> `catch` { _ -> Signal<Api.messages.AffectedMessages?, NoError> in
                return .single(nil)
            }
            |> mapToSignal { result -> Signal<Void, NoError> in
                if let result, case let .affectedMessages(data) = result {
                    account.stateManager.addUpdateGroups([.updatePts(pts: data.pts, ptsCount: data.ptsCount)])
                }
                return .complete()
            }
        }
    }
}

'''
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique consumed-message anchor for explicit server read action")
    return source.replace(anchor, helper + anchor, 1)


def integrate_manual_read_until_api(source: str) -> str:
    marker = "public func ayuGramMarkMessageReadOnServer(messageId: MessageId)"
    if marker in source:
        return source
    anchor = "        public func markMessageContentAsConsumedInteractively(messageId: MessageId) -> Signal<Void, NoError> {\n"
    method = '''        public func ayuGramMarkMessageReadOnServer(messageId: MessageId) -> Signal<Void, NoError> {
            return _internal_ayuGramMarkMessageReadOnServer(account: self.account, messageId: messageId)
        }

'''
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique engine API anchor for explicit server read action")
    return source.replace(anchor, method + anchor, 1)


def integrate_manual_read_until_context(source: str) -> str:
    marker = "ayuGramMarkMessageReadOnServer(messageId: message.id)"
    if marker in source:
        return source
    anchor = "        if data.messageActions.options.contains(.forward) {\n"
    action = '''        if message.flags.contains(.Incoming),
           (message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel),
           !AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().sendReadPackets {
            let title = Locale.preferredLanguages.first?.hasPrefix("ru") == true ? "Прочитать на сервере до этого сообщения" : "Read on server up to this message"
            actions.append(.action(ContextMenuActionItem(text: title, icon: { theme in
                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Read"), color: theme.contextMenu.primaryColor)
            }, action: { _, f in
                f(.dismissWithoutContent)
                let _ = context.engine.messages.ayuGramMarkMessageReadOnServer(messageId: message.id).startStandalone()
            })))
        }

'''
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique context-menu anchor for explicit server read action")
    return source.replace(anchor, action + anchor, 1)


def integrate_ttl_context_menu_action(source: str) -> str:
    marker = "Start TTL timer now"
    if marker in source:
        return source.replace("allowAyuGramReadReceiptOnce()", "allowAyuGramReadReceiptOnce(messageId: message.id)")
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
                context.engine.messages.allowAyuGramReadReceiptOnce(messageId: message.id)
                let _ = context.engine.messages.markMessageContentAsConsumedInteractively(messageId: message.id).startStandalone()
            })))
        }

'''
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique context menu insertion point for TTL timer action")
    return source.replace(anchor, action + anchor, 1)


def integrate_ttl_secret_read_gate(source: str) -> str:
    marker = "let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) || ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId, messageId: messageId)"
    if marker in source:
        return source
    signature = "func _internal_markMessageContentAsConsumedInteractively(postbox: Postbox, messageId: MessageId) -> Signal<Void, NoError> {"
    replacement = "func _internal_markMessageContentAsConsumedInteractively(postbox: Postbox, messageId: MessageId, accountPeerId: PeerId) -> Signal<Void, NoError> {"
    if replacement not in source:
        if source.count(signature) != 1:
            raise SystemExit("Could not find unique consumed-message function for TTL read gate")
        source = source.replace(signature, replacement, 1)
    old_gate = "    let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) || ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId)\n"
    new_gate = "    let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) || ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId, messageId: messageId)\n"
    if old_gate in source:
        source = source.replace(old_gate, new_gate, 1)
        return source
    function_start = source.index(replacement)
    transaction_start = source.find("    return postbox.transaction { transaction -> Void in\n", function_start)
    message_guard = "        if let message = transaction.getMessage(messageId), message.flags.contains(.Incoming) {"
    if transaction_start < 0 or source.find(message_guard, transaction_start) != transaction_start + len("    return postbox.transaction { transaction -> Void in\n"):
        raise SystemExit("Could not find consumed-message incoming-message transaction")
    source = source[:transaction_start] + "    let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) || ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId, messageId: messageId)\n" + source[transaction_start:]
    source = source.replace("if let globallyUniqueId = message.globallyUniqueId {", "if allowSecretReadReceipt, let globallyUniqueId = message.globallyUniqueId {", 1)
    source = source.replace("if let state = state, let layer = layer, let globallyUniqueId = message.globallyUniqueId {", "if allowSecretReadReceipt, let state = state, let layer = layer, let globallyUniqueId = message.globallyUniqueId {", 1)
    return source


def integrate_ghost_cloud_content_receipts(source: str) -> str:
    """Drop cloud content-read RPC queue entries while Ghost Mode suppresses receipts."""
    anchor = """                        } else {
                            addSynchronizeConsumeMessageContentsOperation(transaction: transaction, messageIds: [message.id])
                        }
"""
    replacement = """                        } else if ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) {
                            addSynchronizeConsumeMessageContentsOperation(transaction: transaction, messageIds: [message.id])
                        }
"""
    if replacement in source:
        return source
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique cloud content-read operation insertion point")
    return source.replace(anchor, replacement, 1)


def integrate_ghost_content_receipt_consumers(source: str, account_expression: str) -> str:
    """Settle queued content/reaction receipts locally while preserving their local cleanup paths."""
    nested_wait = re.compile(
        r"(ayuGramReadReceiptRequest\(accountPeerId: " + re.escape(account_expression) + r", request: )"
        r"ayuGramWaitForReadReceipts\(accountPeerId: stateManager\.accountPeerId\)\s*\|>\s*castError\(MTRpcError\.self\)\s*\|>\s*mapToSignal \{ _ in\s*"
        r"(network\.request\(Api\.functions\.(?:messages|channels)\.readMessageContents[\s\S]*?\))\s*\}\s*(, (?:once: once, )?logTag:)")
    source = nested_wait.sub(r"\1\2\3", source)
    pattern = re.compile(
        r"requestRetryingTransientErrors\(\s*"
        r"(?:ayuGramWaitForReadReceipts\(accountPeerId: stateManager\.accountPeerId\)\s*\|>\s*castError\(MTRpcError\.self\)\s*\|>\s*mapToSignal \{ _ in\s*)?"
        r"(network\.request\(Api\.functions\.(?:messages|channels)\.readMessageContents[\s\S]*?\))\s*"
        r"\},(?: once: once,)? logTag: \"([^\"]+)\", describe: \{ \"([^\"]+)\" \}\)\s*"
        r"(?:\|> map\(Optional\.init\)\s*)?\|> `catch` \{ _ -> Signal<[^\n]+?NoError> in\s*return \.single\((?:nil|\.boolFalse)\)\s*\}"
    )

    def replace(match: re.Match[str]) -> str:
        once = ", once: once" if ", once: once" in match.group(0) else ""
        return (
            f"ayuGramReadReceiptRequest(accountPeerId: {account_expression}, request: {match.group(1)}{once}, "
            f"logTag: \"{match.group(2)}\", describe: {{ \"{match.group(3)}\" }})"
        )

    result, count = pattern.subn(replace, source)
    if count == 0 and "ayuGramReadReceiptRequest(accountPeerId:" not in source:
        raise SystemExit("Could not find readMessageContents consumer chains to gate")
    return result


def integrate_ghost_reaction_poll_receipts(source: str) -> str:
    function = "private func synchronizeReadMessageReactionsOrPollVotes(transaction: Transaction, postbox: Postbox, network: Network, stateManager: AccountStateManager, id: MessageId) -> Signal<Void, NoError> {"
    function_guard = "    guard ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId) else {\n        return .complete()\n    }\n"
    if function_guard not in source:
        if source.count(function) != 1:
            raise SystemExit("Could not find unique read-reaction/poll consumer")
        source = source.replace(function, function + "\n" + function_guard.rstrip("\n"), 1)

    call = "return synchronizeReadMessageReactionsOrPollVotes(transaction: transaction, postbox: postbox, network: network, stateManager: stateManager, id: entry.id)"
    replacement = '''if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId) {
                                return synchronizeReadMessageReactionsOrPollVotes(transaction: transaction, postbox: postbox, network: network, stateManager: stateManager, id: entry.id)
                            }
                            return .complete()'''
    if replacement not in source:
        if source.count(call) != 1:
            raise SystemExit("Could not find unique read-reaction/poll action dispatch")
        source = source.replace(call, replacement, 1)
    return source


def integrate_account_view_ghost_content_receipts(source: str) -> str:
    guard = "        if !ayuGramReadReceiptsEnabled(accountPeerId: account.peerId) {\n            return .complete()\n        }\n"
    anchor = "                            if let peer = transaction.getPeer(peerId), let inputPeer = apiInputPeer(peer) {\n"
    if guard not in source:
        if source.count(anchor) != 1:
            raise SystemExit("Could not find AccountViewTracker live-location receipt gate")
        source = source.replace(anchor, guard + anchor, 1)
    replacements = (
        ('''ayuGramWaitForReadReceipts(accountPeerId: account.peerId)
                |> castError(MTRpcError.self)
                |> mapToSignal { _ in account.network.request(Api.functions.messages.readMessageContents(id: messageIds.map { $0.id })) }''',
         "account.network.request(Api.functions.messages.readMessageContents(id: messageIds.map { $0.id }))"),
        ('''ayuGramWaitForReadReceipts(accountPeerId: account.peerId)
                |> castError(MTRpcError.self)
                |> mapToSignal { _ in account.network.request(Api.functions.channels.readMessageContents(channel: .inputChannel(.init(channelId: channelId, accessHash: accessHash)), id: messageIds.map { $0.id })) }''',
         "account.network.request(Api.functions.channels.readMessageContents(channel: .inputChannel(.init(channelId: channelId, accessHash: accessHash)), id: messageIds.map { $0.id }))"),
    )
    for old, new in replacements:
        if old in source:
            source = source.replace(old, new, 1)
        elif new not in source:
            raise SystemExit("Could not find AccountViewTracker content receipt request")
    return source


def integrate_mark_all_chats_ghost_reads(source: str) -> str:
    # This file may already contain the final receipt guards when patching a
    # checkout that has been used for a previous overlay pass. Treat that form
    # as complete before checking the legacy insertion anchors below.
    if (
        source.count("if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let inputChannel") == 1
        and source.count("if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let inputPeer") == 1
        and "ayuGramWaitForReadReceipts" not in source
    ):
        return source
    # The pinned pristine source has direct RPC calls, while older local
    # overlay checkouts may still have the receipt-queue wrapper. In both
    # forms, the safe change is to gate the two optional peer conversions.
    direct_guards = (
        ("if let inputChannel = transaction.getPeer(peerId).flatMap(apiInputChannel) {",
         "if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let inputChannel = transaction.getPeer(peerId).flatMap(apiInputChannel) {"),
        ("if let inputPeer = transaction.getPeer(peerId).flatMap(apiInputPeer) {",
         "if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let inputPeer = transaction.getPeer(peerId).flatMap(apiInputPeer) {"),
    )
    if all(new in source for _, new in direct_guards):
        return source
    if all(old in source for old, _ in direct_guards):
        for old, new in direct_guards:
            source = source.replace(old, new, 1)
        return source
    replacements = (
        ('''                            if let inputChannel = transaction.getPeer(peerId).flatMap(apiInputChannel) {
                                signals.append(ayuGramWaitForReadReceipts(accountPeerId: stateManager.accountPeerId)
                |> castError(MTRpcError.self)
                |> mapToSignal { _ in network.request(Api.functions.channels.readHistory(channel: inputChannel, maxId: Int32.max - 1)) }
                                |> `catch` { _ -> Signal<Api.Bool, NoError> in
                                    return .single(.boolFalse)
                                }
                                |> mapToSignal { _ -> Signal<Void, NoError> in
                                    return .complete()
                                })
                            }''',
         '''                            if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let inputChannel = transaction.getPeer(peerId).flatMap(apiInputChannel) {
                                signals.append(network.request(Api.functions.channels.readHistory(channel: inputChannel, maxId: Int32.max - 1))
                                |> `catch` { _ -> Signal<Api.Bool, NoError> in
                                    return .single(.boolFalse)
                                }
                                |> mapToSignal { _ -> Signal<Void, NoError> in
                                    return .complete()
                                })
                            }'''),
        ('''                            if let inputPeer = transaction.getPeer(peerId).flatMap(apiInputPeer) {
                                signals.append(ayuGramWaitForReadReceipts(accountPeerId: stateManager.accountPeerId)
                |> castError(MTRpcError.self)
                |> mapToSignal { _ in network.request(Api.functions.messages.readHistory(peer: inputPeer, maxId: Int32.max - 1)) }
                                |> map(Optional.init)
                                |> `catch` { _ -> Signal<Api.messages.AffectedMessages?, NoError> in
                                    return .single(nil)
                                }
                                |> mapToSignal { result -> Signal<Void, NoError> in
                                    if let result = result {
                                        switch result {
                                            case let .affectedMessages(affectedMessagesData):
                                                let (pts, ptsCount) = (affectedMessagesData.pts, affectedMessagesData.ptsCount)
                                                stateManager.addUpdateGroups([.updatePts(pts: pts, ptsCount: ptsCount)])
                                        }
                                    }
                                    return .complete()
                                })
                            }''',
         '''                            if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let inputPeer = transaction.getPeer(peerId).flatMap(apiInputPeer) {
                                signals.append(network.request(Api.functions.messages.readHistory(peer: inputPeer, maxId: Int32.max - 1))
                                |> map(Optional.init)
                                |> `catch` { _ -> Signal<Api.messages.AffectedMessages?, NoError> in
                                    return .single(nil)
                                }
                                |> mapToSignal { result -> Signal<Void, NoError> in
                                    if let result = result {
                                        switch result {
                                            case let .affectedMessages(affectedMessagesData):
                                                let (pts, ptsCount) = (affectedMessagesData.pts, affectedMessagesData.ptsCount)
                                                stateManager.addUpdateGroups([.updatePts(pts: pts, ptsCount: ptsCount)])
                                        }
                                    }
                                    return .complete()
                                })
                            }'''),
    )
    for old, new in replacements:
        if old in source:
            source = source.replace(old, new, 1)
        elif new not in source:
            raise SystemExit("Could not find MarkAllChatsAsRead Ghost Mode insertion")
    return source


def integrate_read_consumer(source: str, account_expression: str, calls: tuple[str, ...]) -> str:
    if "ayuGramReadReceiptRequest(" in source and "readMessageContents" in source:
        return source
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
    wrapper = '''private func pushThreadRead(postbox: Postbox, network: Network, item: PendingThreadReads.Item, accountPeerId: PeerId?) -> Signal<Never, NoError> {
    guard let accountPeerId else {
        return pushThreadReadEnabled(postbox: postbox, network: network, item: item)
    }
    return postbox.transaction { _ -> Bool in
        return ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId)
    }
    |> mapToSignal { enabled -> Signal<Never, NoError> in
        if enabled {
            return pushThreadReadEnabled(postbox: postbox, network: network, item: item)
        }
        return postbox.transaction { transaction -> Void in
            removePendingThreadRead(transaction: transaction, item: item)
        }
        |> ignoreValues
    }
}

'''
    legacy_wrapper = '''private func pushThreadRead(postbox: Postbox, network: Network, item: PendingThreadReads.Item, accountPeerId: PeerId?) -> Signal<Never, NoError> {
    guard let accountPeerId else {
        return pushThreadReadEnabled(postbox: postbox, network: network, item: item)
    }
    return ayuGramWaitForReadReceipts(accountPeerId: accountPeerId)
    |> mapToSignal { _ in
        return pushThreadReadEnabled(postbox: postbox, network: network, item: item)
    }
}

'''
    if enabled not in source:
        if source.count(original) != 1:
            raise SystemExit("Could not find unique legacy pending-thread-read function")
        source = source.replace(original, wrapper + enabled, 1)
    elif legacy_wrapper in source:
        source = source.replace(legacy_wrapper, wrapper, 1)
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

    method_marker = "private func ayuGramSendReadAfterMessageAttempt"
    legacy_method_marker = "private func ayuGramSendReadAfterSuccessfulMessage"
    if method_marker not in source and legacy_method_marker in source:
        source = source.replace("ayuGramSendReadAfterSuccessfulMessage", "ayuGramSendReadAfterMessageAttempt")
    if method_marker not in source:
        anchor = "    private func applySentGroupMessages(postbox: Postbox, stateManager: AccountStateManager, messages: [Message], result: Api.Updates) -> Signal<Void, NoError> {\n"
        method = '''    private func ayuGramSendReadAfterMessageAttempt(postbox: Postbox, stateManager: AccountStateManager, messages: [Message]) -> Signal<Void, NoError> {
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

    successful_call = "ayuGramSendReadAfterMessageAttempt(postbox: postbox, stateManager: stateManager, messages: messages)"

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
        |> then(self.ayuGramSendReadAfterMessageAttempt(postbox: postbox, stateManager: stateManager, messages: messages))
'''
    legacy_successful_call = "ayuGramSendReadAfterMessageAttempt(postbox: postbox, stateManager: stateManager, messages: messages)"
    if replacement not in source:
        if source.count(apply_anchor) != 1:
            if source.count(legacy_successful_call) != 1:
                raise SystemExit("Could not find unique sent-message completion block")
        else:
            source = source.replace(apply_anchor, replacement, 1)

    group_error_anchor = '''                |> `catch` { error -> Signal<Void, NoError> in
                    return deferred {
                        if let strongSelf = self {
                            let errorText: String = error.errorDescription
'''
    group_error_updated = '''                |> `catch` { error -> Signal<Void, NoError> in
                    return deferred {
                        if let strongSelf = self {
                            if !isForward {
                                let _ = strongSelf.ayuGramSendReadAfterMessageAttempt(postbox: postbox, stateManager: stateManager, messages: messages.map { $0.0 }).startStandalone()
                            }
                            let errorText: String = error.errorDescription
'''
    if group_error_updated not in source:
        if source.count(group_error_anchor) != 1:
            raise SystemExit("Could not find unique grouped-message send error callback")
        source = source.replace(group_error_anchor, group_error_updated, 1)

    single_error_anchor = '''                |> `catch` { error -> Signal<Void, NoError> in
                    queue.async {
                        guard let strongSelf = self, let context = strongSelf.messageContexts[messageId] else {
                            return
                        }
                        if error.errorDescription.hasPrefix("FILEREF_INVALID") || error.errorDescription.hasPrefix("FILE_REFERENCE_") {
'''
    single_error_updated = '''                |> `catch` { error -> Signal<Void, NoError> in
                    queue.async {
                        guard let strongSelf = self, let context = strongSelf.messageContexts[messageId] else {
                            return
                        }
                        switch content.content {
                        case .text, .media, .richMessage:
                            let _ = strongSelf.ayuGramSendReadAfterMessageAttempt(postbox: postbox, stateManager: stateManager, messages: [message]).startStandalone()
                        default:
                            break
                        }
                        if error.errorDescription.hasPrefix("FILEREF_INVALID") || error.errorDescription.hasPrefix("FILE_REFERENCE_") {
'''
    if single_error_updated not in source:
        if source.count(single_error_anchor) != 1:
            raise SystemExit("Could not find unique single-message send error callback")
        source = source.replace(single_error_anchor, single_error_updated, 1)
    if source.count(successful_call) != 1:
        raise SystemExit("Could not verify successful send read-history callback")
    return source


def integrate_message_text_history(source: str) -> str:
    """Store bounded prior revisions and deleted messages, including Secret Chat TTL."""
    if "import SettingsModel\n" not in source:
        if "import Postbox\n" in source:
            source = source.replace("import Postbox\n", "import Postbox\nimport SettingsModel\n", 1)
        else:
            source = "import SettingsModel\n" + source
    source = source.replace(
        "(settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil)",
        "(settings?.saveForBots == false && ayuGramDialogIsBot(message))",
    )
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
    let saveMedia: Bool?
    let saveMediaInPrivateChats: Bool?
    let saveMediaInPublicChannels: Bool?
    let saveMediaInPrivateChannels: Bool?
    let saveMediaInPublicGroups: Bool?
    let saveMediaInPrivateGroups: Bool?
}

private func ayuGramDialogIsBot(_ message: Message) -> Bool {
    guard message.id.peerId.namespace == Namespaces.Peer.CloudUser else {
        return false
    }
    return (message.peers[message.id.peerId] as? TelegramUser)?.botInfo != nil
}

private func ayuGramArchiveCachedMedia(mediaBox: MediaBox, accountPeerId: PeerId, message: Message) {
    let configurationKey = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    guard settings?.saveMedia != false else { return }
    let scopeAllowsMedia: Bool
    switch message.id.peerId.namespace {
    case Namespaces.Peer.CloudUser:
        scopeAllowsMedia = settings?.saveMediaInPrivateChats ?? true
    case Namespaces.Peer.SecretChat:
        scopeAllowsMedia = settings?.saveMediaInPrivateChats ?? true
    case Namespaces.Peer.CloudGroup:
        scopeAllowsMedia = settings?.saveMediaInPrivateGroups ?? true
    case Namespaces.Peer.CloudChannel:
        guard let channel = message.peers[message.id.peerId] as? TelegramChannel else { return }
        let isPublic = channel.username != nil || !channel.usernames.isEmpty
        if case .group = channel.info {
            scopeAllowsMedia = isPublic ? (settings?.saveMediaInPublicGroups ?? false) : (settings?.saveMediaInPrivateGroups ?? true)
        } else {
            scopeAllowsMedia = isPublic ? (settings?.saveMediaInPublicChannels ?? false) : (settings?.saveMediaInPrivateChannels ?? true)
        }
    default:
        return
    }
    guard scopeAllowsMedia else { return }
    let mediaArchiveStore = AyuGramLocalFilterStore(accountPeerId: accountPeerId.toInt64())
    let mediaArchiveGeneration = mediaArchiveStore.mediaArchiveWriteGeneration()
    let resources: [(TelegramMediaResource, String)] = message.media.compactMap { media in
        if let file = media as? TelegramMediaFile {
            let fileName = file.attributes.compactMap { attribute -> String? in
                if case let .FileName(fileName) = attribute { return fileName }
                return nil
            }.first ?? ""
            let candidate = (fileName as NSString).pathExtension.lowercased()
            let ext = candidate.range(of: "^[a-z0-9]{1,8}$", options: .regularExpression) == nil ? "bin" : candidate
            return (file.resource, ext)
        } else if let image = media as? TelegramMediaImage {
            guard let representation = image.representations.max(by: { Int64($0.dimensions.width) * Int64($0.dimensions.height) < Int64($1.dimensions.width) * Int64($1.dimensions.height) }) else { return nil }
            return (representation.resource, "jpg")
        } else if let webpage = media as? TelegramMediaWebpage, case let .Loaded(content) = webpage.content {
            if let file = content.file {
                let fileName = file.attributes.compactMap { attribute -> String? in
                    if case let .FileName(fileName) = attribute { return fileName }
                    return nil
                }.first ?? ""
                let candidate = (fileName as NSString).pathExtension.lowercased()
                let ext = candidate.range(of: "^[a-z0-9]{1,8}$", options: .regularExpression) == nil ? "bin" : candidate
                return (file.resource, ext)
            } else if let image = content.image {
                guard let representation = image.representations.max(by: { Int64($0.dimensions.width) * Int64($0.dimensions.height) < Int64($1.dimensions.width) * Int64($1.dimensions.height) }) else { return nil }
                return (representation.resource, "jpg")
            }
        }
        return nil
    }
    guard !resources.isEmpty else { return }
    guard let applicationSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first else { return }
    let base = applicationSupport
        .appendingPathComponent("AyuGramMessageHistory", isDirectory: true)
        .appendingPathComponent(String(accountPeerId.toInt64()), isDirectory: true)
        .appendingPathComponent("media", isDirectory: true)
    let messageKey = Data(message.id.description.utf8).base64EncodedString().replacingOccurrences(of: "/", with: "_").replacingOccurrences(of: "+", with: "-")
    let mediaPathsKey = "ayugram.localMediaHistory.\\(accountPeerId.toInt64()).\\(message.id.description)"
    for (index, item) in resources.prefix(8).enumerated() {
        let (resource, fileExtension) = item
        if let expectedSize = resource.size, expectedSize < 0 || expectedSize > 20 * 1024 * 1024 { continue }
        let resourceKey = Data(resource.id.stringRepresentation.utf8).base64EncodedString().replacingOccurrences(of: "/", with: "_").replacingOccurrences(of: "+", with: "-")
        let destination = base.appendingPathComponent("\\(messageKey.prefix(80))_\\(index)_\\(resourceKey.prefix(80)).\\(fileExtension)")
        if FileManager.default.fileExists(atPath: destination.path) { continue }
        let mediaDataDisposable = MetaDisposable()
        mediaDataDisposable.set(mediaBox.resourceData(resource, option: .complete(waitUntilFetchStatus: false), attemptSynchronously: true).start(next: { resourceData in
            guard resourceData.complete, resourceData.size > 0, resourceData.size <= 20 * 1024 * 1024,
                  let data = mediaBox.readContent(resourceData) else {
                mediaDataDisposable.dispose()
                return
            }
            var didWrite = false
            let generationIsCurrent = mediaArchiveStore.performMediaArchiveWrite(generation: mediaArchiveGeneration) {
                do {
                    try FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
                    try data.write(to: destination, options: .atomic)
                    try FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: destination.path)
                    var resourceValues = URLResourceValues()
                    resourceValues.isExcludedFromBackup = true
                    var protectedDestination = destination
                    try protectedDestination.setResourceValues(resourceValues)
                    var paths = UserDefaults.standard.stringArray(forKey: mediaPathsKey) ?? []
                    if !paths.contains(destination.path) { paths.append(destination.path) }
                    UserDefaults.standard.set(paths, forKey: mediaPathsKey)
                    didWrite = true
                } catch {
                    try? FileManager.default.removeItem(at: destination)
                }
            }
            if !generationIsCurrent || !didWrite {
                mediaDataDisposable.dispose()
                return
            }
            mediaDataDisposable.dispose()
        }))
    }
    // Keep this account's private archive bounded and expire files after the same 30-day window as its text records.
    if let files = try? FileManager.default.contentsOfDirectory(at: base, includingPropertiesForKeys: [.contentModificationDateKey, .fileSizeKey]), !files.isEmpty {
        let now = Date()
        var totalSize: Int64 = 0
        let dated = files.map { url -> (URL, Date, Int64) in
            let values = try? url.resourceValues(forKeys: [.contentModificationDateKey, .fileSizeKey])
            return (url, values?.contentModificationDate ?? .distantPast, Int64(values?.fileSize ?? 0))
        }.sorted { $0.1 < $1.1 }
        for item in dated {
            totalSize += item.2
            if now.timeIntervalSince(item.1) > 30 * 24 * 60 * 60 || totalSize > 100 * 1024 * 1024 {
                try? FileManager.default.removeItem(at: item.0)
                totalSize -= item.2
            }
        }
    }
}

private func ayuGramSavePreviousMessageText(transaction: Transaction, mediaBox: MediaBox, accountPeerId: PeerId, message: Message) {
    guard message.id.namespace == Namespaces.Message.Cloud,
          message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel,
          !message.flags.contains(.CopyProtected),
          message.text.utf16.count <= 16384,
          !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) else {
        return
    }

    let configurationKey = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    if settings?.saveMessagesHistory == false || settings?.saveForBots == false && ayuGramDialogIsBot(message) {
        return
    }
    ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)
    guard !message.text.isEmpty else { return }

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
    let authorTitle: String?
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
    let groupingId: Int64?
}

func ayuGramSaveDeletedMessageText(transaction: Transaction, mediaBox: MediaBox, accountPeerId: PeerId, message: Message) {
    let isCloudMessage = message.id.namespace == Namespaces.Message.Cloud && (message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel)
    let isSecretMessage = message.id.peerId.namespace == Namespaces.Peer.SecretChat && (message.id.namespace == Namespaces.Message.SecretIncoming || message.id.namespace == Namespaces.Message.Local)
    guard isCloudMessage || isSecretMessage,
          message.text.utf16.count <= 16384,
          !message.attributes.contains(where: { $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) else {
        return
    }

    let configurationKey = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    guard settings?.saveDeletedMessages != false,
          !(settings?.saveForBots == false && ayuGramDialogIsBot(message)) else {
        return
    }
    ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)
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
    let authorTitle: String?
    if let author = message.effectiveAuthor as? TelegramUser {
        authorTitle = String(author.nameOrPhone.prefix(256))
    } else if let author = message.effectiveAuthor as? TelegramGroup {
        authorTitle = String(author.title.prefix(256))
    } else if let author = message.effectiveAuthor as? TelegramChannel {
        authorTitle = String(author.title.prefix(256))
    } else {
        authorTitle = nil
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
    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, authorTitle: authorTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities, reactions: reactions, groupingId: message.groupingKey))
    records.sort { $0.savedAt < $1.savedAt }
    if records.count > 100 {
        records.removeFirst(records.count - 100)
    }
    transaction.setNoticeEntry(key: key, value: CodableEntry(records))
}

public func ayuGramArchiveMessageForUserAction(transaction: Transaction, mediaBox: MediaBox, accountPeerId: PeerId, messageId: MessageId) {
    guard let message = transaction.getMessage(messageId) else {
        return
    }
    ayuGramSaveDeletedMessageText(transaction: transaction, mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)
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

    media_helper_start = declarations.index("private func ayuGramArchiveCachedMedia")
    media_helper_end = declarations.index("private func ayuGramSavePreviousMessageText")
    media_helper = declarations[media_helper_start:media_helper_end]
    if "private func ayuGramArchiveCachedMedia" not in source and "private func ayuGramSavePreviousMessageText" in source:
        source = source.replace("private func ayuGramSavePreviousMessageText", media_helper + "private func ayuGramSavePreviousMessageText", 1)
    elif "private func ayuGramArchiveCachedMedia" in source and "private func ayuGramSavePreviousMessageText" in source:
        existing_media_start = source.index("private func ayuGramArchiveCachedMedia")
        existing_media_end = source.index("private func ayuGramSavePreviousMessageText", existing_media_start)
        existing_media_helper = source[existing_media_start:existing_media_end]
        # Regenerate this owned helper when its implementation differs from the
        # current template. Earlier checks only covered the original file/image
        # implementation, so later safety and webpage-preview updates were left
        # stale in existing checkouts after `--force`.
        required_media_helper_markers = (
            "scopeAllowsMedia",
            "mediaPathsKey",
            ".FileName(fileName)",
            "fileExtension",
            "MetaDisposable()",
            "mediaArchiveStore.mediaArchiveWriteGeneration()",
            "mediaArchiveStore.performMediaArchiveWrite(generation: mediaArchiveGeneration)",
            "resourceData.complete, resourceData.size > 0, resourceData.size <= 20 * 1024 * 1024",
            "TelegramMediaWebpage, case let .Loaded(content) = webpage.content",
            "if let expectedSize = resource.size, expectedSize < 0 || expectedSize > 20 * 1024 * 1024",
        )
        if any(marker not in existing_media_helper for marker in required_media_helper_markers):
            source = source[:existing_media_start] + media_helper + source[existing_media_end:]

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
    let saveMedia: Bool?
    let saveMediaInPrivateChats: Bool?
    let saveMediaInPublicChannels: Bool?
    let saveMediaInPrivateChannels: Bool?
    let saveMediaInPublicGroups: Bool?
    let saveMediaInPrivateGroups: Bool?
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
    elif '''private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
    let saveForBots: Bool?
    let saveDeletedMessages: Bool?
    let saveFormatting: Bool?
    let saveReactions: Bool?
}''' in source:
        source = source.replace('''private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
    let saveForBots: Bool?
    let saveDeletedMessages: Bool?
    let saveFormatting: Bool?
    let saveReactions: Bool?
}''', updated_settings, 1)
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
    reactions_deleted_record = '''private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
}'''
    grouped_deleted_record = '''private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
    let groupingId: Int64?
}'''
    author_deleted_record = '''private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let authorTitle: String?
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
}'''
    new_deleted_record = '''private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let authorTitle: String?
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
    let groupingId: Int64?
}'''
    if legacy_deleted_record in source:
        source = source.replace(legacy_deleted_record, new_deleted_record, 1)
    elif old_deleted_record in source:
        source = source.replace(old_deleted_record, new_deleted_record, 1)
    elif reactions_deleted_record in source:
        source = source.replace(reactions_deleted_record, new_deleted_record, 1)
    elif grouped_deleted_record in source:
        source = source.replace(grouped_deleted_record, new_deleted_record, 1)
    elif author_deleted_record in source:
        source = source.replace(author_deleted_record, new_deleted_record, 1)
    elif new_deleted_record not in source:
        raise SystemExit("Could not migrate deleted-message record for reaction history")

    legacy_deleted_append = "    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text))"
    old_deleted_append = "    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities))"
    reaction_history_deleted_append = "    let entities = settings?.saveFormatting == false ? [] : Array(message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }.flatMap { $0 }.prefix(256))\n    let reactions = settings?.saveReactions == false ? nil : message.attributes.compactMap { ($0 as? ReactionsMessageAttribute)?.reactions }.first\n    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities, reactions: reactions))"
    author_capture = "    let authorTitle: String?\n    if let author = message.effectiveAuthor as? TelegramUser {\n        authorTitle = String(author.nameOrPhone.prefix(256))\n    } else if let author = message.effectiveAuthor as? TelegramGroup {\n        authorTitle = String(author.title.prefix(256))\n    } else if let author = message.effectiveAuthor as? TelegramChannel {\n        authorTitle = String(author.title.prefix(256))\n    } else {\n        authorTitle = nil\n    }\n"
    new_deleted_append = "    let entities = settings?.saveFormatting == false ? [] : Array(message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }.flatMap { $0 }.prefix(256))\n    let reactions = settings?.saveReactions == false ? nil : message.attributes.compactMap { ($0 as? ReactionsMessageAttribute)?.reactions }.first\n" + author_capture + "    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, authorTitle: authorTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities, reactions: reactions, groupingId: message.groupingKey))"
    updated_deleted_append = "    let reactions = settings?.saveReactions == false ? nil : message.attributes.compactMap { ($0 as? ReactionsMessageAttribute)?.reactions }.first\n" + old_deleted_append
    grouped_deleted_append = "    let reactions = settings?.saveReactions == false ? nil : message.attributes.compactMap { ($0 as? ReactionsMessageAttribute)?.reactions }.first\n    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities, reactions: reactions, groupingId: message.groupingKey))"
    grouped_deleted_append_with_author = grouped_deleted_append.replace("    records.append(", author_capture + "    records.append(", 1).replace("peerTitle: peerTitle, timestamp:", "peerTitle: peerTitle, authorTitle: authorTitle, timestamp:", 1)
    author_deleted_append = new_deleted_append.replace(", groupingId: message.groupingKey", "")
    author_deleted_call = "records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, authorTitle: authorTitle, timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities, reactions: reactions))"
    author_grouped_call = author_deleted_call.replace("reactions: reactions))", "reactions: reactions, groupingId: message.groupingKey))")
    if legacy_deleted_append in source:
        source = source.replace(legacy_deleted_append, new_deleted_append, 1)
    elif old_deleted_append in source:
        source = source.replace(old_deleted_append, updated_deleted_append, 1)
    elif reaction_history_deleted_append in source:
        source = source.replace(reaction_history_deleted_append, new_deleted_append, 1)
    elif updated_deleted_append in source:
        source = source.replace(updated_deleted_append, grouped_deleted_append_with_author, 1)
    elif grouped_deleted_append in source:
        source = source.replace(grouped_deleted_append, grouped_deleted_append_with_author, 1)
    elif author_deleted_append in source:
        source = source.replace(author_deleted_append, new_deleted_append, 1)
    elif author_deleted_call in source:
        source = source.replace(author_deleted_call, author_grouped_call, 1)
    elif grouped_deleted_append_with_author in source:
        pass
    elif author_grouped_call in source:
        pass
    elif new_deleted_append in source:
        pass
    elif "authorTitle: authorTitle" in source and "groupingId: message.groupingKey" in source:
        pass
    elif new_deleted_append not in source:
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
    if settings?.saveMessagesHistory == false || settings?.saveForBots == false && ayuGramDialogIsBot(message) {
        return
    }
'''
    previous_bot_save_guard = '''    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    if settings?.saveMessagesHistory == false || settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil {
        return
    }
'''
    if previous_bot_save_guard in source:
        source = source.replace(previous_bot_save_guard, updated_save_guard, 1)
    if legacy_save_guard in source:
        source = source.replace(legacy_save_guard, updated_save_guard, 1)
    elif prior_save_guard in source:
        source = source.replace(prior_save_guard, updated_save_guard, 1)
    elif updated_save_guard not in source:
        raise SystemExit("Could not verify message history settings guard")

    previous_deleted_bot_guard = '''    guard settings?.saveDeletedMessages != false,
          !(settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil) else {
        return
    }
'''
    previous_deleted_bot_guard_one_line = "    guard settings?.saveDeletedMessages != false, !(settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil) else { return }"
    updated_deleted_bot_guard = '''    guard settings?.saveDeletedMessages != false,
          !(settings?.saveForBots == false && ayuGramDialogIsBot(message)) else {
        return
    }
'''
    updated_deleted_bot_guard_one_line = "    guard settings?.saveDeletedMessages != false, !(settings?.saveForBots == false && ayuGramDialogIsBot(message)) else { return }"
    legacy_deleted_guard = '''    guard message.id.namespace == Namespaces.Message.Cloud,
          message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel,
          !message.flags.contains(.CopyProtected),
          message.text.utf16.count <= 16384,
          !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) else {
        return
    }
'''
    if previous_deleted_bot_guard in source:
        source = source.replace(previous_deleted_bot_guard, updated_deleted_bot_guard, 1)
    elif previous_deleted_bot_guard_one_line in source:
        source = source.replace(previous_deleted_bot_guard_one_line, "    guard settings?.saveDeletedMessages != false, !(settings?.saveForBots == false && ayuGramDialogIsBot(message)) else { return }", 1)
    elif updated_deleted_bot_guard not in source and updated_deleted_bot_guard_one_line not in source:
        raise SystemExit("Could not verify deleted-message bot dialog guard")
    source = source.replace(legacy_deleted_guard, "", 1)

    bot_helper = '''private func ayuGramDialogIsBot(_ message: Message) -> Bool {
    guard message.id.peerId.namespace == Namespaces.Peer.CloudUser else {
        return false
    }
    return (message.peers[message.id.peerId] as? TelegramUser)?.botInfo != nil
}

'''
    if bot_helper not in source:
        helper_anchor = "private func ayuGramSavePreviousMessageText("
        if source.count(helper_anchor) != 1:
            raise SystemExit("Could not find message history bot-dialog helper insertion point")
        source = source.replace(helper_anchor, bot_helper + helper_anchor, 1)

    user_archive_wrapper = '''public func ayuGramArchiveMessageForUserAction(transaction: Transaction, mediaBox: MediaBox, accountPeerId: PeerId, messageId: MessageId) {
    guard let message = transaction.getMessage(messageId) else {
        return
    }
    ayuGramSaveDeletedMessageText(transaction: transaction, mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)
}

'''
    if user_archive_wrapper not in source:
        wrapper_anchor = "extension ReplayContext {\n"
        if source.count(wrapper_anchor) != 1:
            raise SystemExit("Could not find unique user-archive API insertion point")
        source = source.replace(wrapper_anchor, user_archive_wrapper + wrapper_anchor, 1)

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
        function_text = function_text.replace(record_anchor, record_anchor + "        if let previousMessage {\n            ayuGramSavePreviousMessageText(transaction: transaction, mediaBox: self.mediaBox, accountPeerId: self.accountPeerId, message: previousMessage)\n        }\n", 1)
        source = source[:function_start] + function_text + source[function_end:]

    legacy_edit_snapshot_call = '''        if let previousMessage, previousMessage.text != message.text {
            ayuGramSavePreviousMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: previousMessage)
        }
'''
    updated_edit_snapshot_call = '''        if let previousMessage {
            ayuGramSavePreviousMessageText(transaction: transaction, mediaBox: self.mediaBox, accountPeerId: self.accountPeerId, message: previousMessage)
        }
'''
    current_edit_snapshot_call = '''        if let previousMessage {
            ayuGramSavePreviousMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: previousMessage)
        }
'''
    if legacy_edit_snapshot_call in source:
        source = source.replace(legacy_edit_snapshot_call, updated_edit_snapshot_call, 1)
    elif current_edit_snapshot_call in source:
        source = source.replace(current_edit_snapshot_call, updated_edit_snapshot_call, 1)
    elif updated_edit_snapshot_call not in source and "ayuGramSavePreviousMessageText(transaction: transaction, mediaBox: self.mediaBox" not in source:
        raise SystemExit("Could not verify edit-history capture condition")
    source = source.replace(
        "private func ayuGramSavePreviousMessageText(transaction: Transaction, accountPeerId: PeerId, message: Message)",
        "private func ayuGramSavePreviousMessageText(transaction: Transaction, mediaBox: MediaBox, accountPeerId: PeerId, message: Message)",
    )
    source = source.replace(
        "func ayuGramSaveDeletedMessageText(transaction: Transaction, accountPeerId: PeerId, message: Message)",
        "func ayuGramSaveDeletedMessageText(transaction: Transaction, mediaBox: MediaBox, accountPeerId: PeerId, message: Message)",
    )
    source = source.replace(
        "ayuGramSavePreviousMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: previousMessage)",
        "ayuGramSavePreviousMessageText(transaction: transaction, mediaBox: self.mediaBox, accountPeerId: self.accountPeerId, message: previousMessage)",
    )

    previous_start = source.find("private func ayuGramSavePreviousMessageText(")
    deleted_start = source.find("private struct AyuGramDeletedMessageTextRecord", previous_start)
    if deleted_start < 0:
        deleted_start = source.find("func ayuGramSaveDeletedMessageText(", previous_start)
    deleted_function_start = source.find("func ayuGramSaveDeletedMessageText(", deleted_start)
    user_archive_start = source.find("public func ayuGramArchiveMessageForUserAction(", deleted_function_start)
    if min(previous_start, deleted_start, deleted_function_start, user_archive_start) < 0:
        raise SystemExit(f"Could not locate archive helpers for cached-media migration: {previous_start}, {deleted_start}, {deleted_function_start}, {user_archive_start}")

    previous_helper = source[previous_start:deleted_start]
    if "!message.containsSecretMedia" not in previous_helper:
        previous_helper = previous_helper.replace("          !message.flags.contains(.CopyProtected),\n", "          !message.flags.contains(.CopyProtected),\n          !message.containsSecretMedia,\n", 1)
    previous_helper = previous_helper.replace("          !message.text.isEmpty,\n", "", 1)
    previous_settings_guard = '''    if settings?.saveMessagesHistory == false || settings?.saveForBots == false && ayuGramDialogIsBot(message) {
        return
    }
'''
    if "ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)" not in previous_helper:
        if previous_helper.count(previous_settings_guard) != 1:
            raise SystemExit("Could not find edit-history media archival insertion point")
        previous_helper = previous_helper.replace(previous_settings_guard, previous_settings_guard + "    ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)\n    guard !message.text.isEmpty else { return }\n", 1)
    # Upgrade existing generated edit-history hooks as well as clean upstream.
    # Older overlays stored only text, which silently ignored AyuGram's
    # saveFormatting option and lost entities in both the local viewer and
    # encrypted AyuSync snapshots.
    if "let entities: [MessageTextEntity] = settings?.saveFormatting == false" not in previous_helper:
        legacy_deduplication = """    guard revisions.last?.text != message.text else {
        return
    }
"""
        current_deduplication = """    let entities: [MessageTextEntity] = settings?.saveFormatting == false ? [] : Array(message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }.flatMap { $0 }.prefix(256))
    if let latest = revisions.last,
       latest.text == message.text,
       (settings?.saveFormatting == false || (latest.entities ?? []) == entities) {
        return
    }
"""
        legacy_revision = "    revisions.append(AyuGramMessageTextRevision(timestamp: message.timestamp, savedAt: now, text: message.text))"
        current_revision = "    revisions.append(AyuGramMessageTextRevision(timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities))"
        if legacy_revision in previous_helper:
            if previous_helper.count(legacy_revision) != 1 or previous_helper.count(legacy_deduplication) != 1:
                raise SystemExit("Could not uniquely find legacy edit-history guard and revision append")
            previous_helper = previous_helper.replace(legacy_deduplication, current_deduplication, 1)
            previous_helper = previous_helper.replace(legacy_revision, current_revision, 1)
    source = source[:previous_start] + previous_helper + source[deleted_start:]

    deleted_start = source.find("func ayuGramSaveDeletedMessageText(")
    user_archive_start = source.find("public func ayuGramArchiveMessageForUserAction(", deleted_start)
    deleted_helper = source[deleted_start:user_archive_start]
    old_deleted_guard = '''    guard message.id.namespace == Namespaces.Message.Cloud,
          message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel,
          !message.flags.contains(.CopyProtected),
          message.text.utf16.count <= 16384,
          !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) else {
        return
    }
'''
    new_deleted_guard = '''    let isCloudMessage = message.id.namespace == Namespaces.Message.Cloud && (message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel)
    let isSecretMessage = message.id.peerId.namespace == Namespaces.Peer.SecretChat && (message.id.namespace == Namespaces.Message.SecretIncoming || message.id.namespace == Namespaces.Message.Local)
    guard isCloudMessage || isSecretMessage,
          message.text.utf16.count <= 16384,
          !message.attributes.contains(where: { $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) else {
        return
    }
'''
    current_cloud_deleted_guard = '''    guard message.id.namespace == Namespaces.Message.Cloud,
          message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel,
          !message.flags.contains(.CopyProtected),
          message.text.utf16.count <= 16384,
          !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) else {
        return
    }
'''
    if old_deleted_guard in deleted_helper:
        deleted_helper = deleted_helper.replace(old_deleted_guard, new_deleted_guard, 1)
    elif current_cloud_deleted_guard in deleted_helper:
        deleted_helper = deleted_helper.replace(current_cloud_deleted_guard, new_deleted_guard, 1)
    elif "Namespaces.Message.SecretIncoming" not in deleted_helper and "guard message.id.namespace == Namespaces.Message.Cloud" in deleted_helper:
        deleted_helper, replacement_count = re.subn(r"    guard message\.id\.namespace == Namespaces\.Message\.Cloud,.*?        return\n    }\n", new_deleted_guard, deleted_helper, count=1, flags=re.DOTALL)
        if replacement_count != 1:
            raise SystemExit("Could not locate legacy deleted-message eligibility guard")
    elif "Namespaces.Message.SecretIncoming" not in deleted_helper:
        signature = "func ayuGramSaveDeletedMessageText(transaction: Transaction, mediaBox: MediaBox, accountPeerId: PeerId, message: Message) {\n"
        if deleted_helper.count(signature) != 1:
            raise SystemExit("Could not find legacy deleted-message helper signature")
        deleted_helper = deleted_helper.replace(signature, signature + new_deleted_guard, 1)
    deleted_settings_guard = '''    guard settings?.saveDeletedMessages != false,
          !(settings?.saveForBots == false && ayuGramDialogIsBot(message)) else {
        return
    }
'''
    deleted_settings_guard_one_line = "    guard settings?.saveDeletedMessages != false, !(settings?.saveForBots == false && ayuGramDialogIsBot(message)) else { return }"
    if "ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)" not in deleted_helper:
        if deleted_helper.count(deleted_settings_guard) == 1:
            deleted_helper = deleted_helper.replace(deleted_settings_guard, deleted_settings_guard + "    ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)\n", 1)
        elif deleted_helper.count(deleted_settings_guard_one_line) == 1:
            deleted_helper = deleted_helper.replace(deleted_settings_guard_one_line, deleted_settings_guard_one_line + "\n    ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)", 1)
        else:
            raise SystemExit("Could not find deleted-history media archival insertion point")
    deleted_helper = deleted_helper.replace("    guard !message.text.isEmpty else { return }\n", "")
    source = source[:deleted_start] + deleted_helper + source[user_archive_start:]

    delete_anchor = "    func applyDeleteMessages(_ ids: [MessageId]) {\n"
    delete_start = source.find(delete_anchor)
    if delete_start < 0 or source.find(delete_anchor, delete_start + len(delete_anchor)) >= 0:
        raise SystemExit("Could not find unique applyDeleteMessages history call site")
    delete_end = source.find("\n    func ", delete_start + len(delete_anchor))
    if delete_end < 0:
        delete_end = len(source)
    delete_body = source[delete_start:delete_end]
    if "ayuGramSaveDeletedMessageText(transaction: transaction" not in delete_body:
        delete_call = '''        for id in ids {
            if let deletedMessage = transaction.getMessage(id) {
                ayuGramSaveDeletedMessageText(transaction: transaction, mediaBox: self.mediaBox, accountPeerId: self.accountPeerId, message: deletedMessage)
            }
        }
'''
        source = source.replace(delete_anchor, delete_anchor + delete_call, 1)

    global_delete_anchor = "        let attributed = transaction.messageIdsForGlobalIds(ids).count\n"
    global_delete_call = '''        for id in transaction.messageIdsForGlobalIds(ids) {
            if let deletedMessage = transaction.getMessage(id) {
                ayuGramSaveDeletedMessageText(transaction: transaction, mediaBox: self.mediaBox, accountPeerId: self.accountPeerId, message: deletedMessage)
            }
        }
'''
    if "for id in transaction.messageIdsForGlobalIds(ids)" not in source:
        if source.count(global_delete_anchor) != 1:
            raise SystemExit("Could not find unique global delete history call site")
        source = source.replace(global_delete_anchor, global_delete_anchor + global_delete_call, 1)
    source = source.replace(
        "ayuGramSaveDeletedMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: deletedMessage)",
        "ayuGramSaveDeletedMessageText(transaction: transaction, mediaBox: self.mediaBox, accountPeerId: self.accountPeerId, message: deletedMessage)",
    )
    return source


def integrate_secret_ttl_deleted_message_capture(source: str, kind: str) -> str:
    """Capture eligible messages immediately before Telegram Core deletes them."""
    if kind == "secret":
        old_signature = "func processSecretChatIncomingDecryptedOperations(encryptionProvider: EncryptionProvider, mediaBox: MediaBox, transaction: Transaction, peerId: PeerId) -> SecretChatOperationProcessResult {"
        new_signature = "func processSecretChatIncomingDecryptedOperations(encryptionProvider: EncryptionProvider, mediaBox: MediaBox, transaction: Transaction, accountPeerId: PeerId, peerId: PeerId) -> SecretChatOperationProcessResult {"
        if old_signature in source:
            source = source.replace(old_signature, new_signature, 1)
        elif new_signature not in source:
            raise SystemExit("Could not find secret-chat deletion processor signature")
        old_delete = "                                        _internal_deleteMessages(transaction: transaction, mediaBox: mediaBox, ids: filteredMessageIds)"
        new_delete = '''                                        for messageId in filteredMessageIds {
                                            if let deletedMessage = transaction.getMessage(messageId) {
                                                ayuGramSaveDeletedMessageText(transaction: transaction, mediaBox: mediaBox, accountPeerId: accountPeerId, message: deletedMessage)
                                            }
                                        }
                                        _internal_deleteMessages(transaction: transaction, mediaBox: mediaBox, ids: filteredMessageIds)'''
        if old_delete in source and new_delete not in source:
            source = source.replace(old_delete, new_delete, 1)
        elif new_delete not in source:
            raise SystemExit("Could not instrument secret-chat deletion before removal")
    elif kind == "autoremove":
        old_signature = "func managedAutoremoveMessageOperations(network: Network, postbox: Postbox, isRemove: Bool) -> Signal<Void, NoError> {"
        new_signature = "func managedAutoremoveMessageOperations(network: Network, postbox: Postbox, accountPeerId: PeerId, isRemove: Bool) -> Signal<Void, NoError> {"
        if old_signature in source:
            source = source.replace(old_signature, new_signature, 1)
        elif new_signature not in source:
            raise SystemExit("Could not find autoremove processor signature")
        old_delete = '''                        if message.id.peerId.namespace == Namespaces.Peer.SecretChat || isRemove {
                            _internal_deleteMessages(transaction: transaction, mediaBox: postbox.mediaBox, ids: [entry.messageId])'''
        new_delete = '''                        if message.id.peerId.namespace == Namespaces.Peer.SecretChat || isRemove {
                            ayuGramSaveDeletedMessageText(transaction: transaction, mediaBox: postbox.mediaBox, accountPeerId: accountPeerId, message: message)
                            _internal_deleteMessages(transaction: transaction, mediaBox: postbox.mediaBox, ids: [entry.messageId])'''
        if old_delete in source and new_delete not in source:
            source = source.replace(old_delete, new_delete, 1)
        elif new_delete not in source:
            raise SystemExit("Could not instrument autoremove before removal")
    elif kind == "interactive":
        old_call = "        deleteMessagesInteractively(transaction: transaction, stateManager: account.stateManager, postbox: account.postbox, messageIds: messageIds, type: type, removeIfPossiblyDelivered: true)"
        new_call = '''        for messageId in messageIds {
            if let deletedMessage = transaction.getMessage(messageId) {
                ayuGramSaveDeletedMessageText(transaction: transaction, mediaBox: account.postbox.mediaBox, accountPeerId: account.peerId, message: deletedMessage)
            }
        }
        deleteMessagesInteractively(transaction: transaction, stateManager: account.stateManager, postbox: account.postbox, messageIds: messageIds, type: type, removeIfPossiblyDelivered: true)'''
        if old_call in source and new_call not in source:
            source = source.replace(old_call, new_call, 1)
        elif new_call not in source:
            raise SystemExit("Could not instrument interactive deletion before removal")
    elif kind == "finalize":
        old_call = "processSecretChatIncomingDecryptedOperations(encryptionProvider: encryptionProvider, mediaBox: mediaBox, transaction: transaction, peerId: peerId)"
        new_call = "processSecretChatIncomingDecryptedOperations(encryptionProvider: encryptionProvider, mediaBox: mediaBox, transaction: transaction, accountPeerId: self.accountPeerId, peerId: peerId)"
        if old_call in source:
            source = source.replace(old_call, new_call, 1)
        elif new_call not in source:
            raise SystemExit("Could not pass account id to secret-chat deletion processor")
    elif kind == "account":
        old_call = "managedAutoremoveMessageOperations(network: self.network, postbox: self.postbox, isRemove:"
        new_call = "managedAutoremoveMessageOperations(network: self.network, postbox: self.postbox, accountPeerId: self.peerId, isRemove:"
        if old_call in source:
            source = source.replace(old_call, new_call)
        elif source.count(new_call) != 2:
            raise SystemExit("Could not pass account id to autoremove operations")
    else:
        raise ValueError(f"Unknown deleted-message capture integration {kind}")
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
                                let detail = AyuGramArchivedMessageTextController(context: context, title: ayuGramFilterString("Saved message text", "Сохранённый текст сообщения"), text: revision.text, entities: revision.entities ?? [])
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
    updated_detail = '''                                let attachments = ayuGramArchivedMessageAttachmentPaths(accountPeerId: context.account.peerId.toInt64(), messageId: message.id.description)
                                let detail = AyuGramArchivedMessageTextController(context: context, title: ayuGramFilterString("Saved message text", "Сохранённый текст сообщения"), text: revision.text, entities: revision.entities ?? [], attachmentPaths: attachments)
                                let viewer = UINavigationController(rootViewController: detail)
                                viewer.modalPresentationStyle = .pageSheet
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                                    navigationController.topViewController?.present(viewer, animated: true)
                                }
'''
    prior_controller_detail = '''                                let detail = AyuGramArchivedMessageTextController(title: ayuGramFilterString("Saved message text", "Сохранённый текст сообщения"), text: revision.text, entities: revision.entities ?? [])
                                let viewer = UINavigationController(rootViewController: detail)
                                viewer.modalPresentationStyle = .pageSheet
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                                    navigationController.topViewController?.present(viewer, animated: true)
                                }
'''
    current_controller_detail = '''                                let attachments = ayuGramArchivedMessageAttachmentPaths(accountPeerId: context.account.peerId.toInt64(), messageId: message.id.description)
                                let detail = AyuGramArchivedMessageTextController(context: context, title: "Saved message text", text: revision.text, entities: revision.entities ?? [], attachmentPaths: attachments)
                                let viewer = UINavigationController(rootViewController: detail)
                                viewer.modalPresentationStyle = .pageSheet
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                                    navigationController.topViewController?.present(viewer, animated: true)
                                }
'''
    source = source.replace("AyuGramArchivedMessageTextController(title:", "AyuGramArchivedMessageTextController(context: context, title:")
    if legacy_detail in source:
        source = source.replace(legacy_detail, updated_detail, 1)
    elif actual_legacy_detail in source:
        source = source.replace(actual_legacy_detail, updated_detail, 1)
    elif prior_controller_detail in source:
        source = source.replace(prior_controller_detail, updated_detail, 1)
    elif current_controller_detail in source:
        source = source.replace(current_controller_detail, updated_detail, 1)
    elif updated_detail not in source and "AyuGramArchivedMessageTextController(context: context, title:" not in source:
        raise SystemExit("Could not verify rich message history viewer")
    return source


def integrate_manual_message_archive_action(source: str) -> str:
    """Expose the local archive as an explicit action before ordinary message deletion."""
    settings_import = "import SettingsModel\n"
    if settings_import not in source:
        anchor = "import TelegramUIPreferences\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique context-menu SettingsModel import point")
        source = source.replace(anchor, anchor + settings_import, 1)
    localization_helper = '''private func ayuGramMessageActionLocalizedString(_ translations: [String: String]) -> String {
    let language = Locale.preferredLanguages.first?.split(separator: "-").first.map(String.init) ?? "en"
    return translations[language] ?? translations["en"] ?? ""
}

'''
    if localization_helper not in source:
        anchor = "import Foundation\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique message context-menu localization insertion point")
        source = source.replace(anchor, anchor + "\n" + localization_helper, 1)
    old_archive_title = '            let archiveActionTitle = Locale.preferredLanguages.first?.hasPrefix("ru") == true ? "Сохранить в архив AyuGram" : "Save in AyuGram history"\n'
    new_archive_title = '            let archiveActionTitle = ayuGramMessageActionLocalizedString(["en": "Save in AyuGram history", "ru": "Сохранить в архив AyuGram", "be": "Захаваць у архіў AyuGram", "es": "Guardar en el archivo AyuGram", "pt": "Guardar no arquivo AyuGram", "uk": "Зберегти в архів AyuGram"])\n'
    if old_archive_title in source:
        source = source.replace(old_archive_title, new_archive_title, 1)
    old_save_delete_title = '            let saveAndDeleteActionTitle = Locale.preferredLanguages.first?.hasPrefix("ru") == true ? "Удалить и сохранить в архиве" : "Delete and keep in AyuGram history"\n'
    new_save_delete_title = '            let saveAndDeleteActionTitle = ayuGramMessageActionLocalizedString(["en": "Delete and keep in AyuGram history", "ru": "Удалить и сохранить в архиве", "be": "Выдаліць і захаваць у архіве", "es": "Eliminar y guardar en el archivo", "pt": "Excluir e salvar no arquivo", "uk": "Видалити та зберегти в архіві"])\n'
    if old_save_delete_title in source:
        source = source.replace(old_save_delete_title, new_save_delete_title, 1)
    anchor = "        if !isReplyThreadHead, (!data.messageActions.options.intersection([.deleteLocally, .deleteGlobally]).isEmpty || clearCacheAsDelete) {\n"
    if "archiveActionTitle" in source and "archiveMessageIds" in source:
        if "saveAndDeleteActionTitle" not in source:
            delete_anchor = "        if !isReplyThreadHead, (!data.messageActions.options.intersection([.deleteLocally, .deleteGlobally]).isEmpty || clearCacheAsDelete) {\n"
            if source.count(delete_anchor) != 1:
                raise SystemExit("Could not find unique delete-menu AyuGram save-and-delete insertion point")
            save_and_delete_action = (
                "        if AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().saveDeletedMessages,\n"
                "           message.id.namespace == Namespaces.Message.Cloud,\n"
                "           !isCopyProtected,\n"
                "           !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) {\n"
                '            let saveAndDeleteActionTitle = ayuGramMessageActionLocalizedString(["en": "Delete and keep in AyuGram history", "ru": "Удалить и сохранить в архиве", "be": "Выдаліць і захаваць у архіве", "es": "Eliminar y guardar en el archivo", "pt": "Excluir e salvar no arquivo", "uk": "Видалити та зберегти в архіві"])\n'
                "            actions.append(.action(ContextMenuActionItem(text: saveAndDeleteActionTitle, textColor: .destructive, icon: { theme in\n"
                "                return generateTintedImage(image: UIImage(bundleImageName: \"Chat/Context Menu/Delete\"), color: theme.actionSheet.destructiveActionTextColor)\n"
                "            }, action: { controller, f in\n"
                "                let archiveMessageIds = (selectAll ? messages : [message]).map(\\.id)\n"
                "                let _ = context.account.postbox.transaction { transaction in\n"
                "                    for messageId in archiveMessageIds {\n"
                "                        ayuGramArchiveMessageForUserAction(transaction: transaction, mediaBox: context.account.postbox.mediaBox, accountPeerId: context.account.peerId, messageId: messageId)\n"
                "                    }\n"
                "                }.start(next: { _ in\n"
                "                    interfaceInteraction.deleteMessages(selectAll ? messages : [message], controller, f)\n"
                "                })\n"
                "            })))\n"
                "        }\n\n"
            )
            source = source.replace(delete_anchor, save_and_delete_action + delete_anchor, 1)
        old_gate = "        if message.id.namespace == Namespaces.Message.Cloud,\n"
        new_gate = "        if AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().saveDeletedMessages,\n           message.id.namespace == Namespaces.Message.Cloud,\n"
        if new_gate not in source:
            action_index = source.index("archiveActionTitle")
            gate_index = source.rfind(old_gate, 0, action_index)
            if gate_index < 0:
                raise SystemExit("Could not find unique manual archive preference gate")
            source = source[:gate_index] + new_gate + source[gate_index + len(old_gate):]
        return source
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique delete-menu AyuGram archive action insertion point")
    if "Save in AyuGram history" in source:
        anchor_index = source.index(anchor)
        legacy_start = source.rfind("        if message.id.namespace == Namespaces.Message.Cloud,", 0, anchor_index)
        if legacy_start < 0:
            raise SystemExit("Could not migrate prior AyuGram archive menu action")
        source = source[:legacy_start] + source[anchor_index:]
    action = (
        "        if AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().saveDeletedMessages,\n"
        "           message.id.namespace == Namespaces.Message.Cloud,\n"
        "           message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel,\n"
        "           !isCopyProtected,\n"
        "           !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) {\n"
        '            let archiveActionTitle = ayuGramMessageActionLocalizedString(["en": "Save in AyuGram history", "ru": "Сохранить в архив AyuGram", "be": "Захаваць у архіў AyuGram", "es": "Guardar en el archivo AyuGram", "pt": "Guardar no arquivo AyuGram", "uk": "Зберегти в архів AyuGram"])\n'
        "            actions.append(.action(ContextMenuActionItem(text: archiveActionTitle, icon: { theme in\n"
        "                return generateTintedImage(image: UIImage(bundleImageName: \"Chat/Context Menu/Save\"), color: theme.actionSheet.primaryTextColor)\n"
        "            }, action: { _, f in\n"
        "                let archiveMessageIds = (selectAll ? messages : [message]).map(\\.id)\n"
        "                let _ = context.account.postbox.transaction { transaction in\n"
        "                    for messageId in archiveMessageIds {\n"
        "                        ayuGramArchiveMessageForUserAction(transaction: transaction, mediaBox: context.account.postbox.mediaBox, accountPeerId: context.account.peerId, messageId: messageId)\n"
        "                    }\n"
        "                }.startStandalone()\n"
        "                f(.dismissWithoutContent)\n"
        "            })))\n"
        "        }\n\n"
    )
    delete_anchor = "        if !isReplyThreadHead, (!data.messageActions.options.intersection([.deleteLocally, .deleteGlobally]).isEmpty || clearCacheAsDelete) {\n"
    save_and_delete_action = (
        "        if AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().saveDeletedMessages,\n"
        "           message.id.namespace == Namespaces.Message.Cloud,\n"
        "           !isCopyProtected,\n"
        "           !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute }) {\n"
        '            let saveAndDeleteActionTitle = ayuGramMessageActionLocalizedString(["en": "Delete and keep in AyuGram history", "ru": "Удалить и сохранить в архиве", "be": "Выдаліць і захаваць у архіве", "es": "Eliminar y guardar en el archivo", "pt": "Excluir e salvar no arquivo", "uk": "Видалити та зберегти в архіві"])\n'
        "            actions.append(.action(ContextMenuActionItem(text: saveAndDeleteActionTitle, textColor: .destructive, icon: { theme in\n"
        "                return generateTintedImage(image: UIImage(bundleImageName: \"Chat/Context Menu/Delete\"), color: theme.actionSheet.destructiveActionTextColor)\n"
        "            }, action: { controller, f in\n"
        "                let archiveMessageIds = (selectAll ? messages : [message]).map(\\.id)\n"
        "                let _ = context.account.postbox.transaction { transaction in\n"
        "                    for messageId in archiveMessageIds {\n"
        "                        ayuGramArchiveMessageForUserAction(transaction: transaction, mediaBox: context.account.postbox.mediaBox, accountPeerId: context.account.peerId, messageId: messageId)\n"
        "                    }\n"
        "                }.start(next: { _ in\n"
        "                    interfaceInteraction.deleteMessages(selectAll ? messages : [message], controller, f)\n"
        "                })\n"
        "            })))\n"
        "        }\n\n"
    )
    if source.count(delete_anchor) != 1:
        raise SystemExit("Could not find unique delete-menu AyuGram save-and-delete insertion point")
    action += save_and_delete_action
    return source.replace(anchor, action + anchor, 1)



def integrate_delete_confirmation_archive_checkbox(source: str) -> str:
    """Offer opt-in local archiving in Telegram's native delete confirmation."""
    if "import SettingsModel\n" not in source:
        anchor = "import AlertCheckComponent\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique delete-confirmation SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)

    marker = "            var displayUnsendPersonalMessagesCheck = false\n"
    archiveable_message_predicate = """                ((message.id.peerId.namespace == Namespaces.Peer.SecretChat && (message.id.namespace == Namespaces.Message.SecretIncoming || message.id.namespace == Namespaces.Message.Local)) ||
                 (message.id.namespace == Namespaces.Message.Cloud && (message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel))) &&
                !message.attributes.contains(where: { $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute })"""
    injected = "\n".join([
        "            var displayUnsendPersonalMessagesCheck = false",
        "            let ayuGramArchiveCheckState = AlertCheckComponent.ExternalState()",
        "            let ayuGramArchiveCandidateIds = Set(messages.values.compactMap { $0 }.filter { message in",
        archiveable_message_predicate,
        "            }.map(\\.id))",
        "            let ayuGramArchiveCheckEnabled = AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().saveDeletedMessages && !messageIds.isEmpty && ayuGramArchiveCandidateIds == messageIds",
        "            let deleteWithOptionalAyuGramArchive: (Bool, Bool) -> Void = { [weak self] deleteGlobally, archiveLocally in",
        "                guard let self else { return }",
        "                let finishDelete = {",
        "                    self.updateChatPresentationInterfaceState(animated: true, interactive: true, { $0.updatedInterfaceState { $0.withoutSelectionState() } })",
        "                    self.beginDeleteMessagesWithUndo(messageIds: messageIds, type: deleteGlobally ? .forEveryone : .forLocalPeer)",
        "                }",
        "                if archiveLocally && ayuGramArchiveCheckEnabled {",
        "                    let _ = self.context.account.postbox.transaction { transaction in",
        "                        for messageId in ayuGramArchiveCandidateIds {",
        "                            ayuGramArchiveMessageForUserAction(transaction: transaction, mediaBox: self.context.account.postbox.mediaBox, accountPeerId: self.context.account.peerId, messageId: messageId)",
        "                        }",
        "                    }.start(next: { _ in finishDelete() })",
        "                } else { finishDelete() }",
        "            }",
        ""
    ])
    if "ayuGramArchiveCheckEnabled" not in source:
        if source.count(marker) != 1:
            raise SystemExit("Could not find unique delete-confirmation archive checkbox insertion point")
        source = source.replace(marker, injected, 1)
    legacy_candidate_predicate = """                message.id.namespace == Namespaces.Message.Cloud &&
                (message.id.peerId.namespace == Namespaces.Peer.CloudUser || message.id.peerId.namespace == Namespaces.Peer.CloudGroup || message.id.peerId.namespace == Namespaces.Peer.CloudChannel) &&
                !self.chatPresentationInterfaceState.copyProtectionEnabled && !message.isCopyProtected() &&
                !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute || $0 is EphemeralMessageAttribute || $0 is EphemeralReplacementMessageAttribute })"""
    if legacy_candidate_predicate in source:
        source = source.replace(legacy_candidate_predicate, archiveable_message_predicate, 1)

    global_start = source.find("                alertActions.append(AlertScreen.Action(title: globalTitle")
    local_start = source.find("                alertActions.append(AlertScreen.Action(title: localOptionText")
    if global_start < 0 or local_start < 0:
        raise SystemExit("Could not find delete confirmation alert actions")
    global_end = source.find("\n                }))", global_start)
    local_end = source.find("\n                }))", local_start)
    if global_end < 0 or local_end < 0:
        raise SystemExit("Could not find end of delete confirmation alert actions")
    global_block = source[global_start:global_end]
    local_block = source[local_start:local_end]
    global_call = "strongSelf.beginDeleteMessagesWithUndo(messageIds: messageIds, type: .forEveryone)"
    local_call = "strongSelf.beginDeleteMessagesWithUndo(messageIds: messageIds, type: unsendPersonalMessagesState.value ? .forEveryone : .forLocalPeer)"
    if global_call in global_block:
        source = source[:global_start] + global_block.replace(global_call, "deleteWithOptionalAyuGramArchive(true, ayuGramArchiveCheckState.value)", 1) + source[global_end:]
    if local_call in local_block:
        # Recompute after the first replacement shifted source indices.
        local_start = source.find("                alertActions.append(AlertScreen.Action(title: localOptionText")
        local_end = source.find("\n                }))", local_start)
        local_block = source[local_start:local_end]
        source = source[:local_start] + local_block.replace(local_call, "deleteWithOptionalAyuGramArchive(unsendPersonalMessagesState.value, ayuGramArchiveCheckState.value)", 1) + source[local_end:]

    checkbox_anchor = """                if displayUnsendPersonalMessagesCheck {
                    alertContent.append(AnyComponentWithIdentity(
"""
    checkbox = """                if ayuGramArchiveCheckEnabled {
                    let archiveTitle: String
                    switch Locale.preferredLanguages.first?.split(separator: "-").first.map(String.init) {
                    case "ru": archiveTitle = "Сохранить удаляемые сообщения в истории AyuGram"
                    case "be": archiveTitle = "Захоўваць выдаленыя паведамленні ў гісторыі AyuGram"
                    case "es": archiveTitle = "Guardar mensajes eliminados en el historial de AyuGram"
                    case "pt": archiveTitle = "Salvar mensagens excluídas no histórico do AyuGram"
                    case "uk": archiveTitle = "Зберігати видалені повідомлення в історії AyuGram"
                    default: archiveTitle = "Save deleted messages in AyuGram history"
                    }
                    alertContent.append(AnyComponentWithIdentity(
                        id: "ayuGramArchiveMessages",
                        component: AnyComponent(
                            AlertCheckComponent(title: archiveTitle, initialValue: false, externalState: ayuGramArchiveCheckState)
                        )
                    ))
                }
"""
    if 'id: "ayuGramArchiveMessages"' not in source:
        if source.count(checkbox_anchor) != 1:
            raise SystemExit("Could not find unique delete-confirmation checkbox render point")
        source = source.replace(checkbox_anchor, checkbox + checkbox_anchor, 1)
    return source

def integrate_peer_info_settings_dependencies(source: str) -> str:
    """Keep direct Bazel dependencies aligned with AyuGram settings imports."""
    dependencies = (
        ('        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n', '        "//submodules/SettingsUI",\n'),
        ('        "//submodules/TelegramUI/Components/PeerSelectionController",\n', '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'),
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
    else:
        if source.count(legacy) != 1:
            raise SystemExit("Could not find unique AccountContext user-limit subscription")
        source = source.replace(legacy, updated, 1)
    helper_start = source.find("public func ayuGramLocalPremiumSignal(accountPeerId: Int64) -> Signal<Bool, NoError> {")
    if helper_start >= 0:
        helper_end = source.find("\n}\n", helper_start)
        if helper_end < 0:
            raise SystemExit("Could not remove the old AccountContext local Premium signal helper")
        source = source[:helper_start] + source[helper_end + 3:]
    return integrate_local_premium_audio_trial(source)


def integrate_local_premium_signal_module(source: str, build: str) -> tuple[str, str]:
    """Place the shared local Premium signal in AccountContext, visible to dependent UI targets."""
    helper = '''import Foundation
import SwiftSignalKit
import SettingsModel

public func ayuGramLocalPremiumSignal(accountPeerId: Int64) -> Signal<Bool, NoError> {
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

public func ayuGramIsLocalPremium(accountPeerId: Int64) -> Bool {
    return AyuGramLocalFilterStore(accountPeerId: accountPeerId).load().localPremium
}
'''
    prior_helper = helper.split("\npublic func ayuGramIsLocalPremium", 1)[0] + "\n"
    if source and source != helper and source.rstrip() != prior_helper.rstrip():
        raise SystemExit("Unexpected contents in AccountContext AyuGram local Premium helper file")
    source = helper
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/SSignalKit/SwiftSignalKit:SwiftSignalKit",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find AccountContext SettingsModel dependency insertion point")
        build = build.replace(anchor, dependency + anchor, 1)
    return source, build


def integrate_local_premium_send_effects(source: str) -> str:
    """Use account-local Premium for the presentation-only message-effects menu gate."""
    import_anchor = "import ChatTextInputPanelNode\n"
    settings_import = "import SettingsModel\n"
    if settings_import not in source:
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find send-message options SettingsModel import anchor")
        source = source.replace(import_anchor, import_anchor + settings_import, 1)
    legacy = '''    let hasPremium = selfController.context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: selfController.context.account.peerId))
    |> map { peer -> Bool in
        guard case let .user(user) = peer else {
            return false
        }
        return user.isPremium
    }
'''
    updated = '''    let localPremium = ayuGramLocalPremiumSignal(accountPeerId: selfController.context.account.peerId.toInt64())
    let hasPremium = combineLatest(
        selfController.context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: selfController.context.account.peerId)),
        localPremium
    )
    |> map { peer, localPremium -> Bool in
        guard case let .user(user) = peer else {
            return localPremium
        }
        return user.isPremium || localPremium
    }
'''
    if updated in source:
        return source
    if source.count(legacy) != 1:
        raise SystemExit("Could not find unique send-message effects Premium gate")
    return source.replace(legacy, updated, 1)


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


def integrate_local_premium_transcription_progress(source: str) -> str:
    """Keep a transcription in progress for local Premium or an existing group boost."""
    replacements = (
        (
            "if !item.context.isPremium, case .inProgress = self.audioTranscriptionState {",
            "if !item.associatedData.isPremium && !item.associatedData.alwaysDisplayTranscribeButton.providedByGroupBoost, case .inProgress = self.audioTranscriptionState {",
        ),
        (
            "if !context.isPremium, case .inProgress = self.audioTranscriptionState {",
            "if let arguments = self.arguments, !arguments.associatedData.isPremium && !arguments.associatedData.alwaysDisplayTranscribeButton.providedByGroupBoost, case .inProgress = self.audioTranscriptionState {",
        ),
    )
    if any(updated in source for _, updated in replacements):
        return source
    for legacy, updated in replacements:
        if source.count(legacy) == 1:
            return source.replace(legacy, updated, 1)
    raise SystemExit("Could not find unique audio transcription progress entitlement guard")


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


def integrate_local_premium_speech_to_text_runtime(models_source: str, transcription_source: str) -> tuple[str, str]:
    """Use account-local Premium for runtime speech-to-text availability and on-device preference semantics."""
    old_gate = "return SpeechToTextGate(appConfigValue: context.getAppConfigValue(SpeechToTextGate.appConfigKey)).allows(isPremium: context.isPremium)"
    new_gate = "return SpeechToTextGate(appConfigValue: context.getAppConfigValue(SpeechToTextGate.appConfigKey)).allows(isPremium: context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64()))"
    if new_gate not in models_source:
        if models_source.count(old_gate) != 1:
            raise SystemExit("Could not find unique runtime speech-to-text Premium gate")
        models_source = models_source.replace(old_gate, new_gate, 1)

    old_setting = "ChatInputDictationModels.speechSettings.transcribesLocally(isPremium: context.isPremium)"
    new_setting = "ChatInputDictationModels.speechSettings.transcribesLocally(isPremium: context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64()))"
    if new_setting not in transcription_source:
        if transcription_source.count(old_setting) != 2:
            raise SystemExit("Could not find both local transcription Premium preference checks")
        transcription_source = transcription_source.replace(old_setting, new_setting)
    return models_source, transcription_source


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


def integrate_local_premium_installed_sticker_quick_reaction(source: str) -> str:
    """Use live account-local Premium when resolving quick reaction in sticker settings."""
    old = '''            quickReaction = combineLatest(
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.ApplicationSpecificPreference(key: PreferencesKeys.reactionSettings))
            )
            |> map { peer, preferencesView -> MessageReaction.Reaction? in
'''
    new = '''            quickReaction = combineLatest(
                combineLatest(
                    context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                    ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
                ),
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.ApplicationSpecificPreference(key: PreferencesKeys.reactionSettings))
            )
            |> map { peer, preferencesView -> MessageReaction.Reaction? in
'''
    # Keep tuple destructuring unambiguous in Swift by flattening the inner pair below.
    new = '''            quickReaction = combineLatest(
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64()),
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.ApplicationSpecificPreference(key: PreferencesKeys.reactionSettings))
            )
            |> map { peer, localPremium, preferencesView -> MessageReaction.Reaction? in
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique installed-sticker quick-reaction Premium signal")
        source = source.replace(old, new, 1)
    old_value = "                var hasPremium = false\n"
    new_value = "                var hasPremium = localPremium\n"
    if new_value not in source:
        if source.count(old_value) != 1:
            raise SystemExit("Could not find installed-sticker quick-reaction Premium state")
        source = source.replace(old_value, new_value, 1)
    old_user_premium = "                    hasPremium = user.isPremium\n"
    new_user_premium = "                    hasPremium = user.isPremium || localPremium\n"
    if new_user_premium not in source:
        if source.count(old_user_premium) != 1:
            raise SystemExit("Could not find unique installed-sticker server Premium merge")
        source = source.replace(old_user_premium, new_user_premium, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find installed-sticker SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_chat_list_v2_page_data(source: str) -> str:
    """Use account-local Premium when calculating V2 chat-list folder and pin limits."""
    old = '''        let accountIsPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId))
        |> map { peer -> Bool in
            return peer?.isPremium ?? false
        }
'''
    new = '''        let accountIsPremium = combineLatest(
            context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)),
            ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())
        )
        |> map { peer, localPremium -> Bool in
            return (peer?.isPremium ?? false) || localPremium
        }
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique V2 chat-list account Premium signal")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find V2 chat-list SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_chat_list_v2_pin_limit(source: str) -> str:
    """Keep the V2 folder/pin limit response UI consistent with local Premium state."""
    old = '''                let _ = (context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                |> deliverOnMainQueue).startStandalone(next: { peer in
'''
    new = '''                let _ = (combineLatest(
                    context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                    ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
                )
                |> deliverOnMainQueue).startStandalone(next: { peer, localPremium in
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique V2 chat-list pin Premium signal")
        source = source.replace(old, new, 1)
    old_value = "                    let isPremium = peer?.isPremium ?? false\n"
    new_value = "                    let isPremium = (peer?.isPremium ?? false) || localPremium\n"
    if new_value not in source:
        if source.count(old_value) != 1:
            raise SystemExit("Could not find unique V2 chat-list pin Premium state")
        source = source.replace(old_value, new_value, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find V2 chat-list interaction SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_account_limit(source: str) -> str:
    """Use each AccountContext's effective entitlement for device account-count UI limits."""
    old_current = "accountAndPeer?.1.isPremium == true"
    new_current = "accountAndPeer?.0.isPremium == true"
    if new_current not in source:
        if source.count(old_current) != 1:
            raise SystemExit("Could not find unique current-account Premium limit")
        source = source.replace(old_current, new_current, 1)
    old_other = "if peer.isPremium {"
    new_other = "if accountContext.isPremium {"
    if new_other not in source:
        if source.count(old_other) != 1:
            raise SystemExit("Could not find unique other-account Premium limit")
        source = source.replace(old_other, new_other, 1)
    old_loop = "for (accountContext, peer, _) in accountsAndPeers {"
    new_loop = "for (accountContext, _, _) in accountsAndPeers {"
    if new_loop not in source:
        if source.count(old_loop) != 1:
            raise SystemExit("Could not find unique account-count tuple loop")
        source = source.replace(old_loop, new_loop, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find account-limit SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_settings_account_help(source: str) -> str:
    """Keep the Settings account-limit explanation consistent with local Premium contexts."""
    old_current = "    if data.peer?.isPremium == true && !context.account.testingEnvironment {\n"
    new_current = "    if (data.peer?.isPremium == true || context.isPremium) && !context.account.testingEnvironment {\n"
    local_current = "    if (data.peer?.isPremium == true || context.isPremium || localPremium) && !context.account.testingEnvironment {\n"
    self_local_current = "    if (data.peer?.isPremium == true || (data.peer?.id == context.account.peerId && localPremium)) && !context.account.testingEnvironment {\n"
    if new_current not in source and local_current not in source and self_local_current not in source:
        if source.count(old_current) != 1:
            raise SystemExit("Could not find unique Settings account Premium help condition")
        source = source.replace(old_current, new_current, 1)
    old_other = "                if peer.isPremium {\n                    hasPremiumAccounts = true\n"
    new_other = "                if accountContext.isPremium {\n                    hasPremiumAccounts = true\n"
    if new_other not in source:
        if source.count(old_other) != 1:
            raise SystemExit("Could not find unique Settings other-account Premium help condition")
        source = source.replace(old_other, new_other, 1)
    source = source.replace("for (accountContext, peer, _) in settings.accountsAndPeers {", "for (accountContext, _, _) in settings.accountsAndPeers {", 1)
    return source


def integrate_local_premium_profile_edit_account_help(source: str) -> str:
    """Use effective Premium when showing the add-account help text in the profile editor."""
    old_current = "data.peer?.isPremium == true && !context.account.testingEnvironment"
    new_current = "(data.peer?.isPremium == true || context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())) && !context.account.testingEnvironment"
    legacy_current = "(data.peer?.isPremium == true || context.isPremium) && !context.account.testingEnvironment"
    if new_current not in source:
        previous_current = next((value for value in (old_current, legacy_current) if source.count(value) == 1), None)
        if previous_current is None:
            raise SystemExit("Could not find unique profile-edit current-account Premium help check")
        source = source.replace(previous_current, new_current, 1)

    old_other = "where !accountContext.account.testingEnvironment && peer.isPremium {"
    legacy_other = "where !accountContext.account.testingEnvironment && accountContext.isPremium {"
    new_other = "where !accountContext.account.testingEnvironment && (accountContext.isPremium || ayuGramIsLocalPremium(accountPeerId: accountContext.account.peerId.toInt64())) {"
    if new_other not in source:
        previous_other = next((value for value in (old_other, legacy_other) if source.count(value) == 1), None)
        if previous_other is None:
            raise SystemExit("Could not find unique profile-edit other-account Premium help check")
        source = source.replace(previous_other, new_other, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find profile-edit SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_profile_snapshot(source: str) -> str:
    """Show account-local Premium on the account's own profile badge only."""
    old = "            isPremium: peer.isPremium,\n"
    new = "            isPremium: peer.isPremium || (peer.id == context.account.peerId && AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium),\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique ProfileSnapshot premium badge mapping")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_profile_owner_text(source: str) -> str:
    """Use account-local Premium for owner links and viewer profile-note links."""
    old = "                    ownerIsPremium = user.isPremium\n"
    new = "                    ownerIsPremium = user.isPremium || (user.id == component.context.account.peerId && AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium)\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique ProfileScreen owner Premium mapping")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ProfileScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    old_viewer = "                    viewerIsPremium: component.context.isPremium,"
    new_viewer = "                    viewerIsPremium: component.context.isPremium || ayuGramIsLocalPremium(accountPeerId: component.context.account.peerId.toInt64()),"
    if new_viewer not in source:
        if source.count(old_viewer) != 1:
            raise SystemExit("Could not find unique ProfileScreen viewer Premium mapping")
        source = source.replace(old_viewer, new_viewer, 1)
    return source


def integrate_local_premium_story_viewers(source: str) -> str:
    """Apply account-local Premium to the current account's Story viewers UI."""
    old = "                        hasPremium = user.isPremium\n"
    new = "                        hasPremium = user.isPremium || (user.id == component.context.account.peerId && AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium)\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique Story viewer Premium mapping")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_profile_bio_entities(source: str) -> str:
    """Enable Premium bio entities for the current account's own profile."""
    old = "enabledEntities: user.isPremium ? enabledPublicBioEntities : enabledPrivateBioEntities"
    new = "enabledEntities: (user.isPremium || (user.id == context.account.peerId && (context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium))) ? enabledPublicBioEntities : enabledPrivateBioEntities"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique profile bio Premium entity mapping")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_forum_topic_emoji(source: str) -> str:
    """Use a reactive account-local Premium signal for forum topic emoji selection."""
    old = '''            self.isPremiumDisposable = (context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
            |> distinctUntilChanged).start(next: { [weak self] hasPremium in
'''
    new = '''            self.isPremiumDisposable = (combineLatest(
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
            )
            |> map { peer, localPremium -> Bool in
                guard case let .user(user) = peer else {
                    return localPremium
                }
                return user.isPremium || localPremium
            }
            |> distinctUntilChanged).start(next: { [weak self] hasPremium in
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique forum topic emoji Premium signal")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find forum topic SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_allowed_reactions_search(source: str) -> str:
    """Use account-local Premium when searching premium reaction emoji."""
    old = '''                                    let hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                                    |> map { peer -> Bool in
                                        guard case let .user(user) = peer else {
                                            return false
                                        }
                                        return user.isPremium
                                    }
                                    |> distinctUntilChanged
'''
    new = '''                                    let hasPremium = combineLatest(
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
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique allowed-reactions Premium search signal")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find allowed-reactions SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_rich_text_send_effects(source: str) -> str:
    """Include local Premium in the RichTextAttachment send-effects context menu."""
    old = '''            let hasPremium = await (context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }).get()
'''
    new = '''            let hasPremium = await (context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                let localPremium = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium
                guard case let .user(user) = peer else {
                    return localPremium
                }
                return user.isPremium || localPremium
            }).get()
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique rich-text send-effects Premium query")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_account_switcher_badge(source: str) -> str:
    """Show a Premium badge for account-local Premium in the account switcher."""
    old = "            } else if user.isPremium {\n                iconContent = .premium(color: self.presentationData.theme.list.itemAccentColor)\n"
    new = "            } else if user.isPremium || (user.id == self.item.account.peerId && AyuGramLocalFilterStore(accountPeerId: self.item.account.peerId.toInt64()).load().localPremium) {\n                iconContent = .premium(color: self.presentationData.theme.list.itemAccentColor)\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique account switcher Premium badge mapping")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find account switcher SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_story_peer_list_badge(source: str) -> str:
    """Show a local Premium badge for the current account in Story peer lists."""
    old = "                } else if peer.isPremium {\n                    statusIcon = .premium(color: component.theme.list.itemAccentColor)\n"
    new = "                } else if peer.isPremium || (peer.id == component.context.account.peerId && component.context.isPremium) {\n                    statusIcon = .premium(color: component.theme.list.itemAccentColor)\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique Story peer-list Premium badge mapping")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_name_color_profile_badge(source: str) -> str:
    """Show a local Premium badge in the own-profile name-color preview."""
    old = "peer.isPremium && !premiumConfiguration.isPremiumDisabled"
    new = "(peer.isPremium || (peer.id == item.context.account.peerId && (item.context.isPremium || AyuGramLocalFilterStore(accountPeerId: item.context.account.peerId.toInt64()).load().localPremium))) && !premiumConfiguration.isPremiumDisabled"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique name-color profile preview Premium badge")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find name-color SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_custom_emoji_context_menu(source: str) -> str:
    """Use account-local Premium when showing premium emoji context-menu locks."""
    old = '''        return context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId))
        |> map { peer -> Bool in
            var hasPremium = false
            if case let .user(user) = peer, user.isPremium {
                hasPremium = true
            }
            return hasPremium
        }
'''
    new = '''        return combineLatest(
            context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)),
            ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())
        )
        |> map { peer, localPremium -> Bool in
            var hasPremium = localPremium
            if case let .user(user) = peer, user.isPremium {
                hasPremium = true
            }
            return hasPremium
        }
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique premium custom-emoji context-menu signal")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find custom-emoji SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_archive_settings(source: str) -> str:
    """Expose Telegram's Premium archive preference to the account-local Premium UI."""
    old_signal = '''        context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.App()),
        context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
    )
    |> deliverOnMainQueue
    |> map { presentationData, settings, appConfiguration, accountPeer -> (ItemListControllerState, (ItemListNodeState, Any)) in
'''
    new_signal = '''        context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.App()),
        context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
    )
    |> deliverOnMainQueue
    |> map { presentationData, settings, appConfiguration, accountPeer, localPremium -> (ItemListControllerState, (ItemListNodeState, Any)) in
'''
    if new_signal not in source:
        if source.count(old_signal) != 1:
            raise SystemExit("Could not find unique archive settings Premium signal")
        source = source.replace(old_signal, new_signal, 1)
    old_premium = "        let isPremium = accountPeer?.isPremium ?? false\n"
    new_premium = "        let isPremium = (accountPeer?.isPremium ?? false) || localPremium\n"
    if new_premium not in source:
        if source.count(old_premium) != 1:
            raise SystemExit("Could not find unique archive settings Premium value")
        source = source.replace(old_premium, new_premium, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find archive settings SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_deleted_message_mark_toast(source: str) -> str:
    """Show a short local deleted-message mark after an eligible cloud message leaves Postbox."""
    if "private struct AyuGramDeletedMarkToastRecord" not in source:
        anchor = "public final class ChatControllerImpl: TelegramBaseController, ChatController, GalleryHiddenMediaTarget, UIDropInteractionDelegate, NotificationOpenHeldChat {"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique ChatControllerImpl declaration for deleted mark toast")
        declaration = '''private struct AyuGramDeletedMarkToastRecord: Decodable {
    let messageId: String
    let text: String
}

'''
        source = source.replace(anchor, declaration + anchor, 1)

    disposable_anchor = "    let sentMessageEventsDisposable = MetaDisposable()\n"
    disposable_line = "    let ayuGramDeletedMessageMarkDisposable = MetaDisposable()\n"
    if disposable_line not in source:
        if source.count(disposable_anchor) != 1:
            raise SystemExit("Could not find unique ChatController disposable insertion point")
        source = source.replace(disposable_anchor, disposable_anchor + disposable_line, 1)

    load_anchor = "        self.loadDisplayNodeImpl()\n"
    if "ayuGramDeletedMessageMarkDisposable.set(" not in source:
        if source.count(load_anchor) != 1:
            raise SystemExit("Could not find unique ChatController display-node setup point")
        setup = '''        self.ayuGramDeletedMessageMarkDisposable.set((self.context.account.stateManager.deletedMessages
        |> deliverOnMainQueue).start(next: { [weak self] deletedIds in
            guard let self,
                  self.traceVisibility(),
                  let peerId = self.chatLocation.peerId else {
                return
            }
            let settings = AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load()
            guard settings.saveDeletedMessages else {
                return
            }
            let messageIdDescriptions = deletedIds.compactMap { deletedId -> String? in
                switch deletedId {
                case let .messageId(messageId) where messageId.peerId == peerId:
                    return messageId.description
                case let .global(id) where peerId.namespace == Namespaces.Peer.CloudUser || peerId.namespace == Namespaces.Peer.CloudGroup:
                    return "\\(peerId):\\(Namespaces.Message.Cloud)_\\(id)"
                default:
                    return nil
                }
            }
            guard !messageIdDescriptions.isEmpty else {
                return
            }
            let key = NoticeEntryKey(namespace: ValueBoxKey("ayugram.deletedText.v1"), key: ValueBoxKey("records"))
            let _ = self.context.account.postbox.transaction { transaction -> [AyuGramDeletedMarkToastRecord] in
                let records = transaction.getNoticeEntry(key: key)?.get([AyuGramDeletedMarkToastRecord].self) ?? []
                let ids = Set(messageIdDescriptions)
                return records.filter { ids.contains($0.messageId) }
            }
            |> deliverOnMainQueue
            |> take(1)
            |> start(next: { [weak self] records in
                guard let self, !records.isEmpty else {
                    return
                }
                let previews = records.prefix(3).map { record -> String in
                    let preview = String(record.text.prefix(120))
                    return preview.isEmpty ? settings.deletedMessageMark : "\\(settings.deletedMessageMark) \\(preview)"
                }
                let remaining = records.count - previews.count
                let suffix = remaining > 0 ? "\\n+\\(remaining)" : ""
                let text = previews.joined(separator: "\\n") + suffix
                self.present(UndoOverlayController(presentationData: self.presentationData, content: .info(title: nil, text: text, timeout: 5.0, customUndoText: nil), elevatedLayout: false, action: { _ in return false }), in: .current)
            })
        }))
'''
        source = source.replace(load_anchor, load_anchor + setup, 1)

    old_single_record_notice = '''                guard let self, let record = records.first else {
                    return
                }
                let preview = String(record.text.prefix(180))
                let text = preview.isEmpty ? settings.deletedMessageMark : "\\(settings.deletedMessageMark) \\(preview)"
'''
    new_batch_record_notice = '''                guard let self, !records.isEmpty else {
                    return
                }
                let previews = records.prefix(3).map { record -> String in
                    let preview = String(record.text.prefix(120))
                    return preview.isEmpty ? settings.deletedMessageMark : "\\(settings.deletedMessageMark) \\(preview)"
                }
                let remaining = records.count - previews.count
                let suffix = remaining > 0 ? "\\n+\\(remaining)" : ""
                let text = previews.joined(separator: "\\n") + suffix
'''
    if old_single_record_notice in source:
        source = source.replace(old_single_record_notice, new_batch_record_notice, 1)

    legacy_message_id_filter = '''            let messageIds = deletedIds.compactMap { deletedId -> MessageId? in
                if case let .messageId(messageId) = deletedId, messageId.peerId == peerId {
                    return messageId
                }
                return nil
            }
            guard !messageIds.isEmpty else {
                return
            }
'''
    migrated_message_id_filter = '''            let messageIdDescriptions = deletedIds.compactMap { deletedId -> String? in
                switch deletedId {
                case let .messageId(messageId) where messageId.peerId == peerId:
                    return messageId.description
                case let .global(id) where peerId.namespace == Namespaces.Peer.CloudUser || peerId.namespace == Namespaces.Peer.CloudGroup:
                    return "\\(peerId):\\(Namespaces.Message.Cloud)_\\(id)"
                default:
                    return nil
                }
            }
            guard !messageIdDescriptions.isEmpty else {
                return
            }
'''
    if legacy_message_id_filter in source:
        source = source.replace(legacy_message_id_filter, migrated_message_id_filter, 1)
    if "let ids = Set(messageIds.map(\\.description))" in source:
        source = source.replace("let ids = Set(messageIds.map(\\.description))", "let ids = Set(messageIdDescriptions)", 1)

    required = [
        "AyuGramDeletedMarkToastRecord",
        "stateManager.deletedMessages",
        "settings.saveDeletedMessages",
        "case let .global(id)",
        'ValueBoxKey("ayugram.deletedText.v1")',
        "settings.deletedMessageMark",
        "UndoOverlayController",
    ]
    if any(fragment not in source for fragment in required):
        raise SystemExit("Could not verify local deleted-message mark toast")
    return source


def integrate_secret_chat_screenshot_capture(source: str) -> str:
    """Keep screenshot notifications for stills while matching AyuGram's silent recording behavior."""
    old_init = "    public init(check: @escaping () -> Bool) {"
    new_init = "    public init(check: @escaping () -> Bool, checkVideo: (() -> Bool)? = nil) {"
    if new_init not in source:
        if source.count(old_init) != 1:
            raise SystemExit("Could not find unique screen-capture manager initializer")
        source = source.replace(old_init, new_init, 1)

    old_timer = """                            if check() {
                                strongSelf.screenRecordingCheckTimer?.invalidate()
                                strongSelf.screenRecordingCheckTimer = nil
                            }
"""
    new_timer = """                            if (checkVideo?() ?? check()) {
                                strongSelf.screenRecordingCheckTimer?.invalidate()
                                strongSelf.screenRecordingCheckTimer = nil
                            }
"""
    if new_timer not in source:
        if source.count(old_timer) != 1:
            raise SystemExit("Could not find unique screen-recording polling callback")
        source = source.replace(old_timer, new_timer, 1)
    return source


def integrate_still_screenshot_only(source: str) -> str:
    """Avoid treating screen recording as an Android-style screenshot event."""
    pattern = re.compile(r"(?P<indent>[ \t]*)\.start\(next: \{ \[weak self\] _ in\n(?P<body>[ \t]*)if let strongSelf = self, strongSelf\.traceVisibility\(\) \{")
    if "guard case .still = event else {" not in source:
        matches = list(pattern.finditer(source))
        if len(matches) != 1:
            raise SystemExit("Could not find unique still-screenshot event callback")
        match = matches[0]
        body = match.group("body")
        replacement = ".start(next: { [weak self] event in\n" + body + "guard case .still = event else {\n" + body + "    return\n" + body + "}\n" + body + "if let strongSelf = self, strongSelf.traceVisibility() {"
        source = source[:match.start()] + replacement + source[match.end():]
    return source


def integrate_secret_chat_video_capture_suppression(source: str) -> str:
    """Do not send Telegram's screenshot notification when iOS only observes screen recording."""
    old = '''                    } else {
                        return false
                    }
                })
            } else if peerId.isTelegramNotifications {
'''
    new = '''                    } else {
                        return false
                    }
                }, checkVideo: {
                    // Android AyuGram allows screen recording but its screenshot observer only reports saved still images.
                    return true
                })
            } else if peerId.isTelegramNotifications {
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique Secret Chat capture-manager call")
        source = source.replace(old, new, 1)
    if "checkVideo:" not in source:
        raise SystemExit("Could not verify Secret Chat recording suppression")
    return source


def integrate_secret_chat_capture_ui(source: str, kind: str) -> str:
    """Remove iOS secure-layer screenshot suppression from Secret Chats, preserving other protected chats."""
    replacements = {
        "chat_node": (
            "self.historyNodeContainer = HistoryNodeContainer(isSecret: chatLocation.peerId?.namespace == Namespaces.Peer.SecretChat)",
            "self.historyNodeContainer = HistoryNodeContainer(isSecret: (chatPresentationInterfaceState.copyProtectionEnabled || chatLocation.peerId?.isVerificationCodes == true) && chatLocation.peerId?.namespace != Namespaces.Peer.SecretChat)",
            "let isSecret = self.chatPresentationInterfaceState.copyProtectionEnabled || self.chatLocation.peerId?.namespace == Namespaces.Peer.SecretChat || self.chatLocation.peerId?.isVerificationCodes == true",
            "let isSecret = (self.chatPresentationInterfaceState.copyProtectionEnabled || self.chatLocation.peerId?.isVerificationCodes == true) && self.chatLocation.peerId?.namespace != Namespaces.Peer.SecretChat",
        ),
        "chat_controller": (
            "let isSecret = strongSelf.presentationInterfaceState.copyProtectionEnabled || strongSelf.chatLocation.peerId?.namespace == Namespaces.Peer.SecretChat",
            "let isSecret = strongSelf.presentationInterfaceState.copyProtectionEnabled && strongSelf.chatLocation.peerId?.namespace != Namespaces.Peer.SecretChat",
        ),
        "message_menu": (
            "disableScreenshots: isSecret, hideReactionPanelTail: hideReactionPanelTail",
            "disableScreenshots: isSecret && self.chatLocation.peerId?.namespace != Namespaces.Peer.SecretChat, hideReactionPanelTail: hideReactionPanelTail",
        ),
        "gallery_footer": (
            "setLayerDisableScreenshots(videoFramePreviewNode.layer, isSecret)",
            "setLayerDisableScreenshots(videoFramePreviewNode.layer, false)",
        ),
        "message_media": (
            "captureProtected: associatedData.isCopyProtectionEnabled || message.isCopyProtected() || isExtendedMedia || message.paidContent != nil || message.containsSecretMedia || message.minAutoremoveOrClearTimeout == viewOnceTimeout,",
            "captureProtected: message.id.peerId.namespace != Namespaces.Peer.SecretChat && (associatedData.isCopyProtectionEnabled || message.isCopyProtected() || isExtendedMedia || message.paidContent != nil || message.containsSecretMedia || message.minAutoremoveOrClearTimeout == viewOnceTimeout),",
        ),
    }
    if kind not in replacements:
        raise SystemExit(f"Unknown Secret Chat capture UI target: {kind}")
    fragments = replacements[kind]
    if kind == "chat_node":
        old_a, new_a, old_b, new_b = fragments
        if new_a not in source:
            if source.count(old_a) != 1:
                raise SystemExit("Could not find Secret Chat screenshot layer initialization")
            source = source.replace(old_a, new_a, 1)
        if new_b not in source:
            if source.count(old_b) != 1:
                raise SystemExit("Could not find Secret Chat screenshot layer update")
            source = source.replace(old_b, new_b, 1)
    elif kind == "message_media":
        old, new = fragments
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit("Could not find Secret Chat HLS capture protection")
            source = source.replace(old, new, 1)
        old_native = "captureProtected: associatedData.isCopyProtectionEnabled || message.isCopyProtected() || isExtendedMedia,"
        new_native = "captureProtected: message.id.peerId.namespace != Namespaces.Peer.SecretChat && (associatedData.isCopyProtectionEnabled || message.isCopyProtected() || isExtendedMedia),"
        if new_native not in source:
            if source.count(old_native) != 1:
                raise SystemExit("Could not find Secret Chat native video capture protection")
            source = source.replace(old_native, new_native, 1)
        old_image = "strongSelf.imageNode.captureProtected = associatedData.isCopyProtectionEnabled || message.isCopyProtected() || isExtendedMedia"
        new_image = "strongSelf.imageNode.captureProtected = message.id.peerId.namespace != Namespaces.Peer.SecretChat && (associatedData.isCopyProtectionEnabled || message.isCopyProtected() || isExtendedMedia)"
        if new_image not in source:
            if source.count(old_image) != 1:
                raise SystemExit("Could not find Secret Chat image capture protection")
            source = source.replace(old_image, new_image, 1)
    else:
        old, new = fragments
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not find unique Secret Chat capture UI point: {kind}")
            source = source.replace(old, new, 1)
    return source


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


def integrate_local_premium_required_messaging_panel(source: str) -> str:
    """Use account-local Premium for the client-side Premium-required chat panel."""
    import_line = "import AccountContext\n"
    settings_import = "import SettingsModel\n"
    if settings_import not in source:
        if source.count(import_line) != 1:
            raise SystemExit("Could not find unique AccountContext import for local Premium messaging panel")
        source = source.replace(import_line, import_line + settings_import, 1)

    legacy_variants = (
        "    if chatPresentationInterfaceState.isPremiumRequiredForMessaging && !chatPresentationInterfaceState.isPremium {",
        "    if chatPresentationInterfaceState.isPremiumRequiredForMessaging {",
    )
    updated = "    if chatPresentationInterfaceState.isPremiumRequiredForMessaging && !(chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium) {"
    if updated in source:
        return source
    matches = [legacy for legacy in legacy_variants if source.count(legacy) == 1]
    if len(matches) != 1 or any(source.count(legacy) > 1 for legacy in legacy_variants):
        raise SystemExit("Could not find unique Premium-required messaging panel gate")
    return source.replace(matches[0], updated, 1)


def integrate_local_premium_empty_chat_gate(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium to bypass the client-only empty-chat gate."""
    import_line = "import AccountContext\n"
    settings_import = "import SettingsModel\n"
    if settings_import not in source:
        if source.count(import_line) != 1:
            raise SystemExit("Could not find unique AccountContext import for empty-chat Premium gate")
        source = source.replace(import_line, import_line + settings_import, 1)

    legacy = "                } else if interfaceState.isPremiumRequiredForMessaging {\n"
    updated = "                } else if interfaceState.isPremiumRequiredForMessaging && !(interfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) {\n"
    if updated not in source:
        if source.count(legacy) != 1:
            raise SystemExit("Could not find unique ChatEmptyNode premium-required content gate")
        source = source.replace(legacy, updated, 1)

    settings_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    legacy_settings_dependency = '        "//submodules/SettingsModel",\n'
    build = build.replace(legacy_settings_dependency, "")
    account_dependency = '        "//submodules/AccountContext",\n'
    if settings_dependency not in build:
        if build.count(account_dependency) != 1:
            raise SystemExit("Could not find unique ChatEmptyNode AccountContext dependency")
        build = build.replace(account_dependency, account_dependency + settings_dependency, 1)

    if updated not in source or settings_dependency not in build:
        raise SystemExit("Could not verify local Premium ChatEmptyNode integration")
    return source, build


def integrate_local_premium_chat_list_filters(source: str) -> str:
    """Apply account-local Premium to chat-folder tab limits and ordering."""
    legacy = (
        "        self.filterDisposable.set((combineLatest(queue: .mainQueue(),\n"
        "            filterItems,\n"
        "            self.context.account.postbox.peerView(id: self.context.account.peerId),\n"
        "            self.context.engine.data.get(TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false))\n"
        "        )\n"
        "        |> deliverOnMainQueue).startStrict(next: { [weak self] countAndFilterItems, peerView, limits in\n"
    )
    updated = (
        "        self.filterDisposable.set((combineLatest(queue: .mainQueue(),\n"
        "            filterItems,\n"
        "            self.context.account.postbox.peerView(id: self.context.account.peerId),\n"
        "            self.context.engine.data.get(TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false)),\n"
        "            ayuGramLocalPremiumSignal(accountPeerId: self.context.account.peerId.toInt64())\n"
        "        )\n"
        "        |> deliverOnMainQueue).startStrict(next: { [weak self] countAndFilterItems, peerView, limits, localPremium in\n"
    )
    if updated not in source:
        if source.count(legacy) != 1:
            if "ayuGramLocalPremiumSignal(accountPeerId: self.context.account.peerId.toInt64())" in source:
                return source
            raise SystemExit("Could not find unique ChatListController filter subscription")
        source = source.replace(legacy, updated, 1)
    legacy_premium = (
        "            let isPremium = peerView.peers[peerView.peerId]?.isPremium\n"
        "            strongSelf.isPremium = isPremium ?? false\n"
    )
    updated_premium = (
        "            let serverIsPremium = peerView.peers[peerView.peerId]?.isPremium\n"
        "            let isPremium = (serverIsPremium ?? false) || localPremium\n"
        "            strongSelf.isPremium = isPremium\n"
    )
    if updated_premium not in source:
        if source.count(legacy_premium) != 1:
            raise SystemExit("Could not find unique ChatListController Premium state")
        source = source.replace(legacy_premium, updated_premium, 1)
    source = source.replace("if let isPremium = isPremium, !isPremium && filterItems.count > 0 {", "if !isPremium && filterItems.count > 0 {")
    source = source.replace("let filtersLimit = isPremium == false ? limits.maxFoldersCount : nil", "let filtersLimit = !isPremium ? limits.maxFoldersCount : nil")
    source = source.replace("if let isPremium = isPremium, !isPremium && availableFilters.count > 0 {", "if !isPremium && availableFilters.count > 0 {")
    source = source.replace("if isPremium == nil && items.isEmpty {", "if serverIsPremium == nil && items.isEmpty {")
    if "serverIsPremium == nil && items.isEmpty" not in source or "ayuGramLocalPremiumSignal(accountPeerId: self.context.account.peerId.toInt64())" not in source:
        raise SystemExit("ChatListController local Premium filter integration is incomplete")
    return source


def integrate_local_premium_chat_list_presentation(source: str) -> str:
    """Apply account-local Premium to chat-list story quality and pin-limit presentation."""
    old_story_quality = '''            |> map { setting, peer -> Bool in
                let isPremium = peer?.isPremium ?? false
                return setting && isPremium
            }
'''
    new_story_quality = '''            |> map { setting, peer, localPremium -> Bool in
                let isPremium = (peer?.isPremium ?? false) || localPremium
                return setting && isPremium
            }
'''
    if new_story_quality not in source:
        if source.count(old_story_quality) != 1:
            raise SystemExit("Could not find unique chat-list high-quality Stories Premium gate")
        source = source.replace(old_story_quality, new_story_quality, 1)

    old_story_quality_inputs = '''                context.engine.data.subscribe(
                    TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
                )
            )
'''
    new_story_quality_inputs = '''                context.engine.data.subscribe(
                    TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
                ),
                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
            )
'''
    if new_story_quality_inputs not in source:
        if source.count(old_story_quality_inputs) != 1:
            raise SystemExit("Could not find unique chat-list Stories Premium signal inputs")
        source = source.replace(old_story_quality_inputs, new_story_quality_inputs, 1)

    return source


def integrate_local_premium_chat_list_node_state(source: str) -> str:
    """Refresh chat-list Premium-dependent presentation when the local toggle changes."""
    old = '''        let accountIsPremium = combineLatest(
            context.engine.data.subscribe(
                TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
            ),
            sideListParentPeer
        )
        |> map { accountPeer, parentPeer -> ChatListNodeAccountPeerState in
            return ChatListNodeAccountPeerState(isPremium: accountPeer?.isPremium ?? false, parentPeer: parentPeer)
        }
'''
    new = '''        let accountIsPremium = combineLatest(
            context.engine.data.subscribe(
                TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
            ),
            sideListParentPeer,
            ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
        )
        |> map { accountPeer, parentPeer, localPremium -> ChatListNodeAccountPeerState in
            return ChatListNodeAccountPeerState(isPremium: (accountPeer?.isPremium ?? false) || localPremium, parentPeer: parentPeer)
        }
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique chat-list node account Premium state")
        source = source.replace(old, new, 1)
    old_pin_limit = """                    let isPremium = peer?.isPremium ?? false
                    let location: TogglePeerChatPinnedLocation
"""
    new_pin_limit = """                    let isPremium = (peer?.isPremium ?? false) || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())
                    let location: TogglePeerChatPinnedLocation
"""
    if new_pin_limit not in source:
        if source.count(old_pin_limit) != 1:
            raise SystemExit("Could not find unique chat-list pin-limit Premium presentation")
        source = source.replace(old_pin_limit, new_pin_limit, 1)
    return source


def integrate_local_premium_chat_list_tab_menu(source: str) -> str:
    """Use account-local Premium in the shared Chats tab folder limit menu."""
    old_inputs = "\n".join([
        "            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),",
        "            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)",
        "        )",
        "    )",
    ])
    new_inputs = "\n".join([
        "            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),",
        "            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)",
        "        ),",
        "        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())",
        "    )",
    ])
    if new_inputs not in source:
        if source.count(old_inputs) != 1:
            raise SystemExit("Could not find unique chat-list tab-menu Premium signal inputs")
        source = source.replace(old_inputs, new_inputs, 1)
    old_callback = "startStandalone(next: { presetList, filterItemsAndTotalCount, result in"
    new_callback = "startStandalone(next: { presetList, filterItemsAndTotalCount, result, localPremium in"
    if new_callback not in source:
        if source.count(old_callback) != 1:
            raise SystemExit("Could not find unique chat-list tab-menu callback")
        source = source.replace(old_callback, new_callback, 1)
    source = source.replace("let isPremium = accountPeer?.isPremium ?? false", "let isPremium = (accountPeer?.isPremium ?? false) || localPremium", 1)
    return source


def integrate_local_premium_chat_search_download_menu(source: str) -> str:
    """Use account-local Premium for the large-file download shortcut in chat search."""
    old_inputs = "        context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))\n            )"
    new_inputs = "        context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),\n                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n            )"
    if new_inputs not in source:
        if source.count(old_inputs) != 1:
            raise SystemExit("Could not find unique chat-search download Premium signal inputs")
        source = source.replace(old_inputs, new_inputs, 1)
    old_callback = "|> map { [weak self] actions, isCachedValue, accountPeer -> [ContextMenuItem] in"
    new_callback = "|> map { [weak self] actions, isCachedValue, accountPeer, localPremium -> [ContextMenuItem] in"
    if new_callback not in source:
        if source.count(old_callback) != 1:
            raise SystemExit("Could not find unique chat-search download Premium callback")
        source = source.replace(old_callback, new_callback, 1)
    old_premium = "let isPremium = accountPeer?.isPremium ?? false"
    new_premium = "let isPremium = (accountPeer?.isPremium ?? false) || localPremium"
    if new_premium not in source:
        if source.count(old_premium) != 1:
            raise SystemExit("Could not find unique chat-search download Premium gate")
        source = source.replace(old_premium, new_premium, 1)
    return source


def integrate_local_premium_chat_list_folder_add(source: str) -> str:
    """Use local Premium for the client-only member limit in legacy folder menus."""
    legacy = (
        "                                    ),\n"
        "                                    self.context.engine.peers.currentChatListFilters()\n"
        "                                ).startStandalone(next: { [weak self] result, presetList in\n"
    )
    updated = (
        "                                    ),\n"
        "                                    self.context.engine.peers.currentChatListFilters(),\n"
        "                                    ayuGramLocalPremiumSignal(accountPeerId: self.context.account.peerId.toInt64())\n"
        "                                ).startStandalone(next: { [weak self] result, presetList, localPremium in\n"
    )
    if updated not in source:
        if source.count(legacy) != 1:
            if "presetList, localPremium in" in source:
                return source
            raise SystemExit("Could not find unique legacy folder-add Premium subscription")
        source = source.replace(legacy, updated, 1)
    legacy_premium = "                                            let isPremium = accountPeer?.isPremium ?? false\n"
    updated_premium = "                                            let isPremium = (accountPeer?.isPremium ?? false) || localPremium\n"
    if updated_premium not in source:
        if source.count(legacy_premium) != 1:
            raise SystemExit("Could not find unique legacy folder-add Premium state")
        source = source.replace(legacy_premium, updated_premium, 1)
    if "presetList, localPremium in" not in source or "(accountPeer?.isPremium ?? false) || localPremium" not in source:
        raise SystemExit("Legacy folder-add local Premium integration is incomplete")
    return source


def integrate_local_premium_folder_preset_creation(source: str) -> str:
    """Apply local Premium to both suggested and manual chat-folder creation gates."""
    legacy = (
        "            filtersWithCounts.get() |> take(1)\n"
        "        ).start(next: { result, filters in\n"
        "            let (accountPeer, limits, premiumLimits) = result\n"
        "            let isPremium = accountPeer?.isPremium ?? false\n"
    )
    updated = (
        "            filtersWithCounts.get() |> take(1),\n"
        "            ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n"
        "        ).start(next: { result, filters, localPremium in\n"
        "            let (accountPeer, limits, premiumLimits) = result\n"
        "            let isPremium = (accountPeer?.isPremium ?? false) || localPremium\n"
    )
    if updated not in source:
        if source.count(legacy) != 2:
            if source.count(updated) == 2:
                return source
            raise SystemExit("Could not find both suggested/manual folder-creation Premium gates")
        source = source.replace(legacy, updated)
    if source.count(updated) != 2:
        raise SystemExit("Expected both folder-creation Premium gates to use the local signal")
    return source


def integrate_local_premium_folder_preset_settings(source: str) -> str:
    """Apply local Premium to folder tag controls and folder-order gating."""
    legacy_signal_tail = (
        "        context.engine.data.subscribe(\n"
        "            TelegramEngine.EngineData.Item.ChatList.FiltersDisplayTags()\n"
        "        )\n"
        "    )\n"
        "    |> map { presentationData, state, filtersWithCountsValue, preferences, updatedFilterOrderValue, suggestedFilters, peer, allLimits, displayTags -> (ItemListControllerState, (ItemListNodeState, Any)) in\n"
    )
    updated_signal_tail = (
        "        context.engine.data.subscribe(\n"
        "            TelegramEngine.EngineData.Item.ChatList.FiltersDisplayTags()\n"
        "        ),\n"
        "        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n"
        "    )\n"
        "    |> map { presentationData, state, filtersWithCountsValue, preferences, updatedFilterOrderValue, suggestedFilters, peer, allLimits, displayTags, localPremium -> (ItemListControllerState, (ItemListNodeState, Any)) in\n"
    )
    # Join the tuple fragments into the exact source sequence used by the pinned checkout.
    updated_signal_tail = "".join(updated_signal_tail)
    if updated_signal_tail not in source:
        if source.count(legacy_signal_tail) != 1:
            if "displayTags, localPremium ->" in source:
                pass
            else:
                raise SystemExit("Could not find unique folder-settings premium state subscription")
        else:
            source = source.replace(legacy_signal_tail, updated_signal_tail, 1)
    old_premium = "        let isPremium = peer?.isPremium ?? false\n"
    new_premium = "        let isPremium = (peer?.isPremium ?? false) || localPremium\n"
    if new_premium not in source:
        if source.count(old_premium) < 1:
            raise SystemExit("Could not find unique folder-settings account Premium state")
        source = source.replace(old_premium, new_premium, 1)

    legacy_reorder = (
        "            updatedFilterOrder.get() |> take(1),\n"
        "            context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))\n"
        "        )\n"
        "        |> deliverOnMainQueue).start(next: { order, peer in\n"
        "            let isPremium = peer?.isPremium ?? false\n"
    )
    updated_reorder = (
        "            updatedFilterOrder.get() |> take(1),\n"
        "            context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),\n"
        "            ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n"
        "        )\n"
        "        |> deliverOnMainQueue).start(next: { order, peer, localPremium in\n"
        "            let isPremium = (peer?.isPremium ?? false) || localPremium\n"
    )
    if updated_reorder not in source:
        if source.count(legacy_reorder) != 1:
            if "order, peer, localPremium in" not in source:
                raise SystemExit("Could not find unique folder-order Premium gate")
        else:
            source = source.replace(legacy_reorder, updated_reorder, 1)
    if "displayTags, localPremium ->" not in source or "order, peer, localPremium in" not in source:
        raise SystemExit("Folder settings local Premium integration is incomplete")
    return source


def integrate_local_premium_folder_preset_editor(source: str) -> str:
    """Use account-local Premium for folder editor presentation controls."""
    legacy = (
        "        stateWithPeers,\n"
        "        context.account.postbox.peerView(id: context.account.peerId),\n"
        "        context.engine.data.get(\n"
        "            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)\n"
        "        ),\n"
        "        sharedLinks.get(),\n"
        "        updatedCurrentPreset\n"
        "    )\n"
        "    |> deliverOnMainQueue\n"
        "    |> map { presentationData, stateWithPeers, peerView, premiumLimits, sharedLinks, currentPreset -> (ItemListControllerState, (ItemListNodeState, Any)) in\n"
        "        var presentationData = presentationData\n"
    )
    updated = (
        "        stateWithPeers,\n"
        "        context.account.postbox.peerView(id: context.account.peerId),\n"
        "        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64()),\n"
        "        context.engine.data.get(\n"
        "            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)\n"
        "        ),\n"
        "        sharedLinks.get(),\n"
        "        updatedCurrentPreset\n"
        "    )\n"
        "    |> deliverOnMainQueue\n"
        "    |> map { presentationData, stateWithPeers, peerView, localPremium, premiumLimits, sharedLinks, currentPreset -> (ItemListControllerState, (ItemListNodeState, Any)) in\n"
        "        var presentationData = presentationData\n"
    )
    if updated not in source:
        if source.count(legacy) != 1:
            if "peerView, localPremium, premiumLimits" in source:
                return source
            raise SystemExit("Could not find unique folder editor Premium subscription")
        source = source.replace(legacy, updated, 1)
    old_premium = "        let isPremium = peerView.peers[peerView.peerId]?.isPremium ?? false\n"
    new_premium = "        let isPremium = (peerView.peers[peerView.peerId]?.isPremium ?? false) || localPremium\n"
    if new_premium not in source:
        if source.count(old_premium) != 1:
            raise SystemExit("Could not find unique folder editor Premium presentation state")
        source = source.replace(old_premium, new_premium, 1)

    legacy_include = (
        "                stateWithPeers |> take(1),\n"
        "                updatedCurrentPreset |> take(1)\n"
        "            ).start(next: { result, state, currentPreset in\n"
        "                let (accountPeer, limits, premiumLimits) = result\n"
        "                let isPremium = accountPeer?.isPremium ?? false\n"
    )
    updated_include = (
        "                stateWithPeers |> take(1),\n"
        "                updatedCurrentPreset |> take(1),\n"
        "                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n"
        "            ).start(next: { result, state, currentPreset, localPremium in\n"
        "                let (accountPeer, limits, premiumLimits) = result\n"
        "                let isPremium = (accountPeer?.isPremium ?? false) || localPremium\n"
    )
    if updated_include not in source:
        if source.count(legacy_include) != 1:
            if "currentPreset, localPremium in" not in source:
                raise SystemExit("Could not find unique folder-editor add-members Premium gate")
        else:
            source = source.replace(legacy_include, updated_include, 1)
    return source


def integrate_local_premium_chat_translation_runtime(source: str) -> str:
    """Use local Premium when evaluating the per-chat translation state."""
    old = '''                    let isPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                    |> map { peer -> Bool in
                        return peer?.isPremium ?? false
                    } |> distinctUntilChanged
'''
    new = '''                    let isPremium = combineLatest(
                        context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
                    )
                    |> map { peer, localPremium -> Bool in
                        return (peer?.isPremium ?? false) || localPremium
                    } |> distinctUntilChanged
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique chat translation Premium signal")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find chat translation SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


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

    old_v2_story_gate = '''        let preferHighQualityStories: Signal<Bool, NoError> = combineLatest(
            context.sharedContext.automaticMediaDownloadSettings
            |> map { settings in
                return settings.highQualityStories
            }
            |> distinctUntilChanged,
            context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
        )
        |> map { setting, peer -> Bool in
            let isPremium = peer?.isPremium ?? false
            return setting && isPremium
        }
'''
    new_v2_story_gate = '''        let preferHighQualityStories: Signal<Bool, NoError> = combineLatest(
            context.sharedContext.automaticMediaDownloadSettings
            |> map { settings in
                return settings.highQualityStories
            }
            |> distinctUntilChanged,
            context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
            ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
        )
        |> map { setting, peer, localPremium -> Bool in
            let isPremium = (peer?.isPremium ?? false) || localPremium
            return setting && isPremium
        }
'''
    if new_v2_story_gate not in source and old_v2_story_gate in source:
        if source.count(old_v2_story_gate) != 1:
            raise SystemExit("Could not find unique V2 high-quality stories Premium gate")
        source = source.replace(old_v2_story_gate, new_v2_story_gate, 1)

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
    previous_context_gate = "        let isPremium = chatPresentationInterfaceState.isPremium" + "\n"
    new_context_gate = "        let isPremium = chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium" + "\n"
    if new_context_gate not in source:
        if source.count(old_context_gate) == 1:
            source = source.replace(old_context_gate, new_context_gate, 1)
        elif source.count(previous_context_gate) == 1:
            source = source.replace(previous_context_gate, new_context_gate, 1)
        elif old_context_gate in source or previous_context_gate in source:
            raise SystemExit("Could not find unique message context-menu Premium gate")
    old_premium_sticker_favorite_gate = "            if !isPremiumSticker || chatPresentationInterfaceState.isPremium {"
    new_premium_sticker_favorite_gate = "            if !isPremiumSticker || isPremium {"
    if new_premium_sticker_favorite_gate not in source and old_premium_sticker_favorite_gate in source:
        if source.count(old_premium_sticker_favorite_gate) != 1:
            raise SystemExit("Could not find unique Premium sticker favorite context-menu gate")
        source = source.replace(old_premium_sticker_favorite_gate, new_premium_sticker_favorite_gate, 1)
    old_sponsored_hide_premium_gate = "            if !chatPresentationInterfaceState.isPremium && !premiumConfiguration.isPremiumDisabled {"
    new_sponsored_hide_premium_gate = "            if !chatPresentationInterfaceState.isPremium && !AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium && !premiumConfiguration.isPremiumDisabled {"
    if new_sponsored_hide_premium_gate not in source and old_sponsored_hide_premium_gate in source:
        if source.count(old_sponsored_hide_premium_gate) != 1:
            raise SystemExit("Could not find unique sponsored-message Premium hide gate")
        source = source.replace(old_sponsored_hide_premium_gate, new_sponsored_hide_premium_gate, 1)
    return source


def integrate_local_premium_news_tab_signal(source: str) -> str:
    """Keep the Premium news tab reactive to the account-local Premium toggle."""
    old = '''        let isPremiumSignal = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
        |> map { peer -> Bool in
            return peer?.isPremium ?? false
        }
        |> distinctUntilChanged
'''
    new = '''        let isPremiumSignal = combineLatest(
            context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
            ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
        )
        |> map { peer, localPremium -> Bool in
            return (peer?.isPremium ?? false) || localPremium
        }
        |> distinctUntilChanged
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique ApplicationContext Premium news-tab signal")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ApplicationContext SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_news_feed_views(chat_source: str, title_source: str, application_source: str) -> tuple[str, str, str]:
    """Use account-local Premium for News-feed client presentation and initial root-tab state."""
    old_initial = "self.showNewsTab = isNewsFeedEnabled(appConfiguration: context.currentAppConfiguration.with { $0 }, isPremium: context.isPremium)"
    new_initial = "self.showNewsTab = isNewsFeedEnabled(appConfiguration: context.currentAppConfiguration.with { $0 }, isPremium: context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64()))"
    if new_initial not in application_source:
        if application_source.count(old_initial) != 1:
            raise SystemExit("Could not find initial News-tab Premium gate")
        application_source = application_source.replace(old_initial, new_initial, 1)

    old_chat = "featureEnabled: isNewsFeedEnabled(appConfiguration: context.currentAppConfiguration.with { $0 }, isPremium: context.isPremium)"
    new_chat = "featureEnabled: isNewsFeedEnabled(appConfiguration: context.currentAppConfiguration.with { $0 }, isPremium: context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64()))"
    if new_chat not in chat_source:
        if chat_source.count(old_chat) != 1:
            raise SystemExit("Could not find unique chat News-feed Premium presentation gate")
        chat_source = chat_source.replace(old_chat, new_chat, 1)

    old_title = "isNewsFeedEnabled(appConfiguration: component.context.currentAppConfiguration.with { $0 }, isPremium: component.context.isPremium)"
    new_title = "isNewsFeedEnabled(appConfiguration: component.context.currentAppConfiguration.with { $0 }, isPremium: component.context.isPremium || ayuGramIsLocalPremium(accountPeerId: component.context.account.peerId.toInt64()))"
    if new_title not in title_source:
        if title_source.count(old_title) != 1:
            raise SystemExit("Could not find unique chat-title News-feed Premium presentation gate")
        title_source = title_source.replace(old_title, new_title, 1)
    return chat_source, title_source, application_source


def integrate_logout_local_data_cleanup(source: str, logout_calls: tuple[tuple[str, str], ...]) -> str:
    """Clear account-scoped AyuGram data immediately before Telegram removes a local account."""
    for call, account_peer_expression in logout_calls:
        cleanup = f"AyuGramLocalFilterStore(accountPeerId: {account_peer_expression}.toInt64()).clearAccountData()"
        lines = source.splitlines(keepends=True)
        matches = [index for index, line in enumerate(lines) if call in line]
        if len(matches) == 1 and matches[0] > 0 and cleanup in lines[matches[0] - 1]:
            continue
        if len(matches) != 1:
            raise SystemExit(f"Could not find unique logout call for AyuGram local-data cleanup: {call}")
        index = matches[0]
        indentation = lines[index][:len(lines[index]) - len(lines[index].lstrip())]
        lines.insert(index, indentation + cleanup + "\n")
        source = "".join(lines)
    if "AyuGramLocalFilterStore(" in source and "import SettingsModel\n" not in source:
        anchor = "import TelegramCore\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find unique SettingsModel import point for logout cleanup")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_sponsored_ad_visibility(source: str) -> str:
    """Apply the account-local sponsored-message preference to dynamic chat ads as well."""
    anchor = """        self.adMessagesDisposable = (adMessages
        |> deliverOnMainQueue).startStrict(next: { [weak self] interPostInterval, messages, _, _ in
"""
    replacement = """        let localFilterStore = AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64())
        let localConfiguration = Signal<AyuGramLocalFilterConfiguration, NoError> { subscriber in
            subscriber.putNext(localFilterStore.load())
            let observer = NotificationCenter.default.addObserver(forName: .ayuGramLocalFilterConfigurationDidChange, object: nil, queue: nil) { _ in
                subscriber.putNext(localFilterStore.load())
            }
            return ActionDisposable {
                NotificationCenter.default.removeObserver(observer)
            }
        }
        self.adMessagesDisposable = (combineLatest(queue: .mainQueue(), adMessages, localConfiguration)
        |> map { adState, configuration -> (interPostInterval: Int32?, messages: [Message], startDelay: Int32?, betweenDelay: Int32?) in
            let messages = configuration.hideSponsoredMessages ? adState.messages.filter { $0.adAttribute == nil } : adState.messages
            return (adState.interPostInterval, messages, adState.startDelay, adState.betweenDelay)
        }
        |> deliverOnMainQueue).startStrict(next: { [weak self] interPostInterval, messages, _, _ in
"""
    if replacement in source:
        return source
    if source.count(anchor) != 1:
        raise SystemExit("Could not find unique dynamic sponsored-message signal insertion point")
    return source.replace(anchor, replacement, 1)


def integrate_local_premium_initial_account_limits(source: str) -> str:
    """Seed newly added account contexts and one-time account defaults with local Premium."""
    old = "                                    let isPremium = accountPeer?.isPremium ?? false\n"
    new = "                                    let isPremium = (accountPeer?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: account.peerId.toInt64()).load().localPremium\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique initial account Premium limit selector")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find SharedAccountContext SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    old_default = "                if user.isPremium {\n                    let _ = updateMediaDownloadSettingsInteractively(accountManager: self.accountManager, { settings in\n"
    new_default = "                if user.isPremium || AyuGramLocalFilterStore(accountPeerId: primary.account.peerId.toInt64()).load().localPremium {\n                    let _ = updateMediaDownloadSettingsInteractively(accountManager: self.accountManager, { settings in\n"
    if new_default not in source:
        if source.count(old_default) != 1:
            raise SystemExit("Could not find unique one-time Premium media preference default")
        source = source.replace(old_default, new_default, 1)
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


def integrate_local_premium_peer_info_limits(source: str) -> str:
    """Use account-local Premium for the active account's profile limits and metadata."""
    old_signal = '''        context.engine.data.get(
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
        ),
        hasPassword,
'''
    new_signal = '''        context.engine.data.get(
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
        ),
        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64()),
        hasPassword,
'''
    if new_signal not in source:
        if source.count(old_signal) != 1:
            raise SystemExit("Could not find unique PeerInfoData Premium limits signal")
        source = source.replace(old_signal, new_signal, 1)

    old_closure = "suggestions, limits, hasPassword, isPowerSavingEnabled"
    new_closure = "suggestions, limits, localPremiumForLimits, hasPassword, isPowerSavingEnabled"
    if new_closure not in source:
        if source.count(old_closure) != 1:
            raise SystemExit("Could not find unique PeerInfoData limits closure arguments")
        source = source.replace(old_closure, new_closure, 1)

    old_peer = '''        let peer = peerView.peers[peerId]
        let globalSettings = TelegramGlobalSettings(
'''
    new_peer = '''        let peer = peerView.peers[peerId]
        let effectiveAccountPremium = (peer?.isPremium ?? false) || localPremiumForLimits
        let globalSettings = TelegramGlobalSettings(
'''
    if new_peer not in source:
        if source.count(old_peer) != 1:
            raise SystemExit("Could not find unique PeerInfoData profile peer mapping")
        source = source.replace(old_peer, new_peer, 1)

    old_limits = "            userLimits: peer?.isPremium == true ? limits.1 : limits.0,\n"
    new_limits = "            userLimits: effectiveAccountPremium ? limits.1 : limits.0,\n"
    if new_limits not in source:
        if source.count(old_limits) != 1:
            raise SystemExit("Could not find unique PeerInfoData Premium user limits selector")
        source = source.replace(old_limits, new_limits, 1)

    old_account_premium = "            accountIsPremium: peer?.isPremium ?? false,\n"
    new_account_premium = "            accountIsPremium: effectiveAccountPremium,\n"
    if new_account_premium not in source:
        if source.count(old_account_premium) != 1:
            raise SystemExit("Could not find unique PeerInfoData Premium metadata field")
        source = source.replace(old_account_premium, new_account_premium, 1)
    return source


def integrate_local_premium_create_bot_gate(source: str) -> str:
    """Keep the create-bot presentation gate aligned with the account's effective Premium state."""
    old = '''                self.isPremiumDisposable = (component.context.engine.data.subscribe(
                    TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)
                )
                |> map { peer -> Bool in
                    return peer?.isPremium ?? false
                }
'''
    new = '''                self.isPremiumDisposable = (combineLatest(
                    component.context.engine.data.subscribe(
                        TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)
                    ),
                    ayuGramLocalPremiumSignal(accountPeerId: component.context.account.peerId.toInt64())
                )
                |> map { peer, localPremium -> Bool in
                    return (peer?.isPremium ?? false) || localPremium
                }
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique CreateBotScreen Premium subscription")
        source = source.replace(old, new, 1)
    old_error_limit = "                        let isPremium = (await component.context.engine.data.get(\n                            TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)\n                        ).get())?.isPremium ?? false\n"
    new_error_limit = "                        let serverIsPremium = (await component.context.engine.data.get(\n                            TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)\n                        ).get())?.isPremium ?? false\n                        let isPremium = serverIsPremium || component.context.isPremium || ayuGramIsLocalPremium(accountPeerId: component.context.account.peerId.toInt64())\n"
    if new_error_limit not in source:
        legacy_error_limit = "                        let serverIsPremium = (await component.context.engine.data.get(\n                            TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)\n                        ).get())?.isPremium ?? false\n                        let isPremium = serverIsPremium || component.context.isPremium\n"
        if source.count(old_error_limit) == 1:
            source = source.replace(old_error_limit, new_error_limit, 1)
        elif source.count(legacy_error_limit) == 1:
            source = source.replace(legacy_error_limit, new_error_limit, 1)
        else:
            raise SystemExit("Could not find unique CreateBotScreen server-limit fallback")
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find CreateBotScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_media_editor_gates(source: str) -> str:
    """Keep story-editor Premium presentation checks aligned with the account-local setting."""
    old_subscription = '''            self.isPremiumDisposable = (context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> deliverOnMainQueue).start(next: { [weak self] peer in
                if let self {
                    self.isPremium = peer?.isPremium ?? false
'''
    new_subscription = '''            self.isPremiumDisposable = (combineLatest(
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
            )
            |> deliverOnMainQueue).start(next: { [weak self] peer, localPremium in
                if let self {
                    self.isPremium = (peer?.isPremium ?? false) || localPremium
'''
    if new_subscription not in source:
        if source.count(old_subscription) != 1:
            raise SystemExit("Could not find unique MediaEditorScreen Premium subscription")
        source = source.replace(old_subscription, new_subscription, 1)

    old_post_intro = "                        let isPremium = peer?.isPremium ?? false\n"
    new_post_intro = '''                        let localPremium = AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium
                        let isPremium = (peer?.isPremium ?? false) || localPremium
'''
    if new_post_intro not in source:
        if source.count(old_post_intro) != 1:
            raise SystemExit("Could not find unique MediaEditorScreen post-intro Premium check")
        source = source.replace(old_post_intro, new_post_intro, 1)

    old_story_privacy_signal = '''                self.context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: self.context.account.peerId))
            ).start(next: { [weak self] state, peer in
'''
    new_story_privacy_signal = '''                self.context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: self.context.account.peerId)),
                ayuGramLocalPremiumSignal(accountPeerId: self.context.account.peerId.toInt64())
            ).start(next: { [weak self] state, peer, localPremium in
'''
    if new_story_privacy_signal not in source:
        if source.count(old_story_privacy_signal) != 1:
            raise SystemExit("Could not find unique MediaEditorScreen Story privacy signal")
        source = source.replace(old_story_privacy_signal, new_story_privacy_signal, 1)

    old_story_timeout = "if case let .user(user) = peer, !user.isPremium && privacy.timeout != 86400 {"
    previous_story_timeout = "if case let .user(user) = peer, !user.isPremium && !self.context.isPremium && privacy.timeout != 86400 {"
    new_story_timeout = "if case let .user(user) = peer, !user.isPremium && !localPremium && privacy.timeout != 86400 {"
    if new_story_timeout not in source:
        if source.count(previous_story_timeout) == 1:
            source = source.replace(previous_story_timeout, new_story_timeout, 1)
        elif source.count(old_story_timeout) == 1:
            source = source.replace(old_story_timeout, new_story_timeout, 1)
        else:
            raise SystemExit("Could not find unique MediaEditorScreen story timeout Premium gate")

    old_caption_limit = "self.presentCaptionLimitPremiumSuggestion(isPremium: peer?.isPremium ?? false)"
    previous_caption_limit = "self.presentCaptionLimitPremiumSuggestion(isPremium: (peer?.isPremium ?? false) || self.context.isPremium)"
    new_caption_limit = "self.presentCaptionLimitPremiumSuggestion(isPremium: (peer?.isPremium ?? false) || self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)"
    if new_caption_limit not in source:
        if source.count(previous_caption_limit) == 1:
            source = source.replace(previous_caption_limit, new_caption_limit, 1)
        elif source.count(old_caption_limit) == 1:
            source = source.replace(old_caption_limit, new_caption_limit, 1)
        else:
            raise SystemExit("Could not find unique MediaEditorScreen story caption Premium gate")

    old_reaction_suggestion = "            if context.isPremium {\n"
    new_reaction_suggestion = "            if context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium {\n"
    if new_reaction_suggestion not in source:
        if source.count(old_reaction_suggestion) != 1:
            raise SystemExit("Could not find unique MediaEditorScreen reaction-limit Premium presentation")
        source = source.replace(old_reaction_suggestion, new_reaction_suggestion, 1)

    old_completion_gate = "        if !self.context.isPremium {\n            let entities = self.node.entitiesView.entities.filter { !($0 is DrawingMediaEntity) }"
    new_completion_gate = "        if !self.context.isPremium && !AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium {\n            let entities = self.node.entitiesView.entities.filter { !($0 is DrawingMediaEntity) }"
    if new_completion_gate not in source:
        if source.count(old_completion_gate) != 1:
            raise SystemExit("Could not find unique MediaEditorScreen custom reaction completion gate")
        source = source.replace(old_completion_gate, new_completion_gate, 1)

    media_editor_premium_replacements = {
        "controller.presentCaptionLimitPremiumSuggestion(isPremium: controller.context.isPremium)":
            "controller.presentCaptionLimitPremiumSuggestion(isPremium: controller.context.isPremium || AyuGramLocalFilterStore(accountPeerId: controller.context.account.peerId.toInt64()).load().localPremium)",
        "guard self.context.isPremium else {":
            "guard self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium else {",
        "        if self.context.isPremium {\n            items.append(.action(ContextMenuActionItem(text: presentationData.strings.MediaEditor_Shortcut_Link":
            "        if self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium {\n            items.append(.action(ContextMenuActionItem(text: presentationData.strings.MediaEditor_Shortcut_Link",
        "let hasPremium = self.context.isPremium":
            "let hasPremium = self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium",
    }
    for old, new in media_editor_premium_replacements.items():
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not uniquely find MediaEditorScreen local Premium gate: {old}")
            source = source.replace(old, new, 1)

    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find MediaEditorScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_camera_story_gate(source: str) -> str:
    """Keep CameraScreen's post-Premium story availability UI in sync with account-local Premium."""
    old = "                            let isPremium = peer?.isPremium ?? false\n"
    previous = "                            let isPremium = (peer?.isPremium ?? false) || context.isPremium\n"
    new = "                            let isPremium = (peer?.isPremium ?? false) || context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())\n"
    if new not in source:
        if source.count(previous) == 1:
            source = source.replace(previous, new, 1)
        elif source.count(old) == 1:
            source = source.replace(old, new, 1)
        else:
            raise SystemExit("Could not find unique CameraScreen post-intro Premium check")
    return source


def integrate_local_premium_chat_list_v2_story_stealth(source: str) -> str:
    """Use account-local Premium for the V2 chat-list's anonymous story-view action."""
    old_expression = "self.context.isPremium"
    new_expression = "self.context.isPremium || ayuGramIsLocalPremium(accountPeerId: self.context.account.peerId.toInt64())"
    if source.count(old_expression) == 2 and new_expression not in source:
        source = source.replace(old_expression, new_expression)
    if source.count(new_expression) != 2 or "Chat/Context Menu/EyeLocked" not in source:
        raise SystemExit("Could not integrate both V2 story stealth Premium checks")
    return source


def integrate_local_premium_story_caption_entities(source: str) -> str:
    """Allow the account owner to retain Premium story-caption entities with local Premium."""
    old = "if !component.slice.effectivePeer.isService && !component.slice.effectivePeer.isPremium {"
    new = "if !component.slice.effectivePeer.isService && !(component.slice.effectivePeer.isPremium || (component.slice.effectivePeer.id == component.context.account.peerId && ayuGramIsLocalPremium(accountPeerId: component.context.account.peerId.toInt64()))) {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique StoryItemSetContainerComponent Premium caption gate")
        source = source.replace(old, new, 1)
    return source

def integrate_local_premium_recommended_peers_gate(source: str) -> str:
    """Use effective account Premium for peer recommendation limits and presentation."""
    old = "            context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))\n            |> map { peer -> Bool in\n                return peer?.isPremium ?? false\n            }\n"
    new = "            combineLatest(\n                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),\n                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n            )\n            |> map { peer, localPremium -> Bool in\n                return (peer?.isPremium ?? false) || localPremium\n            }\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique recommended peers Premium signal")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_old_channels_limits(source: str) -> str:
    """Use account-local Premium when presenting archive-of-old-channels limits."""
    old_combine = '''        context.engine.data.get(
            TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
        )
'''
    new_combine = '''        context.engine.data.get(
            TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
        ),
        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
'''
    old_map = "|> map { presentationData, state, peers, limits -> (ItemListControllerState, (ItemListNodeState, Any)) in"
    new_map = "|> map { presentationData, state, peers, limits, localPremium -> (ItemListControllerState, (ItemListNodeState, Any)) in"
    old_premium = "        let isPremium = accountPeer?.isPremium ?? false\n"
    new_premium = "        let isPremium = (accountPeer?.isPremium ?? false) || localPremium\n"
    if new_combine not in source:
        if source.count(old_combine) != 1 or source.count(old_map) != 1 or source.count(old_premium) != 1:
            raise SystemExit("Could not find unique OldChannelsController Premium integration points")
        source = source.replace(old_combine, new_combine, 1)
        source = source.replace(old_map, new_map, 1)
        source = source.replace(old_premium, new_premium, 1)
    return source

def integrate_local_premium_story_send_as(source: str) -> str:
    """Use effective account Premium for the Story composer send-as selector."""
    old = "                component.context.engine.peers.liveStorySendAsAvailablePeers(peerId: peerId)\n            ).startStrict(next: { [weak self, weak view] accountPeer, peers in\n"
    new = "                component.context.engine.peers.liveStorySendAsAvailablePeers(peerId: peerId),\n                ayuGramLocalPremiumSignal(accountPeerId: component.context.account.peerId.toInt64())\n            ).startStrict(next: { [weak self, weak view] accountPeer, peers, localPremium in\n"
    old_premium = "                let isPremium = accountPeer.isPremium\n"
    new_premium = "                let isPremium = accountPeer.isPremium || localPremium\n"
    if new not in source:
        if source.count(old) != 1 or source.count(old_premium) != 1:
            raise SystemExit("Could not find unique Story send-as Premium integration points")
        source = source.replace(old, new, 1)
        source = source.replace(old_premium, new_premium, 1)
    return source


def integrate_local_premium_entity_keyboard(source: str) -> str:
    """Apply account-local Premium to native emoji/sticker picker availability gates."""
    old_editor_gate = "if !file.isPremiumSticker {"
    local_editor_gate = "if !file.isPremiumSticker || hasPremium {"
    if local_editor_gate not in source and old_editor_gate in source:
        if source.count(old_editor_gate) != 1:
            raise SystemExit("Could not find unique premium-sticker editor action gate")
        source = source.replace(old_editor_gate, local_editor_gate, 1)
    custom_emoji_old = '''                    return context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)) |> map { peer -> Bool in
                        var hasPremium = false
                        if case let .user(user) = peer, user.isPremium {
                            hasPremium = true
                        }
                        return hasPremium
                    }
'''
    custom_emoji_new = '''                    return ChatEntityKeyboardInputNode.hasPremium(context: context, chatPeerId: nil, premiumIfSavedMessages: false)
'''
    if custom_emoji_old in source:
        source = source.replace(custom_emoji_old, custom_emoji_new, 1)
    sticker_old = '''                        context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)) |> map { peer -> Bool in
                            var hasPremium = false
                            if case let .user(user) = peer, user.isPremium {
                                hasPremium = true
                            }
                            return hasPremium
                        },
'''
    sticker_new = '''                        ChatEntityKeyboardInputNode.hasPremium(context: context, chatPeerId: nil, premiumIfSavedMessages: false),
'''
    if sticker_old in source:
        source = source.replace(sticker_old, sticker_new, 1)
    direct_old = '''                        let hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                        |> map { peer -> Bool in
                            guard case let .user(user) = peer else {
                                return false
                            }
                            return user.isPremium
                        }
                        |> distinctUntilChanged
'''
    direct_new = '''                        let hasPremium = ChatEntityKeyboardInputNode.hasPremium(context: context, chatPeerId: nil, premiumIfSavedMessages: false)
'''
    if direct_old in source:
        source = source.replace(direct_old, direct_new, 1)
    unused_account_peer_id = "                let accountPeerId = context.account.peerId\n                let chatPeerId = strongSelf.chatPeerId\n"
    if unused_account_peer_id in source and direct_new in source:
        source = source.replace(unused_account_peer_id, "                let chatPeerId = strongSelf.chatPeerId\n", 1)
    has_direct_gate = direct_new in source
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
        return source.replace("Self.hasPremium(context:", "ChatEntityKeyboardInputNode.hasPremium(context:")
    if old not in source and has_direct_gate:
        return source.replace("Self.hasPremium(context:", "ChatEntityKeyboardInputNode.hasPremium(context:")
    if source.count(old) != 1:
        raise SystemExit("Could not find unique ChatEntityKeyboardInputNode Premium signal")
    source = source.replace(old, new, 1)
    # This call also appears in a gesture-recognizer closure whose `Self`
    # resolves to the closure's inferred type under the pinned Swift toolchain.
    # Use the declaring type explicitly for every helper call in this source.
    return source


def integrate_local_premium_emoji_search(source: str) -> str:
    """Include the local Premium setting when filtering premium emoji search results."""
    import_anchor = "import ChatControllerInteraction\n"
    if "import SettingsModel\n" not in source:
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find emoji search SettingsModel import anchor")
        source = source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)

    old = '''            let hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
            |> distinctUntilChanged
'''
    new = '''            let hasPremium = combineLatest(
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
        raise SystemExit("Could not find unique premium emoji search gate")
    return source.replace(old, new, 1)


def integrate_local_premium_own_profile_badge(source: str) -> str:
    """Show the account-local Premium badge on the owner's profile only."""
    old_icon = """            } else if peer.isPremium && !premiumConfiguration.isPremiumDisabled && (peer.id != self.context.account.peerId || self.isSettings || self.isMyProfile) {
                credibilityIcon = .premium
"""
    new_icon = """            } else if (peer.isPremium || (peer.id == self.context.account.peerId && AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)) && !premiumConfiguration.isPremiumDisabled && (peer.id != self.context.account.peerId || self.isSettings || self.isMyProfile) {
                credibilityIcon = .premium
"""
    if new_icon not in source:
        if source.count(old_icon) != 1:
            raise SystemExit("Could not find unique own-profile Premium badge condition")
        source = source.replace(old_icon, new_icon, 1)

    old_title = "            isPremium = peer.isPremium\n"
    new_title = "            isPremium = peer.isPremium || (peer.id == self.context.account.peerId && AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)\n"
    if new_title not in source:
        if source.count(old_title) != 1:
            raise SystemExit("Could not find unique profile Premium title state")
        source = source.replace(old_title, new_title, 1)
    return source


def integrate_local_premium_chat_text_input_preview(source: str) -> str:
    """Use account-local Premium when deciding whether to show premium emoji/sticker previews."""
    old = '''        return context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId))
        |> map { peer -> Bool in
            var hasPremium = false
            if case let .user(user) = peer, user.isPremium {
                hasPremium = true
            }
            return hasPremium
        }
'''
    new = '''        return combineLatest(
            context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)),
            ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())
        )
        |> map { peer, localPremium -> Bool in
            var hasPremium = localPremium
            if case let .user(user) = peer, user.isPremium {
                hasPremium = true
            }
            return hasPremium
        }
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique ChatTextInputPanelNode Premium preview gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatTextInputPanelNode SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_story_high_quality(source: str) -> str:
    """Use account-local Premium for preferred high-quality story prefetch/display signals."""
    starts = list(re.finditer(r"let preferHighQualityStories: Signal<Bool, NoError> = combineLatest\(", source))
    if not starts:
        raise SystemExit("Could not find StoryChatContent high-quality story preference signals")
    output = source
    for start in reversed(starts):
        map_start = output.find("|> map { setting, peer -> Bool in", start.start())
        if map_start < 0:
            map_start = output.find("|> map { setting, peer, localPremium -> Bool in", start.start())
        block_end = output.find("|> distinctUntilChanged", map_start) if map_start >= 0 else -1
        if block_end < 0:
            raise SystemExit("Could not find StoryChatContent high-quality story signal terminator")
        block = output[start.start():block_end]
        if "ayuGramLocalPremiumSignal(" in block:
            continue
        peer_signal = re.compile(
            r"(context\.engine\.data\.subscribe\(\s*"
            r"TelegramEngine\.EngineData\.Item\.Peer\.Peer\(id: context\.account\.peerId\)\s*\)\s*)"
            r"\n(?P<indent>[ \t]*)\)"
        )
        block, signal_count = peer_signal.subn(
            lambda match: match.group(1) + ",\n" + match.group("indent") + "    "
            + "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n"
            + match.group("indent") + ")",
            block,
            count=1,
        )
        if signal_count != 1:
            raise SystemExit("Could not find StoryChatContent account Premium signal insertion point")
        map_pattern = re.compile(
            r"(?m)^([ \t]*)\|> map \{ setting, peer -> Bool in\n"
            r"[ \t]*let isPremium = peer\?\.isPremium \?\? false\n"
            r"[ \t]*return setting && isPremium\n[ \t]*\}"
        )
        block, map_count = map_pattern.subn(
            lambda match: match.group(1) + "|> map { setting, peer, localPremium -> Bool in\n"
            + match.group(1) + "    let isPremium = (peer?.isPremium ?? false) || localPremium\n"
            + match.group(1) + "    return setting && isPremium\n"
            + match.group(1) + "}",
            block,
            count=1,
        )
        if map_count != 1:
            raise SystemExit("Could not find StoryChatContent high-quality Premium map")
        output = output[:start.start()] + block + output[block_end:]
    if "import SettingsModel\n" not in output:
        anchor = "import AccountContext\n"
        if output.count(anchor) < 1:
            raise SystemExit("Could not find StoryChatContent SettingsModel import point")
        output = output.replace(anchor, anchor + "import SettingsModel\n", 1)
    return output


def integrate_local_premium_text_processing(source: str, build: str) -> tuple[str, str]:
    """Use the account-local setting for AI text-style limits and message-effect UI."""
    old = "return user.isPremium\n"
    previous = "return user.isPremium || component.context.isPremium\n"
    new = "return user.isPremium || component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium\n"
    if source.count(new) < 2:
        if source.count(old) == 2:
            source = source.replace(old, new)
        elif source.count(previous) == 2:
            source = source.replace(previous, new)
        else:
            raise SystemExit("Could not find both TextProcessingScreen account Premium checks")
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find TextProcessingScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find TextProcessingScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_avatar_editor(source: str) -> str:
    """Apply account-local Premium UI access to avatar backgrounds and sticker avatars."""
    if "var ayuGramLocalPremium = false" not in source:
        anchor = "        var selectedFile: TelegramMediaFile?\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find AvatarEditorScreen state properties")
        source = source.replace(anchor, anchor + "        var ayuGramLocalPremium = false\n", 1)

    if "private var ayuGramLocalPremiumDisposable: Disposable?" not in source:
        anchor = "        private var fileDisposable: Disposable?\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find AvatarEditorScreen state disposable")
        source = source.replace(anchor, anchor + "        private var ayuGramLocalPremiumDisposable: Disposable?\n", 1)

    subscription = '''            self.ayuGramLocalPremiumDisposable = (ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
            |> deliverOnMainQueue).start(next: { [weak self] value in
                guard let self, self.ayuGramLocalPremium != value else {
                    return
                }
                self.ayuGramLocalPremium = value
                self.updated(transition: .immediate)
            })
'''
    if subscription not in source:
        anchor = "            super.init()\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find AvatarEditorScreen state initialization point")
        source = source.replace(anchor, anchor + "\n" + subscription, 1)

    dispose = "            self.ayuGramLocalPremiumDisposable?.dispose()\n"
    if dispose not in source:
        anchor = "            self.fileDisposable?.dispose()\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find AvatarEditorScreen state deinit")
        source = source.replace(anchor, anchor + dispose, 1)

    source = source.replace("isPremium: component.context.isPremium,", "isPremium: component.context.isPremium || state.ayuGramLocalPremium,")
    source = source.replace("!component.context.isPremium {", "!(component.context.isPremium || state.ayuGramLocalPremium) {")
    source = source.replace("if !component.context.isPremium && isLocked {", "if !(component.context.isPremium || state.ayuGramLocalPremium) && isLocked {")
    if "ayuGramLocalPremiumSignal(accountPeerId:" not in source or "!component.context.isPremium {" in source:
        raise SystemExit("AvatarEditorScreen local Premium integration was incomplete")
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find AvatarEditorScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_attachment_actions(source: str) -> str:
    """Expose Premium-gated quick replies, todo UI, and rich-text emoji insertion locally."""
    single_replacements = {
        "if context.isPremium, shortcutMessageList.items.count > 0, let user = peer as? TelegramUser, user.botInfo == nil {":
            "if (context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium), shortcutMessageList.items.count > 0, let user = peer as? TelegramUser, user.botInfo == nil {",
        "guard self.context.isPremium else {":
            "guard self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium else {",
    }
    for old, new in single_replacements.items():
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not uniquely find ChatControllerOpenAttachmentMenu Premium gate: {old}")
            source = source.replace(old, new, 1)
    old_strong = "if strongSelf.context.isPremium {"
    new_strong = "if strongSelf.context.isPremium || AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium {"
    if source.count(new_strong) != 2:
        if source.count(old_strong) != 2:
            raise SystemExit("Could not find both ChatControllerOpenAttachmentMenu strongSelf Premium gates")
        source = source.replace(old_strong, new_strong)
    return source


def integrate_local_premium_todo_send_gate(source: str) -> str:
    """Use account-local Premium for the chat-level todo creation paywall presentation."""
    old = "if !self.context.isPremium {\n                let controller = UndoOverlayController(\n                    presentationData: self.presentationData,\n                    content: .premiumPaywall(title: nil, text: self.presentationData.strings.Chat_Todo_PremiumRequired"
    new = "if !(self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) {\n                let controller = UndoOverlayController(\n                    presentationData: self.presentationData,\n                    content: .premiumPaywall(title: nil, text: self.presentationData.strings.Chat_Todo_PremiumRequired"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique ChatController todo creation Premium paywall")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_rich_text_gate(source: str) -> str:
    """Use local Premium for rich-text and custom-emoji composition, while retaining Secret Chat limits."""
    old_gate = "if requiresRichContent && (isSecretChat || !self.context.isPremium) && !sendWithoutFormatting {"
    new_gate = "if requiresRichContent && (isSecretChat || !(self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)) && !sendWithoutFormatting {"
    if new_gate not in source:
        if source.count(old_gate) != 1:
            raise SystemExit("Could not find unique ChatControllerNode rich-text Premium gate")
        source = source.replace(old_gate, new_gate, 1)

    old_emoji = "if self.context.isPremium {"
    new_emoji = "if self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium {"
    if new_emoji not in source:
        if source.count(old_emoji) != 1:
            raise SystemExit("Could not find unique ChatControllerNode custom-emoji Premium gate")
        source = source.replace(old_emoji, new_emoji, 1)

    old_emoji_display = "file.isPremiumEmoji && !self.chatPresentationInterfaceState.isPremium && self.chatPresentationInterfaceState.chatLocation.peerId != self.context.account.peerId && !isPeerSpecific"
    new_emoji_display = "file.isPremiumEmoji && !(self.chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) && self.chatPresentationInterfaceState.chatLocation.peerId != self.context.account.peerId && !isPeerSpecific"
    if new_emoji_display not in source:
        if source.count(old_emoji_display) != 1:
            raise SystemExit("Could not find unique ChatControllerNode premium emoji display gate")
        source = source.replace(old_emoji_display, new_emoji_display, 1)

    old_translation_panel = "isPremium: self.chatPresentationInterfaceState.isPremium,"
    new_translation_panel = "isPremium: self.chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium,"
    if new_translation_panel not in source:
        if source.count(old_translation_panel) != 1:
            raise SystemExit("Could not find unique chat translation panel Premium state")
        source = source.replace(old_translation_panel, new_translation_panel, 1)

    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatControllerNode SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_sticker_link(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for adding a link from sticker media editing UI."""
    replacements = {
        "if controller.context.isPremium {":
            "if controller.context.isPremium || AyuGramLocalFilterStore(accountPeerId: controller.context.account.peerId.toInt64()).load().localPremium {",
        'iconName: self.context.isPremium ? "Media Editor/Link" : "Media Editor/LinkLocked",':
            'iconName: (self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) ? "Media Editor/Link" : "Media Editor/LinkLocked",',
    }
    for old, new in replacements.items():
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not uniquely find StickerPickerScreen local Premium source: {old}")
            source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find StickerPickerScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find StickerPickerScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_profile_notes(source: str) -> str:
    """Use account-local Premium when rendering formatted entities in personal profile notes."""
    old = "if context.isPremium {\n                        entities = generateTextEntities(note.text, enabledTypes: [.mention, .hashtag, .allUrl], currentEntities: entities)"
    new = "if context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium {\n                        entities = generateTextEntities(note.text, enabledTypes: [.mention, .hashtag, .allUrl], currentEntities: entities)"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique PeerInfoProfileItems personal note Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find PeerInfoProfileItems SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_wallpaper_gallery(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for profile wallpaper controls and set-for-both action."""
    replacements = {
        "doneButtonType = .setPeer(peer.compactDisplayTitle, self.context.isPremium)":
            "doneButtonType = .setPeer(peer.compactDisplayTitle, self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)",
        "if forBoth && !strongSelf.context.isPremium {":
            "if forBoth && !(strongSelf.context.isPremium || AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium) {",
    }
    for old, new in replacements.items():
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not uniquely find WallpaperGalleryController Premium source: {old}")
            source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find WallpaperGalleryController SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find WallpaperGalleryController SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_theme_accent(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for theme/profile accent-color wallpaper actions."""
    replacements = {
        "doneButtonType = .setPeer(peer.compactDisplayTitle, context.isPremium)":
            "doneButtonType = .setPeer(peer.compactDisplayTitle, context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)",
        "doneButtonType = .setPeer(peer.compactDisplayTitle, self.context.isPremium)":
            "doneButtonType = .setPeer(peer.compactDisplayTitle, self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)",
    }
    for old, new in replacements.items():
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not uniquely find ThemeAccentColorControllerNode Premium source: {old}")
            source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ThemeAccentColorControllerNode SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find ThemeAccentColorScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_copy_protection(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for copy-protection disable UI and presentation."""
    replacements = {
        "if component.context.isPremium {":
            "if component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium {",
        "if !self.context.isPremium {":
            "if !(self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) {",
    }
    for old, new in replacements.items():
        if new not in source:
            expected = 2 if old.startswith("if component.context") else 1
            if source.count(old) != expected:
                raise SystemExit(f"Could not find expected PeerCopyProtectionInfoScreen Premium source: {old}")
            source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find PeerCopyProtectionInfoScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find PeerCopyProtectionInfoScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_chat_todo_context_menu(source: str) -> str:
    """Use local Premium for the check/uncheck task actions in todo context menus."""
    old = "if !self.context.isPremium {"
    new = "if !(self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) {"
    if source.count(new) != 2:
        if source.count(old) != 2:
            raise SystemExit("Could not find both ChatControllerOpenTodoContextMenu Premium gates")
        source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatControllerOpenTodoContextMenu SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_profile_copy_protection(source: str) -> str:
    """Use local Premium for the profile-level disable-sharing action presentation."""
    old = "if !context.isPremium {"
    new = "if !(context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium) {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique ProfileChatSettingsHandler Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ProfileChatSettingsHandler SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_peer_copy_protection_action(source: str) -> str:
    """Use account-local Premium for the direct profile copy-protection action."""
    old = "if !self.context.isPremium {"
    new = "if !(self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique PeerInfoScreen copy-protection Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find PeerInfoScreenPerformButtonAction SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_account_name_color(source: str, build: str) -> tuple[str, str]:
    """Use local Premium when presenting account name-color changes."""
    old = "else if !component.context.isPremium {"
    new = "else if !(component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium) {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique UserAppearanceScreen account Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find UserAppearanceScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find PeerNameColorScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_gift_wear_action(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for the owned collectible-gift wear action."""
    old = "if self.context.isPremium {\n                            let _ = self.context.engine.accountData.setStarGiftStatus"
    new = "if self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium {\n                            let _ = self.context.engine.accountData.setStarGiftStatus"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique PeerInfoGiftsPaneNode gift-wear Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find PeerInfoGiftsPaneNode SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find PeerInfoVisualMediaPaneNode SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_owned_gift_badge(source: str, build: str) -> tuple[str, str]:
    """Show the account's local Premium mark in the owned collectible-gift presentation."""
    old = "if peer.id == component.context.account.peerId, peer.isPremium {"
    new = "if peer.id == component.context.account.peerId, (peer.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium) {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique owned gift Premium badge condition")
        source = source.replace(old, new, 1)
    replacements = {
        "canWear = component.context.isPremium":
            "canWear = component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium",
        "} else if !isChannelGift && !component.context.isPremium {":
            "} else if !isChannelGift && !(component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium) {",
    }
    for previous, updated in replacements.items():
        if updated not in source:
            if source.count(previous) != 1:
                raise SystemExit(f"Could not uniquely find owned GiftViewScreen Premium gate: {previous}")
            source = source.replace(previous, updated, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find GiftViewScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find GiftViewScreen SettingsModel dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_gift_options(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for premium-gift purchase presentation and limits."""
    replacements = {
        "if gift.flags.contains(.requiresPremium) && !component.context.isPremium && !((gift.availability?.resale ?? 0) > 0) {":
            "if gift.flags.contains(.requiresPremium) && !(component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium) && !((gift.availability?.resale ?? 0) > 0) {",
        "else if component.context.isPremium, let perUserLimit = gift.perUserLimit {":
            "else if (component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium), let perUserLimit = gift.perUserLimit {",
    }
    for old, new in replacements.items():
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not uniquely find GiftOptionsScreen local Premium gate: {old}")
            source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find GiftOptionsScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find GiftOptionsScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_forward_rich_text(source: str) -> str:
    """Use account-local Premium for the rich-text hide-senders option when forwarding."""
    replacements = {
        "guard !selfController.context.isPremium, !messageIds.isEmpty else {":
            "guard !(selfController.context.isPremium || AyuGramLocalFilterStore(accountPeerId: selfController.context.account.peerId.toInt64()).load().localPremium), !messageIds.isEmpty else {",
        "let isPremium = selfController.context.isPremium":
            "let isPremium = selfController.context.isPremium || AyuGramLocalFilterStore(accountPeerId: selfController.context.account.peerId.toInt64()).load().localPremium",
    }
    for old, new in replacements.items():
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not uniquely find ChatMessageActionOptions Premium source: {old}")
            source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatMessageActionOptions SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_forward_selection(source: str) -> str:
    """Use account-local Premium for selecting sender-hidden rich-text forwards."""
    old = "if hasRichMessages && !context.isPremium {"
    new = "if hasRichMessages && !(context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())) {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique PeerSelectionController rich-forward Premium gate")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_no_ads_action(source: str) -> str:
    """Use account-local Premium for the existing Telegram no-ads presentation action."""
    old = "if self.context.isPremium {"
    new = "if self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique ChatController no-ads Premium action")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_ad_close_action(source: str) -> str:
    """Expose Telegram's existing sponsored-message removal action to local Premium UI."""
    old = "if self.context.isPremium, let adAttribute = adMessage.adAttribute {"
    new = "if (self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium), let adAttribute = adMessage.adAttribute {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique ChatControllerNode ad-close Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatControllerNode SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_rich_text_attachment(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for rich-text editing controls, while preserving Secret Chat restrictions."""
    old = "component.context.isPremium"
    new = "(component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium)"
    if source.count(new) != 10:
        if source.count(old) != 10:
            raise SystemExit("Could not find all ten RichTextAttachmentScreen account Premium gates")
        source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find RichTextAttachmentScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find RichTextAttachmentScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_ads_info_remove(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for the sponsored-message removal action in AdsInfoScreen."""
    old = "if context.isPremium {\n                                    removeAd(adAttribute.opaqueId)"
    new = "if context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium {\n                                    removeAd(adAttribute.opaqueId)"
    if source.count(new) != 2:
        if source.count(old) != 2:
            raise SystemExit("Could not find both AdsInfoScreen remove-ad Premium gates")
        source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find AdsInfoScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find AdsInfoScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_chat_list_search_remove_ad(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for the sponsored-ad action in V2 chat-list search."""
    old = "if context.isPremium {\n                    self.present(UndoOverlayController(presentationData: self.presentationData, content: .actionSucceeded(title: nil, text: self.presentationData.strings.ReportAd_Hidden"
    new = "if context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium {\n                    self.present(UndoOverlayController(presentationData: self.presentationData, content: .actionSucceeded(title: nil, text: self.presentationData.strings.ReportAd_Hidden"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique V2 chat-list search remove-ad Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find V2 chat-list search SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find V2 chat-list search SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_message_action_limits(source: str) -> str:
    """Merge account-local Premium into reactive message-action availability data."""
    old_return = """    return engine.data.subscribe(
        TelegramEngine.EngineData.Item.Configuration.Limits(),
        EngineDataMap(Set(messageIds.map(\\.peerId)).map(TelegramEngine.EngineData.Item.Peer.Peer.init)),
        EngineDataMap(Set(messageIds).map(TelegramEngine.EngineData.Item.Messages.Message.init)),
        EngineDataMap(Set(messageIds.map(\\.peerId)).map(TelegramEngine.EngineData.Item.Peer.CopyProtectionEnabled.init)),
        EngineDataMap(Set(messageIds.map(\\.peerId)).map(TelegramEngine.EngineData.Item.Peer.MyCopyProtectionEnabled.init)),
        EngineDataMap(Set(messageIds.map(\\.peerId)).map(TelegramEngine.EngineData.Item.Peer.LinkedDiscussionPeerId.init)),
        TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)
    )
    |> take(keepUpdated ? Int.max : 1)
    |> map { limitsConfiguration, peerMap, messageMap, copyProtectionMap, myCopyProtectionMap, linkedDiscussionPeerIdMap, accountPeer -> ChatAvailableMessageActions in
        let isPremium: Bool
        if let accountPeer {
            isPremium = accountPeer.isPremium
        } else {
            isPremium = false
        }
"""
    new_return = """    return combineLatest(
        engine.data.subscribe(
            TelegramEngine.EngineData.Item.Configuration.Limits(),
            EngineDataMap(Set(messageIds.map(\\.peerId)).map(TelegramEngine.EngineData.Item.Peer.Peer.init)),
            EngineDataMap(Set(messageIds).map(TelegramEngine.EngineData.Item.Messages.Message.init)),
            EngineDataMap(Set(messageIds.map(\\.peerId)).map(TelegramEngine.EngineData.Item.Peer.CopyProtectionEnabled.init)),
            EngineDataMap(Set(messageIds.map(\\.peerId)).map(TelegramEngine.EngineData.Item.Peer.MyCopyProtectionEnabled.init)),
            EngineDataMap(Set(messageIds.map(\\.peerId)).map(TelegramEngine.EngineData.Item.Peer.LinkedDiscussionPeerId.init)),
            TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)
        ),
        ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())
    )
    |> take(keepUpdated ? Int.max : 1)
    |> map { values, localPremium -> ChatAvailableMessageActions in
        let (limitsConfiguration, peerMap, messageMap, copyProtectionMap, myCopyProtectionMap, linkedDiscussionPeerIdMap, accountPeer) = values
        let isPremium = (accountPeer?.isPremium ?? false) || localPremium
"""
    if new_return not in source:
        if source.count(old_return) != 1:
            raise SystemExit("Could not find unique chatAvailableMessageActionsImpl Premium source")
        source = source.replace(old_return, new_return, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatInterfaceStateContextMenus SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_reaction_context_menu(source: str) -> str:
    """Use account-local Premium for reaction-tag labels and custom-reaction UI gates."""
    old = "self.presentationInterfaceState.isPremium"
    new = "(self.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)"
    expected = 3
    if source.count(new) != expected:
        if source.count(old) != expected:
            raise SystemExit("Could not find all three reaction context-menu Premium gates")
        source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find reaction context-menu SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_reaction_tagging(source: str) -> str:
    """Allow account-local Premium to access client-side saved-message reaction tagging UI."""
    replacements = (
        (
            "if !strongSelf.presentationInterfaceState.isPremium {\n                    strongSelf.presentTagPremiumPaywall()",
            "if !(strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium) {\n                    strongSelf.presentTagPremiumPaywall()",
            "Could not locate the saved-message reaction-tag Premium gate",
        ),
        (
            "if !chatController.presentationInterfaceState.isPremium {\n        return nil",
            "if !(chatController.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: chatController.context.account.peerId.toInt64()).load().localPremium) {\n        return nil",
            "Could not locate the saved-message reaction-tag share UI gate",
        ),
        (
            "if !self.presentationInterfaceState.isPremium {\n                self.presentTagPremiumPaywall()",
            "if !(self.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) {\n                self.presentTagPremiumPaywall()",
            "Could not locate the saved-message reaction-tag context-menu gate",
        ),
    )
    matched = False
    for old, new, error in replacements:
        if new not in source:
            if old in source:
                if source.count(old) != 1:
                    raise SystemExit(error)
                source = source.replace(old, new, 1)
                matched = True
        else:
            matched = True
    if not matched:
        raise SystemExit("Could not find a supported reaction-tag Premium gate")
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find reaction-tag SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_chat_display_gates(source: str) -> str:
    """Merge account-local Premium into chat send-as, emoji display, and quick-reply UI gates."""
    old_send_as = "let isPremium = strongSelf.presentationInterfaceState.isPremium"
    new_send_as = "let isPremium = strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium"
    if source.count(new_send_as) != 2:
        if source.count(old_send_as) != 2:
            raise SystemExit("Could not find both ChatControllerLoadDisplayNode send-as Premium values")
        source = source.replace(old_send_as, new_send_as)

    old_emoji_gate = "file.isPremiumEmoji && !strongSelf.presentationInterfaceState.isPremium && strongSelf.chatLocation.peerId != strongSelf.context.account.peerId"
    new_emoji_gate = "file.isPremiumEmoji && !(strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium) && strongSelf.chatLocation.peerId != strongSelf.context.account.peerId"
    if new_emoji_gate not in source:
        if source.count(old_emoji_gate) != 1:
            raise SystemExit("Could not find ChatControllerLoadDisplayNode premium emoji display gate")
        source = source.replace(old_emoji_gate, new_emoji_gate, 1)

    old_quick_reply_gate = "if !self.presentationInterfaceState.isPremium {\n                let controller = PremiumIntroScreen(context: self.context, source: .settings)"
    new_quick_reply_gate = "if !(self.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) {\n                let controller = PremiumIntroScreen(context: self.context, source: .settings)"
    if new_quick_reply_gate not in source:
        if source.count(old_quick_reply_gate) != 1:
            raise SystemExit("Could not find quick-reply Premium client gate")
        source = source.replace(old_quick_reply_gate, new_quick_reply_gate, 1)

    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find chat display SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_chat_reaction_state(source: str) -> str:
    """Use effective Premium in reaction layout and local maximum-count guidance."""
    replacements = (
        (
            "isPremium: strongSelf.presentationInterfaceState.isPremium, forceInline: false",
            "isPremium: (strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium), forceInline: false",
            "Could not find inline reaction layout Premium value",
        ),
        (
            "if !strongSelf.presentationInterfaceState.isPremium && mappedUpdatedReactions.count > strongSelf.context.userLimits.maxReactionsPerMessage {",
            "if !(strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium) && mappedUpdatedReactions.count > strongSelf.context.userLimits.maxReactionsPerMessage {",
            "Could not find multiple-reaction limit guidance gate",
        ),
    )
    for old, new, error in replacements:
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(error)
            source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find reaction state SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_todo_bubble(source: str, build: str) -> tuple[str, str]:
    """Allow the todo bubble's local completion interaction for account-local Premium."""
    old = "node.isPremium = context.isPremium"
    new = "node.isPremium = context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find todo bubble Premium interaction state")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find todo bubble SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)

    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find todo bubble SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_profile_settings_rows(source: str) -> str:
    """Use account-local Premium for self-profile Settings rows without changing other users' badges."""
    signature = "func settingsItems(data: PeerInfoScreenData?, context: AccountContext, presentationData: PresentationData, interaction: PeerInfoInteraction, isExpanded: Bool) -> [(AnyHashable, [PeerInfoScreenItem])] {\n"
    local_value = "    let localPremium = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium\n"
    if local_value not in source:
        if source.count(signature) != 1:
            raise SystemExit("Could not find settingsItems Premium state insertion point")
        source = source.replace(signature, signature + local_value, 1)

    editing_signature = "func settingsEditingItems(data: PeerInfoScreenData?, state: PeerInfoState, context: AccountContext, presentationData: PresentationData, interaction: PeerInfoInteraction, isMyProfile: Bool) -> [(AnyHashable, [PeerInfoScreenItem])] {\n"
    if source.count(editing_signature) != 1:
        raise SystemExit("Could not find settingsEditingItems Premium state insertion point")
    editing_body_start = source.index(editing_signature) + len(editing_signature)
    next_function = source.find("\nfunc ", editing_body_start)
    editing_body_end = len(source) if next_function < 0 else next_function
    if local_value not in source[editing_body_start:editing_body_end]:
        source = source[:editing_body_start] + local_value + source[editing_body_start:]

    replacements = (
        (
            "if case let .user(peer) = data.peer, peer.isPremium || (peer.id == context.account.peerId && (context.isPremium || localPremium)) {",
            (
                "if case let .user(peer) = data.peer, peer.isPremium || (peer.id == context.account.peerId && context.isPremium) {",
                "if case let .user(peer) = data.peer, peer.isPremium {",
            ),
            1,
        ),
        ("var isAccountPremium = context.isPremium || localPremium", ("var isAccountPremium = context.isPremium",), 1),
        (
            "isAccountPremium = user.isPremium || (user.id == context.account.peerId && (context.isPremium || localPremium))",
            (
                "isAccountPremium = user.isPremium || (user.id == context.account.peerId && localPremium) || (user.id == context.account.peerId && (context.isPremium || localPremium))",
                "isAccountPremium = user.isPremium || (user.id == context.account.peerId && localPremium)",
                "isAccountPremium = user.isPremium || (user.id == context.account.peerId && context.isPremium)",
                "isAccountPremium = user.isPremium",
            ),
            1,
        ),
        ("if !isPremiumDisabled || context.isPremium || localPremium {", ("if !isPremiumDisabled || context.isPremium {",), 2),
        (
            "if (data.peer?.isPremium == true || (data.peer?.id == context.account.peerId && localPremium)) && !context.account.testingEnvironment {",
            (
                "if (data.peer?.isPremium == true || context.isPremium || localPremium) && !context.account.testingEnvironment {",
                "if (data.peer?.isPremium == true || context.isPremium) && !context.account.testingEnvironment {",
                "if data.peer?.isPremium == true && !context.account.testingEnvironment {",
            ),
            1,
        ),
    )
    for new, old_values, expected in replacements:
        if new not in source:
            old = next((value for value in old_values if source.count(value) == expected), None)
            if old is None:
                raise SystemExit(f"Could not find expected profile Settings Premium condition, tried: {old_values}")
            source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find PeerInfoSettingsItems SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_qr_studio(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium when resolving and syncing QR profile themes."""
    old = "context.isPremium"
    new = "(context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium)"
    if source.count(new) != 3:
        if source.count(old) != 3:
            raise SystemExit("Could not find all three QrStudioScreen account Premium references")
        source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find QrStudioScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find QrStudioScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_qr_emoji_tab(source: str) -> str:
    """Use account-local Premium for QR-studio emoji search and selection."""
    replacements = {
        "let hasPremium = context.isPremium":
            "let hasPremium = context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium",
        "if file.isPremiumEmoji && !self.context.isPremium {":
            "if file.isPremiumEmoji && !(self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium) {",
    }
    for old, new in replacements.items():
        if new not in source:
            if source.count(old) != 1:
                raise SystemExit(f"Could not uniquely find QrStudioEmojiTabView Premium source: {old}")
            source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find QrStudioEmojiTabView SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_story_context_menu(source: str) -> str:
    """Use the viewing account's Premium state in each story context-menu scope."""
    previous = "isAccountPremium = user.isPremium || (user.id == context.account.peerId && (context.isPremium || localPremium))"
    if "accountUser.isPremium" in source:
        count = source.count("accountUser.isPremium")
        if count == 8:
            source = source.replace("accountUser.isPremium", "isAccountPremium")
        elif not (count == 1 and "let isAccountPremium = accountUser.isPremium || AyuGramLocalFilterStore" in source):
            raise SystemExit("Could not find all eight story context-menu account Premium uses")

    if source.count("isAccountPremium") < 8 and previous not in source:
        raise SystemExit("Story context-menu Premium integration was incomplete")

    my_start = source.find("private func performMyMoreAction")
    other_start = source.find("private func performOtherMoreAction", my_start if my_start >= 0 else 0)
    if my_start >= 0 and other_start >= 0:
        my_segment = source[my_start:other_start]
        my_value = "                        let isAccountPremium = component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium\n"
        my_segment = my_segment.replace("                    if case let .user(accountUser) = component.slice.effectivePeer, !isLiveStream {\n", "                    if case .user = component.slice.effectivePeer, !isLiveStream {\n")
        my_anchor = "                    if case .user = component.slice.effectivePeer, !isLiveStream {\n"
        if my_value not in my_segment:
            if my_segment.count(my_anchor) != 1:
                raise SystemExit("Could not find unique performMyMoreAction Premium scope")
            my_segment = my_segment.replace(my_anchor, my_anchor + my_value, 1)
        source = source[:my_start] + my_segment + source[other_start:]

        other_start = source.find("private func performOtherMoreAction", my_start)
        other_segment = source[other_start:]
        other_value = "                let isAccountPremium = accountUser.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium\n"
        other_anchor = "                guard case let .user(accountUser) = accountPeer else {\n                    return\n                }\n"
        if other_value not in other_segment:
            if other_segment.count(other_anchor) != 1:
                raise SystemExit("Could not find unique performOtherMoreAction Premium scope")
            other_segment = other_segment.replace(other_anchor, other_anchor + other_value, 1)
        source = source[:other_start] + other_segment
    elif my_start < 0 and other_start < 0:
        # Keep small focused fixtures and older overlay migrations testable.
        legacy_value = "                let isAccountPremium = accountUser.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium\n"
        legacy_anchor = "                guard case let .user(accountUser) = accountPeer else {\n                    return\n                }\n"
        if legacy_value not in source and source.count(legacy_anchor) == 1:
            source = source.replace(legacy_anchor, legacy_anchor + legacy_value, 1)
    else:
        raise SystemExit("Could not identify both story context-menu Premium scopes")
    if source.count("isAccountPremium") < 9 and previous not in source:
        raise SystemExit("Story context-menu Premium integration was incomplete")

    messaging_gate = "} else if component.slice.additionalPeerData.isPremiumRequiredForMessaging && !(component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium) {"
    previous_gate = "} else if component.slice.additionalPeerData.isPremiumRequiredForMessaging && !component.context.isPremium {"
    old_gate = "} else if component.slice.additionalPeerData.isPremiumRequiredForMessaging {"
    if messaging_gate not in source:
        if source.count(previous_gate) == 1:
            source = source.replace(previous_gate, messaging_gate, 1)
        elif source.count(old_gate) == 1:
            source = source.replace(old_gate, messaging_gate, 1)
        else:
            raise SystemExit("Could not find unique story Premium-required messaging placeholder gate")
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find StoryItemSetContainerComponent SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_contact_input_panel(source: str) -> str:
    """Hide Telegram's Premium-required composer panel for account-local Premium."""
    old = "if chatPresentationInterfaceState.isPremiumRequiredForMessaging {"
    old_server_gate = "if chatPresentationInterfaceState.isPremiumRequiredForMessaging && !chatPresentationInterfaceState.isPremium {"
    new = "if chatPresentationInterfaceState.isPremiumRequiredForMessaging && !(chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium) {"
    if new not in source:
        legacy = [candidate for candidate in (old, old_server_gate) if source.count(candidate) == 1]
        if len(legacy) != 1 or any(source.count(candidate) > 1 for candidate in (old, old_server_gate)):
            raise SystemExit("Could not find unique Premium-required chat input panel gate")
        source = source.replace(legacy[0], new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find chat input panel SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_similar_channels(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for expanding the similar-channels list."""
    old = "if !component.context.isPremium {"
    new = "if !(component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium) {"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique similar-channels Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatMessageJoinedChannelBubbleContentNode SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find similar-channels SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_schedule_repeat(source: str) -> str:
    """Merge account-local Premium into the recurring scheduled-message picker."""
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find schedule controller SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)

    view_anchor = "        private var component: ChatScheduleTimeSheetContentComponent?\n"
    view_properties = '''        private var ayuGramLocalPremiumAccountPeerId: Int64?
        private var ayuGramLocalPremium = false
        private let ayuGramLocalPremiumDisposable = MetaDisposable()
'''
    if "private var ayuGramLocalPremiumAccountPeerId" not in source:
        if source.count(view_anchor) != 1:
            raise SystemExit("Could not find schedule component view state insertion point")
        source = source.replace(view_anchor, view_properties + view_anchor, 1)

    update_anchor = "            self.component = component\n            self.state = state\n"
    premium_subscription = '''            let accountPeerId = component.context.account.peerId.toInt64()
            if self.ayuGramLocalPremiumAccountPeerId != accountPeerId {
                self.ayuGramLocalPremiumAccountPeerId = accountPeerId
                self.ayuGramLocalPremium = AyuGramLocalFilterStore(accountPeerId: accountPeerId).load().localPremium
                let store = AyuGramLocalFilterStore(accountPeerId: accountPeerId)
                let key = "ayugram.localFilters.\\(accountPeerId)"
                self.ayuGramLocalPremiumDisposable.set(Signal<Bool, NoError> { subscriber in
                    let observer = NotificationCenter.default.addObserver(forName: .ayuGramLocalFilterConfigurationDidChange, object: nil, queue: .main) { notification in
                        guard notification.object as? String == key else { return }
                        subscriber.putNext(store.load().localPremium)
                    }
                    return ActionDisposable {
                        NotificationCenter.default.removeObserver(observer)
                    }
                }.start(next: { [weak self] value in
                    guard let self, self.ayuGramLocalPremium != value else { return }
                    self.ayuGramLocalPremium = value
                    self.state?.updated()
                }))
            }

'''
    if "self.ayuGramLocalPremiumDisposable.set(Signal<Bool, NoError>" not in source:
        if source.count(update_anchor) != 1:
            raise SystemExit("Could not find schedule component state assignment")
        source = source.replace(update_anchor, premium_subscription + update_anchor, 1)

    source = source.replace("isLocked: !component.context.isPremium", "isLocked: !(component.context.isPremium || self.ayuGramLocalPremium)", 1)
    source = source.replace("if component.context.isPremium {\n                                        self.repeatPeriod = value", "if component.context.isPremium || self.ayuGramLocalPremium {\n                                        self.repeatPeriod = value", 1)
    if "isLocked: !(component.context.isPremium || self.ayuGramLocalPremium)" not in source:
        raise SystemExit("Could not apply recurring-schedule Premium UI gate")
    if "if component.context.isPremium || self.ayuGramLocalPremium {" not in source:
        raise SystemExit("Could not apply recurring-schedule Premium selection gate")
    return source


def integrate_local_premium_emoji_status_search(source: str) -> str:
    """Use account-local Premium for emoji-status search and gift-wear tip limits."""
    old = '''                                let hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                                |> map { peer -> Bool in
                                    guard case let .user(user) = peer else {
                                        return false
                                    }
                                    return user.isPremium
                                }
'''
    new = '''                                let hasPremium = combineLatest(
                                    context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                                    ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
                                )
                                |> map { peer, localPremium -> Bool in
                                    guard case let .user(user) = peer else {
                                        return localPremium
                                    }
                                    return user.isPremium || localPremium
                                }
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique EmojiStatusSelectionComponent Premium search gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find EmojiStatusSelectionComponent SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    old_wear_gate = "if !self.context.isPremium || count < 3, let pushController = controller.pushController {"
    new_wear_gate = "if !(self.context.isPremium || ayuGramIsLocalPremium(accountPeerId: self.context.account.peerId.toInt64())) || count < 3, let pushController = controller.pushController {"
    if new_wear_gate not in source:
        if source.count(old_wear_gate) != 1:
            raise SystemExit("Could not find unique emoji-status gift-wear Premium tip gate")
        source = source.replace(old_wear_gate, new_wear_gate, 1)
    return source


def integrate_local_premium_emoji_suggestions(source: str) -> str:
    """Use account-local Premium in animated emoji suggestions and emoji search results."""
    old = '''            hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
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
'''
    if source.count(new) < 2:
        if source.count(old) != 2:
            raise SystemExit("Could not find both EmojiSuggestionsComponent Premium checks")
        source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find EmojiSuggestionsComponent SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_emoji_pager(source: str) -> str:
    """Use account-local Premium for the shared native emoji/reaction/status pager."""
    old = '''            hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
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
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique EntityKeyboard Premium signal")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find EntityKeyboard SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_emoji_search_source(source: str) -> str:
    """Use local Premium for emoji-search discovery in both the picker and composer query paths."""
    old = re.compile(
        r"(?m)^([ \t]*)let hasPremium = context\.engine\.data\.subscribe\(TelegramEngine\.EngineData\.Item\.Peer\.Peer\(id: context\.account\.peerId\)\)\n"
        r"\1\|> map \{ peer -> Bool in\n"
        r"\1    guard case let \.user\(user\) = peer else \{\n"
        r"\1        return false\n"
        r"\1    \}\n"
        r"\1    return user\.isPremium\n"
        r"\1\}\n"
    )
    if "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" not in source:
        source, count = old.subn(
            lambda match: match.group(1) + "let hasPremium = combineLatest(\n"
            + match.group(1) + "    context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),\n"
            + match.group(1) + "    ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n"
            + match.group(1) + ")\n"
            + match.group(1) + "|> map { peer, localPremium -> Bool in\n"
            + match.group(1) + "    guard case let .user(user) = peer else {\n"
            + match.group(1) + "        return localPremium\n"
            + match.group(1) + "    }\n"
            + match.group(1) + "    return user.isPremium || localPremium\n"
            + match.group(1) + "}\n",
            source,
            count=1,
        )
        if count != 1:
            raise SystemExit("Could not find unique emoji-search Premium signal")
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find emoji-search SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_emoji_pager(source: str) -> str:
    """Use account-local Premium for the shared native emoji/reaction/status pager."""
    old = '''            hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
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
'''
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique EntityKeyboard Premium signal")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find EntityKeyboard SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_emoji_suggestions(source: str) -> str:
    """Use account-local Premium in animated emoji suggestions and emoji search results."""
    old = '''            hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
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
'''
    if source.count(new) < 2:
        if source.count(old) != 2:
            raise SystemExit("Could not find both EmojiSuggestionsComponent Premium checks")
        source = source.replace(old, new)
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find EmojiSuggestionsComponent SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_text_processing(source: str, build: str) -> tuple[str, str]:
    """Use the account-local setting for AI text-style limits and message-effect UI."""
    old = "return user.isPremium\n"
    previous = "return user.isPremium || component.context.isPremium\n"
    new = "return user.isPremium || component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium\n"
    if source.count(new) < 2:
        if source.count(old) == 2:
            source = source.replace(old, new)
        elif source.count(previous) == 2:
            source = source.replace(previous, new)
        else:
            raise SystemExit("Could not find both TextProcessingScreen account Premium checks")
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find TextProcessingScreen SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/AccountContext",\n'
        if build.count(anchor) != 1:
            raise SystemExit("Could not find TextProcessingScreen SettingsModel BUILD dependency point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_chatlist_status(source: str) -> str:
    """Show a local Premium status indicator for the current account in the main chat-list header."""
    old = '''            peerStatus = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> NetworkStatusTitle.Status? in
                guard case let .user(user) = peer else {
                    return nil
                }
                if let emojiStatus = user.emojiStatus {
                    return .emoji(emojiStatus)
                } else if user.isPremium {
                    return .premium
                } else {
                    return nil
                }
            }
            |> distinctUntilChanged
'''
    new = '''            peerStatus = combineLatest(
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
            )
            |> map { peer, localPremium -> NetworkStatusTitle.Status? in
                guard case let .user(user) = peer else {
                    return nil
                }
                if let emojiStatus = user.emojiStatus {
                    return .emoji(emojiStatus)
                } else if user.isPremium || localPremium {
                    return .premium
                } else {
                    return nil
                }
            }
            |> distinctUntilChanged
'''
    if new in source:
        return source
    if source.count(old) != 1:
        raise SystemExit("Could not find unique chat-list account Premium status source")
    return source.replace(old, new, 1)


def integrate_local_premium_self_emoji_status_action(source: str) -> str:
    """Expose the emoji-status settings action for the account's own local-Premium profile."""
    old = "    if case let .user(peer) = data.peer, peer.isPremium {\n"
    new = "    if case let .user(peer) = data.peer, peer.isPremium || (peer.id == context.account.peerId && context.isPremium) {\n"
    local_new = "    if case let .user(peer) = data.peer, peer.isPremium || (peer.id == context.account.peerId && (context.isPremium || localPremium)) {\n"
    if new in source or local_new in source:
        return source
    if source.count(old) != 1:
        raise SystemExit("Could not find unique own-profile emoji-status Premium gate")
    return source.replace(old, new, 1)


def integrate_local_premium_settings_newsfeed_gate(source: str) -> str:
    """Keep the local Premium state when Settings selects the Premium News/Contacts row."""
    old = "        isAccountPremium = user.isPremium\n"
    new = "        isAccountPremium = user.isPremium || (user.id == context.account.peerId && context.isPremium)\n"
    local_new = "        isAccountPremium = user.isPremium || (user.id == context.account.peerId && (context.isPremium || localPremium))\n"
    settings_rows_new = "        isAccountPremium = user.isPremium || (user.id == context.account.peerId && localPremium)\n"
    if new in source or local_new in source or settings_rows_new in source:
        return source
    if source.count(old) != 1:
        raise SystemExit("Could not find unique Settings News/Contacts Premium state")
    return source.replace(old, new, 1)


def integrate_local_premium_voice_message_privacy(source: str) -> str:
    """Expose Telegram's voice-message privacy controls for account-local Premium."""
    old = "        let isPremium = accountPeer?.isPremium ?? false\n"
    new = "        let isPremium = (accountPeer?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique Privacy & Security Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        import_anchor = "import AccountContext\n"
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find Privacy & Security SettingsModel import point")
        source = source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_chat_avatar_video(source: str) -> str:
    """Allow server or account-local Premium to use the owner's video avatar in chats."""
    old = "        if let peer = peer, peer.isPremium {\n"
    new = "        if let peer = peer, (peer.isPremium || (peer.id == context.account.peerId && (context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())))) {\n"
    prior = "        if let peer = peer, (peer.isPremium || (peer.id == context.account.peerId && context.isPremium)) {\n"
    if new not in source:
        if source.count(prior) == 1:
            source = source.replace(prior, new, 1)
        elif source.count(old) == 1:
            source = source.replace(old, new, 1)
        else:
            raise SystemExit("Could not find unique chat avatar Premium video gate")
    return source


def integrate_local_premium_message_author_avatar_video(source: str) -> str:
    """Allow the account-local Premium state to autoplay the owner's message avatar."""
    old = "        if peer.isPremium && context.sharedContext.energyUsageSettings.autoplayVideo {\n"
    new = "        if (peer.isPremium || (peer.id == context.account.peerId && ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64()))) && context.sharedContext.energyUsageSettings.autoplayVideo {\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique message-author avatar Premium video gate")
        source = source.replace(old, new, 1)
    return source


def integrate_local_premium_voice_message_privacy_editor(source: str) -> str:
    """Apply account-local Premium to client-side Premium controls in selective privacy settings."""
    signature = "private func selectivePrivacySettingsControllerEntries(presentationData: PresentationData, kind: SelectivePrivacySettingsKind, state: SelectivePrivacySettingsControllerState, peerName: String, phoneNumber: String, peer: EnginePeer?, birthday: TelegramBirthday?, publicPhoto: TelegramMediaImage??) -> [SelectivePrivacySettingsEntry] {"
    updated_signature = "private func selectivePrivacySettingsControllerEntries(presentationData: PresentationData, kind: SelectivePrivacySettingsKind, state: SelectivePrivacySettingsControllerState, peerName: String, phoneNumber: String, peer: EnginePeer?, birthday: TelegramBirthday?, publicPhoto: TelegramMediaImage??, localPremium: Bool = false) -> [SelectivePrivacySettingsEntry] {"
    if updated_signature not in source:
        if source.count(signature) != 1:
            raise SystemExit("Could not find unique selective privacy editor signature")
        source = source.replace(signature, updated_signature, 1)

    old_premium = "    let isPremium = peer?.isPremium ?? false\n"
    prior_voice_scope = "    let isVoiceMessagePrivacy: Bool\n    if case .voiceMessages = kind {\n        isVoiceMessagePrivacy = true\n    } else {\n        isVoiceMessagePrivacy = false\n    }\n    let isPremium = (peer?.isPremium ?? false) || (isVoiceMessagePrivacy && localPremium)\n"
    new_premium = "    let isPremium = (peer?.isPremium ?? false) || localPremium\n"
    if new_premium not in source:
        if source.count(prior_voice_scope) == 1:
            source = source.replace(prior_voice_scope, new_premium, 1)
        elif source.count(old_premium) == 1:
            source = source.replace(old_premium, new_premium, 1)
        else:
            raise SystemExit("Could not find unique selective privacy editor Premium state")

    old_presence_label = "if !peer.isPremium {"
    new_presence_label = "if !isPremium {"
    if new_presence_label not in source:
        if source.count(old_presence_label) != 1:
            raise SystemExit("Could not find unique presence-privacy Premium label")
        source = source.replace(old_presence_label, new_presence_label, 1)

    old_presence_condition = "if case .presence = kind, let peer {"
    new_presence_condition = "if case .presence = kind, peer != nil {"
    if new_presence_condition not in source:
        if source.count(old_presence_condition) != 1:
            raise SystemExit("Could not find unique presence-privacy peer condition")
        source = source.replace(old_presence_condition, new_presence_condition, 1)

    old_call = "entries: selectivePrivacySettingsControllerEntries(presentationData: presentationData, kind: kind, state: state, peerName: peerName ?? \"\", phoneNumber: phoneNumber, peer: peer, birthday: birthday, publicPhoto: publicPhoto.knownValue)"
    new_call = "entries: selectivePrivacySettingsControllerEntries(presentationData: presentationData, kind: kind, state: state, peerName: peerName ?? \"\", phoneNumber: phoneNumber, peer: peer, birthday: birthday, publicPhoto: publicPhoto.knownValue, localPremium: AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium)"
    if new_call not in source:
        if source.count(old_call) != 1:
            raise SystemExit("Could not find unique selective privacy editor call site")
        source = source.replace(old_call, new_call, 1)

    if "import SettingsModel\n" not in source:
        import_anchor = "import AccountContext\n"
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find selective privacy editor SettingsModel import point")
        source = source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_incoming_message_privacy(source: str) -> str:
    """Use account-local Premium for the incoming paid-message controls only."""
    old_enable = '''    let enableSetting: Signal<Bool, NoError> = context.engine.data.subscribe(
        TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId),
        TelegramEngine.EngineData.Item.Configuration.App()
    )
    |> map { accountPeer, appConfig -> Bool in
        if let accountPeer, accountPeer.isPremium {
            return true
        }
'''
    new_enable = '''    let enableSetting: Signal<Bool, NoError> = combineLatest(
        context.engine.data.subscribe(
            TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId),
            TelegramEngine.EngineData.Item.Configuration.App()
        ),
        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())
    )
    |> map { result -> Bool in
        let ((accountPeer, appConfig), localPremium) = result
        if let accountPeer, accountPeer.isPremium || localPremium {
            return true
        }
'''
    legacy_map = '''    |> map { accountPeer, appConfig, localPremium -> Bool in
        if let accountPeer, accountPeer.isPremium || localPremium {
            return true
        }
'''
    if new_enable not in source:
        if source.count(legacy_map) == 1:
            source = source.replace(legacy_map, new_enable, 1)
        elif source.count(old_enable) == 1:
            source = source.replace(old_enable, new_enable, 1)
        else:
            raise SystemExit("Could not find unique incoming-message Premium enable signal")

    old_entries = "incomingMessagePrivacyScreenEntries(presentationData: presentationData, state: state, enableSetting: enableSetting, isPremium: context.isPremium, configuration: configuration)"
    new_entries = "incomingMessagePrivacyScreenEntries(presentationData: presentationData, state: state, enableSetting: enableSetting, isPremium: context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium, configuration: configuration)"
    if new_entries not in source:
        if source.count(old_entries) != 1:
            raise SystemExit("Could not find unique incoming-message Premium entries call")
        source = source.replace(old_entries, new_entries, 1)

    old_attempt = "if !context.isPremium, case .paidMessages = updatedValue {"
    new_attempt = "if !(context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium), case .paidMessages = updatedValue {"
    if new_attempt not in source:
        if source.count(old_attempt) != 1:
            raise SystemExit("Could not find unique incoming-message Premium update gate")
        source = source.replace(old_attempt, new_attempt, 1)

    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find incoming-message SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_app_icons(source: str) -> str:
    """Use local Premium for the account's app-icon picker and icon-selection action."""
    old_filter = '''    let premiumConfiguration = PremiumConfiguration.with(appConfiguration: context.currentAppConfiguration.with { $0 })
    if premiumConfiguration.isPremiumDisabled || context.account.testingEnvironment {
'''
    new_filter = '''    let premiumConfiguration = PremiumConfiguration.with(appConfiguration: context.currentAppConfiguration.with { $0 })
    let localPremium = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium
    if (premiumConfiguration.isPremiumDisabled && !localPremium) || context.account.testingEnvironment {
'''
    if new_filter not in source:
        if source.count(old_filter) != 1:
            raise SystemExit("Could not find unique app-icon Premium availability filter")
        source = source.replace(old_filter, new_filter, 1)

    old_action = "            let isPremium = peer?.isPremium ?? false\n"
    new_action = "            let isPremium = (peer?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium\n"
    if new_action not in source:
        if source.count(old_action) != 1:
            raise SystemExit("Could not find unique app-icon selection Premium gate")
        source = source.replace(old_action, new_action, 1)

    old_list_gate = "        let isPremium = peerView.peers[peerView.peerId]?.isPremium ?? false\n"
    new_list_gate = "        let isPremium = (peerView.peers[peerView.peerId]?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium\n"
    if new_list_gate not in source:
        if source.count(old_list_gate) != 1:
            raise SystemExit("Could not find unique app-icon list Premium gate")
        source = source.replace(old_list_gate, new_list_gate, 1)

    if "import SettingsModel\n" not in source:
        import_anchor = "import AccountContext\n"
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find app-icon SettingsModel import point")
        source = source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_folder_create_search_limit(source: str) -> str:
    """Apply local Premium to the folder-limit check opened from Settings search."""
    old = "                    let isPremium = accountPeer?.isPremium ?? false\n"
    new = "                    let isPremium = (accountPeer?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique Settings-search folder Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        import_anchor = "import AccountContext\n"
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find Settings-search SettingsModel import point")
        source = source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_chat_translation(source: str) -> str:
    """Use account-local Premium for the translate-entire-chat setting and lock state."""
    old = "            let isPremium = peer?.isPremium ?? false\n"
    new = "            let isPremium = (peer?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique chat-translation Premium gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        import_anchor = "import AccountContext\n"
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find chat-translation SettingsModel import point")
        source = source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    return source


def integrate_local_premium_public_channel_links(source: str) -> str:
    """Use account-local Premium for client limits in public-channel visibility settings."""
    selection_anchor = (
        "                context.engine.data.get(\n"
        "                    TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),\n"
        "                    TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)\n"
        "                )\n"
        "            ).start(next: { peers, accountPeer, peer, data in"
    )
    selection_replacement = (
        "                context.engine.data.get(\n"
        "                    TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),\n"
        "                    TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)\n"
        "                ),\n"
        "                ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())\n"
        "            ).start(next: { peers, accountPeer, peer, data, localPremium in"
    )
    if selection_replacement not in source:
        if source.count(selection_anchor) != 1:
            raise SystemExit("Could not find unique public-channel selection Premium signal")
        source = source.replace(selection_anchor, selection_replacement, 1)
    entries_anchor = (
        "            TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)\n"
        "        ),\n"
        "        temporaryOrder.get()\n"
        "    )\n"
        "    |> deliverOnMainQueue\n"
        "    |> map { presentationData, state, view, publicChannelsToRevoke, importersContext, importers, data, temporaryOrder ->"
    )
    entries_replacement = (
        "            TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)\n"
        "        ),\n"
        "        ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64()),\n"
        "        temporaryOrder.get()\n"
        "    )\n"
        "    |> deliverOnMainQueue\n"
        "    |> map { presentationData, state, view, publicChannelsToRevoke, importersContext, importers, data, localPremium, temporaryOrder ->"
    )
    if entries_replacement not in source:
        if source.count(entries_anchor) != 1:
            raise SystemExit("Could not find unique ChannelVisibilityController entries Premium signal")
        source = source.replace(entries_anchor, entries_replacement, 1)
    import re
    gate = re.compile(r"(?m)^(\s*)let isPremium = accountPeer\?\.isPremium \?\? false$")
    matches = list(gate.finditer(source))
    if matches:
        if len(matches) != 2:
            raise SystemExit("Could not find both public-channel Premium gates")
        source = gate.sub(r"\1let isPremium = (accountPeer?.isPremium ?? false) || localPremium", source)
    elif source.count("let isPremium = (accountPeer?.isPremium ?? false) || localPremium") < 2:
        raise SystemExit("Could not verify both merged public-channel Premium gates")
    return source


def integrate_local_premium_file_uploads(chat_source: str, story_source: str) -> tuple[str, str]:
    """Use local Premium for the account's premium upload allowance in chat and Stories."""
    old_chat = "            let isPremium = accountPeer?.isPremium ?? false\n"
    new_chat = "            let isPremium = (accountPeer?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium\n"
    if new_chat not in chat_source:
        if chat_source.count(old_chat) != 1:
            raise SystemExit("Could not find unique chat file-upload Premium gate")
        chat_source = chat_source.replace(old_chat, new_chat, 1)
    if "import SettingsModel\n" not in chat_source:
        import_anchor = "import AccountContext\n"
        if chat_source.count(import_anchor) != 1:
            raise SystemExit("Could not find chat file-upload SettingsModel import point")
        chat_source = chat_source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)

    old_story = "            let isPremium = accountPeer?.isPremium ?? false\n"
    new_story = "            let isPremium = (accountPeer?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium\n"
    if new_story not in story_source:
        if story_source.count(old_story) != 1:
            raise SystemExit("Could not find unique story file-upload Premium gate")
        story_source = story_source.replace(old_story, new_story, 1)
    if "import SettingsModel\n" not in story_source:
        import_anchor = "import AccountContext\n"
        if story_source.count(import_anchor) != 1:
            raise SystemExit("Could not find story file-upload SettingsModel import point")
        story_source = story_source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    return chat_source, story_source


def integrate_local_premium_saved_gif_limit(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium when applying Telegram's Premium saved-GIF limit."""
    old = "            let isPremium = transaction.getPeer(account.peerId)?.isPremium ?? false\n"
    new = "            let isPremium = (transaction.getPeer(account.peerId)?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: account.peerId.toInt64()).load().localPremium\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique saved-GIF Premium limit gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        import_anchor = "import SwiftSignalKit\n"
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find saved-GIF SettingsModel import point")
        source = source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/Postbox:Postbox",\n'
        if build.count(anchor) < 1:
            raise SystemExit("Could not find TelegramCore SettingsModel dependency insertion point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


def integrate_local_premium_saved_sticker_limit(source: str, build: str) -> tuple[str, str]:
    """Use account-local Premium for Telegram's saved-sticker count limit."""
    old = "        let isPremium = transaction.getPeer(accountPeerId)?.isPremium ?? false\n"
    new = "        let isPremium = (transaction.getPeer(accountPeerId)?.isPremium ?? false) || AyuGramLocalFilterStore(accountPeerId: accountPeerId.toInt64()).load().localPremium\n"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit("Could not find unique saved-sticker Premium limit gate")
        source = source.replace(old, new, 1)
    if "import SettingsModel\n" not in source:
        import_anchor = "import SwiftSignalKit\n"
        if source.count(import_anchor) != 1:
            raise SystemExit("Could not find saved-sticker SettingsModel import point")
        source = source.replace(import_anchor, import_anchor + "import SettingsModel\n", 1)
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build:
        anchor = '        "//submodules/Postbox:Postbox",\n'
        if build.count(anchor) < 1:
            raise SystemExit("Could not find TelegramCore SettingsModel dependency insertion point")
        build = build.replace(anchor, anchor + dependency, 1)
    return source, build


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
    importer_paths = (
        "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/AyuGramFilterSettingsController.swift",
        "submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift",
    )
    access_paths = importer_paths + (
        "submodules/TelegramUI/Sources/ChatControllerAdminBanUsers.swift",
    )

    def add_sorted(source: str, paths: tuple[str, ...]) -> str:
        lines = source.splitlines()
        comments = [line for line in lines if line.startswith("#")]
        entries = {line for line in lines if line and not line.startswith("#")}
        entries.update(paths)
        return "\n".join(comments + sorted(entries)) + "\n"

    return add_sorted(allowed_importers, importer_paths), add_sorted(allowed_access, access_paths)


def integrate_postbox_client_visibility(build_file: str) -> str:
    """Allow the AyuGram settings package to use the local Postbox archive."""
    entry = '        "//submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen",\n'
    if entry in build_file:
        return build_file
    anchor = '        "//submodules/TelegramUI/Components/MediaEditorScreen",\n'
    if build_file.count(anchor) != 1:
        raise SystemExit("Could not find unique Postbox clients visibility insertion point")
    return build_file.replace(anchor, anchor + entry, 1)


def integrate_postbox_all_peer_read_states(source: str) -> str:
    marker = "    public func getCombinedPeerReadState(_ id: PeerId) -> CombinedPeerReadState? {"
    addition = '''    public func getAllPeerReadStates() -> [(PeerId, [(MessageId.Namespace, PeerReadState)])] {
        assert(!self.disposed)
        guard let postbox = self.postbox else {
            return []
        }
        return postbox.chatListIndexTable.getAllPeerIds().compactMap { peerId in
            guard let states = postbox.readStateTable.getCombinedState(peerId)?.states else {
                return nil
            }
            return (peerId, states)
        }
    }

'''
    if "public func getAllPeerReadStates()" in source:
        return source
    if source.count(marker) != 1:
        raise ValueError("Postbox read-state API insertion point not found exactly once")
    return source.replace(marker, addition + marker, 1)


def integrate_kicked_chat_retention(source: str) -> str:
    """Keep cached kicked cloud chats in Telegram's local Archive list, without changing membership state."""
    old_group = '''                        switch group.membership {
                            case .Member:
                                updatePeerChatInclusionWithMinTimestamp(transaction: transaction, id: peerId, minTimestamp: group.creationDate, forceRootGroupIfNotExists: false, peer: group)
                            default:
                                transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)
                        }'''
    new_group = '''                        switch group.membership {
                            case .Member:
                                updatePeerChatInclusionWithMinTimestamp(transaction: transaction, id: peerId, minTimestamp: group.creationDate, forceRootGroupIfNotExists: false, peer: group)
                            case .Removed:
                                transaction.updatePeerChatListInclusion(peerId, inclusion: .ifHasMessagesOrOneOf(groupId: Namespaces.PeerGroup.archive, pinningIndex: nil, minTimestamp: group.creationDate))
                            case .Left:
                                transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)
                        }'''
    old_channel = '''                        case .left:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)
                        case .kicked where channel.creationDate == 0:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)
                        default:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)'''
    new_channel = '''                        case .left:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)
                        case .kicked:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .ifHasMessagesOrOneOf(groupId: Namespaces.PeerGroup.archive, pinningIndex: nil, minTimestamp: channel.creationDate))'''
    old_community = '''                        case .left:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)
                        case .kicked where community.creationDate == 0:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)
                        default:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)'''
    new_community = '''                        case .left:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .notIncluded)
                        case .kicked:
                            transaction.updatePeerChatListInclusion(peerId, inclusion: .ifHasMessagesOrOneOf(groupId: Namespaces.PeerGroup.archive, pinningIndex: nil, minTimestamp: community.creationDate))'''
    if old_group in source:
        source = source.replace(old_group, new_group, 1)
    elif new_group not in source:
        raise SystemExit("Could not find unique group membership inclusion switch for kicked-chat retention")
    if old_channel in source:
        source = source.replace(old_channel, new_channel, 1)
    elif new_channel not in source:
        raise SystemExit("Could not find unique channel participation inclusion switch for kicked-chat retention")
    if old_community in source:
        source = source.replace(old_community, new_community, 1)
    elif new_community not in source:
        raise SystemExit("Could not find unique community participation inclusion switch for kicked-chat retention")

    retention_flag = "    let isRetainedInLocalArchive = transaction.getPeerChatListInclusion(peerId).groupId == Namespaces.PeerGroup.archive\n"
    should_exclude_anchor = "func shouldExcludePeerFromChatList(transaction: Transaction, peerId: PeerId, peer: Peer? = nil) -> Bool {\n"
    if retention_flag not in source:
        if source.count(should_exclude_anchor) != 1:
            raise SystemExit("Could not find unique chat-list exclusion function for kicked-chat retention")
        guard_anchor = "    guard let peer = peer ?? transaction.getPeer(peerId) else {\n        return false\n    }\n"
        if source.count(guard_anchor) != 1:
            raise SystemExit("Could not find unique peer guard for kicked-chat retention")
        source = source.replace(guard_anchor, guard_anchor + retention_flag, 1)

    old_group_exclusion = '''        switch group.membership {
        case .Member:
            return false
        default:
            return true
        }'''
    new_group_exclusion = '''        switch group.membership {
        case .Member:
            return false
        case .Removed where isRetainedInLocalArchive:
            return false
        default:
            return true
        }'''
    if old_group_exclusion in source:
        source = source.replace(old_group_exclusion, new_group_exclusion, 1)
    elif new_group_exclusion not in source:
        raise SystemExit("Could not find group exclusion switch for archive retention")

    old_channel_exclusion = '''    } else if let channel = peer as? TelegramChannel {
        return channelShouldBeExcludedFromChatList(channel, isHiddenByCollapsedCommunity: {'''
    new_channel_exclusion = '''    } else if let channel = peer as? TelegramChannel {
        if channel.participationStatus == .kicked && isRetainedInLocalArchive {
            return false
        }
        return channelShouldBeExcludedFromChatList(channel, isHiddenByCollapsedCommunity: {'''
    if old_channel_exclusion in source:
        source = source.replace(old_channel_exclusion, new_channel_exclusion, 1)
    elif new_channel_exclusion not in source:
        raise SystemExit("Could not find channel exclusion branch for archive retention")

    old_community_exclusion = "        return community.participationStatus != .member || community.collapsedInDialogs != true"
    new_community_exclusion = '''        if community.participationStatus == .kicked && isRetainedInLocalArchive {
            return false
        }
        return community.participationStatus != .member || community.collapsedInDialogs != true'''
    if new_community_exclusion in source:
        pass
    elif old_community_exclusion in source:
        source = source.replace(old_community_exclusion, new_community_exclusion, 1)
    else:
        raise SystemExit("Could not find community exclusion branch for archive retention")
    return source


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


def integrate_local_premium_chat_list_folders(source: str) -> str:
    """Apply account-local Premium to chat-list folder-count presentation limits."""
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatListV2ScreenFolders SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)

    legacy = '''        return (combineLatest(queue: .mainQueue(),
            filterItems,
            self.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)),
            self.context.engine.data.get(TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false))
        )
        |> deliverOnMainQueue).startStrict(next: { [weak self] countAndFilterItems, accountPeer, limits in
            guard let self else {
                return
            }
            let emissionToken = self.folderEmissionTokens.take()
            let isPremium = accountPeer?.isPremium
            self.isPremium = isPremium ?? false
'''
    updated = '''        let premiumAndLimits = combineLatest(
            self.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId)),
            ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())
        )
        |> mapToSignal { accountPeer, localPremium in
            let isPremium = (accountPeer?.isPremium ?? false) || localPremium
            return self.context.engine.data.get(TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: isPremium))
            |> map { limits in
                return (isPremium, limits)
            }
        }
        return (combineLatest(queue: .mainQueue(), filterItems, premiumAndLimits)
        |> deliverOnMainQueue).startStrict(next: { [weak self] countAndFilterItems, premiumAndLimits in
            guard let self else {
                return
            }
            let emissionToken = self.folderEmissionTokens.take()
            let (isPremium, limits) = premiumAndLimits
            self.isPremium = isPremium
'''
    if updated not in source:
        if source.count(legacy) != 1:
            raise SystemExit("Could not find unique ChatListV2 folder premium limits subscription")
        source = source.replace(legacy, updated, 1)
    source = source.replace("if let isPremium, !isPremium && tabEntries.count > 0 {", "if !isPremium && tabEntries.count > 0 {")
    old_lock_checks = "folders.isLocked(folderId, isPremium: self.context.isPremium)"
    new_lock_checks = "folders.isLocked(folderId, isPremium: self.context.isPremium || ayuGramIsLocalPremium(accountPeerId: self.context.account.peerId.toInt64()))"
    if new_lock_checks not in source:
        if source.count(old_lock_checks) != 2:
            raise SystemExit("Could not find both ChatListV2 folder tab lock checks")
        source = source.replace(old_lock_checks, new_lock_checks)
    return source




def integrate_local_premium_folder_member_limit(source: str) -> str:
    """Use account-local Premium for the add-chats-to-folder UI limit only."""
    if "import SettingsModel\n" not in source:
        anchor = "import AccountContext\n"
        if source.count(anchor) != 1:
            raise SystemExit("Could not find ChatListV2ScreenFolderMenus SettingsModel import point")
        source = source.replace(anchor, anchor + "import SettingsModel\n", 1)

    legacy_subscription = """TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
                                    ),
                                    self.context.engine.peers.currentChatListFilters()"""
    updated_subscription = """TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
                                    ),
                                    self.context.engine.peers.currentChatListFilters(),
                                    ayuGramLocalPremiumSignal(accountPeerId: self.context.account.peerId.toInt64())"""
    previous_malformed_subscription = """TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
                                    ),
                                    ayuGramLocalPremiumSignal(accountPeerId: self.context.account.peerId.toInt64())
                                ),
                                    self.context.engine.peers.currentChatListFilters()"""
    previous_malformed_callback = ").startStandalone(next: { [weak self] result, localPremium, presetList in"
    if previous_malformed_subscription in source and previous_malformed_callback in source:
        source = source.replace(previous_malformed_subscription, updated_subscription, 1)
        source = source.replace(previous_malformed_callback, ").startStandalone(next: { [weak self] result, presetList, localPremium in", 1)
    if updated_subscription not in source:
        if source.count(legacy_subscription) != 1:
            raise SystemExit("Could not find unique ChatListV2 folder member-limit subscription")
        source = source.replace(legacy_subscription, updated_subscription, 1)
        callback = ").startStandalone(next: { [weak self] result, presetList in"
        start = source.index(updated_subscription)
        callback_index = source.find(callback, start)
        if callback_index < 0 or source.find(callback, callback_index + len(callback)) >= 0:
            raise SystemExit("Could not find unique ChatListV2 folder member-limit callback")
        source = source[:callback_index] + source[callback_index:].replace(callback, ").startStandalone(next: { [weak self] result, presetList, localPremium in", 1)

    old_premium = "let isPremium = accountPeer?.isPremium ?? false"
    new_premium = "let isPremium = (accountPeer?.isPremium ?? false) || localPremium"
    if new_premium not in source:
        if source.count(old_premium) != 1:
            raise SystemExit("Could not find unique ChatListV2 folder member-limit Premium check")
        source = source.replace(old_premium, new_premium, 1)
    return source

def integrate_local_premium_search_tags(title_panel: str, search_panel: str) -> tuple[str, str]:
    """Use account-local Premium for UI-only saved-message search tag affordances."""
    title_premium = "let hasAyuGramPremium = chatPresentationInterfaceState.isPremium || context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium"
    previous_title_premium = "let hasAyuGramPremium = chatPresentationInterfaceState.isPremium || context.isPremium"
    title_gate = """    if let search = chatPresentationInterfaceState.search {
        var matches = false
"""
    if previous_title_premium in title_panel:
        if title_premium in title_panel:
            title_panel = title_panel.replace("        " + previous_title_premium + "\n", "", 1)
        else:
            title_panel = title_panel.replace(previous_title_premium, title_premium, 1)
    if title_premium not in title_panel:
        if title_panel.count(title_gate) != 1:
            raise SystemExit("Could not find unique chat title search Premium gate")
        title_panel = title_panel.replace(
            title_gate,
            title_gate.replace(
                "        var matches = false\n",
                "        var matches = false\n        " + title_premium + "\n",
            ),
            1,
        )
    if "import SettingsModel\n" not in title_panel:
        anchor = "import AccountContext\n"
        if title_panel.count(anchor) != 1:
            raise SystemExit("Could not find chat title SettingsModel import point")
        title_panel = title_panel.replace(anchor, anchor + "import SettingsModel\n", 1)
    title_panel = title_panel.replace("chatPresentationInterfaceState.hasSearchTags || !chatPresentationInterfaceState.isPremium", "chatPresentationInterfaceState.hasSearchTags || !hasAyuGramPremium")
    title_panel = title_panel.replace("if !chatPresentationInterfaceState.isPremium {\n                matches = false", "if !hasAyuGramPremium {\n                matches = false")
    if "!hasAyuGramPremium" not in title_panel:
        raise SystemExit("Chat title saved-message search Premium integration was incomplete")

    search_gate = "    private func update(params: Params, transition: ContainedViewLayoutTransition) {\n        let panelHeight: CGFloat = 40.0\n"
    search_premium = "let hasAyuGramPremium = params.interfaceState.isPremium || self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium"
    previous_search_premium = "let hasAyuGramPremium = params.interfaceState.isPremium || self.context.isPremium"
    if previous_search_premium in search_panel:
        if search_premium in search_panel:
            search_panel = search_panel.replace("        " + previous_search_premium + "\n", "", 1)
        else:
            search_panel = search_panel.replace(previous_search_premium, search_premium, 1)
    if search_premium not in search_panel:
        if search_panel.count(search_gate) == 1:
            search_panel = search_panel.replace(
                search_gate,
                search_gate + "        " + search_premium + "\n",
                1,
            )
        elif search_panel.count("        let panelHeight: CGFloat = 40.0\n") == 1:
            fixture_gate = "        let panelHeight: CGFloat = 40.0\n"
            search_panel = search_panel.replace(
                fixture_gate,
                fixture_gate + "        " + search_premium + "\n",
                1,
            )
        else:
            raise SystemExit("Could not find unique search tag panel Premium gate")
    if "import SettingsModel\n" not in search_panel:
        anchor = "import AccountContext\n"
        if search_panel.count(anchor) != 1:
            raise SystemExit("Could not find search tag panel SettingsModel import point")
        search_panel = search_panel.replace(anchor, anchor + "import SettingsModel\n", 1)
    search_panel = search_panel.replace("!params.interfaceState.isPremium", "!hasAyuGramPremium")
    if "isLocked: !hasAyuGramPremium" not in search_panel:
        search_panel = search_panel.replace("isLocked: !params.interfaceState.isPremium", "isLocked: !hasAyuGramPremium")
    if search_panel.count("!params.interfaceState.isPremium"):
        raise SystemExit("Search tag panel still contains server-only Premium gates")
    if "!hasAyuGramPremium" not in search_panel:
        raise SystemExit("Search tag panel Premium integration was incomplete")
    return title_panel, search_panel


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

    account_signal_path = checkout / "submodules/AccountContext/Sources/AyuGramLocalPremium.swift"
    account_module_build_path = checkout / "submodules/AccountContext/BUILD"
    account_signal_source, account_module_build = integrate_local_premium_signal_module(
        account_signal_path.read_text(encoding="utf-8") if account_signal_path.exists() else "",
        account_module_build_path.read_text(encoding="utf-8"),
    )
    account_signal_path.write_text(account_signal_source, encoding="utf-8", newline="\n")
    account_module_build_path.write_text(account_module_build, encoding="utf-8", newline="\n")
    print("Moved account-local Premium signal into shared AccountContext module")

    account_context_path = checkout / "submodules/TelegramUI/Sources/AccountContext.swift"
    account_context = integrate_local_premium_context(account_context_path.read_text(encoding="utf-8"))
    account_context_path.write_text(account_context, encoding="utf-8", newline="\n")

    create_bot_path = checkout / "submodules/TelegramUI/Components/CreateBotScreen/Sources/CreateBotScreen.swift"
    create_bot_text = integrate_local_premium_create_bot_gate(create_bot_path.read_text(encoding="utf-8"))
    create_bot_path.write_text(create_bot_text, encoding="utf-8", newline="\n")
    create_bot_build_path = checkout / "submodules/TelegramUI/Components/CreateBotScreen/BUILD"
    create_bot_build_text = create_bot_build_path.read_text(encoding="utf-8")
    create_bot_settings_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if create_bot_settings_dependency not in create_bot_build_text:
        create_bot_dependency_anchor = '        "//submodules/AccountContext",\n'
        if create_bot_build_text.count(create_bot_dependency_anchor) != 1:
            raise SystemExit("Could not find CreateBotScreen SettingsModel dependency insertion point")
        create_bot_build_path.write_text(create_bot_build_text.replace(create_bot_dependency_anchor, create_bot_dependency_anchor + create_bot_settings_dependency, 1), encoding="utf-8", newline="\n")

    media_editor_path = checkout / "submodules/TelegramUI/Components/MediaEditorScreen/Sources/MediaEditorScreen.swift"
    media_editor_text = integrate_local_premium_media_editor_gates(media_editor_path.read_text(encoding="utf-8"))
    media_editor_path.write_text(media_editor_text, encoding="utf-8", newline="\n")
    media_editor_build_path = checkout / "submodules/TelegramUI/Components/MediaEditorScreen/BUILD"
    media_editor_build_text = media_editor_build_path.read_text(encoding="utf-8")
    media_editor_settings_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if media_editor_settings_dependency not in media_editor_build_text:
        media_editor_dependency_anchor = '        "//submodules/AccountContext:AccountContext",\n'
        if media_editor_build_text.count(media_editor_dependency_anchor) != 1:
            raise SystemExit("Could not find MediaEditorScreen SettingsModel dependency insertion point")
        media_editor_build_path.write_text(media_editor_build_text.replace(media_editor_dependency_anchor, media_editor_dependency_anchor + media_editor_settings_dependency, 1), encoding="utf-8", newline="\n")

    camera_screen_path = checkout / "submodules/TelegramUI/Components/CameraScreen/Sources/CameraScreen.swift"
    camera_screen_text = integrate_local_premium_camera_story_gate(camera_screen_path.read_text(encoding="utf-8"))
    camera_screen_path.write_text(camera_screen_text, encoding="utf-8", newline="\n")

    recommended_peers_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoPanes/Sources/Panes/PeerInfoRecommendedPeersPane.swift"
    recommended_peers_text = integrate_local_premium_recommended_peers_gate(recommended_peers_path.read_text(encoding="utf-8"))
    recommended_peers_path.write_text(recommended_peers_text, encoding="utf-8", newline="\n")

    old_channels_path = checkout / "submodules/TelegramUI/Components/PeerManagement/OldChannelsController/Sources/OldChannelsController.swift"
    old_channels_text = integrate_local_premium_old_channels_limits(old_channels_path.read_text(encoding="utf-8"))
    old_channels_path.write_text(old_channels_text, encoding="utf-8", newline="\n")

    story_send_as_path = checkout / "submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemSetContainerViewSendMessage.swift"
    story_send_as_text = integrate_local_premium_story_send_as(story_send_as_path.read_text(encoding="utf-8"))
    story_send_as_path.write_text(story_send_as_text, encoding="utf-8", newline="\n")

    schedule_screen_path = checkout / "submodules/TelegramUI/Components/ChatScheduleTimeController/Sources/ChatScheduleTimeScreen.swift"
    schedule_screen_text = integrate_local_premium_schedule_repeat(schedule_screen_path.read_text(encoding="utf-8"))
    schedule_screen_path.write_text(schedule_screen_text, encoding="utf-8", newline="\n")
    schedule_build_path = checkout / "submodules/TelegramUI/Components/ChatScheduleTimeController/BUILD"
    schedule_build_text = schedule_build_path.read_text(encoding="utf-8")
    schedule_settings_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if schedule_settings_dependency not in schedule_build_text:
        schedule_dependency_anchor = '        "//submodules/AccountContext",\n'
        if schedule_build_text.count(schedule_dependency_anchor) != 1:
            raise SystemExit("Could not find ChatScheduleTimeController SettingsModel dependency insertion point")
        schedule_build_path.write_text(schedule_build_text.replace(schedule_dependency_anchor, schedule_dependency_anchor + schedule_settings_dependency, 1), encoding="utf-8", newline="\n")

    send_effects_path = checkout / "submodules/TelegramUI/Sources/Chat/ChatMessageDisplaySendMessageOptions.swift"
    send_effects_text = integrate_local_premium_send_effects(send_effects_path.read_text(encoding="utf-8"))
    send_effects_path.write_text(send_effects_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into message-effect send options")

    application_context_path = checkout / "submodules/TelegramUI/Sources/ApplicationContext.swift"
    application_context = integrate_local_premium_news_tab_signal(application_context_path.read_text(encoding="utf-8"))
    news_chat_path = checkout / "submodules/TelegramUI/Components/Chat/ChatChannelSubscriberInputPanelNode/Sources/ChatChannelSubscriberInputPanelNode.swift"
    news_title_path = checkout / "submodules/TelegramUI/Components/ChatTitleView/Sources/ChatTitleComponent.swift"
    news_chat_text, news_title_text, application_context = integrate_local_premium_news_feed_views(
        news_chat_path.read_text(encoding="utf-8"),
        news_title_path.read_text(encoding="utf-8"),
        application_context,
    )
    news_chat_path.write_text(news_chat_text, encoding="utf-8", newline="\n")
    news_title_path.write_text(news_title_text, encoding="utf-8", newline="\n")
    application_context_path.write_text(application_context, encoding="utf-8", newline="\n")
    shared_account_context_path = checkout / "submodules/TelegramUI/Sources/SharedAccountContext.swift"
    shared_account_context = integrate_local_premium_initial_account_limits(shared_account_context_path.read_text(encoding="utf-8"))
    shared_account_context_path.write_text(shared_account_context, encoding="utf-8", newline="\n")
    print("Integrated account-scoped local Premium interface limits")

    speech_to_text_path = checkout / "submodules/TelegramUI/Components/Settings/SpeechToTextSettingsScreen/Sources/SpeechToTextSettingsScreen.swift"
    speech_to_text_text = integrate_local_premium_speech_to_text_settings(speech_to_text_path.read_text(encoding="utf-8"))
    speech_to_text_path.write_text(speech_to_text_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into speech-to-text settings")
    dictation_models_path = checkout / "submodules/TelegramUI/Components/Chat/ChatInputDictation/Sources/ChatInputDictationModels.swift"
    local_transcription_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageLocalTranscription/Sources/LocalMessageTranscription.swift"
    dictation_models_text, local_transcription_text = integrate_local_premium_speech_to_text_runtime(
        dictation_models_path.read_text(encoding="utf-8"),
        local_transcription_path.read_text(encoding="utf-8"),
    )
    dictation_models_path.write_text(dictation_models_text, encoding="utf-8", newline="\n")
    local_transcription_path.write_text(local_transcription_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into speech-to-text runtime gates")

    quick_reaction_path = checkout / "submodules/TelegramUI/Components/Settings/QuickReactionSetupController/Sources/QuickReactionSetupController.swift"
    quick_reaction_text = integrate_local_premium_quick_reaction_settings(quick_reaction_path.read_text(encoding="utf-8"))
    quick_reaction_path.write_text(quick_reaction_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into quick-reaction settings")

    peer_info_data_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoData/Sources/PeerInfoData.swift"
    peer_info_data_text = integrate_local_premium_profile_story_gates(peer_info_data_path.read_text(encoding="utf-8"))
    peer_info_data_text = integrate_local_premium_peer_info_limits(peer_info_data_text)
    peer_info_data_path.write_text(peer_info_data_text, encoding="utf-8", newline="\n")
    peer_info_header_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoHeaderNode.swift"
    peer_info_header_text = integrate_local_premium_own_profile_badge(peer_info_header_path.read_text(encoding="utf-8"))
    peer_info_header_path.write_text(peer_info_header_text, encoding="utf-8", newline="\n")
    peer_info_items_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoProfileItems.swift"
    peer_info_items_text = integrate_local_premium_profile_notes(peer_info_items_path.read_text(encoding="utf-8"))
    peer_info_items_path.write_text(peer_info_items_text, encoding="utf-8", newline="\n")
    peer_info_settings_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsItems.swift"
    peer_info_settings_text = integrate_local_premium_profile_settings_rows(peer_info_settings_path.read_text(encoding="utf-8"))
    peer_info_settings_path.write_text(peer_info_settings_text, encoding="utf-8", newline="\n")
    channel_visibility_path = checkout / "submodules/PeerInfoUI/Sources/ChannelVisibilityController.swift"
    channel_visibility_text = integrate_local_premium_public_channel_links(channel_visibility_path.read_text(encoding="utf-8"))
    channel_visibility_path.write_text(channel_visibility_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into public-channel link limits")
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
    chat_list_header_text = integrate_local_premium_chatlist_status(chat_list_header_text)
    chat_list_header_path.write_text(chat_list_header_text, encoding="utf-8", newline="\n")
    chat_list_screen_path.write_text(chat_list_screen_text, encoding="utf-8", newline="\n")
    chat_list_build_path.write_text(chat_list_build_text, encoding="utf-8", newline="\n")
    print("Integrated account-scoped Ghost Mode shortcut in the chat-list context menu")

    chat_avatar_path = checkout / "submodules/TelegramUI/Components/Chat/ChatAvatarNavigationNode/Sources/ChatAvatarNavigationNode.swift"
    chat_avatar_text = integrate_local_premium_chat_avatar_video(chat_avatar_path.read_text(encoding="utf-8"))
    chat_avatar_path.write_text(chat_avatar_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into the self-profile video avatar gate")

    message_author_avatar_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageItemImpl/Sources/ChatMessageDateHeader.swift"
    message_author_avatar_text = integrate_local_premium_message_author_avatar_video(message_author_avatar_path.read_text(encoding="utf-8"))
    message_author_avatar_path.write_text(message_author_avatar_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into the self message-author video avatar gate")

    chat_list_v2_data_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2PageData.swift"
    chat_list_v2_data_text = integrate_local_premium_chat_list_v2_page_data(chat_list_v2_data_path.read_text(encoding="utf-8"))
    chat_list_v2_data_path.write_text(chat_list_v2_data_text, encoding="utf-8", newline="\n")
    chat_list_v2_interaction_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2PageInteractionHost.swift"
    chat_list_v2_interaction_text = integrate_local_premium_chat_list_v2_pin_limit(chat_list_v2_interaction_path.read_text(encoding="utf-8"))
    chat_list_v2_interaction_path.write_text(chat_list_v2_interaction_text, encoding="utf-8", newline="\n")
    chat_list_v2_stories_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenStories.swift"
    chat_list_v2_stories_text = integrate_local_premium_chat_list_v2_story_stealth(chat_list_v2_stories_path.read_text(encoding="utf-8"))
    chat_list_v2_stories_path.write_text(chat_list_v2_stories_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into V2 folder and pin limits")

    chat_list_folders_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenFolders.swift"
    chat_list_folders_text = integrate_local_premium_chat_list_folders(chat_list_folders_path.read_text(encoding="utf-8"))
    chat_list_folders_path.write_text(chat_list_folders_text, encoding="utf-8", newline="\n")
    chat_list_folder_menus_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenFolderMenus.swift"
    chat_list_folder_menus_text = integrate_local_premium_folder_member_limit(chat_list_folder_menus_path.read_text(encoding="utf-8"))
    chat_list_folder_menus_path.write_text(chat_list_folder_menus_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into chat-list folder-count and member limits")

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
    keyboard_settings_dependencies = (
        '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n',
        '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n',
    )
    if not any(dependency in keyboard_build_text for dependency in keyboard_settings_dependencies):
        dependency_anchors = (
            '        "//submodules/AccountContext:AccountContext",\n',
            '        "//submodules/AccountContext",\n',
        )
        dependency_anchor = next((anchor for anchor in dependency_anchors if keyboard_build_text.count(anchor) == 1), None)
        if dependency_anchor is None:
            raise SystemExit("Could not find ChatEntityKeyboardInputNode Bazel dependency insertion point")
        keyboard_build_path.write_text(keyboard_build_text.replace(dependency_anchor, dependency_anchor + keyboard_settings_dependencies[0], 1), encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into emoji and sticker picker gates")

    text_input_panel_path = checkout / "submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/ChatTextInputPanelNode.swift"
    text_input_panel_text = integrate_local_premium_chat_text_input_preview(text_input_panel_path.read_text(encoding="utf-8"))
    text_input_panel_path.write_text(text_input_panel_text, encoding="utf-8", newline="\n")
    text_input_panel_build_path = checkout / "submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/BUILD"
    text_input_panel_build_text = text_input_panel_build_path.read_text(encoding="utf-8")
    text_input_panel_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if text_input_panel_dependency not in text_input_panel_build_text:
        dependency_anchor = '        "//submodules/AccountContext",\n'
        if text_input_panel_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find ChatTextInputPanelNode SettingsModel dependency insertion point")
        text_input_panel_build_path.write_text(text_input_panel_build_text.replace(dependency_anchor, dependency_anchor + text_input_panel_dependency, 1), encoding="utf-8", newline="\n")

    story_chat_content_path = checkout / "submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryChatContent.swift"
    story_chat_content_text = integrate_local_premium_story_high_quality(story_chat_content_path.read_text(encoding="utf-8"))
    story_chat_content_path.write_text(story_chat_content_text, encoding="utf-8", newline="\n")
    story_context_menu_path = checkout / "submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemSetContainerComponent.swift"
    story_context_menu_text = integrate_local_premium_story_context_menu(story_context_menu_path.read_text(encoding="utf-8"))
    story_context_menu_text = integrate_local_premium_story_viewers(story_context_menu_text)
    story_context_menu_text = integrate_local_premium_story_caption_entities(story_context_menu_text)
    story_context_menu_path.write_text(story_context_menu_text, encoding="utf-8", newline="\n")
    chat_input_panels_path = checkout / "submodules/TelegramUI/Sources/ChatInterfaceStateInputPanels.swift"
    chat_input_panels_text = integrate_local_premium_contact_input_panel(chat_input_panels_path.read_text(encoding="utf-8"))
    chat_input_panels_path.write_text(chat_input_panels_text, encoding="utf-8", newline="\n")
    similar_channels_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageJoinedChannelBubbleContentNode/Sources/ChatMessageJoinedChannelBubbleContentNode.swift"
    similar_channels_build_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageJoinedChannelBubbleContentNode/BUILD"
    similar_channels_text, similar_channels_build = integrate_local_premium_similar_channels(
        similar_channels_path.read_text(encoding="utf-8"),
        similar_channels_build_path.read_text(encoding="utf-8"),
    )
    similar_channels_path.write_text(similar_channels_text, encoding="utf-8", newline="\n")
    similar_channels_build_path.write_text(similar_channels_build, encoding="utf-8", newline="\n")
    story_chat_build_path = checkout / "submodules/TelegramUI/Components/Stories/StoryContainerScreen/BUILD"
    story_chat_build_text = story_chat_build_path.read_text(encoding="utf-8")
    story_chat_dependencies = (
        '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n',
        '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n',
    )
    if not any(dependency in story_chat_build_text for dependency in story_chat_dependencies):
        story_chat_anchors = (
            '        "//submodules/AccountContext:AccountContext",\n',
            '        "//submodules/AccountContext",\n',
        )
        dependency_anchor = next((anchor for anchor in story_chat_anchors if story_chat_build_text.count(anchor) == 1), None)
        if dependency_anchor is None:
            raise SystemExit("Could not find StoryContainerScreen SettingsModel dependency insertion point")
        story_chat_build_path.write_text(story_chat_build_text.replace(dependency_anchor, dependency_anchor + story_chat_dependencies[0], 1), encoding="utf-8", newline="\n")

    text_processing_path = checkout / "submodules/TelegramUI/Components/TextProcessingScreen/Sources/TextProcessingScreen.swift"
    text_processing_build_path = checkout / "submodules/TelegramUI/Components/TextProcessingScreen/BUILD"
    text_processing_text, text_processing_build = integrate_local_premium_text_processing(
        text_processing_path.read_text(encoding="utf-8"),
        text_processing_build_path.read_text(encoding="utf-8"),
    )
    text_processing_path.write_text(text_processing_text, encoding="utf-8", newline="\n")
    text_processing_build_path.write_text(text_processing_build, encoding="utf-8", newline="\n")

    avatar_editor_path = checkout / "submodules/TelegramUI/Components/AvatarEditorScreen/Sources/AvatarEditorScreen.swift"
    avatar_editor_text = integrate_local_premium_avatar_editor(avatar_editor_path.read_text(encoding="utf-8"))
    avatar_editor_path.write_text(avatar_editor_text, encoding="utf-8", newline="\n")
    avatar_editor_build_path = checkout / "submodules/TelegramUI/Components/AvatarEditorScreen/BUILD"
    avatar_editor_build = avatar_editor_build_path.read_text(encoding="utf-8")
    settings_model_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if settings_model_dependency not in avatar_editor_build:
        account_context_dependency = '        "//submodules/AccountContext:AccountContext",\n'
        if avatar_editor_build.count(account_context_dependency) != 1:
            raise SystemExit("Could not find AvatarEditorScreen SettingsModel dependency point")
        avatar_editor_build = avatar_editor_build.replace(account_context_dependency, account_context_dependency + settings_model_dependency, 1)
        avatar_editor_build_path.write_text(avatar_editor_build, encoding="utf-8", newline="\n")

    emoji_status_path = checkout / "submodules/TelegramUI/Components/EmojiStatusSelectionComponent/Sources/EmojiStatusSelectionComponent.swift"
    emoji_status_text = integrate_local_premium_emoji_status_search(emoji_status_path.read_text(encoding="utf-8"))
    emoji_status_path.write_text(emoji_status_text, encoding="utf-8", newline="\n")
    emoji_status_build_path = checkout / "submodules/TelegramUI/Components/EmojiStatusSelectionComponent/BUILD"
    emoji_status_build_text = emoji_status_build_path.read_text(encoding="utf-8")
    emoji_status_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if emoji_status_dependency not in emoji_status_build_text:
        dependency_anchor = '        "//submodules/TelegramUI/Components/EmojiStatusComponent:EmojiStatusComponent",\n'
        if emoji_status_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find EmojiStatusSelectionComponent SettingsModel dependency insertion point")
        emoji_status_build_path.write_text(emoji_status_build_text.replace(dependency_anchor, dependency_anchor + emoji_status_dependency, 1), encoding="utf-8", newline="\n")

    emoji_suggestions_path = checkout / "submodules/TelegramUI/Components/EmojiSuggestionsComponent/Sources/EmojiSuggestionsComponent.swift"
    emoji_suggestions_text = integrate_local_premium_emoji_suggestions(emoji_suggestions_path.read_text(encoding="utf-8"))
    emoji_suggestions_path.write_text(emoji_suggestions_text, encoding="utf-8", newline="\n")
    emoji_suggestions_build_path = checkout / "submodules/TelegramUI/Components/EmojiSuggestionsComponent/BUILD"
    emoji_suggestions_build_text = emoji_suggestions_build_path.read_text(encoding="utf-8")
    emoji_suggestions_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if emoji_suggestions_dependency not in emoji_suggestions_build_text:
        dependency_anchor = '        "//submodules/AccountContext:AccountContext",\n'
        if emoji_suggestions_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find EmojiSuggestionsComponent SettingsModel dependency insertion point")
        emoji_suggestions_build_path.write_text(emoji_suggestions_build_text.replace(dependency_anchor, dependency_anchor + emoji_suggestions_dependency, 1), encoding="utf-8", newline="\n")

    emoji_pager_path = checkout / "submodules/TelegramUI/Components/EntityKeyboard/Sources/EmojiPagerContentSignals.swift"
    emoji_pager_text = integrate_local_premium_emoji_pager(emoji_pager_path.read_text(encoding="utf-8"))
    emoji_pager_path.write_text(emoji_pager_text, encoding="utf-8", newline="\n")
    emoji_pager_build_path = checkout / "submodules/TelegramUI/Components/EntityKeyboard/BUILD"
    emoji_pager_build_text = emoji_pager_build_path.read_text(encoding="utf-8")
    emoji_pager_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if emoji_pager_dependency not in emoji_pager_build_text:
        dependency_anchor = '        "//submodules/AccountContext:AccountContext",\n'
        if emoji_pager_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find EntityKeyboard SettingsModel dependency insertion point")
        emoji_pager_build_path.write_text(emoji_pager_build_text.replace(dependency_anchor, dependency_anchor + emoji_pager_dependency, 1), encoding="utf-8", newline="\n")

    emoji_queries_path = checkout / "submodules/TelegramUI/Sources/ChatInterfaceStateContextQueries.swift"
    emoji_queries_text = integrate_local_premium_emoji_search(emoji_queries_path.read_text(encoding="utf-8"))
    emoji_queries_path.write_text(emoji_queries_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into inline premium-emoji search")

    emoji_search_path = checkout / "submodules/TelegramUI/Components/EntityKeyboard/Sources/EmojiSearchContent.swift"
    emoji_search_text = integrate_local_premium_emoji_search_source(emoji_search_path.read_text(encoding="utf-8"))
    emoji_search_path.write_text(emoji_search_text, encoding="utf-8", newline="\n")
    context_queries_path = checkout / "submodules/TelegramUI/Components/MessageInputPanelComponent/Sources/InputContextQueries.swift"
    context_queries_text = integrate_local_premium_emoji_search_source(context_queries_path.read_text(encoding="utf-8"))
    context_queries_path.write_text(context_queries_text, encoding="utf-8", newline="\n")
    context_queries_build_path = checkout / "submodules/TelegramUI/Components/MessageInputPanelComponent/BUILD"
    context_queries_build_text = context_queries_build_path.read_text(encoding="utf-8")
    context_queries_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel",\n'
    if context_queries_dependency not in context_queries_build_text:
        dependency_anchor = '        "//submodules/AccountContext",\n'
        if context_queries_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find MessageInputPanelComponent SettingsModel dependency insertion point")
        context_queries_build_path.write_text(context_queries_build_text.replace(dependency_anchor, dependency_anchor + context_queries_dependency, 1), encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into emoji search and composer query paths")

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
    logout_options_path = checkout / "submodules/SettingsUI/Sources/LogoutOptionsController.swift"
    logout_options_text = integrate_local_premium_account_limit(logout_options_path.read_text(encoding="utf-8"))
    logout_options_path.write_text(logout_options_text, encoding="utf-8", newline="\n")
    delete_account_options_path = checkout / "submodules/SettingsUI/Sources/DeleteAccountOptionsController.swift"
    delete_account_options_text = integrate_local_premium_account_limit(delete_account_options_path.read_text(encoding="utf-8"))
    delete_account_options_path.write_text(delete_account_options_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into settings rows and account-count limits")

    privacy_security_path = checkout / "submodules/SettingsUI/Sources/Privacy and Security/PrivacyAndSecurityController.swift"
    privacy_security_text = integrate_local_premium_voice_message_privacy(privacy_security_path.read_text(encoding="utf-8"))
    privacy_security_path.write_text(privacy_security_text, encoding="utf-8", newline="\n")
    privacy_security_build_path = checkout / "submodules/SettingsUI/BUILD"
    privacy_security_build_text = privacy_security_build_path.read_text(encoding="utf-8")
    if settings_model_dependency not in privacy_security_build_text:
        dependency_anchor = '        "//submodules/AccountContext:AccountContext",\n'
        if privacy_security_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find SettingsUI SettingsModel dependency insertion point")
        privacy_security_build_path.write_text(privacy_security_build_text.replace(dependency_anchor, dependency_anchor + settings_model_dependency, 1), encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into voice-message privacy settings")

    selective_privacy_path = checkout / "submodules/SettingsUI/Sources/Privacy and Security/SelectivePrivacySettingsController.swift"
    selective_privacy_text = integrate_local_premium_voice_message_privacy_editor(selective_privacy_path.read_text(encoding="utf-8"))
    selective_privacy_path.write_text(selective_privacy_text, encoding="utf-8", newline="\n")
    print("Integrated local Premium into the voice-message privacy editor")

    incoming_privacy_path = checkout / "submodules/SettingsUI/Sources/Privacy and Security/IncomingMessagePrivacyScreen.swift"
    incoming_privacy_text = integrate_local_premium_incoming_message_privacy(incoming_privacy_path.read_text(encoding="utf-8"))
    incoming_privacy_path.write_text(incoming_privacy_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into incoming paid-message controls")

    theme_settings_path = checkout / "submodules/SettingsUI/Sources/Themes/ThemeSettingsController.swift"
    theme_settings_text = integrate_local_premium_app_icons(theme_settings_path.read_text(encoding="utf-8"))
    theme_settings_path.write_text(theme_settings_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into app-icon selection")

    settings_search_path = checkout / "submodules/SettingsUI/Sources/Search/SettingsSearchableItems.swift"
    settings_search_text = integrate_local_premium_folder_create_search_limit(settings_search_path.read_text(encoding="utf-8"))
    settings_search_path.write_text(settings_search_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into Settings-search folder creation")

    localization_path = checkout / "submodules/SettingsUI/Sources/Language Selection/LocalizationListControllerNode.swift"
    localization_text = integrate_local_premium_chat_translation(localization_path.read_text(encoding="utf-8"))
    localization_path.write_text(localization_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into chat-translation settings")

    installed_stickers_path = checkout / "submodules/SettingsUI/Sources/Stickers/InstalledStickerPacksController.swift"
    installed_stickers_text = integrate_local_premium_installed_sticker_quick_reaction(installed_stickers_path.read_text(encoding="utf-8"))
    installed_stickers_path.write_text(installed_stickers_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into installed-sticker quick-reaction settings")

    emoji_context_path = checkout / "submodules/TelegramUI/Sources/EmojisChatInputContextPanelNode.swift"
    emoji_context_text = integrate_local_premium_custom_emoji_context_menu(emoji_context_path.read_text(encoding="utf-8"))
    emoji_context_path.write_text(emoji_context_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into custom-emoji context menus")

    archive_settings_path = checkout / "submodules/SettingsUI/Sources/ArchiveSettingsController.swift"
    archive_settings_text = integrate_local_premium_archive_settings(archive_settings_path.read_text(encoding="utf-8"))
    archive_settings_path.write_text(archive_settings_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into archive settings")

    chat_upload_path = checkout / "submodules/TelegramUI/Sources/ChatControllerOpenAttachmentMenu.swift"
    story_upload_path = checkout / "submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemSetContainerViewSendMessage.swift"
    chat_upload_text, story_upload_text = integrate_local_premium_file_uploads(
        chat_upload_path.read_text(encoding="utf-8"),
        story_upload_path.read_text(encoding="utf-8"),
    )
    chat_upload_text = integrate_local_premium_attachment_actions(chat_upload_text)
    chat_upload_path.write_text(chat_upload_text, encoding="utf-8", newline="\n")
    story_upload_path.write_text(story_upload_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into chat and Story file-upload limits")

    sticker_picker_path = checkout / "submodules/TelegramUI/Components/StickerPickerScreen/Sources/StickerPickerScreen.swift"
    sticker_picker_build_path = checkout / "submodules/TelegramUI/Components/StickerPickerScreen/BUILD"
    sticker_picker_text, sticker_picker_build = integrate_local_premium_sticker_link(
        sticker_picker_path.read_text(encoding="utf-8"),
        sticker_picker_build_path.read_text(encoding="utf-8"),
    )
    sticker_picker_path.write_text(sticker_picker_text, encoding="utf-8", newline="\n")
    sticker_picker_build_path.write_text(sticker_picker_build, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into sticker editor link action")

    wallpaper_gallery_path = checkout / "submodules/TelegramUI/Components/Settings/WallpaperGalleryScreen/Sources/WallpaperGalleryController.swift"
    wallpaper_gallery_build_path = checkout / "submodules/TelegramUI/Components/Settings/WallpaperGalleryScreen/BUILD"
    wallpaper_gallery_text, wallpaper_gallery_build = integrate_local_premium_wallpaper_gallery(
        wallpaper_gallery_path.read_text(encoding="utf-8"),
        wallpaper_gallery_build_path.read_text(encoding="utf-8"),
    )
    wallpaper_gallery_path.write_text(wallpaper_gallery_text, encoding="utf-8", newline="\n")
    wallpaper_gallery_build_path.write_text(wallpaper_gallery_build, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into profile wallpaper controls")

    theme_accent_path = checkout / "submodules/TelegramUI/Components/Settings/ThemeAccentColorScreen/Sources/ThemeAccentColorControllerNode.swift"
    theme_accent_build_path = checkout / "submodules/TelegramUI/Components/Settings/ThemeAccentColorScreen/BUILD"
    theme_accent_text, theme_accent_build = integrate_local_premium_theme_accent(
        theme_accent_path.read_text(encoding="utf-8"),
        theme_accent_build_path.read_text(encoding="utf-8"),
    )
    theme_accent_path.write_text(theme_accent_text, encoding="utf-8", newline="\n")
    theme_accent_build_path.write_text(theme_accent_build, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into theme accent controls")

    copy_protection_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerCopyProtectionInfoScreen/Sources/PeerCopyProtectionInfoScreen.swift"
    copy_protection_build_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerCopyProtectionInfoScreen/BUILD"
    copy_protection_text, copy_protection_build = integrate_local_premium_copy_protection(
        copy_protection_path.read_text(encoding="utf-8"),
        copy_protection_build_path.read_text(encoding="utf-8"),
    )
    copy_protection_path.write_text(copy_protection_text, encoding="utf-8", newline="\n")
    copy_protection_build_path.write_text(copy_protection_build, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into copy-protection controls")

    ads_info_path = checkout / "submodules/TelegramUI/Components/Ads/AdsInfoScreen/Sources/AdsInfoScreen.swift"
    ads_info_build_path = checkout / "submodules/TelegramUI/Components/Ads/AdsInfoScreen/BUILD"
    ads_info_text, ads_info_build = integrate_local_premium_ads_info_remove(
        ads_info_path.read_text(encoding="utf-8"),
        ads_info_build_path.read_text(encoding="utf-8"),
    )
    ads_info_path.write_text(ads_info_text, encoding="utf-8", newline="\n")
    ads_info_build_path.write_text(ads_info_build, encoding="utf-8", newline="\n")

    chat_list_search_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenSearch.swift"
    chat_list_search_build_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/BUILD"
    chat_list_search_text, chat_list_search_build = integrate_local_premium_chat_list_search_remove_ad(
        chat_list_search_path.read_text(encoding="utf-8"),
        chat_list_search_build_path.read_text(encoding="utf-8"),
    )
    chat_list_search_path.write_text(chat_list_search_text, encoding="utf-8", newline="\n")
    chat_list_search_build_path.write_text(chat_list_search_build, encoding="utf-8", newline="\n")

    todo_context_path = checkout / "submodules/TelegramUI/Sources/Chat/ChatControllerOpenTodoContextMenu.swift"
    todo_context_text = integrate_local_premium_chat_todo_context_menu(todo_context_path.read_text(encoding="utf-8"))
    todo_context_path.write_text(todo_context_text, encoding="utf-8", newline="\n")
    profile_chat_settings_path = checkout / "submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Actions/ProfileChatSettingsHandler.swift"
    profile_chat_settings_text = integrate_local_premium_profile_copy_protection(profile_chat_settings_path.read_text(encoding="utf-8"))
    profile_chat_settings_path.write_text(profile_chat_settings_text, encoding="utf-8", newline="\n")
    profile_button_action_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenPerformButtonAction.swift"
    profile_button_action_text = integrate_local_premium_peer_copy_protection_action(profile_button_action_path.read_text(encoding="utf-8"))
    profile_button_action_path.write_text(profile_button_action_text, encoding="utf-8", newline="\n")

    name_color_path = checkout / "submodules/TelegramUI/Components/Settings/PeerNameColorScreen/Sources/UserApperanceScreen.swift"
    name_color_build_path = checkout / "submodules/TelegramUI/Components/Settings/PeerNameColorScreen/BUILD"
    name_color_text, name_color_build = integrate_local_premium_account_name_color(
        name_color_path.read_text(encoding="utf-8"),
        name_color_build_path.read_text(encoding="utf-8"),
    )
    name_color_path.write_text(name_color_text, encoding="utf-8", newline="\n")
    name_color_build_path.write_text(name_color_build, encoding="utf-8", newline="\n")
    gift_wear_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoVisualMediaPaneNode/Sources/PeerInfoGiftsPaneNode.swift"
    gift_wear_build_path = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoVisualMediaPaneNode/BUILD"
    gift_wear_text, gift_wear_build = integrate_local_premium_gift_wear_action(
        gift_wear_path.read_text(encoding="utf-8"),
        gift_wear_build_path.read_text(encoding="utf-8"),
    )
    gift_wear_path.write_text(gift_wear_text, encoding="utf-8", newline="\n")
    gift_wear_build_path.write_text(gift_wear_build, encoding="utf-8", newline="\n")
    owned_gift_path = checkout / "submodules/TelegramUI/Components/Gifts/GiftViewScreen/Sources/GiftViewScreen.swift"
    owned_gift_build_path = checkout / "submodules/TelegramUI/Components/Gifts/GiftViewScreen/BUILD"
    owned_gift_text, owned_gift_build = integrate_local_premium_owned_gift_badge(
        owned_gift_path.read_text(encoding="utf-8"),
        owned_gift_build_path.read_text(encoding="utf-8"),
    )
    owned_gift_path.write_text(owned_gift_text, encoding="utf-8", newline="\n")
    owned_gift_build_path.write_text(owned_gift_build, encoding="utf-8", newline="\n")
    gift_options_path = checkout / "submodules/TelegramUI/Components/Gifts/GiftOptionsScreen/Sources/GiftOptionsScreen.swift"
    gift_options_build_path = checkout / "submodules/TelegramUI/Components/Gifts/GiftOptionsScreen/BUILD"
    gift_options_text, gift_options_build = integrate_local_premium_gift_options(
        gift_options_path.read_text(encoding="utf-8"),
        gift_options_build_path.read_text(encoding="utf-8"),
    )
    gift_options_path.write_text(gift_options_text, encoding="utf-8", newline="\n")
    gift_options_build_path.write_text(gift_options_build, encoding="utf-8", newline="\n")
    qr_studio_path = checkout / "submodules/TelegramUI/Components/QrStudioScreen/Sources/QrStudioScreen.swift"
    qr_studio_build_path = checkout / "submodules/TelegramUI/Components/QrStudioScreen/BUILD"
    qr_studio_text, qr_studio_build = integrate_local_premium_qr_studio(
        qr_studio_path.read_text(encoding="utf-8"),
        qr_studio_build_path.read_text(encoding="utf-8"),
    )
    qr_studio_path.write_text(qr_studio_text, encoding="utf-8", newline="\n")
    qr_studio_build_path.write_text(qr_studio_build, encoding="utf-8", newline="\n")
    qr_emoji_tab_path = checkout / "submodules/TelegramUI/Components/QrStudioScreen/Sources/QrStudioEmojiTabView.swift"
    qr_emoji_tab_text = integrate_local_premium_qr_emoji_tab(qr_emoji_tab_path.read_text(encoding="utf-8"))
    qr_emoji_tab_path.write_text(qr_emoji_tab_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into todo, profile sharing, name colors, collectible gifts, and QR themes")

    saved_gifs_path = checkout / "submodules/TelegramCore/Sources/State/SynchronizeSavedGifsOperation.swift"
    telegram_core_build_path = checkout / "submodules/TelegramCore/BUILD"
    saved_gifs_text, telegram_core_build = integrate_local_premium_saved_gif_limit(
        saved_gifs_path.read_text(encoding="utf-8"),
        telegram_core_build_path.read_text(encoding="utf-8"),
    )
    saved_gifs_path.write_text(saved_gifs_text, encoding="utf-8", newline="\n")
    telegram_core_build_path.write_text(telegram_core_build, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into saved-GIF limits")

    saved_stickers_path = checkout / "submodules/TelegramCore/Sources/TelegramEngine/Stickers/SavedStickers.swift"
    saved_stickers_text, telegram_core_build = integrate_local_premium_saved_sticker_limit(
        saved_stickers_path.read_text(encoding="utf-8"),
        telegram_core_build_path.read_text(encoding="utf-8"),
    )
    saved_stickers_path.write_text(saved_stickers_text, encoding="utf-8", newline="\n")
    telegram_core_build_path.write_text(telegram_core_build, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into saved-sticker limits")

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
    postbox_api_path = checkout / "submodules/Postbox/Sources/Postbox.swift"
    postbox_api = integrate_postbox_all_peer_read_states(postbox_api_path.read_text(encoding="utf-8"))
    postbox_api_path.write_text(postbox_api, encoding="utf-8", newline="\n")
    print("Recorded explicit Postbox allowances for the local archive paths")

    update_peers_path = checkout / "submodules/TelegramCore/Sources/UpdatePeers.swift"
    update_peers_text = integrate_kicked_chat_retention(update_peers_path.read_text(encoding="utf-8"))
    update_peers_path.write_text(update_peers_text, encoding="utf-8", newline="\n")
    print("Retained cached kicked cloud chats in the local Archive list")

    for source, relative_destination in FILES:
        if not source.is_file():
            raise SystemExit(f"Missing overlay file: {source}")
        destination = checkout / relative_destination
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.read_bytes() != source.read_bytes() and not args.force:
            raise SystemExit(f"Refusing to overwrite differing source: {destination}")
        shutil.copyfile(source, destination)
        print(f"Applied {source.relative_to(ROOT)} -> {relative_destination}")

    chat_history_list_path = checkout / "submodules/TelegramUI/Sources/ChatHistoryListNode.swift"
    chat_history_list_text = integrate_sponsored_ad_visibility(chat_history_list_path.read_text(encoding="utf-8"))
    chat_history_list_path.write_text(chat_history_list_text, encoding="utf-8", newline="\n")
    print("Integrated account-local sponsored-ad filtering into dynamic chat ads")

    logout_cleanup_targets = (
        (
            Path("submodules/TelegramUI/Sources/ApplicationContext.swift"),
            (
                ('let _ = logoutFromAccount(id: accountId, accountManager: accountManager, alreadyLoggedOutRemotely: false).start()', "context.account.peerId"),
                ('let _ = logoutFromAccount(id: accountId, accountManager: accountManager, alreadyLoggedOutRemotely: true).start()', "strongSelf.context.account.peerId"),
                ('let _ = logoutFromAccount(id: strongSelf.context.account.id, accountManager: strongSelf.context.sharedContext.accountManager, alreadyLoggedOutRemotely: false).start()', "strongSelf.context.account.peerId"),
            ),
        ),
        (
            Path("submodules/TelegramUI/Sources/SharedNotificationManager.swift"),
            (("let _ = logoutFromAccount(id: account.id, accountManager: accountManager, alreadyLoggedOutRemotely: true).startStandalone()", "account.peerId"),),
        ),
        (
            Path("submodules/SettingsUI/Sources/LogoutOptionsController.swift"),
            (("let _ = logoutFromAccount(id: context.account.id, accountManager: context.sharedContext.accountManager, alreadyLoggedOutRemotely: false).start()", "context.account.peerId"),),
        ),
        (
            Path("submodules/SettingsUI/Sources/DeleteAccountDataController.swift"),
            (("let _ = logoutFromAccount(id: accountId, accountManager: accountManager, alreadyLoggedOutRemotely: false).start(completed: {", "context.account.peerId"),),
        ),
        (
            Path("submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsRowActions.swift"),
            (("let _ = logoutFromAccount(id: id, accountManager: self.context.sharedContext.accountManager, alreadyLoggedOutRemotely: false).startStandalone()", "self.context.account.peerId"),),
        ),
        (
            Path("submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsTabActions.swift"),
            (("let _ = logoutFromAccount(id: id, accountManager: strongSelf.context.sharedContext.accountManager, alreadyLoggedOutRemotely: false).startStandalone()", "strongSelf.context.account.peerId"),),
        ),
    )
    for relative_path, logout_calls in logout_cleanup_targets:
        logout_path = checkout / relative_path
        logout_text = integrate_logout_local_data_cleanup(logout_path.read_text(encoding="utf-8"), logout_calls)
        logout_path.write_text(logout_text, encoding="utf-8", newline="\n")
    print("Integrated AyuGram local-data cleanup into account logout paths")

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

    if "groupedMessageFilterTexts" not in history:
        anchor = "    var count = 0\n    loop: for entry in view.entries {\n"
        if history.count(anchor) != 1:
            raise SystemExit(f"Could not find message loop anchor in {HISTORY_SOURCE}")
        history = history.replace(anchor, HISTORY_GROUP_TEXTS + anchor, 1)
    if "localMessageFilter.shouldHideMessage" not in history:
        anchor = "        if pendingRemovedMessages.contains(message.id) {\n            continue\n        }\n"
        if history.count(anchor) != 1:
            raise SystemExit(f"Expected one pending-removal anchor in {HISTORY_SOURCE}")
        history = history.replace(anchor, HISTORY_FILTER_CALL + "\n" + anchor, 1)
    elif "shouldHideMessage(text: message.text" in history:
        history = history.replace(HISTORY_LEGACY_FILTER_CALL, HISTORY_FILTER_CALL, 1)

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

    stories_v2_path = checkout / "submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenStories.swift"
    stories_v2_text = integrate_local_premium_chat_ui_gates(stories_v2_path.read_text(encoding="utf-8"))
    stories_v2_path.write_text(stories_v2_text, encoding="utf-8", newline="\n")

    instant_video_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageInteractiveInstantVideoNode/Sources/ChatMessageInteractiveInstantVideoNode.swift"
    instant_video_text = integrate_local_premium_transcription_progress(instant_video_path.read_text(encoding="utf-8"))
    instant_video_path.write_text(instant_video_text, encoding="utf-8", newline="\n")
    file_node_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift"
    file_node_text = integrate_local_premium_transcription_progress(file_node_path.read_text(encoding="utf-8"))
    file_node_path.write_text(file_node_text, encoding="utf-8", newline="\n")
    print("Integrated local Premium and boost transcription progress gates")

    chat_controller = checkout / "submodules/TelegramUI/Sources/ChatController.swift"
    chat_controller_text = integrate_auto_scheduling(chat_controller.read_text(encoding="utf-8"))
    chat_controller_text = integrate_deleted_message_mark_toast(chat_controller_text)
    chat_controller_text = integrate_secret_chat_video_capture_suppression(chat_controller_text)
    chat_controller_text = integrate_secret_chat_capture_ui(chat_controller_text, "chat_controller")
    chat_controller_text = integrate_local_premium_chat_state(chat_controller_text)
    chat_controller_text = integrate_local_premium_todo_send_gate(chat_controller_text)
    chat_controller_text = integrate_local_premium_no_ads_action(chat_controller_text)
    chat_controller_text = integrate_local_premium_chat_reaction_state(chat_controller_text)
    chat_controller.write_text(chat_controller_text, encoding="utf-8", newline="\n")

    screen_capture_path = checkout / "submodules/ScreenCaptureDetection/Sources/ScreenCaptureDetection.swift"
    screen_capture_text = integrate_secret_chat_screenshot_capture(screen_capture_path.read_text(encoding="utf-8"))
    screen_capture_path.write_text(screen_capture_text, encoding="utf-8", newline="\n")

    gallery_path = checkout / "submodules/GalleryUI/Sources/GalleryController.swift"
    gallery_text = integrate_still_screenshot_only(gallery_path.read_text(encoding="utf-8"))
    gallery_path.write_text(gallery_text, encoding="utf-8", newline="\n")
    secret_media_preview_path = checkout / "submodules/GalleryUI/Sources/SecretMediaPreviewController.swift"
    secret_media_preview_text = integrate_still_screenshot_only(secret_media_preview_path.read_text(encoding="utf-8"))
    secret_media_preview_path.write_text(secret_media_preview_text, encoding="utf-8", newline="\n")
    chat_capture_node_path = checkout / "submodules/TelegramUI/Sources/ChatControllerNode.swift"
    chat_capture_node_text = integrate_secret_chat_capture_ui(chat_capture_node_path.read_text(encoding="utf-8"), "chat_node")
    chat_capture_node_path.write_text(chat_capture_node_text, encoding="utf-8", newline="\n")
    message_menu_capture_path = checkout / "submodules/TelegramUI/Sources/Chat/ChatControllerOpenMessageContextMenu.swift"
    message_menu_capture_text = integrate_secret_chat_capture_ui(message_menu_capture_path.read_text(encoding="utf-8"), "message_menu")
    message_menu_capture_path.write_text(message_menu_capture_text, encoding="utf-8", newline="\n")
    gallery_footer_capture_path = checkout / "submodules/GalleryUI/Sources/ChatItemGalleryFooterContentNode.swift"
    gallery_footer_capture_text = integrate_secret_chat_capture_ui(gallery_footer_capture_path.read_text(encoding="utf-8"), "gallery_footer")
    gallery_footer_capture_path.write_text(gallery_footer_capture_text, encoding="utf-8", newline="\n")
    message_media_capture_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageInteractiveMediaNode/Sources/ChatMessageInteractiveMediaNode.swift"
    message_media_capture_text = integrate_secret_chat_capture_ui(message_media_capture_path.read_text(encoding="utf-8"), "message_media")
    message_media_capture_path.write_text(message_media_capture_text, encoding="utf-8", newline="\n")

    input_panels = checkout / "submodules/TelegramUI/Sources/ChatInterfaceStateInputPanels.swift"
    input_panels_text = integrate_local_premium_required_messaging_panel(input_panels.read_text(encoding="utf-8"))
    input_panels.write_text(input_panels_text, encoding="utf-8", newline="\n")
    chat_empty_node = checkout / "submodules/TelegramUI/Components/Chat/ChatEmptyNode/Sources/ChatEmptyNode.swift"
    chat_empty_build = checkout / "submodules/TelegramUI/Components/Chat/ChatEmptyNode/BUILD"
    chat_empty_text, chat_empty_build_text = integrate_local_premium_empty_chat_gate(
        chat_empty_node.read_text(encoding="utf-8"),
        chat_empty_build.read_text(encoding="utf-8"),
    )
    chat_empty_node.write_text(chat_empty_text, encoding="utf-8", newline="\n")
    chat_empty_build.write_text(chat_empty_build_text, encoding="utf-8", newline="\n")
    chat_display_path = checkout / "submodules/TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift"
    chat_display_text = integrate_local_premium_chat_display_gates(chat_display_path.read_text(encoding="utf-8"))
    chat_display_path.write_text(chat_display_text, encoding="utf-8", newline="\n")
    todo_bubble_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageTodoBubbleContentNode/Sources/ChatMessageTodoBubbleContentNode.swift"
    todo_bubble_build_path = checkout / "submodules/TelegramUI/Components/Chat/ChatMessageTodoBubbleContentNode/BUILD"
    todo_bubble_text, todo_bubble_build = integrate_local_premium_todo_bubble(
        todo_bubble_path.read_text(encoding="utf-8"),
        todo_bubble_build_path.read_text(encoding="utf-8"),
    )
    todo_bubble_path.write_text(todo_bubble_text, encoding="utf-8", newline="\n")
    todo_bubble_build_path.write_text(todo_bubble_build, encoding="utf-8", newline="\n")
    chat_list_controller_path = checkout / "submodules/ChatListUI/Sources/ChatListController.swift"
    chat_list_controller_text = integrate_local_premium_chat_list_filters(chat_list_controller_path.read_text(encoding="utf-8"))
    chat_list_controller_text = integrate_local_premium_chat_list_presentation(chat_list_controller_text)
    chat_list_controller_text = integrate_local_premium_chat_list_tab_menu(chat_list_controller_text)
    chat_list_controller_text = integrate_local_premium_chat_list_folder_add(chat_list_controller_text)
    chat_list_controller_path.write_text(chat_list_controller_text, encoding="utf-8", newline="\n")
    chat_list_node_path = checkout / "submodules/ChatListUI/Sources/Node/ChatListNode.swift"
    chat_list_node_text = integrate_local_premium_chat_list_node_state(chat_list_node_path.read_text(encoding="utf-8"))
    chat_list_node_path.write_text(chat_list_node_text, encoding="utf-8", newline="\n")
    chat_search_path = checkout / "submodules/ChatListUI/Sources/ChatListSearchContainerNode.swift"
    chat_search_text = integrate_local_premium_chat_search_download_menu(chat_search_path.read_text(encoding="utf-8"))
    chat_search_path.write_text(chat_search_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into legacy chat-list folder tabs and member limits")
    filter_preset_list_path = checkout / "submodules/ChatListUI/Sources/ChatListFilterPresetListController.swift"
    filter_preset_list_text = integrate_local_premium_folder_preset_settings(filter_preset_list_path.read_text(encoding="utf-8"))
    filter_preset_list_text = integrate_local_premium_folder_preset_creation(filter_preset_list_text)
    filter_preset_list_path.write_text(filter_preset_list_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into suggested and manual folder creation limits")
    filter_preset_editor_path = checkout / "submodules/ChatListUI/Sources/ChatListFilterPresetController.swift"
    filter_preset_editor_text = integrate_local_premium_folder_preset_editor(filter_preset_editor_path.read_text(encoding="utf-8"))
    filter_preset_editor_path.write_text(filter_preset_editor_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into folder editor presentation controls")
    chat_controller_node = checkout / "submodules/TelegramUI/Sources/ChatControllerNode.swift"
    chat_controller_node_text = integrate_local_premium_rich_text_gate(chat_controller_node.read_text(encoding="utf-8"))
    chat_controller_node_text = integrate_local_premium_ad_close_action(chat_controller_node_text)
    chat_controller_node.write_text(chat_controller_node_text, encoding="utf-8", newline="\n")
    message_action_options_path = checkout / "submodules/TelegramUI/Sources/Chat/ChatMessageActionOptions.swift"
    message_action_options_text = integrate_local_premium_forward_rich_text(message_action_options_path.read_text(encoding="utf-8"))
    message_action_options_path.write_text(message_action_options_text, encoding="utf-8", newline="\n")
    peer_selection_path = checkout / "submodules/TelegramUI/Components/PeerSelectionController/Sources/PeerSelectionControllerNode.swift"
    peer_selection_text = integrate_local_premium_forward_selection(peer_selection_path.read_text(encoding="utf-8"))
    peer_selection_path.write_text(peer_selection_text, encoding="utf-8", newline="\n")
    rich_text_attachment_path = checkout / "submodules/TelegramUI/Components/RichTextAttachmentScreen/Sources/RichTextAttachmentScreen.swift"
    rich_text_attachment_build_path = checkout / "submodules/TelegramUI/Components/RichTextAttachmentScreen/BUILD"
    rich_text_attachment_text, rich_text_attachment_build = integrate_local_premium_rich_text_attachment(
        rich_text_attachment_path.read_text(encoding="utf-8"),
        rich_text_attachment_build_path.read_text(encoding="utf-8"),
    )
    rich_text_attachment_path.write_text(rich_text_attachment_text, encoding="utf-8", newline="\n")
    rich_text_attachment_build_path.write_text(rich_text_attachment_build, encoding="utf-8", newline="\n")
    chat_content_data_path = checkout / "submodules/TelegramUI/Sources/ChatControllerContentData.swift"
    chat_content_data = integrate_local_premium_chat_translation_runtime(chat_content_data_path.read_text(encoding="utf-8"))
    chat_content_data_path.write_text(chat_content_data, encoding="utf-8", newline="\n")
    print("Integrated opt-in automatic scheduling in common chat send paths")

    presence_manager = checkout / "submodules/TelegramCore/Sources/State/ManagedAccountPresence.swift"
    presence_text = integrate_online_presence(presence_manager.read_text(encoding="utf-8"))
    presence_manager.write_text(presence_text, encoding="utf-8", newline="\n")
    typing_path = checkout / TYPING_SOURCE
    typing_text = integrate_ghost_typing(typing_path.read_text(encoding="utf-8"))
    typing_path.write_text(typing_text, encoding="utf-8", newline="\n")
    typing_stop_path = checkout / "submodules/TelegramCore/Sources/State/TypingDraftStop.swift"
    typing_stop_text = integrate_ghost_typing_stop_draft(typing_stop_path.read_text(encoding="utf-8"))
    typing_stop_path.write_text(typing_stop_text, encoding="utf-8", newline="\n")
    typing_engine_path = checkout / "submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift"
    typing_engine_text = integrate_ghost_typing_stop_draft_call(typing_engine_path.read_text(encoding="utf-8"))
    typing_engine_path.write_text(typing_engine_text, encoding="utf-8", newline="\n")
    print("Applied the account-scoped Ghost Mode typing gate to start and stop draft RPCs")
    print("Integrated account-scoped Ghost Mode typing suppression")
    read_sync_path = checkout / READ_SYNC_SOURCE
    read_sync_text = integrate_read_receipt_gate(read_sync_path.read_text(encoding="utf-8"))
    read_sync_path.write_text(read_sync_text, encoding="utf-8", newline="\n")
    engine_messages_path = checkout / ENGINE_MESSAGES_SOURCE
    engine_messages_text = integrate_ttl_read_receipt_api(engine_messages_path.read_text(encoding="utf-8"))
    engine_messages_text = integrate_manual_read_until_api(engine_messages_text)
    engine_messages_path.write_text(engine_messages_text, encoding="utf-8", newline="\n")
    consumed_message_path = checkout / CONSUMED_MESSAGE_SOURCE
    consumed_message_text = integrate_ttl_secret_read_gate(consumed_message_path.read_text(encoding="utf-8"))
    consumed_message_text = integrate_manual_read_until_core(consumed_message_text)
    consumed_message_text = integrate_ghost_cloud_content_receipts(consumed_message_text)
    consumed_message_path.write_text(consumed_message_text, encoding="utf-8", newline="\n")
    context_menu_path = checkout / "submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift"
    context_menu_text = integrate_manual_read_until_context(context_menu_path.read_text(encoding="utf-8"))
    context_menu_path.write_text(context_menu_text, encoding="utf-8", newline="\n")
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
    for relative_path, kind in (
        (SECRET_DELETE_SOURCE, "secret"),
        (AUTOREMOVE_SOURCE, "autoremove"),
        (INTERACTIVE_DELETE_SOURCE, "interactive"),
        (Path("submodules/TelegramCore/Sources/State/Sync/StateReplay+Finalize.swift"), "finalize"),
        (Path("submodules/TelegramCore/Sources/Account/Account.swift"), "account"),
    ):
        source_path = checkout / relative_path
        source_path.write_text(integrate_secret_ttl_deleted_message_capture(source_path.read_text(encoding="utf-8"), kind), encoding="utf-8", newline="\n")
    context_menu_path = checkout / "submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift"
    context_menu_text = integrate_message_history_viewer(context_menu_path.read_text(encoding="utf-8"))
    context_menu_text = integrate_manual_message_archive_action(context_menu_text)
    context_menu_text = integrate_ttl_context_menu_action(context_menu_text)
    context_menu_text = integrate_local_premium_chat_ui_gates(context_menu_text)
    context_menu_text = integrate_local_premium_message_action_limits(context_menu_text)
    context_menu_path.write_text(context_menu_text, encoding="utf-8", newline="\n")
    delete_confirmation_path = checkout / "submodules/TelegramUI/Sources/ChatControllerAdminBanUsers.swift"
    delete_confirmation_text = integrate_delete_confirmation_archive_checkbox(delete_confirmation_path.read_text(encoding="utf-8"))
    delete_confirmation_path.write_text(delete_confirmation_text, encoding="utf-8", newline="\n")
    reaction_context_menu_path = checkout / "submodules/TelegramUI/Sources/Chat/ChatControllerOpenMessageContextMenu.swift"
    reaction_context_menu_text = integrate_local_premium_reaction_context_menu(reaction_context_menu_path.read_text(encoding="utf-8"))
    reaction_context_menu_text = integrate_secret_chat_capture_ui(reaction_context_menu_text, "message_menu")
    reaction_context_menu_path.write_text(reaction_context_menu_text, encoding="utf-8", newline="\n")
    reaction_tagging_path = checkout / "submodules/TelegramUI/Sources/ChatController.swift"
    reaction_tagging_text = integrate_local_premium_reaction_tagging(reaction_tagging_path.read_text(encoding="utf-8"))
    reaction_tagging_path.write_text(reaction_tagging_text, encoding="utf-8", newline="\n")
    reaction_tagging_share_path = checkout / "submodules/TelegramUI/Sources/ChatControllerOpenMessageShareMenu.swift"
    reaction_tagging_share_text = integrate_local_premium_reaction_tagging(reaction_tagging_share_path.read_text(encoding="utf-8"))
    reaction_tagging_share_path.write_text(reaction_tagging_share_text, encoding="utf-8", newline="\n")
    reaction_tagging_context_path = checkout / "submodules/TelegramUI/Sources/ChatControllerOpenMessageReactionContextMenu.swift"
    reaction_tagging_context_text = integrate_local_premium_reaction_tagging(reaction_tagging_context_path.read_text(encoding="utf-8"))
    reaction_tagging_context_path.write_text(reaction_tagging_context_text, encoding="utf-8", newline="\n")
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
        source_text = source_path.read_text(encoding="utf-8")
        if relative_path == READ_CONSUMERS[2][0]:
            source_text = integrate_mark_all_chats_ghost_reads(source_text)
        else:
            source_text = integrate_read_consumer(source_text, account_expression, read_calls[relative_path])
        if relative_path in (READ_CONSUMERS[0][0], READ_CONSUMERS[1][0]):
            source_text = integrate_ghost_content_receipt_consumers(source_text, account_expression)
        if relative_path == READ_CONSUMERS[0][0]:
            source_text = integrate_ghost_reaction_poll_receipts(source_text)
        source_path.write_text(source_text, encoding="utf-8", newline="\n")
    account_view_tracker = checkout / "submodules/TelegramCore/Sources/State/AccountViewTracker.swift"
    account_view_text = integrate_account_view_ghost_content_receipts(account_view_tracker.read_text(encoding="utf-8"))
    account_view_tracker.write_text(account_view_text, encoding="utf-8", newline="\n")
    pending_thread_reads = checkout / "submodules/TelegramCore/Sources/State/PendingThreadReads.swift"
    pending_thread_text = integrate_legacy_thread_read_gate(pending_thread_reads.read_text(encoding="utf-8"))
    pending_thread_reads.write_text(pending_thread_text, encoding="utf-8", newline="\n")
    print("Integrated Ghost Mode local settlement in legacy and Lean read-state paths")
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

    title_panel_path = checkout / "submodules/TelegramUI/Sources/ChatInterfaceTitlePanelNodes.swift"
    search_tag_panel_path = checkout / "submodules/TelegramUI/Sources/ChatSearchTitleAccessoryPanelNode.swift"
    title_panel_text, search_tag_panel_text = integrate_local_premium_search_tags(
        title_panel_path.read_text(encoding="utf-8"),
        search_tag_panel_path.read_text(encoding="utf-8"),
    )
    title_panel_path.write_text(title_panel_text, encoding="utf-8", newline="\n")
    search_tag_panel_path.write_text(search_tag_panel_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into saved-message search tags")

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

    profile_snapshot = checkout / "submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/ProfileSnapshotAdapter.swift"
    profile_snapshot_text = integrate_local_premium_profile_snapshot(profile_snapshot.read_text(encoding="utf-8"))
    profile_snapshot.write_text(profile_snapshot_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into the own-profile badge")

    profile_component = checkout / "submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/ProfileScreenComponent.swift"
    profile_component_text = integrate_local_premium_profile_owner_text(profile_component.read_text(encoding="utf-8"))
    profile_component.write_text(profile_component_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into own-profile rich-text rendering")

    profile_items = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoProfileItems.swift"
    profile_items_text = integrate_local_premium_profile_bio_entities(profile_items.read_text(encoding="utf-8"))
    profile_items.write_text(profile_items_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into own-profile bio entities")

    forum_topic_path = checkout / "submodules/TelegramUI/Components/ForumCreateTopicScreen/Sources/ForumCreateTopicScreen.swift"
    forum_topic_text = integrate_local_premium_forum_topic_emoji(forum_topic_path.read_text(encoding="utf-8"))
    forum_topic_path.write_text(forum_topic_text, encoding="utf-8", newline="\n")
    forum_topic_build = checkout / "submodules/TelegramUI/Components/ForumCreateTopicScreen/BUILD"
    forum_topic_build_text = forum_topic_build.read_text(encoding="utf-8")
    forum_topic_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if forum_topic_dependency not in forum_topic_build_text:
        dependency_anchor = '        "//submodules/AccountContext:AccountContext",\n'
        if forum_topic_build_text.count(dependency_anchor) != 1:
            raise SystemExit("Could not find forum topic SettingsModel dependency insertion point")
        forum_topic_build.write_text(forum_topic_build_text.replace(dependency_anchor, dependency_anchor + forum_topic_dependency, 1), encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into forum topic emoji selection")

    allowed_reactions_path = checkout / "submodules/TelegramUI/Components/PeerAllowedReactionsScreen/Sources/PeerAllowedReactionsScreen.swift"
    allowed_reactions_text = integrate_local_premium_allowed_reactions_search(allowed_reactions_path.read_text(encoding="utf-8"))
    allowed_reactions_path.write_text(allowed_reactions_text, encoding="utf-8", newline="\n")
    allowed_reactions_build_path = checkout / "submodules/TelegramUI/Components/PeerAllowedReactionsScreen/BUILD"
    allowed_reactions_build_text = allowed_reactions_build_path.read_text(encoding="utf-8")
    allowed_reactions_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if allowed_reactions_dependency not in allowed_reactions_build_text:
        allowed_reactions_anchor = '        "//submodules/AccountContext",\n'
        if allowed_reactions_build_text.count(allowed_reactions_anchor) != 1:
            raise SystemExit("Could not find allowed-reactions SettingsModel dependency insertion point")
        allowed_reactions_build_path.write_text(allowed_reactions_build_text.replace(allowed_reactions_anchor, allowed_reactions_anchor + allowed_reactions_dependency, 1), encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into allowed-reactions emoji search")

    rich_text_attachment_path = checkout / "submodules/TelegramUI/Components/RichTextAttachmentScreen/Sources/RichTextAttachmentScreen.swift"
    rich_text_attachment_text = integrate_local_premium_rich_text_send_effects(rich_text_attachment_path.read_text(encoding="utf-8"))
    rich_text_attachment_path.write_text(rich_text_attachment_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium into rich-text send effects")

    account_switcher_path = checkout / "submodules/TelegramUI/Components/PeerInfo/AccountPeerContextItem/Sources/AccountPeerContextItem.swift"
    account_switcher_text = integrate_local_premium_account_switcher_badge(account_switcher_path.read_text(encoding="utf-8"))
    account_switcher_path.write_text(account_switcher_text, encoding="utf-8", newline="\n")
    account_switcher_build_path = checkout / "submodules/TelegramUI/Components/PeerInfo/AccountPeerContextItem/BUILD"
    account_switcher_build_text = account_switcher_build_path.read_text(encoding="utf-8")
    account_switcher_dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if account_switcher_dependency not in account_switcher_build_text:
        account_switcher_anchor = '        "//submodules/AccountContext",\n'
        if account_switcher_build_text.count(account_switcher_anchor) != 1:
            raise SystemExit("Could not find account-switcher SettingsModel dependency insertion point")
        account_switcher_build_path.write_text(account_switcher_build_text.replace(account_switcher_anchor, account_switcher_anchor + account_switcher_dependency, 1), encoding="utf-8", newline="\n")
    print("Integrated account-local Premium badge into account switcher")

    story_peer_list_path = checkout / "submodules/TelegramUI/Components/Stories/PeerListItemComponent/Sources/PeerListItemComponent.swift"
    story_peer_list_text = integrate_local_premium_story_peer_list_badge(story_peer_list_path.read_text(encoding="utf-8"))
    story_peer_list_path.write_text(story_peer_list_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium badge into Story peer lists")

    name_color_preview_path = checkout / "submodules/TelegramUI/Components/Settings/PeerNameColorScreen/Sources/PeerNameColorProfilePreviewItem.swift"
    name_color_preview_text = integrate_local_premium_name_color_profile_badge(name_color_preview_path.read_text(encoding="utf-8"))
    name_color_preview_path.write_text(name_color_preview_text, encoding="utf-8", newline="\n")
    print("Integrated account-local Premium badge into name-color profile preview")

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
    actions_text = integrate_local_premium_account_limit(actions_text)
    if "case .ayuGramFilters:" not in actions_text:
        anchor = "        case .dataAndStorage:\n            push(dataAndStorageController(context: self.context))\n"
        if actions_text.count(anchor) != 1:
            raise SystemExit("Could not find unique settings action insertion point")
        actions_text = actions_text.replace(anchor, anchor + "        case .ayuGramFilters:\n            push(ayuGramFilterSettingsController(context: self.context))\n", 1)
    actions.write_text(actions_text, encoding="utf-8", newline="\n")

    settings_items = checkout / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsItems.swift"
    settings_text = settings_items.read_text(encoding="utf-8")
    settings_text = integrate_local_premium_self_emoji_status_action(settings_text)
    settings_text = integrate_local_premium_settings_newsfeed_gate(settings_text)
    settings_text = integrate_local_premium_settings_account_help(settings_text)
    settings_items.write_text(settings_text, encoding="utf-8", newline="\n")
    settings_edit_page = checkout / "submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsEditPage.swift"
    settings_edit_page_text = integrate_local_premium_profile_edit_account_help(settings_edit_page.read_text(encoding="utf-8"))
    settings_edit_page.write_text(settings_edit_page_text, encoding="utf-8", newline="\n")
    if "interaction.openSettings(.ayuGramFilters)" not in settings_text:
        anchor = "    items[.advanced]!.append(PeerInfoScreenDisclosureItem(id: 2, text: presentationData.strings.Settings_ChatSettings, icon: PresentationResourcesSettings.dataAndStorage, action: {\n        interaction.openSettings(.dataAndStorage)\n    }))\n"
        if settings_text.count(anchor) != 1:
            raise SystemExit("Could not find unique legacy Settings row insertion point")
        row = "    items[.advanced]!.append(PeerInfoScreenDisclosureItem(id: 7, text: ayuGramFilterString(\"AyuGram\", \"AyuGram\"), icon: PresentationResourcesSettings.security, action: {\n        interaction.openSettings(.ayuGramFilters)\n    }))\n"
        settings_items.write_text(settings_text.replace(anchor, anchor + row, 1), encoding="utf-8", newline="\n")
    elif "AyuGram Filters\", \"Фильтры AyuGram" in settings_text:
        settings_items.write_text(settings_text.replace("AyuGram Filters\", \"Фильтры AyuGram", "AyuGram\", \"AyuGram"), encoding="utf-8", newline="\n")
        settings_text = settings_text.replace("AyuGram Filters\", \"Фильтры AyuGram", "AyuGram\", \"AyuGram")
    settings_items.write_text(settings_text, encoding="utf-8", newline="\n")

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
