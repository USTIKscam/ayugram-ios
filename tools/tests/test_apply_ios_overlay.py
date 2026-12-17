import pytest

from tools.apply_ios_overlay import integrate_auto_scheduling, integrate_in_chat_prefetch, render_about_metadata, set_main_app_display_name


def test_changes_the_main_app_bundle_names_and_is_idempotent():
    build = '''plist_fragment(
    name = "AppNameInfoPlist",
    extension = "plist",
    template = """
    <key>CFBundleDisplayName</key>
    <string>Telegram</string>
    """
)

plist_fragment(
    name = "TelegramInfoPlist",
    extension = "plist",
    template = """
    <key>CFBundleDisplayName</key>
    <string>Telegram</string>
    <key>CFBundleName</key>
    <string>Telegram</string>
    """
)
'''

    result = set_main_app_display_name(build)
    app_fragment = result.split('name = "TelegramInfoPlist",', 1)[1]
    assert '<key>CFBundleDisplayName</key>\n    <string>AyuGram</string>' in app_fragment
    assert '<key>CFBundleName</key>\n    <string>AyuGram</string>' in app_fragment
    assert set_main_app_display_name(result) == result


def test_fails_when_main_app_display_name_anchor_is_missing():
    with pytest.raises(SystemExit, match="Could not find TelegramInfoPlist"):
        set_main_app_display_name('plist_fragment(name = "AppNameInfoPlist")')


def test_about_metadata_uses_pinned_revisions():
    source = 'let ios = "AYUGRAM_TELEGRAM_SHA_PLACEHOLDER"\nlet android = "AYUGRAM_ANDROID_SHA_PLACEHOLDER"'
    result = render_about_metadata(source, "a" * 40, "b" * 40)
    assert 'let ios = "' + "a" * 40 + '"' in result
    assert 'let android = "' + "b" * 40 + '"' in result


def test_about_metadata_rejects_bad_sha_or_missing_placeholder():
    with pytest.raises(SystemExit, match="Invalid pinned SHA"):
        render_about_metadata('"AYUGRAM_TELEGRAM_SHA_PLACEHOLDER" "AYUGRAM_ANDROID_SHA_PLACEHOLDER"', "bad", "b" * 40)
    with pytest.raises(SystemExit, match="exactly one About placeholder"):
        render_about_metadata('"AYUGRAM_TELEGRAM_SHA_PLACEHOLDER"', "a" * 40, "b" * 40)


def test_in_chat_prefetch_filters_matching_messages_and_keeps_sponsored_check():
    source = """import Foundation
import AccountContext

        guard let options = self.options else {
            return
        }

        var validIds = Set<MediaId>()
        for (message, media) in self.messages {
            guard let id = media.id else {
"""
    result = integrate_in_chat_prefetch(source)
    assert "import SettingsModel\n" in result
    assert "shouldPreventAutomaticDownload(text: message.text, isSponsoredMessage: message.adAttribute != nil)" in result
    assert result.index("shouldPreventAutomaticDownload") < result.index("guard let id = media.id")
    assert integrate_in_chat_prefetch(result) == result


def test_in_chat_prefetch_fails_when_upstream_anchor_changes():
    with pytest.raises(SystemExit, match="prefetch options anchor"):
        integrate_in_chat_prefetch("import Foundation\nimport AccountContext\nfunc changed() {}\n")


def test_auto_scheduling_uses_native_schedule_attributes_and_is_idempotent():
    source = '''import Foundation

    func transformEnqueueMessages(_ messages: [EnqueueMessage], silentPosting: Bool, scheduleTime: Int32? = nil, repeatPeriod: Int32? = nil, postpone: Bool = false) -> [EnqueueMessage] {
        return messages.map { message in
            return message.withUpdatedAttributes { attributes in
                if silentPosting || scheduleTime != nil {
                    for i in (0 ..< attributes.count).reversed() {
                        if attributes[i] is NotificationInfoMessageAttribute {
                            attributes.remove(at: i)
                        } else if let _ = scheduleTime, attributes[i] is OutgoingScheduleInfoMessageAttribute {
                            attributes.remove(at: i)
                        }
                    }
                    if let scheduleTime {
                         attributes.append(OutgoingScheduleInfoMessageAttribute(scheduleTime: scheduleTime, repeatPeriod: repeatPeriod))
                    }
                }
                return attributes
            }
        }
    }

    func shouldDivertMessagesToScheduled(targetPeer: EnginePeer? = nil, messages: [EnqueueMessage]) -> Signal<Bool, NoError> {
        return .single(false)
    }

    func enqueueChatContextResult(_ results: ChatContextResultCollection, _ result: ChatContextResult, hideVia: Bool = false, closeMediaInput: Bool = false, silentPosting: Bool = false, scheduleTime: Int32? = nil, resetTextInputState: Bool = true, postpone: Bool = false) {
        var isScheduledMessages = false
        if case .scheduledMessages = self.presentationInterfaceState.subject {
            isScheduledMessages = true
        }

        let sendMessage: (Int32?, Bool) -> Void = { [weak self] scheduleTime, silentPosting in
            guard let self else {
                return
            }
            if self.context.engine.messages.enqueueOutgoingMessageWithChatContextResult(to: peerId, threadId: threadId, botId: results.botId, result: result, replyToMessageId: replyMessageSubject?.subjectModel, replyToStoryId: nil, hideVia: hideVia, silentPosting: silentPosting, scheduleTime: scheduleTime, sendPaidMessageStars: sendPaidMessageStars, postpone: postpone) {
            }
        }
    }
'''
    result = integrate_auto_scheduling(source)
    assert "import SettingsModel\n" in result
    assert "enabled: AyuGramLocalFilterStore" in result
    assert "isSecretChat: self.chatLocation.peerId?.namespace == Namespaces.Peer.SecretChat" in result
    assert "scheduleTime: effectiveScheduleTime" in result
    assert "scheduleTime: effectiveContextScheduleTime" in result
    assert result.index("guard let self else") < result.index("let effectiveContextScheduleTime")
    assert integrate_auto_scheduling(result) == result


def test_auto_scheduling_fails_closed_when_upstream_send_anchor_changes():
    with pytest.raises(SystemExit, match="transformEnqueueMessages anchor"):
        integrate_auto_scheduling("import Foundation\nfunc changed() {}\n")


def test_online_presence_preference_is_account_local_and_idempotent():
    from tools.apply_ios_overlay import integrate_online_presence

    source = '''import Foundation
internal import TelegramApi
import Postbox
import SwiftSignalKit
import MtProtoKit

private typealias SignalKitTimer = SwiftSignalKit.Timer

private final class AccountPresenceManagerImpl {
    private let queue: Queue
    private let network: Network
    private var shouldKeepOnlinePresenceDisposable: Disposable?
    private let currentRequestDisposable = MetaDisposable()
    private var onlineTimer: SignalKitTimer?
    private var wasOnline: Bool = false
    init(queue: Queue, shouldKeepOnlinePresence: Signal<Bool, NoError>, network: Network) {
        self.queue = queue
        self.network = network
        self.shouldKeepOnlinePresenceDisposable = (shouldKeepOnlinePresence).start(next: { [weak self] value in
            guard let self = self else { return }
            if self.wasOnline != value {
                self.wasOnline = value
                self.updatePresence(value)
            }
        })
    }
    private func updatePresence(_ isOnline: Bool) {
        let request: Signal<Api.Bool, MTRpcError>
        if isOnline {
            request = self.network.request(Api.functions.account.updateStatus(offline: .boolFalse))
        } else {
            request = self.network.request(Api.functions.account.updateStatus(offline: .boolTrue))
        }
    }
    deinit {
        self.shouldKeepOnlinePresenceDisposable?.dispose()
        self.currentRequestDisposable.dispose()
        self.onlineTimer?.invalidate()
    }
}
final class AccountPresenceManager {
    private let queue = Queue()
    private let impl: QueueLocalObject<AccountPresenceManagerImpl>
    init(shouldKeepOnlinePresence: Signal<Bool, NoError>, network: Network) {
        let queue = self.queue
        self.impl = QueueLocalObject(queue: self.queue, generate: {
            return AccountPresenceManagerImpl(queue: queue, shouldKeepOnlinePresence: shouldKeepOnlinePresence, network: network)
        })
    }
}
'''
    result = integrate_online_presence(source)
    assert "UserDefaults.standard.data(forKey: key)" in result
    assert "Notification.Name(\"AyuGramLocalFilterConfigurationDidChange\")" in result
    assert "shouldBeOnline = isOnline && ayuGramShouldSendOnlineStatus" in result
    assert "currentShouldKeepOnlinePresence = value" in result
    assert integrate_online_presence(result) == result
