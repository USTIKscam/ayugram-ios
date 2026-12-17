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

    history_node.write_text(history_node_text, encoding="utf-8", newline="\n")

    chat_controller = checkout / "submodules/TelegramUI/Sources/ChatController.swift"
    chat_controller_text = integrate_auto_scheduling(chat_controller.read_text(encoding="utf-8"))
    chat_controller.write_text(chat_controller_text, encoding="utf-8", newline="\n")
    print("Integrated opt-in automatic scheduling in common chat send paths")

    presence_manager = checkout / "submodules/TelegramCore/Sources/State/ManagedAccountPresence.swift"
    presence_text = integrate_online_presence(presence_manager.read_text(encoding="utf-8"))
    presence_manager.write_text(presence_text, encoding="utf-8", newline="\n")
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
    dependency = '        "//submodules/TelegramUI/Components/Settings/SettingsModel",\n'
    if dependency not in build_text:
        anchor = '        "//submodules/SettingsUI",\n'
        if build_text.count(anchor) != 1:
            raise SystemExit("Could not find unique PeerInfoScreen dependency insertion point")
        build.write_text(build_text.replace(anchor, dependency + anchor, 1), encoding="utf-8", newline="\n")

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
