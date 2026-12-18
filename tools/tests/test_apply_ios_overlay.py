import pytest

from tools.apply_ios_overlay import HISTORY_FILTER_CALL, integrate_auto_scheduling, integrate_in_chat_prefetch, integrate_local_premium_add_account_limit, integrate_local_premium_chat_state, integrate_local_premium_chat_ui_gates, integrate_local_premium_context, integrate_local_premium_entity_keyboard, integrate_local_premium_profile_story_gates, integrate_local_premium_quick_reaction_settings, integrate_local_premium_settings_facts, integrate_local_premium_settings_screen_component, integrate_local_premium_settings_subscription, integrate_local_premium_speech_to_text_settings, integrate_mark_read_after_send, integrate_message_history_viewer, integrate_message_text_history, integrate_peer_info_settings_dependencies, integrate_postbox_allowlists, integrate_postbox_client_visibility, integrate_profile_presence_indicator, integrate_read_consumer, integrate_read_receipt_gate, integrate_ttl_context_menu_action, integrate_ttl_read_receipt_api, integrate_ttl_secret_read_gate, render_about_metadata, set_main_app_display_name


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


def test_own_profile_presence_indicator_matches_android_rule_and_is_idempotent():
    source = "import TelegramUIPreferences\n            } else if self.isMyProfile {\n                let subtitleColor: UIColor\n                subtitleColor = .white\n                subtitleStringText = presentationData.strings.Presence_online\n                subtitleAttributes = MultiScaleTextState.Attributes(font: Font.regular(17.0), color: subtitleColor)\n"
    result = integrate_profile_presence_indicator(source)
    assert "import SettingsModel\n" in result
    assert "AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load()" in result
    assert "localConfiguration.isLikelyOfflineInProfile" in result
    assert 'ayuGramFilterString("offline ?", "\\u{043E}\\u{0444}\\u{043B}\\u{0430}\\u{0439}\\u{043D} ?")' in result
    assert integrate_profile_presence_indicator(result) == result


def test_local_premium_uses_account_scoped_setting_and_reacts_to_updates():
    source = '''import Foundation
import SettingsModel
private final class DeviceSpecificContactImportContext {}
        self.userLimitsConfigurationDisposable = (self.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: account.peerId))
        |> mapToSignal { peer -> Signal<(Bool, EngineConfiguration.UserLimits), NoError> in
            let isPremium = peer?.isPremium ?? false
            return self.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: isPremium))
            |> map { userLimits in
                return (isPremium, userLimits)
            }
        }
        |> deliverOnMainQueue).startStrict(next: { [weak self] isPremium, userLimits in
        self.audioTranscriptionTrialDisposable = (self.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: account.peerId))
        |> mapToSignal { peer -> Signal<AudioTranscription.TrialState, NoError> in
            let isPremium = peer?.isPremium ?? false
'''
    result = integrate_local_premium_context(source)
    assert "AyuGramLocalFilterStore(accountPeerId: accountPeerId)" in result
    assert "public func ayuGramLocalPremiumSignal(accountPeerId: Int64)" in result
    assert 'notification.object as? String == configurationKey' in result
    assert "(peer?.isPremium ?? false) || localPremium" in result
    assert "self.audioTranscriptionTrialDisposable = (combineLatest(" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: account.peerId.toInt64())" in result
    assert "let isPremium = (peer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_context(result) == result
    internal_helper = result.replace("public func ayuGramLocalPremiumSignal(", "func ayuGramLocalPremiumSignal(", 1)
    assert "public func ayuGramLocalPremiumSignal(" in integrate_local_premium_context(internal_helper)


def test_local_premium_updates_chat_presentation_state_live():
    source = '''        self.accountPeerDisposable = (context.account.postbox.peerView(id: context.account.peerId)
        |> deliverOnMainQueue).startStrict(next: { [weak self] peerView in
            if let strongSelf = self {
                let isPremium = peerView.peers[peerView.peerId]?.isPremium ?? false
'''
    result = integrate_local_premium_chat_state(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "(peerView.peers[peerView.peerId]?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_chat_state(result) == result


def test_local_premium_updates_speech_to_text_settings_ui():
    source = '''                self.premiumDisposable = (component.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId))
                |> map { peer -> Bool in
                    return peer?.isPremium ?? false
                }
                |> distinctUntilChanged
'''
    result = integrate_local_premium_speech_to_text_settings(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: component.context.account.peerId.toInt64())" in result
    assert "(peer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_speech_to_text_settings(result) == result


def test_local_premium_updates_quick_reaction_settings_ui():
    source = '''        context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
    )
    |> deliverOnMainQueue
    |> map { presentationData, state, availableReactions, settings, accountPeer -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let isPremium = accountPeer?.isPremium ?? false
'''
    result = integrate_local_premium_quick_reaction_settings(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "let isPremium = (accountPeer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_quick_reaction_settings(result) == result


def test_local_premium_updates_chat_reaction_and_context_menu_gates():
    history_source = '''                var isPremium = false
                if case let .user(user) = accountPeer, user.isPremium {
                    isPremium = true
                }
        let preferredStoryHighQuality: Signal<Bool, NoError> = combineLatest(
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
    reaction_source = '''        let defaultReaction: Signal<(MessageReaction.Reaction?, Bool), NoError> = combineLatest(
            self.context.engine.data.subscribe(
                TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
            ),
            peerReactionSettings,
            self.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.ApplicationSpecificPreference(key: PreferencesKeys.reactionSettings))
        )
        |> map { peer, peerReactionSettings, preferencesView -> (MessageReaction.Reaction?, Bool) in
            var hasPremium = false
            if case let .user(user) = peer {
                hasPremium = user.isPremium
            }
'''
    menu_source = "        let isPremium = accountPeer?.isPremium ?? false\n"
    reaction = integrate_local_premium_chat_ui_gates(reaction_source)
    menu = integrate_local_premium_chat_ui_gates(menu_source)
    history = integrate_local_premium_chat_ui_gates(history_source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in reaction
    assert "hasPremium = user.isPremium || localPremium" in reaction
    assert "chatPresentationInterfaceState.isPremium" in menu
    assert "load().localPremium" in history
    assert "let isPremium = (peer?.isPremium ?? false) || localPremium" in history
    assert integrate_local_premium_chat_ui_gates(reaction) == reaction
    assert integrate_local_premium_chat_ui_gates(menu) == menu
    assert integrate_local_premium_chat_ui_gates(history) == history


def test_local_premium_updates_profile_story_posting_gates():
    source = '''            let accountIsPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                return peer?.isPremium ?? false
            }
            |> distinctUntilChanged
'''
    result = integrate_local_premium_profile_story_gates(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "(peer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_profile_story_gates(result) == result


def test_local_premium_updates_emoji_and_sticker_picker_gate():
    source = '''            hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
            |> distinctUntilChanged
'''
    result = integrate_local_premium_entity_keyboard(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "return user.isPremium || localPremium" in result
    assert "return localPremium" in result
    assert integrate_local_premium_entity_keyboard(result) == result


def test_local_premium_reaches_main_settings_ui_facts():
    source = '''func settingsFacts(data: PeerInfoScreenData, context: AccountContext) -> SettingsFacts {
    var f = SettingsFacts()
    if case let .user(user) = data.peer {
        f.isPremium = user.isPremium
    }
    var isAccountPremium = context.isPremium
    if case let .user(user) = data.peer {
        isAccountPremium = user.isPremium
    }
    f.contextIsPremium = context.isPremium
}'''
    result = integrate_local_premium_settings_facts(source)
    assert "f.isPremium = user.isPremium || localPremium" in result
    assert "var isAccountPremium = context.isPremium || localPremium" in result
    assert "isAccountPremium = user.isPremium || localPremium" in result
    assert "f.contextIsPremium = context.isPremium || localPremium" in result
    assert integrate_local_premium_settings_facts(result) == result


def test_local_premium_updates_settings_screen_rows_live():
    component = '''    let presentationData: PresentationData

    init(context: AccountContext, data: PeerInfoScreenData?, presentationData: PresentationData) {
        self.context = context
        self.data = data
        self.presentationData = presentationData
    }

    static func ==(lhs: SettingsScreenComponent, rhs: SettingsScreenComponent) -> Bool {
        return lhs.context === rhs.context && lhs.data === rhs.data && lhs.presentationData === rhs.presentationData
    }

    settingsFacts(data: data, context: component.context)
'''
    result = integrate_local_premium_settings_screen_component(component)
    assert "let localPremium: Bool" in result
    assert "lhs.localPremium == rhs.localPremium" in result
    assert "localPremium: component.localPremium" in result
    assert integrate_local_premium_settings_screen_component(result) == result

    screen = '''        self.dataDisposable = (combineLatest(queue: .mainQueue(), data, context.sharedContext.presentationData)
        |> deliverOnMainQueue).startStrict(next: { [weak self] data, presentationData in
            let rows = settingsSections(settingsFacts(data: data, context: context))
            self.updateComponent(component: AnyComponent(SettingsScreenComponent(context: context, data: data, presentationData: presentationData)), transition: transition)
        })
'''
    result = integrate_local_premium_settings_subscription(screen)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "data, presentationData, localPremium in" in result
    assert "settingsFacts(data: data, context: context, localPremium: localPremium)" in result
    assert "presentationData: presentationData, localPremium: localPremium" in result
    assert integrate_local_premium_settings_subscription(result) == result


def test_local_premium_applies_to_four_device_account_limit():
    source = '''            let current = SettingsAccountKind(isPremium: accountAndPeer?.1.isPremium == true, isTest: context.account.testingEnvironment)
            let others = accountsAndPeers.map { SettingsAccountKind(isPremium: $0.1.isPremium, isTest: $0.0.account.testingEnvironment) }'''
    result = integrate_local_premium_add_account_limit(source)
    assert "currentLocalPremium" in result
    assert "account.account.peerId.toInt64()" in result
    assert "peer.isPremium || localPremium" in result
    assert integrate_local_premium_add_account_limit(result) == result


def test_ghost_mode_quick_action_preference_is_exposed_in_ayu_settings():
    model = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramMessageFilter.swift").read_text(encoding="utf-8")
    settings = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "showGhostToggleInDrawer: Bool = true" in model
    assert '"Show Ghost Mode quick action (long-press Edit)"' in settings
    assert '"Быстрый Ghost Mode при удержании «Изменить»"' in settings
    assert "entries.append(.showGhostToggleInDrawer(configuration.showGhostToggleInDrawer))" in settings
    assert "showKillButtonInDrawer" not in model
    assert "showKillButtonInDrawer" not in settings


def test_ghost_mode_chat_list_shortcut_is_account_scoped_and_idempotent():
    from tools.apply_ios_overlay import integrate_ghost_mode_chat_list_shortcut

    header = '''import AccountContext
                        self.leftButton = NavigationBarComponent.Button(id: "edit",
                            content: .text(title: presentationData.strings.Common_Edit, isBold: false),
                            action: { [weak self] _ in
                                self?.screen?.editPressed()
                            }
                        )'''
    screen = '''import AccountContext
    // The archive menu
    func openArchiveMoreMenu(sourceView: UIView, gesture: ContextGesture?) {
    }
'''
    build = '''        "//submodules/TelegramUIPreferences:TelegramUIPreferences",
'''

    first_header, first_screen, first_build = integrate_ghost_mode_chat_list_shortcut(header, screen, build)
    second_header, second_screen, second_build = integrate_ghost_mode_chat_list_shortcut(first_header, first_screen, first_build)

    assert first_header == second_header
    assert first_screen == second_screen
    assert first_build == second_build
    assert "openGhostModeQuickActionMenu(sourceView: sourceView, gesture: gesture)" in first_header
    assert "AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64())" in first_screen
    assert "configuration.showGhostToggleInDrawer" in first_screen
    assert "updated.setGhostMode(!updated.isGhostModeActive)" in first_screen
    assert "accountStore.save(updated)" in first_screen
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in first_build
    assert first_screen.index("func openGhostModeQuickActionMenu") < first_screen.index("// The archive menu") < first_screen.index("func openArchiveMoreMenu")


def test_postbox_allowlists_record_only_local_archive_files_and_are_idempotent():
    importer = "# header\nsubmodules/TelegramUI/Sources/AppDelegate.swift\n"
    access = "# header\nsubmodules/TelegramUI/Sources/AppDelegate.swift\n"
    import_result, access_result = integrate_postbox_allowlists(importer, access)
    assert import_result.count("AyuGramFilterSettingsController.swift") == 1
    assert import_result.count("ChatInterfaceStateContextMenus.swift") == 1
    assert access_result.count("AyuGramFilterSettingsController.swift") == 1
    assert access_result.count("ChatInterfaceStateContextMenus.swift") == 1
    assert integrate_postbox_allowlists(import_result, access_result) == (import_result, access_result)


def test_postbox_clients_visibility_allows_peer_info_settings_and_is_idempotent():
    build = 'package_group(\n    name = "clients",\n    packages = [\n        "//submodules/TelegramUI/Components/MediaEditorScreen",\n    ],\n)\n'
    result = integrate_postbox_client_visibility(build)
    assert result.count('"//submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen"') == 1
    assert integrate_postbox_client_visibility(result) == result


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


def test_history_filter_includes_sponsored_visibility_setting():
    assert "shouldHideMessage(text: message.text, isSponsoredMessage: message.adAttribute != nil, isChatMessage: true)" in HISTORY_FILTER_CALL


def test_sponsored_visibility_settings_entry_has_identity_and_equality_cases():
    source = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "case .hideSponsoredMessages: return 11" in source
    assert "(.hideSponsoredMessages(a), .hideSponsoredMessages(b))" in source
    assert "case let .hideSponsoredMessages(value):" in source


def test_deleted_message_mark_is_configurable_and_used_in_archive_rows():
    source = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    model = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramMessageFilter.swift").read_text(encoding="utf-8")
    assert 'deletedMessageMark: String = "🧹"' in model
    assert 'case .deletedMessageMark: return 18' in source
    assert 'arguments.editDeletedMessageMark()' in source
    assert '"\\(mark) \\(record.peerTitle)' in source


def test_deleted_message_reactions_setting_is_exposed_and_archive_can_render_counts():
    model = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramMessageFilter.swift").read_text(encoding="utf-8")
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "saveReactions: Bool = true" in model
    assert "decodeIfPresent(Bool.self, forKey: .saveReactions) ?? true" in model
    assert "case .saveReactions: return 19" in screen
    assert "$0.saveReactions = value" in screen
    assert 'case let .custom(fileId): return "Custom reaction \\(fileId)' in screen
    assert 'let selected = reaction.isSelected ? " ✓" : ""' in screen


def test_message_text_history_saves_previous_cloud_text_and_is_idempotent():
    source = """import Postbox
extension ReplayContext {
    func applyEditMessage(_ id: MessageId, _ message: StoreMessage) {
        transaction.updateMessage(id, update: { _ in .update(message) })
        transaction.recordMessageEdit(message)
    }
    func applyDeleteMessagesWithGlobalIds(_ ids: [Int32]) {
        let attributed = transaction.messageIdsForGlobalIds(ids).count
    }
    func applyDeleteMessages(_ ids: [MessageId]) {
        _internal_deleteMessages(transaction: transaction, mediaBox: mediaBox, ids: ids)
    }
}
"""
    result = integrate_message_text_history(source)
    assert result.index("let previousMessage = transaction.getMessage(id)") < result.index("transaction.updateMessage")
    assert "ayuGramSavePreviousMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: previousMessage)" in result
    assert "Namespaces.Peer.SecretChat" not in result.split("private func ayuGramSavePreviousMessageText", 1)[1].split("extension ReplayContext", 1)[0]
    assert "message.text.utf16.count <= 16384" in result
    assert "settings?.saveForBots == false" in result
    assert "(message.author as? TelegramUser)?.botInfo != nil" in result
    delete_function = result.split("func applyDeleteMessages(_ ids: [MessageId]) {", 1)[1].split("\n    func ", 1)[0]
    assert delete_function.index("ayuGramSaveDeletedMessageText(transaction: transaction") < delete_function.index("_internal_deleteMessages")
    assert "for id in transaction.messageIdsForGlobalIds(ids)" in result
    assert "saveDeletedMessages != false" in result
    assert "ayugram.deletedText.v1" in result
    assert "settings?.saveFormatting == false" in result
    assert "settings?.saveReactions == false ? nil" in result
    assert "($0 as? ReactionsMessageAttribute)?.reactions" in result
    assert "reactions: reactions" in result
    assert "prefix(256)" in result
    assert "let entities: [MessageTextEntity]?" in result
    deleted_helper = result.split("private func ayuGramSaveDeletedMessageText", 1)[1].split("extension ReplayContext", 1)[0]
    assert "!message.flags.contains(.CopyProtected)" in deleted_helper
    assert "AutoremoveTimeoutMessageAttribute" in deleted_helper
    assert "EphemeralReplacementMessageAttribute" in deleted_helper
    assert "records.count > 100" in deleted_helper
    assert integrate_message_text_history(result) == result


def test_message_history_migrates_existing_edit_hook_and_adds_deleted_guard():
    source = """import Postbox
private struct AyuGramMessageTextRevision: Codable { let text: String }
private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
}
private func ayuGramSavePreviousMessageText(transaction: Transaction, accountPeerId: PeerId, message: Message) {
    let configurationKey = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    if let data = UserDefaults.standard.data(forKey: configurationKey),
       let settings = try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: data),
       settings.saveMessagesHistory == false {
        return
    }
}
extension ReplayContext {
    func applyEditMessage(_ id: MessageId, _ message: StoreMessage) {
        let previousMessage = transaction.getMessage(id)
        transaction.recordMessageEdit(message)
        if let previousMessage, previousMessage.text != message.text {
            ayuGramSavePreviousMessageText(transaction: transaction, accountPeerId: self.accountPeerId, message: previousMessage)
        }
    }
    func applyDeleteMessagesWithGlobalIds(_ ids: [Int32]) {
        let attributed = transaction.messageIdsForGlobalIds(ids).count
    }
    func applyDeleteMessages(_ ids: [MessageId]) {
        _internal_deleteMessages(transaction: transaction, mediaBox: mediaBox, ids: ids)
    }
}
"""
    result = integrate_message_text_history(source)
    assert "let saveForBots: Bool?" in result
    assert "let saveDeletedMessages: Bool?" in result
    assert "let saveFormatting: Bool?" in result
    assert "let saveReactions: Bool?" in result
    assert "settings?.saveForBots == false" in result
    assert "private func ayuGramSaveDeletedMessageText" in result
    assert integrate_message_text_history(result) == result


def test_message_history_migrates_legacy_deleted_record_for_reactions():
    source = '''import Postbox
private struct AyuGramMessageHistorySettings: Decodable {
    let saveMessagesHistory: Bool?
    let saveForBots: Bool?
    let saveDeletedMessages: Bool?
    let saveFormatting: Bool?
}
private struct AyuGramDeletedMessageTextRecord: Codable {
    let messageId: String
    let peerTitle: String
    let timestamp: Int32
    let savedAt: Int64
    let text: String
}
private func ayuGramSavePreviousMessageText(transaction: Transaction, accountPeerId: PeerId, message: Message) {}
private func ayuGramSaveDeletedMessageText(transaction: Transaction, accountPeerId: PeerId, message: Message) {
    let configurationKey = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    let settings = UserDefaults.standard.data(forKey: configurationKey).flatMap { try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: $0) }
    guard settings?.saveDeletedMessages != false, !(settings?.saveForBots == false && (message.author as? TelegramUser)?.botInfo != nil) else { return }
    records.append(AyuGramDeletedMessageTextRecord(messageId: message.id.description, peerTitle: peerTitle, timestamp: message.timestamp, savedAt: now, text: message.text))
}
extension ReplayContext {
    func applyEditMessage(_ id: MessageId, _ message: StoreMessage) {
        transaction.updateMessage(id, update: { _ in .update(message) })
        transaction.recordMessageEdit(message)
    }
    func applyDeleteMessagesWithGlobalIds(_ ids: [Int32]) {
        let attributed = transaction.messageIdsForGlobalIds(ids).count
    }
    func applyDeleteMessages(_ ids: [MessageId]) {
        _internal_deleteMessages(transaction: transaction, mediaBox: mediaBox, ids: ids)
    }
}
'''
    result = integrate_message_text_history(source)
    assert "let reactions: [MessageReaction]?" in result
    assert "settings?.saveReactions == false ? nil" in result
    assert "records.append(AyuGramDeletedMessageTextRecord" in result and "reactions: reactions" in result
    assert integrate_message_text_history(result) == result


def test_message_text_history_fails_closed_when_edit_anchor_changes():
    with pytest.raises(SystemExit, match="ReplayContext edit-history"):
        integrate_message_text_history("extension ReplayContext {}\n")


def test_message_history_viewer_only_exposes_eligible_cloud_message_action():
    source = "import TelegramCore\nimport TelegramPresentationData\nprivate struct MessageContextMenuData {\n}\n        if data.messageActions.options.contains(.forward) {\n"
    result = integrate_message_history_viewer(source)
    assert "import Postbox\n" in result
    assert "message.id.namespace == Namespaces.Message.Cloud" in result
    assert "message.id.peerId.namespace == Namespaces.Peer.CloudUser" in result
    assert "$0 is EphemeralMessageAttribute" in result
    assert "transaction.getNoticeEntry(key: key)" in result
    assert "Message edit history" in result
    assert "import PeerInfoScreen\n" in result
    assert "AyuGramArchivedMessageTextController" in result
    assert integrate_message_history_viewer(result) == result


def test_message_history_viewer_migrates_existing_alert_to_rich_text_controller():
    source = '''import TelegramCore
import TelegramPresentationData
private struct AyuGramDisplayedMessageTextRevision: Codable {
    let timestamp: Int32
    let savedAt: Int64
    let text: String
}
        if data.messageActions.options.contains(.forward) {
        }
                                let detail = UIAlertController(title: "Saved message text", message: revision.text, preferredStyle: .alert)
                                detail.addAction(UIAlertAction(title: "OK", style: .default))
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                                    navigationController.topViewController?.present(detail, animated: true)
                                }
'''
    result = integrate_message_history_viewer(source)
    assert "let entities: [MessageTextEntity]?" in result
    assert "AyuGramArchivedMessageTextController(title: \"Saved message text\"" in result
    assert "present(viewer, animated: true)" in result
    assert "UIAlertController(title: \"Saved message text\"" not in result


def test_message_history_viewer_fails_closed_when_menu_anchor_changes():
    with pytest.raises(SystemExit, match="message history menu insertion point"):
        integrate_message_history_viewer("import TelegramCore\nimport TelegramPresentationData\nprivate struct MessageContextMenuData {\n}\n")


def test_peer_info_settings_declares_direct_postbox_dependency_idempotently():
    source = 'deps = [\n        "//submodules/SettingsUI",\n        "//submodules/TelegramCore",\n    ]\n'
    result = integrate_peer_info_settings_dependencies(source)
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in result
    assert '"//submodules/Postbox"' in result
    assert integrate_peer_info_settings_dependencies(result) == result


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


def test_ghost_typing_is_suppressed_per_account():
    from tools.apply_ios_overlay import integrate_ghost_typing

    source = '''import Foundation
import Postbox
import SwiftSignalKit
import MtProtoKit

private func requestActivity(postbox: Postbox, network: Network, accountPeerId: PeerId, peerId: PeerId, threadId: Int64?, activity: PeerInputActivity?) -> Signal<Void, NoError> {
    return .complete()
}
'''
    result = integrate_ghost_typing(source)
    assert 'let key = "ayugram.localFilters.\\(accountPeerId.toInt64())"' in result
    assert 'settings.sendUploadProgress ?? true' in result
    assert 'guard ayuGramShouldSendTyping(accountPeerId: accountPeerId)' in result
    assert integrate_ghost_typing(result) == result


def test_read_receipt_gate_waits_for_account_setting_and_is_idempotent():
    source = "import Foundation\nimport Postbox\nimport SwiftSignalKit\n"
    result = integrate_read_receipt_gate(source)
    assert "func ayuGramWaitForReadReceipts(accountPeerId: PeerId)" in result
    assert 'settings.sendReadPackets ?? true' in result
    assert 'notification.object as? String == key' in result
    assert "func ayuGramConsumeOneShotReadReceipt(accountPeerId: PeerId) -> Bool" in result
    assert "private let ayuGramOneShotReadReceiptPermits = Atomic(value: [Int64: TimeInterval]())" in result
    assert "updatedPermits[key] = Date().timeIntervalSince1970 + 5.0\n        return updatedPermits" in result
    assert "consumed = expiry >= now" in result
    assert "ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId)" not in result.split("func ayuGramWaitForReadReceipts", 1)[1].split("func ayuGramAllowOneReadReceipt", 1)[0]
    assert integrate_read_receipt_gate(result) == result


def test_read_rpc_gate_uses_rpc_error_type_and_is_idempotent():
    call = "network.request(Api.functions.messages.readHistory(peer: peer, maxId: maxId))"
    result = integrate_read_consumer(f"import MtProtoKit\nfunc consume() {{ {call} }}\n", "stateManager.accountPeerId", (call,))
    assert "|> castError(MTRpcError.self)" in result
    assert f"|> mapToSignal {{ _ in {call} }}" in result
    assert integrate_read_consumer(result, "stateManager.accountPeerId", (call,)) == result


def test_secret_ttl_action_offers_one_shot_read_and_is_idempotent():
    context_source = '''        if data.messageActions.options.contains(.forward) {
            actions.append(.action(item))
        }
'''
    action = integrate_ttl_context_menu_action(context_source)
    assert "message.id.peerId.namespace == Namespaces.Peer.SecretChat" in action
    assert "ttlAttribute.countdownBeginTime == nil" in action
    assert "allowAyuGramReadReceiptOnce()" in action
    assert "markMessageContentAsConsumedInteractively(messageId: message.id)" in action
    assert integrate_ttl_context_menu_action(action) == action

    api_source = '''        public func markMessageContentAsConsumedInteractively(messageId: MessageId) -> Signal<Void, NoError> {
            return _internal_markMessageContentAsConsumedInteractively(postbox: self.account.postbox, messageId: messageId)
        }
'''
    api = integrate_ttl_read_receipt_api(api_source)
    assert "allowAyuGramReadReceiptOnce()" in api
    assert "accountPeerId: self.account.peerId" in api
    assert integrate_ttl_read_receipt_api(api) == api

    consumed_source = '''func _internal_markMessageContentAsConsumedInteractively(postbox: Postbox, messageId: MessageId) -> Signal<Void, NoError> {
    return postbox.transaction { transaction -> Void in
        if let message = transaction.getMessage(messageId), message.flags.contains(.Incoming) {
            if let globallyUniqueId = message.globallyUniqueId {
            }
            if let state = state, let layer = layer, let globallyUniqueId = message.globallyUniqueId {
            }
        }
    }
}
'''
    gated = integrate_ttl_secret_read_gate(consumed_source)
    assert "let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) || ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId)" in gated
    assert gated.count("if allowSecretReadReceipt,") == 2
    assert integrate_ttl_secret_read_gate(gated) == gated


def test_read_state_gates_legacy_and_lean_sync_without_fake_success():
    from tools.apply_ios_overlay import integrate_ghost_read_state

    legacy = '''        if push {
            signal = signal
            |> then(pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate))
        }
'''
    guarded_legacy = integrate_ghost_read_state(legacy, core=False)
    assert "ayuGramWaitForReadReceipts(accountPeerId: stateManager.accountPeerId)" in guarded_legacy
    assert "return pushPeerReadState" in guarded_legacy
    assert "fake" not in guarded_legacy.lower()

    core = '''        host.readStateInFlight(token).set(signal.start(next: { [weak host] answer in
            queue.async {
                host?.feedReadState(.answered(token: token, answer: answer))
            }
        }))
'''
    guarded_core = integrate_ghost_read_state(core, core=True)
    assert "if case .push = request" in guarded_core
    assert "gatedSignal = ayuGramWaitForReadReceipts(accountPeerId: self.accountPeerId)" in guarded_core
    assert "gatedSignal = signal" in guarded_core
    assert integrate_ghost_read_state(guarded_legacy, core=False) == guarded_legacy
    assert integrate_ghost_read_state(guarded_core, core=True) == guarded_core


def test_legacy_thread_reads_wait_for_receipt_setting():
    from tools.apply_ios_overlay import integrate_legacy_thread_read_gate

    source = '''private func pushThreadRead(postbox: Postbox, network: Network, item: PendingThreadReads.Item) -> Signal<Never, NoError> {
    return .complete()
}
private final class ManagedThreadReadPushesContext {
    private struct Key: Hashable { var peerId: Int64; var threadId: Int64 }
    private let queue: Queue
    private let postbox: Postbox
    private let network: Network
    private var pushes: [Key: Push] = [:]
    init(queue: Queue, postbox: Postbox, network: Network) {
        self.queue = queue
        self.postbox = postbox
        self.network = network
    }
    func run() { let _ = pushThreadRead(postbox: self.postbox, network: self.network, item: item) }
}
func managedThreadReadPushes(postbox: Postbox, network: Network, stateManager: AccountStateManager? = nil) -> Signal<Void, NoError> {
    let context = QueueLocalObject(queue: Queue(), generate: {
        return ManagedThreadReadPushesContext(queue: queue, postbox: postbox, network: network)
    })
}
'''
    result = integrate_legacy_thread_read_gate(source)
    assert "pushThreadReadEnabled" in result
    assert "ayuGramWaitForReadReceipts(accountPeerId: accountPeerId)" in result
    assert "accountPeerId: self.accountPeerId" in result
    assert "stateManager?.accountPeerId" in result
    assert integrate_legacy_thread_read_gate(result) == result


def test_mark_read_after_send_is_success_gated_and_idempotent():
    source = '''import Foundation
import Postbox
import SwiftSignalKit
internal import TelegramApi
import MtProtoKit

    private func applySentGroupMessages(postbox: Postbox, stateManager: AccountStateManager, messages: [Message], result: Api.Updates) -> Signal<Void, NoError> {
        return applyUpdateGroupMessages(postbox: postbox, stateManager: stateManager, messages: messages, result: result, pendingMessageEvents: { [weak self] pendingMessagesDelivered in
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
    }
'''
    result = integrate_mark_read_after_send(source)
    assert 'settings.sendReadPackets ?? true' in result
    assert 'settings.markReadAfterSend ?? true' in result
    assert 'ForwardSourceInfoAttribute' in result
    assert 'Namespaces.Peer.SecretChat' not in result
    assert 'guard namespace == Namespaces.Message.Cloud' in result
    assert 'channels.readHistory' in result and 'messages.readHistory' in result
    assert '|> map { _ -> Void in\n                    return ()\n                }' in result
    assert 'then(self.ayuGramSendReadAfterSuccessfulMessage' in result
    assert integrate_mark_read_after_send(result) == result
