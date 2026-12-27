from pathlib import Path
import pytest
from tools.apply_ios_overlay import integrate_local_premium_search_tags, integrate_local_premium_profile_settings_rows, integrate_local_premium_chat_list_search_remove_ad, integrate_local_premium_speech_to_text_runtime, integrate_deleted_message_mark_toast, integrate_secret_chat_screenshot_capture, integrate_still_screenshot_only, integrate_secret_chat_video_capture_suppression, integrate_secret_chat_capture_ui, integrate_postbox_all_peer_read_states


def test_saved_message_search_tags_use_account_local_premium():
    title_panel = '''import AccountContext
func title() {
    if let search = chatPresentationInterfaceState.search {
        var matches = false
        if chatPresentationInterfaceState.chatLocation.peerId == context.account.peerId {
            if chatPresentationInterfaceState.hasSearchTags || !chatPresentationInterfaceState.isPremium {
                matches = true
            }
        }
        if case .standard(.embedded) = chatPresentationInterfaceState.mode {
            if !chatPresentationInterfaceState.isPremium {
                matches = false
            }
        }
    }
}
'''
    search_panel = '''import AccountContext
func update() {
        let panelHeight: CGFloat = 40.0
        if !params.interfaceState.isPremium { showPromo() }
        if !params.interfaceState.isPremium { showPaywall() }
        if !params.interfaceState.isPremium { showContextPaywall() }
        itemView.update(isLocked: !params.interfaceState.isPremium)
    }
'''

    title_result, search_result = integrate_local_premium_search_tags(title_panel, search_panel)
    assert "chatPresentationInterfaceState.isPremium || context.isPremium || AyuGramLocalFilterStore" in title_result
    assert title_result.count("let hasAyuGramPremium =") == 1
    assert "import SettingsModel\n" in title_result
    assert "chatPresentationInterfaceState.hasSearchTags || !hasAyuGramPremium" in title_result
    assert "if !hasAyuGramPremium" in title_result
    assert "params.interfaceState.isPremium || self.context.isPremium || AyuGramLocalFilterStore" in search_result
    assert search_result.count("let hasAyuGramPremium =") == 1
    assert "import SettingsModel\n" in search_result
    assert "!params.interfaceState.isPremium" not in search_result
    assert "isLocked: !hasAyuGramPremium" in search_result
    assert integrate_local_premium_search_tags(title_result, search_result) == (title_result, search_result)


def test_public_channel_link_limits_merge_reactive_account_local_premium():
    selection = '''                context.engine.data.get(
                    TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),
                    TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
                )
            ).start(next: { peers, accountPeer, peer, data in
                let isPremium = accountPeer?.isPremium ?? false
'''
    entries = '''            TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)
        ),
        temporaryOrder.get()
    )
    |> deliverOnMainQueue
    |> map { presentationData, state, view, publicChannelsToRevoke, importersContext, importers, data, temporaryOrder ->
        let isPremium = accountPeer?.isPremium ?? false
'''
    source = "import AccountContext\n" + selection + entries
    result = integrate_local_premium_public_channel_links(source)
    assert result.count("ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())") == 2
    assert result.count("(accountPeer?.isPremium ?? false) || localPremium") == 2
    assert "data, localPremium, temporaryOrder ->" in result
    assert "data, localPremium in" in result
    assert integrate_local_premium_public_channel_links(result) == result


def test_archive_viewer_uses_signal_instance_start_and_weak_controller_capture():
    source = Path("ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "|> deliverOnMainQueue).start(next: { [weak self] files in" in source
    assert "let _ = signal.start(next: { [weak controller] records in" in source


def test_profile_settings_rows_use_account_local_premium_on_pinned_source_shape():
    source = '''import AccountContext
func settingsItems(data: PeerInfoScreenData?, context: AccountContext, presentationData: PresentationData, interaction: PeerInfoInteraction, isExpanded: Bool) -> [(AnyHashable, [PeerInfoScreenItem])] {
    var setStatusTitle = ""
    if case let .user(peer) = data.peer, peer.isPremium {
        setStatusTitle = "set"
    }
    var isAccountPremium = context.isPremium
    if case let .user(user) = data.peer {
        isAccountPremium = user.isPremium
    }
    if !isPremiumDisabled || context.isPremium {
        showPremium()
    }
    if !isPremiumDisabled || context.isPremium {
        showBusiness()
    }
    if data.peer?.isPremium == true && !context.account.testingEnvironment {
        hasPremiumAccounts = true
    }
}
func settingsEditingItems(data: PeerInfoScreenData?, state: PeerInfoState, context: AccountContext, presentationData: PresentationData, interaction: PeerInfoInteraction, isMyProfile: Bool) -> [(AnyHashable, [PeerInfoScreenItem])] {
    if (data.peer?.isPremium == true || context.isPremium) && !context.account.testingEnvironment {
    }
}
'''
    result = integrate_local_premium_profile_settings_rows(source)
    assert "peer.id == context.account.peerId && (context.isPremium || localPremium)" in result
    assert "var isAccountPremium = context.isPremium || localPremium" in result
    assert "user.id == context.account.peerId && (context.isPremium || localPremium)" in result
    assert result.count("if !isPremiumDisabled || context.isPremium || localPremium {") == 2
    assert "data.peer?.id == context.account.peerId && localPremium" in result
    assert integrate_local_premium_profile_settings_rows(result) == result

from tools.apply_ios_overlay import HISTORY_FILTER_CALL, HISTORY_GROUP_TEXTS, integrate_local_premium_news_tab_signal, integrate_auto_scheduling, integrate_in_chat_prefetch, integrate_local_premium_add_account_limit, integrate_local_premium_chat_state, integrate_local_premium_chat_ui_gates, integrate_local_premium_chat_list_v2_page_data, integrate_local_premium_chat_list_v2_pin_limit, integrate_local_premium_context, integrate_local_premium_entity_keyboard, integrate_local_premium_profile_story_gates, integrate_local_premium_peer_info_limits, integrate_local_premium_create_bot_gate, integrate_local_premium_media_editor_gates, integrate_local_premium_camera_story_gate, integrate_local_premium_recommended_peers_gate, integrate_local_premium_old_channels_limits, integrate_local_premium_story_send_as, integrate_local_premium_profile_edit_account_help, integrate_local_premium_profile_snapshot, integrate_local_premium_profile_owner_text, integrate_local_premium_story_viewers, integrate_local_premium_profile_bio_entities, integrate_local_premium_forum_topic_emoji, integrate_local_premium_allowed_reactions_search, integrate_local_premium_rich_text_send_effects, integrate_local_premium_account_switcher_badge, integrate_local_premium_story_peer_list_badge, integrate_local_premium_name_color_profile_badge, integrate_local_premium_chat_text_input_preview, integrate_local_premium_story_high_quality, integrate_local_premium_text_processing, integrate_local_premium_avatar_editor, integrate_local_premium_attachment_actions, integrate_local_premium_todo_send_gate, integrate_local_premium_rich_text_gate, integrate_local_premium_sticker_link, integrate_local_premium_profile_notes, integrate_local_premium_wallpaper_gallery, integrate_local_premium_theme_accent, integrate_local_premium_copy_protection, integrate_local_premium_chat_todo_context_menu, integrate_local_premium_profile_copy_protection, integrate_local_premium_peer_copy_protection_action, integrate_local_premium_account_name_color, integrate_local_premium_gift_wear_action, integrate_local_premium_owned_gift_badge, integrate_local_premium_gift_options, integrate_local_premium_forward_rich_text, integrate_local_premium_no_ads_action, integrate_local_premium_ad_close_action, integrate_local_premium_rich_text_attachment, integrate_local_premium_ads_info_remove, integrate_local_premium_message_action_limits, integrate_local_premium_profile_settings_rows, integrate_local_premium_qr_studio, integrate_local_premium_qr_emoji_tab, integrate_local_premium_story_context_menu, integrate_local_premium_similar_channels, integrate_local_premium_emoji_status_search, integrate_local_premium_emoji_suggestions, integrate_local_premium_emoji_pager, integrate_local_premium_emoji_search_source, integrate_local_premium_quick_reaction_settings, integrate_local_premium_settings_facts, integrate_local_premium_settings_screen_component, integrate_local_premium_settings_subscription, integrate_local_premium_send_effects, integrate_local_premium_speech_to_text_settings, integrate_local_premium_account_limit, integrate_local_premium_settings_account_help, integrate_local_premium_public_channel_links, integrate_logout_local_data_cleanup, integrate_sponsored_ad_visibility, integrate_mark_read_after_send, integrate_message_history_viewer, integrate_message_text_history, integrate_peer_info_settings_dependencies, integrate_postbox_allowlists, integrate_postbox_client_visibility, integrate_profile_presence_indicator, integrate_read_consumer, integrate_read_receipt_gate, integrate_ttl_context_menu_action, integrate_ttl_read_receipt_api, integrate_ttl_secret_read_gate, render_about_metadata, set_main_app_display_name


def test_logout_local_data_cleanup_is_idempotent_and_account_scoped():
    call = "logoutFromAccount(id: context.account.id, accountManager: manager, alreadyLoggedOutRemotely: false).start()"
    source = f"import TelegramCore\nfunc logout() {{\n    let _ = {call}\n}}\n"

    result = integrate_logout_local_data_cleanup(source, ((call, "context.account.peerId"),))

    assert "import SettingsModel\n" in result
    assert "AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).clearAccountData()\n    let _ = " + call in result
    assert integrate_logout_local_data_cleanup(result, ((call, "context.account.peerId"),)) == result


def test_dynamic_sponsored_ads_follow_reactive_account_preference():
    anchor = """        self.adMessagesDisposable = (adMessages
        |> deliverOnMainQueue).startStrict(next: { [weak self] interPostInterval, messages, _, _ in
"""
    source = f"func beginAds() {{\n{anchor}    }}\n"

    result = integrate_sponsored_ad_visibility(source)

    assert "localFilterStore.load()" in result
    assert ".ayuGramLocalFilterConfigurationDidChange" in result
    assert "combineLatest(queue: .mainQueue(), adMessages, localConfiguration)" in result
    assert "configuration.hideSponsoredMessages ? adState.messages.filter { $0.adAttribute == nil } : adState.messages" in result
    assert integrate_sponsored_ad_visibility(result) == result


def test_chat_list_v2_limits_use_account_local_premium():
    page_data = '''import AccountContext
        let accountIsPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId))
        |> map { peer -> Bool in
            return peer?.isPremium ?? false
        }
'''
    page_data_result = integrate_local_premium_chat_list_v2_page_data(page_data)
    assert "import SettingsModel\n" in page_data_result
    assert "ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())" in page_data_result
    assert "(peer?.isPremium ?? false) || localPremium" in page_data_result
    assert integrate_local_premium_chat_list_v2_page_data(page_data_result) == page_data_result

    interactions = '''import AccountContext
                let _ = (context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                |> deliverOnMainQueue).startStandalone(next: { peer in
                    let isPremium = peer?.isPremium ?? false
'''
    interaction_result = integrate_local_premium_chat_list_v2_pin_limit(interactions)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in interaction_result
    assert "next: { peer, localPremium in" in interaction_result
    assert "let isPremium = (peer?.isPremium ?? false) || localPremium" in interaction_result
    assert integrate_local_premium_chat_list_v2_pin_limit(interaction_result) == interaction_result


def test_settings_account_limits_use_effective_account_context_premium():
    logout_options = '''import AccountContext
            if accountAndPeer?.1.isPremium == true && !context.account.testingEnvironment {
                maximumAvailableAccounts = 4
            }
            for (accountContext, peer, _) in accountsAndPeers {
                if !accountContext.account.testingEnvironment {
                    if peer.isPremium {
                        maximumAvailableAccounts = 4
                    }
                }
            }
'''
    logout_result = integrate_local_premium_account_limit(logout_options)
    assert "import SettingsModel\n" in logout_result
    assert "accountAndPeer?.0.isPremium == true" in logout_result
    assert "if accountContext.isPremium" in logout_result
    assert "for (accountContext, _, _) in accountsAndPeers" in logout_result
    assert "for (accountContext, peer, _) in accountsAndPeers" not in logout_result
    assert integrate_local_premium_account_limit(logout_result) == logout_result

    settings_items = '''    if data.peer?.isPremium == true && !context.account.testingEnvironment {
        hasPremiumAccounts = true
    }
    for (accountContext, peer, _) in settings.accountsAndPeers {
        if !accountContext.account.testingEnvironment {
                if peer.isPremium {
                    hasPremiumAccounts = true
                    break
                }
        }
    }
'''
    settings_result = integrate_local_premium_settings_account_help(settings_items)
    assert "data.peer?.isPremium == true || context.isPremium" in settings_result
    assert "if accountContext.isPremium" in settings_result
    assert "for (accountContext, _, _) in settings.accountsAndPeers" in settings_result
    assert "for (accountContext, peer, _) in settings.accountsAndPeers" not in settings_result
    assert integrate_local_premium_settings_account_help(settings_result) == settings_result


def test_own_profile_badge_uses_local_premium_without_changing_other_peers():
    source = """func profile(context: AccountContext, peer: EnginePeer) {
        profileBadges(
            isPremium: peer.isPremium,
            isOwnPeer: peer.id == context.account.peerId && !isMyProfile
        )
    }
"""
    result = integrate_local_premium_profile_snapshot(source)
    assert "peer.isPremium || (peer.id == context.account.peerId && AyuGramLocalFilterStore" in result
    assert "isOwnPeer: peer.id == context.account.peerId && !isMyProfile" in result
    assert integrate_local_premium_profile_snapshot(result) == result


def test_own_profile_rich_text_uses_local_premium_for_note_entities():
    source = """import AccountContext
                var ownerIsPremium = false
                if case let .user(user) = component.data?.peer {
                    ownerIsPremium = user.isPremium
                }
                    viewerIsPremium: component.context.isPremium,
"""
    result = integrate_local_premium_profile_owner_text(source)
    assert "import SettingsModel\n" in result
    assert "user.isPremium || (user.id == component.context.account.peerId && AyuGramLocalFilterStore" in result
    assert "viewerIsPremium: component.context.isPremium || ayuGramIsLocalPremium(accountPeerId: component.context.account.peerId.toInt64())" in result
    assert integrate_local_premium_profile_owner_text(result) == result


def test_own_story_viewers_use_local_premium_only_for_current_account():
    source = """if case let .user(user) = component.slice.effectivePeer {
                        hasPremium = user.isPremium
                    }
"""
    result = integrate_local_premium_story_viewers(source)
    assert "user.isPremium || (user.id == component.context.account.peerId && AyuGramLocalFilterStore" in result
    assert integrate_local_premium_story_viewers(result) == result


def test_own_profile_bio_entities_use_local_premium_only_for_current_account():
    source = "enabledEntities: user.isPremium ? enabledPublicBioEntities : enabledPrivateBioEntities"
    result = integrate_local_premium_profile_bio_entities(source)
    assert "user.id == context.account.peerId && (context.isPremium || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_profile_bio_entities(result) == result


def test_forum_topic_emoji_picker_uses_reactive_local_premium():
    source = '''import AccountContext
            self.isPremiumDisposable = (context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
            |> distinctUntilChanged).start(next: { [weak self] hasPremium in
'''
    result = integrate_local_premium_forum_topic_emoji(source)
    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "return user.isPremium || localPremium" in result
    assert integrate_local_premium_forum_topic_emoji(result) == result


def test_allowed_reactions_search_uses_reactive_local_premium():
    source = '''import AccountContext
                                    let hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                                    |> map { peer -> Bool in
                                        guard case let .user(user) = peer else {
                                            return false
                                        }
                                        return user.isPremium
                                    }
                                    |> distinctUntilChanged
'''
    result = integrate_local_premium_allowed_reactions_search(source)
    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "return user.isPremium || localPremium" in result
    assert integrate_local_premium_allowed_reactions_search(result) == result


def test_rich_text_send_effect_menu_includes_local_premium():
    source = '''            let hasPremium = await (context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }).get()
'''
    result = integrate_local_premium_rich_text_send_effects(source)
    assert "AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium" in result
    assert "return user.isPremium || localPremium" in result
    assert integrate_local_premium_rich_text_send_effects(result) == result


def test_account_switcher_badge_uses_account_scoped_local_premium():
    source = '''import AccountContext
            } else if user.isPremium {
                iconContent = .premium(color: self.presentationData.theme.list.itemAccentColor)
'''
    result = integrate_local_premium_account_switcher_badge(source)
    assert "import SettingsModel\n" in result
    assert "user.id == self.item.account.peerId" in result
    assert "self.item.account.peerId.toInt64()).load().localPremium" in result
    assert integrate_local_premium_account_switcher_badge(result) == result


def test_story_peer_list_badge_uses_local_premium_only_for_own_account():
    source = '''                } else if peer.isPremium {
                    statusIcon = .premium(color: component.theme.list.itemAccentColor)
'''
    result = integrate_local_premium_story_peer_list_badge(source)
    assert "peer.id == component.context.account.peerId && component.context.isPremium" in result
    assert "peer.isPremium ||" in result
    assert integrate_local_premium_story_peer_list_badge(result) == result


def test_name_color_profile_preview_uses_local_premium_for_own_peer():
    source = '''import AccountContext
                    } else if peer.isPremium && !premiumConfiguration.isPremiumDisabled {
                        credibilityIcon = .premium
'''
    result = integrate_local_premium_name_color_profile_badge(source)
    assert "import SettingsModel\n" in result
    assert "peer.id == item.context.account.peerId" in result
    assert "item.context.isPremium || AyuGramLocalFilterStore" in result
    assert "!premiumConfiguration.isPremiumDisabled" in result
    assert integrate_local_premium_name_color_profile_badge(result) == result


def test_emoji_search_paths_use_account_local_premium_and_are_idempotent():
    source = '''import AccountContext
        let hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
        |> map { peer -> Bool in
            guard case let .user(user) = peer else {
                return false
            }
            return user.isPremium
        }
'''
    result = integrate_local_premium_emoji_search_source(source)
    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "return user.isPremium || localPremium" in result
    assert integrate_local_premium_emoji_search_source(result) == result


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
    assert "public func ayuGramLocalPremiumSignal(accountPeerId: Int64)" not in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: account.peerId.toInt64())" in result
    assert "(peer?.isPremium ?? false) || localPremium" in result
    assert "self.audioTranscriptionTrialDisposable = (combineLatest(" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: account.peerId.toInt64())" in result
    assert "let isPremium = (peer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_context(result) == result
    legacy_signal = '''public func ayuGramLocalPremiumSignal(accountPeerId: Int64) -> Signal<Bool, NoError> {
    return .single(false)
}
'''
    migrated_root = integrate_local_premium_context(result.replace("private final class DeviceSpecificContactImportContext {}", legacy_signal + "private final class DeviceSpecificContactImportContext {}", 1))
    assert "public func ayuGramLocalPremiumSignal" not in migrated_root
    assert "configurationKey" not in migrated_root


def test_local_premium_signal_is_exported_from_shared_account_context_module():
    from tools.apply_ios_overlay import integrate_local_premium_signal_module

    build = '        "//submodules/SSignalKit/SwiftSignalKit:SwiftSignalKit",\n'
    source, updated_build = integrate_local_premium_signal_module("", build)
    assert "import SettingsModel" in source
    assert "import SwiftSignalKit" in source
    assert "public func ayuGramLocalPremiumSignal(accountPeerId: Int64)" in source
    assert "public func ayuGramIsLocalPremium(accountPeerId: Int64) -> Bool" in source
    assert "return AyuGramLocalFilterStore(accountPeerId: accountPeerId).load().localPremium" in source
    assert "ayuGramLocalFilterConfigurationDidChange" in source
    assert "SettingsModel:SettingsModel" in updated_build
    assert integrate_local_premium_signal_module(source, updated_build) == (source, updated_build)
    old_source = source.split("\npublic func ayuGramIsLocalPremium", 1)[0].rstrip() + "\n"
    assert integrate_local_premium_signal_module(old_source, updated_build) == (source, updated_build)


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


def test_local_premium_updates_chat_folder_filter_limits_and_tab_order():
    from tools.apply_ios_overlay import integrate_local_premium_chat_list_filters

    source = '''        self.filterDisposable.set((combineLatest(queue: .mainQueue(),
            filterItems,
            self.context.account.postbox.peerView(id: self.context.account.peerId),
            self.context.engine.data.get(TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false))
        )
        |> deliverOnMainQueue).startStrict(next: { [weak self] countAndFilterItems, peerView, limits in
            guard let strongSelf = self else {
                return
            }
            let isPremium = peerView.peers[peerView.peerId]?.isPremium
            strongSelf.isPremium = isPremium ?? false
            if let isPremium = isPremium, !isPremium && filterItems.count > 0 {
            }
            let filtersLimit = isPremium == false ? limits.maxFoldersCount : nil
            if let isPremium = isPremium, !isPremium && availableFilters.count > 0 {
            }
            if isPremium == nil && items.isEmpty {
            }
'''
    result = integrate_local_premium_chat_list_filters(source)
    assert "limits, localPremium in" in result
    assert "(serverIsPremium ?? false) || localPremium" in result
    assert "let filtersLimit = !isPremium ? limits.maxFoldersCount : nil" in result
    assert "serverIsPremium == nil && items.isEmpty" in result
    assert "if let isPremium = isPremium" not in result
    assert integrate_local_premium_chat_list_filters(result) == result


def test_local_premium_updates_legacy_folder_member_limit_gate():
    from tools.apply_ios_overlay import integrate_local_premium_chat_list_folder_add

    source = '''                                let _ = combineLatest(
                                    queue: Queue.mainQueue(),
                                    self.context.engine.data.get(
                                        TelegramEngine.EngineData.Item.Peer.Peer(id: self.context.account.peerId),
                                        TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),
                                        TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
                                    ),
                                    self.context.engine.peers.currentChatListFilters()
                                ).startStandalone(next: { [weak self] result, presetList in
                                    let (accountPeer, limits, premiumLimits) = result
                                            let isPremium = accountPeer?.isPremium ?? false
'''
    result = integrate_local_premium_chat_list_folder_add(source)
    assert "currentChatListFilters(),\n                                    ayuGramLocalPremiumSignal" in result
    assert "result, presetList, localPremium in" in result
    assert "(accountPeer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_chat_list_folder_add(result) == result


def test_local_premium_updates_suggested_and_manual_folder_creation_gates():
    from tools.apply_ios_overlay import integrate_local_premium_folder_preset_creation

    source = '''            filtersWithCounts.get() |> take(1)
        ).start(next: { result, filters in
            let (accountPeer, limits, premiumLimits) = result
            let isPremium = accountPeer?.isPremium ?? false
            if filters.count >= limit && !isPremium {
            }
            filtersWithCounts.get() |> take(1)
        ).start(next: { result, filters in
            let (accountPeer, limits, premiumLimits) = result
            let isPremium = accountPeer?.isPremium ?? false
            if filters.count >= limit && !isPremium {
            }
'''
    result = integrate_local_premium_folder_preset_creation(source)
    assert result.count("ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())") == 2
    assert result.count("let isPremium = (accountPeer?.isPremium ?? false) || localPremium") == 2
    assert result.count("if filters.count >= limit && !isPremium") == 2
    assert integrate_local_premium_folder_preset_creation(result) == result


def test_local_premium_unlocks_folder_tags_and_reordering_presentation():
    from tools.apply_ios_overlay import integrate_local_premium_folder_preset_settings

    source = '''        context.engine.data.subscribe(
            TelegramEngine.EngineData.Item.ChatList.FiltersDisplayTags()
        )
    )
    |> map { presentationData, state, filtersWithCountsValue, preferences, updatedFilterOrderValue, suggestedFilters, peer, allLimits, displayTags -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let isPremium = peer?.isPremium ?? false
        let entries = chatListFilterPresetListControllerEntries(isPremium: isPremium)
    controller.setReorderCompleted({ entries in
        let _ = (combineLatest(
            updatedFilterOrder.get() |> take(1),
            context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
        )
        |> deliverOnMainQueue).start(next: { order, peer in
            let isPremium = peer?.isPremium ?? false
'''
    result = integrate_local_premium_folder_preset_settings(source)
    assert "displayTags, localPremium ->" in result
    assert "let isPremium = (peer?.isPremium ?? false) || localPremium" in result
    assert "order, peer, localPremium in" in result
    assert integrate_local_premium_folder_preset_settings(result) == result


def test_local_premium_updates_folder_editor_presentation_controls():
    from tools.apply_ios_overlay import integrate_local_premium_folder_preset_editor

    source = '''        stateWithPeers,
        context.account.postbox.peerView(id: context.account.peerId),
        context.engine.data.get(
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
        ),
        sharedLinks.get(),
        updatedCurrentPreset
    )
    |> deliverOnMainQueue
    |> map { presentationData, stateWithPeers, peerView, premiumLimits, sharedLinks, currentPreset -> (ItemListControllerState, (ItemListNodeState, Any)) in
        var presentationData = presentationData
        let isPremium = peerView.peers[peerView.peerId]?.isPremium ?? false
                stateWithPeers |> take(1),
                updatedCurrentPreset |> take(1)
            ).start(next: { result, state, currentPreset in
                let (accountPeer, limits, premiumLimits) = result
                let isPremium = accountPeer?.isPremium ?? false
'''
    result = integrate_local_premium_folder_preset_editor(source)
    assert "peerView, localPremium, premiumLimits" in result
    assert "(peerView.peers[peerView.peerId]?.isPremium ?? false) || localPremium" in result
    assert "currentPreset, localPremium in" in result
    assert "(accountPeer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_folder_preset_editor(result) == result


def test_local_premium_updates_speech_to_text_settings_ui():
    source = '''                self.premiumDisposable = (component.context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId))
                |> map { peer -> Bool in
                    return peer?.isPremium ?? false
                }
                |> distinctUntilChanged
                    case .limitExceeded:
                        let isPremium = (await component.context.engine.data.get(
                            TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)
                        ).get())?.isPremium ?? false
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
    menu_source = "        let isPremium = accountPeer?.isPremium ?? false\n            if !isPremiumSticker || chatPresentationInterfaceState.isPremium {\n            if !chatPresentationInterfaceState.isPremium && !premiumConfiguration.isPremiumDisabled {\n"
    reaction = integrate_local_premium_chat_ui_gates(reaction_source)
    menu = integrate_local_premium_chat_ui_gates(menu_source)
    history = integrate_local_premium_chat_ui_gates(history_source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in reaction
    assert "hasPremium = user.isPremium || localPremium" in reaction
    assert "chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium" in menu
    assert "if !isPremiumSticker || isPremium {" in menu
    assert "if !chatPresentationInterfaceState.isPremium && !AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium && !premiumConfiguration.isPremiumDisabled {" in menu
    assert "load().localPremium" in history
    assert "let isPremium = (peer?.isPremium ?? false) || localPremium" in history
    assert integrate_local_premium_chat_ui_gates(reaction) == reaction
    assert integrate_local_premium_chat_ui_gates(menu) == menu
    assert integrate_local_premium_chat_ui_gates(history) == history

    previous_overlay_menu = "        let isPremium = chatPresentationInterfaceState.isPremium\n            if !isPremiumSticker || chatPresentationInterfaceState.isPremium {\n            if !chatPresentationInterfaceState.isPremium && !premiumConfiguration.isPremiumDisabled {\n"
    migrated_menu = integrate_local_premium_chat_ui_gates(previous_overlay_menu)
    assert "isPremium = chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore" in migrated_menu
    assert "if !isPremiumSticker || isPremium {" in migrated_menu
    assert "!AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium && !premiumConfiguration.isPremiumDisabled" in migrated_menu
    assert integrate_local_premium_chat_ui_gates(migrated_menu) == migrated_menu


def test_local_premium_updates_premium_news_tab_signal():
    source = """import AccountContext
        let isPremiumSignal = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
        |> map { peer -> Bool in
            return peer?.isPremium ?? false
        }
        |> distinctUntilChanged
"""
    result = integrate_local_premium_news_tab_signal(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "(peer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_news_tab_signal(result) == result


def test_local_premium_news_feed_views_and_initial_tab_state_are_consistent():
    from tools.apply_ios_overlay import integrate_local_premium_news_feed_views
    chat = '''featureEnabled: isNewsFeedEnabled(appConfiguration: context.currentAppConfiguration.with { $0 }, isPremium: context.isPremium)'''
    title = '''isNewsFeedEnabled(appConfiguration: component.context.currentAppConfiguration.with { $0 }, isPremium: component.context.isPremium)'''
    application = '''self.showNewsTab = isNewsFeedEnabled(appConfiguration: context.currentAppConfiguration.with { $0 }, isPremium: context.isPremium)'''
    result = integrate_local_premium_news_feed_views(chat, title, application)
    assert result[0].count("ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())") == 1
    assert result[1].count("ayuGramIsLocalPremium(accountPeerId: component.context.account.peerId.toInt64())") == 1
    assert result[2].count("ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())") == 1
    assert integrate_local_premium_news_feed_views(*result) == result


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


def test_local_premium_updates_own_profile_user_limits_and_metadata():
    source = '''        context.engine.data.get(
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
        ),
        hasPassword,
    )
    |> map { peerView, accountsAndPeers, accountSessions, privacySettings, sharedPreferences, notifications, stickerPacks, hasPassport, accountPreferences, suggestions, limits, hasPassword, isPowerSavingEnabled -> PeerInfoScreenData in
        let peer = peerView.peers[peerId]
        let globalSettings = TelegramGlobalSettings(
            userLimits: peer?.isPremium == true ? limits.1 : limits.0,
        )
        return PeerInfoScreenData(
            accountIsPremium: peer?.isPremium ?? false,
        )
    }
'''
    result = integrate_local_premium_peer_info_limits(source)

    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "limits, localPremiumForLimits, hasPassword" in result
    assert "let effectiveAccountPremium = (peer?.isPremium ?? false) || localPremiumForLimits" in result
    assert "userLimits: effectiveAccountPremium ? limits.1 : limits.0" in result
    assert "accountIsPremium: effectiveAccountPremium" in result
    assert integrate_local_premium_peer_info_limits(result) == result


def test_local_premium_profile_edit_account_help_uses_effective_entitlement():
    source = '''import AccountContext
                if data.peer?.isPremium == true && !context.account.testingEnvironment {
                    hasPremiumAccounts = true
                }
                for (accountContext, peer, _) in data.globalSettings?.accountsAndPeers ?? [] where !accountContext.account.testingEnvironment && peer.isPremium {
                    hasPremiumAccounts = true
                    break
                }
'''
    result = integrate_local_premium_profile_edit_account_help(source)

    assert "data.peer?.isPremium == true || context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())" in result
    assert "accountContext.isPremium || ayuGramIsLocalPremium(accountPeerId: accountContext.account.peerId.toInt64())" in result
    assert "import SettingsModel" in result
    assert "&& peer.isPremium {" not in result
    assert integrate_local_premium_profile_edit_account_help(result) == result


def test_local_premium_text_input_preview_gate_tracks_local_signal():
    source = '''import SwiftSignalKit
import AccountContext
        return context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: accountPeerId))
        |> map { peer -> Bool in
            var hasPremium = false
            if case let .user(user) = peer, user.isPremium {
                hasPremium = true
            }
            return hasPremium
        }
'''
    result = integrate_local_premium_chat_text_input_preview(source)

    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())" in result
    assert "var hasPremium = localPremium" in result
    assert integrate_local_premium_chat_text_input_preview(result) == result


def test_local_premium_story_quality_uses_account_signal():
    block = '''import AccountContext
let preferHighQualityStories: Signal<Bool, NoError> = combineLatest(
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
    |> distinctUntilChanged
'''
    source = block * 5
    result = integrate_local_premium_story_high_quality(source)

    assert result.count("ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())") == 5
    assert result.count("setting, peer, localPremium -> Bool") == 5
    assert result.count("(peer?.isPremium ?? false) || localPremium") == 5
    assert integrate_local_premium_story_high_quality(result) == result


def test_local_premium_text_processing_uses_effective_account_state():
    source = """import AccountContext
return user.isPremium
return user.isPremium
"""
    build = '        "//submodules/AccountContext",\n'
    result, updated_build = integrate_local_premium_text_processing(source, build)

    assert result.count("user.isPremium || component.context.isPremium || AyuGramLocalFilterStore") == 2
    assert "import SettingsModel\n" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_text_processing(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_avatar_editor_uses_reactive_account_setting():
    source = '''import AccountContext
        var selectedFile: TelegramMediaFile?
        private var fileDisposable: Disposable?
            super.init()
            self.fileDisposable?.dispose()
                    isPremium: component.context.isPremium,
            if component.peerType != .suggest, !component.context.isPremium {
            if !component.context.isPremium && isLocked {
            if component.peerType != .suggest, !component.context.isPremium {
'''
    result = integrate_local_premium_avatar_editor(source)

    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "self.ayuGramLocalPremium = value" in result
    assert result.count("component.context.isPremium || state.ayuGramLocalPremium") == 4
    assert "self.ayuGramLocalPremiumDisposable?.dispose()" in result
    assert integrate_local_premium_avatar_editor(result) == result


def test_local_premium_attachment_actions_expose_android_premium_ui():
    source = '''if context.isPremium, shortcutMessageList.items.count > 0, let user = peer as? TelegramUser, user.botInfo == nil {
if strongSelf.context.isPremium {
if strongSelf.context.isPremium {
guard self.context.isPremium else {
'''
    result = integrate_local_premium_attachment_actions(source)

    assert result.count("AyuGramLocalFilterStore(accountPeerId:") == 4
    assert "if (context.isPremium || AyuGramLocalFilterStore" in result
    assert "if strongSelf.context.isPremium || AyuGramLocalFilterStore" in result
    assert "guard self.context.isPremium || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_attachment_actions(result) == result


def test_local_premium_chat_todo_gate_skips_premium_paywall():
    source = '''if !self.context.isPremium {
                let controller = UndoOverlayController(
                    presentationData: self.presentationData,
                    content: .premiumPaywall(title: nil, text: self.presentationData.strings.Chat_Todo_PremiumRequired, customUndoText: nil, timeout: nil, linkAction: nil)
'''
    result = integrate_local_premium_todo_send_gate(source)

    assert "if !(self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)" in result
    assert ".premiumPaywall" in result
    assert integrate_local_premium_todo_send_gate(result) == result


def test_local_premium_rich_text_gate_preserves_secret_chat_limit():
    source = '''import AccountContext
if requiresRichContent && (isSecretChat || !self.context.isPremium) && !sendWithoutFormatting {
if self.context.isPremium {
if file.isPremiumEmoji && !self.chatPresentationInterfaceState.isPremium && self.chatPresentationInterfaceState.chatLocation.peerId != self.context.account.peerId && !isPeerSpecific {
isPremium: self.chatPresentationInterfaceState.isPremium,
'''
    result = integrate_local_premium_rich_text_gate(source)

    assert "import SettingsModel\n" in result
    assert "(isSecretChat || !(self.context.isPremium || AyuGramLocalFilterStore" in result
    assert "if self.context.isPremium || AyuGramLocalFilterStore" in result
    assert "file.isPremiumEmoji && !(self.chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore" in result
    assert "isPremium: self.chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_rich_text_gate(result) == result


def test_local_premium_sticker_editor_link_action_and_icon():
    source = '''import AccountContext
if controller.context.isPremium {
iconName: self.context.isPremium ? "Media Editor/Link" : "Media Editor/LinkLocked",
'''
    build = '''        "//submodules/AccountContext",
'''
    result, updated_build = integrate_local_premium_sticker_link(source, build)

    assert "import SettingsModel\n" in result
    assert result.count("AyuGramLocalFilterStore(accountPeerId:") == 2
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_sticker_link(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_profile_notes_parse_link_entities():
    source = '''import AccountContext
if context.isPremium {
                        entities = generateTextEntities(note.text, enabledTypes: [.mention, .hashtag, .allUrl], currentEntities: entities)
'''
    result = integrate_local_premium_profile_notes(source)

    assert "import SettingsModel\n" in result
    assert "if context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium" in result
    assert integrate_local_premium_profile_notes(result) == result


def test_local_premium_wallpaper_gallery_controls_and_both_action():
    source = '''import AccountContext
doneButtonType = .setPeer(peer.compactDisplayTitle, self.context.isPremium)
if forBoth && !strongSelf.context.isPremium {
'''
    build = '''        "//submodules/AccountContext",
'''
    result, updated_build = integrate_local_premium_wallpaper_gallery(source, build)

    assert "import SettingsModel\n" in result
    assert result.count("AyuGramLocalFilterStore(accountPeerId:") == 2
    assert "if forBoth && !(strongSelf.context.isPremium || AyuGramLocalFilterStore" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_wallpaper_gallery(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_theme_accent_peer_controls():
    source = '''import AccountContext
doneButtonType = .setPeer(peer.compactDisplayTitle, context.isPremium)
doneButtonType = .setPeer(peer.compactDisplayTitle, self.context.isPremium)
'''
    build = '''        "//submodules/AccountContext",
'''
    result, updated_build = integrate_local_premium_theme_accent(source, build)

    assert "import SettingsModel\n" in result
    assert result.count("AyuGramLocalFilterStore(accountPeerId:") == 2
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_theme_accent(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_copy_protection_controls_and_screen_entry():
    source = '''import AccountContext
if component.context.isPremium {
if component.context.isPremium {
if !self.context.isPremium {
'''
    build = '''        "//submodules/AccountContext",
'''
    result, updated_build = integrate_local_premium_copy_protection(source, build)

    assert "import SettingsModel\n" in result
    assert result.count("AyuGramLocalFilterStore(accountPeerId:") == 3
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_copy_protection(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_chat_todo_context_actions():
    source = '''import AccountContext
if !self.context.isPremium {
if !self.context.isPremium {
'''
    result = integrate_local_premium_chat_todo_context_menu(source)

    assert "import SettingsModel\n" in result
    assert result.count("AyuGramLocalFilterStore(accountPeerId:") == 2
    assert integrate_local_premium_chat_todo_context_menu(result) == result


def test_local_premium_profile_copy_protection_gate():
    source = '''import AccountContext
if !context.isPremium {
'''
    result = integrate_local_premium_profile_copy_protection(source)

    assert "import SettingsModel\n" in result
    assert "if !(context.isPremium || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_profile_copy_protection(result) == result


def test_local_premium_peer_copy_protection_button_action():
    source = '''import AccountContext
if !self.context.isPremium {
                                    let context = self.context
'''
    result = integrate_local_premium_peer_copy_protection_action(source)

    assert "import SettingsModel\n" in result
    assert "if !(self.context.isPremium || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_peer_copy_protection_action(result) == result


def test_local_premium_account_name_color_gate():
    source = '''import AccountContext
else if !component.context.isPremium {
'''
    build = '''        "//submodules/AccountContext",
'''
    result, updated_build = integrate_local_premium_account_name_color(source, build)

    assert "import SettingsModel\n" in result
    assert "else if !(component.context.isPremium || AyuGramLocalFilterStore" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_account_name_color(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_collectible_gift_wear_action():
    source = '''import AccountContext
if self.context.isPremium {
                            let _ = self.context.engine.accountData.setStarGiftStatus(starGift: uniqueGift, expirationDate: nil).startStandalone()
'''
    build = '''        "//submodules/AccountContext",
'''
    result, updated_build = integrate_local_premium_gift_wear_action(source, build)

    assert "import SettingsModel\n" in result
    assert "self.context.isPremium || AyuGramLocalFilterStore" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_gift_wear_action(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_badge_for_owned_collectible_gift_is_idempotent():
    source = "import AccountContext\nif peer.id == component.context.account.peerId, peer.isPremium {\ncanWear = component.context.isPremium\n} else if !isChannelGift && !component.context.isPremium {\n"
    build = '        "//submodules/AccountContext",\n'
    result, updated_build = integrate_local_premium_owned_gift_badge(source, build)
    assert "AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium" in result
    assert "canWear = component.context.isPremium || AyuGramLocalFilterStore" in result
    assert "!isChannelGift && !(component.context.isPremium || AyuGramLocalFilterStore" in result
    assert "import SettingsModel\n" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_owned_gift_badge(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_gift_purchase_presentation_gates():
    source = '''import AccountContext
if gift.flags.contains(.requiresPremium) && !component.context.isPremium && !((gift.availability?.resale ?? 0) > 0) {
} else if component.context.isPremium, let perUserLimit = gift.perUserLimit {
'''
    build = '        "//submodules/AccountContext",\n'

    result, updated_build = integrate_local_premium_gift_options(source, build)

    assert "!(component.context.isPremium || AyuGramLocalFilterStore" in result
    assert "else if (component.context.isPremium || AyuGramLocalFilterStore" in result
    assert "import SettingsModel\n" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_gift_options(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_forward_formatted_messages_without_sender_name():
    source = '''import AccountContext
guard !selfController.context.isPremium, !messageIds.isEmpty else {
let isPremium = selfController.context.isPremium
'''
    result = integrate_local_premium_forward_rich_text(source)

    assert "import SettingsModel\n" in result
    assert "guard !(selfController.context.isPremium || AyuGramLocalFilterStore" in result
    assert "let isPremium = selfController.context.isPremium || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_forward_rich_text(result) == result


def test_local_premium_no_ads_actions_retain_standard_rpc_paths():
    controller = "if self.context.isPremium {\n            self.context.engine.accountData.updateAdMessagesEnabled(enabled: false)\n"
    node = "import AccountContext\nif self.context.isPremium, let adAttribute = adMessage.adAttribute {\n            self.controllerInteraction.removeAd(adAttribute.opaqueId)\n"

    controller_result = integrate_local_premium_no_ads_action(controller)
    node_result = integrate_local_premium_ad_close_action(node)

    assert "AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium" in controller_result
    assert "AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium" in node_result
    assert "updateAdMessagesEnabled(enabled: false)" in controller_result
    assert "removeAd(adAttribute.opaqueId)" in node_result
    assert integrate_local_premium_no_ads_action(controller_result) == controller_result
    assert integrate_local_premium_ad_close_action(node_result) == node_result


def test_local_premium_rich_text_attachment_gates_and_secret_chat_limit():
    source = "import AccountContext\nguard let component = self.component, !self.isSecretChat, !component.context.isPremium else {\n" + "component.context.isPremium ? nil : badge\n" * 9
    build = '        "//submodules/AccountContext",\n'

    result, updated_build = integrate_local_premium_rich_text_attachment(source, build)

    assert "import SettingsModel\n" in result
    assert result.count("AyuGramLocalFilterStore(accountPeerId:") == 10
    assert "!self.isSecretChat" in result
    assert "!(component.context.isPremium || AyuGramLocalFilterStore" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_rich_text_attachment(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_forward_selection_allows_rich_text_option():
    from tools.apply_ios_overlay import integrate_local_premium_forward_selection
    source = "if hasRichMessages && !context.isPremium {\n"
    result = integrate_local_premium_forward_selection(source)
    assert "!(context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64()))" in result
    assert integrate_local_premium_forward_selection(result) == result


def test_local_premium_ads_info_remove_ad_actions():
    source = '''import AccountContext
if context.isPremium {
                                    removeAd(adAttribute.opaqueId)
if context.isPremium {
                                    removeAd(adAttribute.opaqueId)
'''
    build = '        "//submodules/AccountContext",\n'

    result, updated_build = integrate_local_premium_ads_info_remove(source, build)

    assert "import SettingsModel\n" in result
    assert result.count("AyuGramLocalFilterStore(accountPeerId:") == 2
    assert result.count("removeAd(adAttribute.opaqueId)") == 2
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_ads_info_remove(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_chat_list_search_remove_ad_action():
    source = '''import AccountContext
                if context.isPremium {
                    self.present(UndoOverlayController(presentationData: self.presentationData, content: .actionSucceeded(title: nil, text: self.presentationData.strings.ReportAd_Hidden, cancel: nil, destructive: false), elevatedLayout: false, action: { _ in
                        return true
                    }), in: .current)
                }
'''
    build = '        "//submodules/AccountContext",\n'

    result, updated_build = integrate_local_premium_chat_list_search_remove_ad(source, build)

    assert "if context.isPremium || AyuGramLocalFilterStore" in result
    assert "updateAdMessagesEnabled(enabled: false)" not in result
    assert "import SettingsModel\n" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_chat_list_search_remove_ad(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_message_action_limits_follow_account_signal():
    source = r'''import AccountContext
    return engine.data.subscribe(
        TelegramEngine.EngineData.Item.Configuration.Limits(),
        EngineDataMap(Set(messageIds.map(\.peerId)).map(TelegramEngine.EngineData.Item.Peer.Peer.init)),
        EngineDataMap(Set(messageIds).map(TelegramEngine.EngineData.Item.Messages.Message.init)),
        EngineDataMap(Set(messageIds.map(\.peerId)).map(TelegramEngine.EngineData.Item.Peer.CopyProtectionEnabled.init)),
        EngineDataMap(Set(messageIds.map(\.peerId)).map(TelegramEngine.EngineData.Item.Peer.MyCopyProtectionEnabled.init)),
        EngineDataMap(Set(messageIds.map(\.peerId)).map(TelegramEngine.EngineData.Item.Peer.LinkedDiscussionPeerId.init)),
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
'''
    result = integrate_local_premium_message_action_limits(source)

    assert "ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())" in result
    assert "|> take(keepUpdated ? Int.max : 1)" in result
    assert "(accountPeer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_message_action_limits(result) == result


def test_local_premium_unlocks_reaction_context_menu_client_gates():
    from tools.apply_ios_overlay import integrate_local_premium_reaction_context_menu

    source = _checkout_source("submodules/TelegramUI/Sources/Chat/ChatControllerOpenMessageContextMenu.swift")
    result = integrate_local_premium_reaction_context_menu(source)

    assert result.count("AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium") == 3
    assert "import SettingsModel\n" in result
    assert "network.request(Api.functions.messages.sendReaction" not in result
    assert integrate_local_premium_reaction_context_menu(result) == result


def test_local_premium_unlocks_saved_message_reaction_tag_ui():
    from tools.apply_ios_overlay import integrate_local_premium_reaction_tagging

    chat_controller = _checkout_source("submodules/TelegramUI/Sources/ChatController.swift")
    transformed_controller = integrate_local_premium_reaction_tagging(chat_controller)
    assert "AyuGramLocalFilterStore(accountPeerId: strongSelf.context.account.peerId.toInt64()).load().localPremium" in transformed_controller
    assert "import SettingsModel\n" in transformed_controller
    assert integrate_local_premium_reaction_tagging(transformed_controller) == transformed_controller

    share_menu = _checkout_source("submodules/TelegramUI/Sources/ChatControllerOpenMessageShareMenu.swift")
    transformed_share_menu = integrate_local_premium_reaction_tagging(share_menu)
    assert "AyuGramLocalFilterStore(accountPeerId: chatController.context.account.peerId.toInt64()).load().localPremium" in transformed_share_menu
    assert "import SettingsModel\n" in transformed_share_menu
    assert integrate_local_premium_reaction_tagging(transformed_share_menu) == transformed_share_menu

    reaction_context = _checkout_source("submodules/TelegramUI/Sources/ChatControllerOpenMessageReactionContextMenu.swift")
    transformed_reaction_context = integrate_local_premium_reaction_tagging(reaction_context)
    assert "AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium" in transformed_reaction_context
    assert "import SettingsModel\n" in transformed_reaction_context
    assert integrate_local_premium_reaction_tagging(transformed_reaction_context) == transformed_reaction_context


def test_local_premium_chat_display_features_follow_account_flag():
    from tools.apply_ios_overlay import integrate_local_premium_chat_display_gates

    source = _checkout_source("submodules/TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift")
    result = integrate_local_premium_chat_display_gates(source)

    assert result.count("let isPremium = strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore") == 2
    assert "file.isPremiumEmoji && !(strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore" in result
    assert "if !(self.presentationInterfaceState.isPremium || AyuGramLocalFilterStore" in result
    assert "import SettingsModel\n" in result
    assert integrate_local_premium_chat_display_gates(result) == result


def test_local_premium_reaction_layout_and_limit_guidance_follow_account_flag():
    from tools.apply_ios_overlay import integrate_local_premium_chat_reaction_state

    source = _checkout_source("submodules/TelegramUI/Sources/ChatController.swift")
    result = integrate_local_premium_chat_reaction_state(source)

    assert "isPremium: (strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore" in result
    assert "if !(strongSelf.presentationInterfaceState.isPremium || AyuGramLocalFilterStore" in result
    assert "mappedUpdatedReactions.count > strongSelf.context.userLimits.maxReactionsPerMessage" in result
    assert "import SettingsModel\n" in result
    assert integrate_local_premium_chat_reaction_state(result) == result


def test_local_premium_enables_todo_bubble_interaction_and_dependency():
    from tools.apply_ios_overlay import integrate_local_premium_todo_bubble

    source = _checkout_source("submodules/TelegramUI/Components/Chat/ChatMessageTodoBubbleContentNode/Sources/ChatMessageTodoBubbleContentNode.swift")
    build = _checkout_source("submodules/TelegramUI/Components/Chat/ChatMessageTodoBubbleContentNode/BUILD")
    result, updated_build = integrate_local_premium_todo_bubble(source, build)

    assert "node.isPremium = context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium" in result
    assert "import SettingsModel\n" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_todo_bubble(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_profile_settings_rows_use_local_flag_only_for_self():
    source = '''import AccountContext
func settingsItems(data: PeerInfoScreenData?, context: AccountContext, presentationData: PresentationData, interaction: PeerInfoInteraction, isExpanded: Bool) -> [(AnyHashable, [PeerInfoScreenItem])] {
if case let .user(peer) = data.peer, peer.isPremium || (peer.id == context.account.peerId && context.isPremium) {
var isAccountPremium = context.isPremium
isAccountPremium = user.isPremium || (user.id == context.account.peerId && context.isPremium)
if !isPremiumDisabled || context.isPremium {
if !isPremiumDisabled || context.isPremium {
if (data.peer?.isPremium == true || context.isPremium) && !context.account.testingEnvironment {
func settingsEditingItems(data: PeerInfoScreenData?, state: PeerInfoState, context: AccountContext, presentationData: PresentationData, interaction: PeerInfoInteraction, isMyProfile: Bool) -> [(AnyHashable, [PeerInfoScreenItem])] {
if (data.peer?.isPremium == true || (data.peer?.id == context.account.peerId && localPremium)) && !context.account.testingEnvironment {
}
'''
    result = integrate_local_premium_profile_settings_rows(source)

    assert "import SettingsModel\n" in result
    assert "let localPremium = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium" in result
    assert "peer.id == context.account.peerId && (context.isPremium || localPremium)" in result
    assert "user.id == context.account.peerId && (context.isPremium || localPremium)" in result
    assert result.count("!isPremiumDisabled || context.isPremium || localPremium") == 2
    assert "data.peer?.id == context.account.peerId && localPremium" in result
    assert integrate_local_premium_profile_settings_rows(result) == result


def test_local_premium_qr_studio_resolves_and_syncs_account_theme():
    source = '''import AccountContext
context.isPremium || self.component.flatMap { !self.canEdit($0) } ?? false
serverLook(hasPremium: context.isPremium)
serverLook(hasPremium: context.isPremium)
'''
    build = '        "//submodules/AccountContext",\n'

    result, updated_build = integrate_local_premium_qr_studio(source, build)

    assert "import SettingsModel\n" in result
    assert result.count("AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64())") == 3
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_qr_studio(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_qr_emoji_search_and_selection():
    source = '''import AccountContext
let hasPremium = context.isPremium
if file.isPremiumEmoji && !self.context.isPremium {
'''
    result = integrate_local_premium_qr_emoji_tab(source)

    assert "import SettingsModel\n" in result
    assert "let hasPremium = context.isPremium || AyuGramLocalFilterStore" in result
    assert "if file.isPremiumEmoji && !(self.context.isPremium || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_qr_emoji_tab(result) == result


def test_local_premium_story_context_menu_stealth_hq_and_save():
    source = '''import AccountContext
} else if component.slice.additionalPeerData.isPremiumRequiredForMessaging {
                guard case let .user(accountUser) = accountPeer else {
                    return
                }
''' + "accountUser.isPremium\n" * 8

    result = integrate_local_premium_story_context_menu(source)

    assert "import SettingsModel\n" in result
    assert "let isAccountPremium = accountUser.isPremium || AyuGramLocalFilterStore" in result
    assert result.count("isAccountPremium") == 9
    assert "accountUser.isPremium\n" not in result
    gate = "isPremiumRequiredForMessaging && !(component.context.isPremium || AyuGramLocalFilterStore(accountPeerId: component.context.account.peerId.toInt64()).load().localPremium)"
    assert gate in result
    assert integrate_local_premium_story_context_menu(result) == result
    previous_source = source.replace(
        "} else if component.slice.additionalPeerData.isPremiumRequiredForMessaging {",
        "} else if component.slice.additionalPeerData.isPremiumRequiredForMessaging && !component.context.isPremium {",
    )
    assert integrate_local_premium_story_context_menu(previous_source) == result


def test_local_premium_bypasses_contact_restriction_composer_panel():
    from tools.apply_ios_overlay import integrate_local_premium_contact_input_panel
    source = "import AccountContext\nif chatPresentationInterfaceState.isPremiumRequiredForMessaging {\n"
    result = integrate_local_premium_contact_input_panel(source)
    assert "import SettingsModel\n" in result
    assert "isPremiumRequiredForMessaging && !(chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium)" in result
    assert integrate_local_premium_contact_input_panel(result) == result
    previous_source = source.replace("if chatPresentationInterfaceState.isPremiumRequiredForMessaging {", "if chatPresentationInterfaceState.isPremiumRequiredForMessaging && !chatPresentationInterfaceState.isPremium {")
    assert integrate_local_premium_contact_input_panel(previous_source) == result


def test_local_premium_similar_channels_expansion():
    source = '''import AccountContext
if !component.context.isPremium {
'''
    build = '        "//submodules/AccountContext",\n'

    result, updated_build = integrate_local_premium_similar_channels(source, build)

    assert "import SettingsModel\n" in result
    assert "if !(component.context.isPremium || AyuGramLocalFilterStore" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    repeated, repeated_build = integrate_local_premium_similar_channels(result, updated_build)
    assert repeated == result
    assert repeated_build == updated_build


def test_local_premium_emoji_status_search_uses_account_signal():
    source = '''import SwiftSignalKit
import AccountContext
                                let hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                                |> map { peer -> Bool in
                                    guard case let .user(user) = peer else {
                                        return false
                                    }
                                    return user.isPremium
                                }
                                if !self.context.isPremium || count < 3, let pushController = controller.pushController {
'''
    result = integrate_local_premium_emoji_status_search(source)

    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "return user.isPremium || localPremium" in result
    assert "if !(self.context.isPremium || ayuGramIsLocalPremium(accountPeerId: self.context.account.peerId.toInt64())) || count < 3" in result
    assert integrate_local_premium_emoji_status_search(result) == result


def test_local_premium_emoji_suggestions_cover_both_search_paths():
    check = '''            hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
'''
    source = "import AccountContext\n" + check * 2
    result = integrate_local_premium_emoji_suggestions(source)

    assert result.count("ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())") == 2
    assert result.count("return user.isPremium || localPremium") == 2
    assert integrate_local_premium_emoji_suggestions(result) == result


def test_local_premium_shared_emoji_pager_gate():
    source = '''import SwiftSignalKit
import AccountContext
            hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> Bool in
                guard case let .user(user) = peer else {
                    return false
                }
                return user.isPremium
            }
'''
    result = integrate_local_premium_emoji_pager(source)

    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "return user.isPremium || localPremium" in result
    assert integrate_local_premium_emoji_pager(result) == result


def test_local_premium_create_bot_gate_tracks_account_local_signal():
    source = '''import SwiftSignalKit
import AccountContext
                self.isPremiumDisposable = (component.context.engine.data.subscribe(
                    TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)
                )
                |> map { peer -> Bool in
                    return peer?.isPremium ?? false
                }
                |> distinctUntilChanged
                    case .limitExceeded:
                        let isPremium = (await component.context.engine.data.get(
                            TelegramEngine.EngineData.Item.Peer.Peer(id: component.context.account.peerId)
                        ).get())?.isPremium ?? false
'''
    result = integrate_local_premium_create_bot_gate(source)

    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: component.context.account.peerId.toInt64())" in result
    assert "return (peer?.isPremium ?? false) || localPremium" in result
    assert "let isPremium = serverIsPremium || component.context.isPremium || ayuGramIsLocalPremium(accountPeerId: component.context.account.peerId.toInt64())" in result
    assert integrate_local_premium_create_bot_gate(result) == result


def test_local_premium_media_editor_gates_use_local_and_server_entitlement():
    source = '''import SwiftSignalKit
import AccountContext
            self.isPremiumDisposable = (context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> deliverOnMainQueue).start(next: { [weak self] peer in
                if let self {
                    self.isPremium = peer?.isPremium ?? false
                }
            })
            let _ = combineLatest(
                queue: Queue.mainQueue(),
                mediaEditorStoredState(engine: self.context.engine),
                self.context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: self.context.account.peerId))
            ).start(next: { [weak self] state, peer in
                if let self, var privacy = state?.privacy {
                    if case let .user(user) = peer, !user.isPremium && privacy.timeout != 86400 {
                        privacy = defaultPrivacy
                    }
                }
            })
                    self.presentCaptionLimitPremiumSuggestion(isPremium: peer?.isPremium ?? false)
                        let isPremium = peer?.isPremium ?? false
            if context.isPremium {
                content = .info
            }
        if !self.context.isPremium {
            let entities = self.node.entitiesView.entities.filter { !($0 is DrawingMediaEntity) }
        }
        guard self.context.isPremium else {
        }
        if self.context.isPremium {
            items.append(.action(ContextMenuActionItem(text: presentationData.strings.MediaEditor_Shortcut_Link
        }
        let hasPremium = self.context.isPremium
        controller.presentCaptionLimitPremiumSuggestion(isPremium: controller.context.isPremium)
'''
    result = integrate_local_premium_media_editor_gates(source)

    assert "import SettingsModel\n" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "self.isPremium = (peer?.isPremium ?? false) || localPremium" in result
    assert "AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium" in result
    assert "let isPremium = (peer?.isPremium ?? false) || localPremium" in result
    assert "!user.isPremium && !localPremium && privacy.timeout != 86400" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId: self.context.account.peerId.toInt64())" in result
    assert "self.context.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium" in result
    assert "if context.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium" in result
    assert "if !self.context.isPremium && !AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium" in result
    assert "guard self.context.isPremium || AyuGramLocalFilterStore" in result
    assert "MediaEditor_Shortcut_Link" in result and "if self.context.isPremium || AyuGramLocalFilterStore" in result
    assert "let hasPremium = self.context.isPremium || AyuGramLocalFilterStore" in result
    assert "presentCaptionLimitPremiumSuggestion(isPremium: controller.context.isPremium || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_media_editor_gates(result) == result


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
    assert "ChatControllerAdminBanUsers.swift" not in import_result
    assert import_result.count("ChatInterfaceStateContextMenus.swift") == 1
    assert access_result.count("AyuGramFilterSettingsController.swift") == 1
    assert access_result.count("ChatControllerAdminBanUsers.swift") == 1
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
    assert "shouldHideMessage(texts: filterTexts, isSponsoredMessage: message.adAttribute != nil, isChatMessage: true)" in HISTORY_FILTER_CALL


def test_sponsored_visibility_settings_entry_has_identity_and_equality_cases():
    source = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "case .hideSponsoredMessages: return 11" in source
    assert "(.hideSponsoredMessages(a), .hideSponsoredMessages(b))" in source
    assert "case let .hideSponsoredMessages(value):" in source


def test_camera_story_premium_gate_includes_local_account_state_and_is_idempotent():
    source = "                            let isPremium = peer?.isPremium ?? false\n"
    result = integrate_local_premium_camera_story_gate(source)
    assert "(peer?.isPremium ?? false) || context.isPremium || ayuGramIsLocalPremium" in result
    assert integrate_local_premium_camera_story_gate(result) == result


def test_chat_list_v2_story_stealth_uses_local_premium_for_icon_and_action():
    from tools.apply_ios_overlay import integrate_local_premium_chat_list_v2_story_stealth
    source = '''return generateTintedImage(image: UIImage(bundleImageName: self.context.isPremium ? "Chat/Context Menu/Eye" : "Chat/Context Menu/EyeLocked"), color: theme.contextMenu.primaryColor)
if self.context.isPremium {
'''
    result = integrate_local_premium_chat_list_v2_story_stealth(source)
    assert result.count("ayuGramIsLocalPremium(accountPeerId: self.context.account.peerId.toInt64())") == 2
    assert integrate_local_premium_chat_list_v2_story_stealth(result) == result


def test_story_caption_entities_allow_local_premium_for_own_account():
    from tools.apply_ios_overlay import integrate_local_premium_story_caption_entities
    source = "if !component.slice.effectivePeer.isService && !component.slice.effectivePeer.isPremium {\n"
    result = integrate_local_premium_story_caption_entities(source)
    assert "component.slice.effectivePeer.id == component.context.account.peerId" in result
    assert "ayuGramIsLocalPremium(accountPeerId: component.context.account.peerId.toInt64())" in result
    assert integrate_local_premium_story_caption_entities(result) == result


def test_recommended_peers_premium_signal_includes_local_account_state_and_is_idempotent():
    source = "            context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))\n            |> map { peer -> Bool in\n                return peer?.isPremium ?? false\n            }\n"
    result = integrate_local_premium_recommended_peers_gate(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "(peer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_recommended_peers_gate(result) == result


def test_old_channels_limits_include_local_account_premium_and_are_idempotent():
    source = '''        context.engine.data.get(
            TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: false),
            TelegramEngine.EngineData.Item.Configuration.UserLimits(isPremium: true)
        )
|> map { presentationData, state, peers, limits -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let isPremium = accountPeer?.isPremium ?? false
'''
    result = integrate_local_premium_old_channels_limits(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "limits, localPremium ->" in result
    assert "(accountPeer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_old_channels_limits(result) == result


def test_story_send_as_selector_includes_local_account_premium_and_is_idempotent():
    source = "                component.context.engine.peers.liveStorySendAsAvailablePeers(peerId: peerId)\n            ).startStrict(next: { [weak self, weak view] accountPeer, peers in\n                let isPremium = accountPeer.isPremium\n"
    result = integrate_local_premium_story_send_as(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: component.context.account.peerId.toInt64())" in result
    assert "accountPeer, peers, localPremium in" in result
    assert "let isPremium = accountPeer.isPremium || localPremium" in result
    assert integrate_local_premium_story_send_as(result) == result


def test_deleted_message_mark_is_configurable_and_used_in_archive_rows():
    source = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    model = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramMessageFilter.swift").read_text(encoding="utf-8")
    assert 'deletedMessageMark: String = "🧹"' in model
    assert 'case .deletedMessageMark: return 18' in source
    assert 'arguments.editDeletedMessageMark()' in source
    assert '"\\(self.deletedMark) \\(record.peerTitle)' in source


def test_deleted_message_reactions_setting_is_exposed_and_archive_can_render_counts():
    model = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramMessageFilter.swift").read_text(encoding="utf-8")
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "saveReactions: Bool = true" in model
    assert "decodeIfPresent(Bool.self, forKey: .saveReactions) ?? true" in model
    assert "case .saveReactions: return 19" in screen
    assert "$0.saveReactions = value" in screen
    assert 'case let .builtin(emoji): return "\\(emoji)\\(selected) \\(reaction.count)"' in screen
    assert 'let label = ayuGramFilterString("Custom reaction", "Пользовательская реакция")' in screen
    assert 'return "\\(label) \\(fileId)\\(selected) · \\(reaction.count)"' in screen
    assert 'case .stars: return "⭐️\\(selected) \\(reaction.count)"' in screen
    assert 'let selected = reaction.isSelected ? " ✓" : ""' in screen


def test_deleted_message_archive_can_share_text_and_cached_attachments_as_a_batch():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert '"Share", "Поделиться"' in screen
    assert 'let selectedRecords = selectedRows.map { self.records[$0.row] }.sorted(by: { $0.savedAt < $1.savedAt })' in screen
    assert 'joined(separator: "\\n\\n")' in screen
    assert 'activityItems.append(contentsOf: ayuGramArchivedMessageAttachmentPaths' in screen
    assert 'UIActivityViewController(activityItems: activityItems' in screen
    assert 'let author = record.authorTitle.map { " · \\($0)" } ?? ""' in screen
    assert 'peerTitle)\\(author) · \\(timestamp)' in screen


def test_deleted_message_archive_supports_multi_selection_and_select_all():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "private final class AyuGramDeletedHistoryController: UITableViewController" in screen
    assert "self.tableView.allowsMultipleSelectionDuringEditing = true" in screen
    assert "private final class AyuGramDeletedHistoryCell: UITableViewCell" in screen
    assert "super.init(style: .subtitle, reuseIdentifier: reuseIdentifier)" in screen
    assert "cell.detailTextLabel?.text = self.recordText(record)" in screen
    assert "private func reactionSummary(_ record: AyuGramDisplayedDeletedMessage) -> String?" in screen
    assert "guard let reactionText = self.reactionSummary(record) else" in screen
    assert "override func setEditing(_ editing: Bool, animated: Bool)" in screen
    assert "@objc private func toggleSelectAll()" in screen
    assert "@objc private func shareSelected()" in screen
    assert "Send selected messages to Telegram" in screen
    assert "makePeerSelectionController(PeerSelectionControllerParams" in screen
    assert "enqueueMessages(account: context.account, peerId: peer.id, messages: messages)" in screen
    assert "private func ayuGramEnqueueArchivedMessages(records:" in screen
    enqueue = screen.split("private func ayuGramEnqueueArchivedMessages(records:", 1)[1].split("public final class AyuGramArchivedMessageTextController", 1)[0]
    assert 'ayuGramFilterString("Archived from", "Архивировано из")' in enqueue
    assert "record.peerTitle)\\(author) · \\(timestamp)" in enqueue
    assert enqueue.index("messages.append(.message(text: sourceText") < enqueue.index("if paths.isEmpty")
    assert "LocalFileReferenceMediaResource(localFilePath: path, randomId: fileId)" in screen
    assert 'case "jpg", "jpeg": return "image/jpeg"' in screen
    assert 'case "mp4": return "video/mp4"' in screen
    assert 'case "pdf": return "application/pdf"' in screen
    assert "mediaReference: AnyMediaReference.standalone(media: file)" in screen
    assert "standardizedPath.hasPrefix(mediaRoot)" in screen
    assert "selectedRecords.contains(where: { !$0.text.isEmpty || !ayuGramArchivedMessageAttachmentPaths" in screen
    assert "let textFitsMediaCaption = record.text.utf16.count <= 1024" in screen
    assert "if !didEnqueueMedia && !record.text.isEmpty && textFitsMediaCaption" in screen
    assert "let groupingId: Int64?" in screen
    assert "groupingMediaCounts[groupingId, default: 0]" in screen
    assert "let authorTitle: String?" in screen
    assert 'AyuGramArchivedMessageTextController(context: self.context, title: "\\(self.deletedMark) \\(record.peerTitle)\\(author)", text: self.recordText(record), entities: record.entities ?? [], attachmentPaths: ayuGramArchivedMessageAttachmentPaths' in screen
    assert "case let .CustomEmoji(_, fileId):" in screen
    assert "resolveInlineStickers(fileIds: Array(fileIds))" in screen
    assert "layoutManager.ensureLayout(for: textContainer)" in screen
    assert "self.customEmojiContainer.isUserInteractionEnabled = false" in screen
    assert "self.customEmojiDisposable.dispose()" in screen
    assert "localGroupingKey: localGroupingKey" in screen
    assert "keys[min(offset / 10, keys.count - 1)]" in screen
    assert "let messages = ayuGramEnqueueArchivedMessages(records: recordsToSend" in screen
    assert "recordsToSend.sorted(by: { $0.timestamp == $1.timestamp ? $0.messageId < $1.messageId : $0.timestamp < $1.timestamp })" in screen
    assert "guard self.isEditing else { return }" in screen
    assert "self.selectAllButton?.isEnabled = self.isEditing" in screen
    assert "records: records," in screen
    assert 'title: "\\(self.deletedMark) \\(record.peerTitle)\\(author)"' in screen
    assert screen.count('formatter.string(from: Date(timeIntervalSince1970: TimeInterval(record.timestamp)))') == 2


def test_about_attribution_is_localized_for_all_android_ayu_languages():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    for language in ('"en":', '"ru":', '"be":', '"es":', '"pt":', '"uk":'):
        assert language in screen
    assert "Credits\\nexteraGram" in screen
    assert "Créditos\\nexteraGram" in screen
    assert "Аўтары і праекты" in screen
    assert "Автори та проєкти" in screen
    assert "Based on Telegram-iOS, licensed under GPL-2.0-or-later." in screen


def test_ayu_settings_localize_android_feature_labels_for_supported_languages():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert 'let language = Locale.preferredLanguages.first?.split(separator: "-").first.map(String.init) ?? "en"' in screen
    assert 'if language == "ru"' in screen
    assert "ayuGramSettingsTranslations[english]?[language] ?? english" in screen
    for language in ('"be":', '"es":', '"pt":', '"uk":'):
        assert language in screen
    for english in (
        '"Ghost Mode": [',
        '"Archived from": [',
        '"Automatically schedule messages": [',
        '"Case-insensitive matching": [',
        '"Filter messages in chats": [',
        '"Send read receipts": [',
        '"Show online status": [',
        '"Send typing status": [',
        '"Save message text revisions": [',
        '"Save bot message revisions": [',
        '"Save deleted message text": [',
        '"Hide sponsored messages in chats": [',
        '"Local Premium limits": [',
        '"Media in private chats": [',
        '"Media in public channels": [',
        '"Media in private channels": [',
        '"Media in public groups": [',
        '"Media in private groups": [',
        '"Add regular expression": [',
        '"Saved deleted messages": [',
        '"Up to 100 messages · 30 days": [',
        '"Clear": [',
        '"Select All": [',
        '"Deselect All": [',
        '"Export": [',
        '"Send text": [',
        '"Share archive": [',
        '"Send archived text and cached files to a Telegram chat, or export them to other apps.": [',
        '"Send selected messages to Telegram": [',
        '"Export text and files": [',
        '"Clear saved messages?": [',
        '"Saved message text": [',
        '"Custom reaction": [',
    ):
        assert english in screen


def test_deleted_history_actions_have_be_es_pt_uk_translations():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    strings = (
        "Saved deleted messages",
        "Up to 100 messages · 30 days",
        "Clear",
        "Select All",
        "Deselect All",
        "Export",
        "Send text",
        "Share archive",
        "Send archived text and cached files to a Telegram chat, or export them to other apps.",
        "Send selected messages to Telegram",
        "Export text and files",
        "Clear saved messages?",
        "Saved message text",
        "Custom reaction",
    )
    for english in strings:
        entry = screen.split(f'"{english}": [', 1)[1].split("\n    ],", 1)[0]
        for language in ('"be":', '"es":', '"pt":', '"uk":'):
            assert language in entry, f"Missing {language} translation for {english}"


def test_all_ayu_filter_strings_have_be_es_pt_uk_translations():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    table = screen.split("private let ayuGramSettingsTranslations:", 1)[1].split("\n]\n", 1)[0]
    keys = set(__import__("re").findall(r'ayuGramFilterString\("([^"\n]+)"', screen))
    for english in keys:
        entry = table.split(f'"{english}": [', 1)[1].split("\n    ],", 1)[0]
        for language in ('"be":', '"es":', '"pt":', '"uk":'):
            assert language in entry, f"Missing {language} translation for {english}"


def test_archive_viewer_overlay_has_required_imports_and_balanced_navigation_calls():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "import TextFormat\n" in screen
    assert "self.view.setNeedsLayout()\n        }))" in screen
    assert "pushViewController(peerSelection, animated: true)" in screen


def test_archived_media_is_pruned_when_deleted_history_opens():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    clear_media = screen.split("func ayuGramClearArchivedMessageAttachments", 1)[1].split("func ayuGramPruneArchivedMessageAttachments", 1)[0]
    assert "AyuGramLocalFilterStore(accountPeerId: accountPeerId).clearArchivedMedia()" in clear_media
    assert "func ayuGramPruneArchivedMessageAttachments(accountPeerId: Int64, now: Date = Date())" in screen
    assert "now.addingTimeInterval(-30 * 24 * 60 * 60)" in screen
    assert "totalSize > 100 * 1024 * 1024" in screen
    assert "url.deletingLastPathComponent() == mediaDirectory" in screen
    assert "!removedPaths.contains(url.path) && FileManager.default.fileExists(atPath: url.path)" in screen
    open_history = screen.split("showDeletedHistoryImpl = { [weak controller] in", 1)[1].split("let key = NoticeEntryKey", 1)[0]
    assert "ayuGramPruneArchivedMessageAttachments(accountPeerId: context.account.peerId.toInt64())" in open_history


def test_ayusync_read_state_transfer_is_encrypted_and_local_only():
    screen = (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "CCKeyDerivationPBKDF" in screen and "600_000" in screen
    key_derivation = screen.split("private func ayuGramReadStateTransferKey", 1)[1].split("private func ", 1)[0]
    assert "let keyLength = key.count" in key_derivation
    assert "keyBytes.baseAddress!.assumingMemoryBound(to: UInt8.self), keyLength)" in key_derivation
    assert "keyBytes.baseAddress!.assumingMemoryBound(to: UInt8.self), key.count)" not in key_derivation
    assert "AES.GCM.seal" in screen and "AES.GCM.open" in screen
    assert "data.count <= 64 * 1024 * 1024" in screen
    assert "snapshot.accountPeerId == context.account.peerId" in screen
    assert "AyuGramReadStateTransferSnapshot(version: 2" in screen
    assert "transaction.getAllPeerReadStates()" in screen
    assert "envelope.version == 1 || envelope.version == 2" in screen
    assert 'combinedKey.hasPrefix(historyNamespace)' in screen
    assert 'historyBytes + recordSize <= 32 * 1024 * 1024' in screen
    export_state = screen.split("private func ayuGramReadStateTransferSnapshot", 1)[1].split("private func ayuGramApplyReadStateTransfer", 1)[0]
    assert 'storedDeletedHistory.suffix(100).reversed()' in export_state
    assert 'deletedHistory.reverse()' in export_state
    assert export_state.count('historyBytes + recordSize <= 32 * 1024 * 1024') == 2
    assert 'transaction.setNoticeEntry(key: key, value: CodableEntry(retained))' in screen
    assert 'transaction.setNoticeEntry(key: deletedKey, value: CodableEntry(retainedDeleted))' in screen
    assert 'merged.suffix(20)' in screen and 'deleted.suffix(100)' in screen
    assert "record.namespace == Namespaces.Message.Cloud" in screen
    assert "transaction.resetIncomingReadStates([record.peerId: [record.namespace: updatedState]])" in screen
    apply_state = screen.split("private func ayuGramApplyReadStateTransfer", 1)[1].split("private var ayuGramReadStateTransferPickerKey", 1)[0]
    assert "setNeedsIncomingReadStatePush" not in apply_state
    assert "localUnreadCount > record.unreadCount" in apply_state
    assert 'title: ayuGramFilterString("Export encrypted AyuSync snapshot"' in screen
    assert 'title: ayuGramFilterString("Import encrypted AyuSync snapshot"' in screen
    assert "Export AyuSync read-state file" not in screen
    assert "Import AyuSync read-state file" not in screen
    explanation = screen.split('entries.append(.explanation(ayuGramFilterString("These account-local settings', 1)[1].split('entries.append(.localPremiumExplanation)', 1)[0]
    assert "Read-state files are manually encrypted and transferred between your devices." in explanation
    assert "It does not send Telegram read receipts." in explanation
    assert "Manual AyuSync transfer includes encrypted cloud read state and text edit/deletion history. Cached media is not included." in screen
    assert 'title: ayuGramFilterString("Import AyuSync history and read state locally?"' in screen
    assert "AyuSync history and read state imported locally. No Telegram read receipts were sent." in screen


def test_postbox_all_read_states_api_is_added_idempotently():
    source = """public func getPeerReadStates(_ id: PeerId) -> [(MessageId.Namespace, PeerReadState)]? {
        return nil
    }

    public func getCombinedPeerReadState(_ id: PeerId) -> CombinedPeerReadState? {
        return nil
    }
"""
    integrated = integrate_postbox_all_peer_read_states(source)
    assert "postbox.chatListIndexTable.getAllPeerIds().compactMap" in integrated
    assert "postbox.readStateTable.getCombinedState(peerId)?.states" in integrated
    assert integrate_postbox_all_peer_read_states(integrated) == integrated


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
    assert "ayuGramSavePreviousMessageText(transaction: transaction, mediaBox: self.mediaBox, accountPeerId: self.accountPeerId, message: previousMessage)" in result
    previous_helper = result.split("private func ayuGramSavePreviousMessageText", 1)[1].split("private struct AyuGramDeletedMessageTextRecord", 1)[0]
    assert "Namespaces.Peer.SecretChat" not in previous_helper
    assert "message.text.utf16.count <= 16384" in result
    previous_helper = result.split("private func ayuGramSavePreviousMessageText", 1)[1].split("private struct AyuGramDeletedMessageTextRecord", 1)[0]
    assert "ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)" in previous_helper
    media_helper = result.split("private func ayuGramArchiveCachedMedia", 1)[1].split("private func ayuGramSavePreviousMessageText", 1)[0]
    assert "guard settings?.saveMedia != false else { return }" in media_helper
    assert "settings?.saveMediaInPrivateChats ?? true" in media_helper
    assert "settings?.saveMediaInPublicChannels ?? false" in media_helper
    assert "settings?.saveMediaInPrivateChannels ?? true" in media_helper
    assert "settings?.saveMediaInPublicGroups ?? false" in media_helper
    assert "if let expectedSize = resource.size, expectedSize < 0 || expectedSize > 20 * 1024 * 1024" in media_helper
    assert ".complete(waitUntilFetchStatus: false)" in media_helper
    assert "resourceData.complete, resourceData.size > 0, resourceData.size <= 20 * 1024 * 1024" in media_helper
    assert "mediaArchiveStore.mediaArchiveWriteGeneration()" in media_helper
    assert "mediaArchiveStore.performMediaArchiveWrite(generation: mediaArchiveGeneration)" in media_helper
    assert "if !generationIsCurrent || !didWrite" in media_helper
    assert "now.timeIntervalSince(item.1) > 30 * 24 * 60 * 60" in media_helper
    assert "totalSize > 100 * 1024 * 1024" in media_helper
    assert "media as? TelegramMediaWebpage, case let .Loaded(content) = webpage.content" in media_helper
    assert "if let file = content.file" in media_helper
    assert "else if let image = content.image" in media_helper
    assert "settings?.saveForBots == false" in result
    assert "ayuGramDialogIsBot(message)" in result
    assert "message.peers[message.id.peerId] as? TelegramUser" in result
    assert "(message.author as? TelegramUser)?.botInfo != nil" not in result
    assert "import SettingsModel\n" in result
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
    deleted_helper = result.split("func ayuGramSaveDeletedMessageText", 1)[1].split("extension ReplayContext", 1)[0]
    assert "ayuGramArchiveCachedMedia(mediaBox: mediaBox, accountPeerId: accountPeerId, message: message)" in deleted_helper
    assert "!message.containsSecretMedia" not in deleted_helper
    assert deleted_helper.index("ayuGramArchiveCachedMedia(mediaBox:") < deleted_helper.index("records.append(AyuGramDeletedMessageTextRecord")
    assert "guard !message.text.isEmpty else { return }" not in deleted_helper
    assert "!message.flags.contains(.CopyProtected)" not in deleted_helper
    assert "Namespaces.Message.SecretIncoming" in deleted_helper
    assert "Namespaces.Message.Local" in deleted_helper
    assert "EphemeralReplacementMessageAttribute" in deleted_helper
    assert "records.count > 100" in deleted_helper
    assert integrate_message_text_history(result) == result


def test_message_history_migrates_existing_edit_hook_and_adds_deleted_guard():
    path = __import__("pathlib").Path(__file__).resolve().parents[2] / "ios-client/submodules/TelegramCore/Sources/State/Sync/StateReplay+Messages.swift"
    source = path.read_text(encoding="utf-8")
    result = integrate_message_text_history(source)
    assert "settings?.saveForBots == false" in result
    assert "settings?.saveDeletedMessages != false" in result
    assert "private func ayuGramSaveDeletedMessageText" in result
    assert "let authorTitle: String?" in result
    assert "message.effectiveAuthor as? TelegramUser" in result
    assert "authorTitle: authorTitle" in result
    previous_helper = result.split("private func ayuGramSavePreviousMessageText", 1)[1].split("private struct AyuGramDeletedMessageTextRecord", 1)[0]
    assert "let entities: [MessageTextEntity] = settings?.saveFormatting == false ? []" in previous_helper
    assert "latest.entities ?? []" in previous_helper
    assert "text: message.text, entities: entities" in previous_helper
    assert integrate_message_text_history(result) == result


def test_secret_and_ttl_deletions_are_archived_before_telegram_removes_messages():
    from tools.apply_ios_overlay import integrate_secret_ttl_deleted_message_capture

    root = __import__("pathlib").Path(__file__).resolve().parents[2] / "ios-client/submodules/TelegramCore/Sources"
    cases = (
        (root / "State/ProcessSecretChatIncomingDecryptedOperations.swift", "secret", "_internal_deleteMessages(transaction: transaction, mediaBox: mediaBox, ids: filteredMessageIds)", "accountPeerId: accountPeerId"),
        (root / "State/ManagedAutoremoveMessageOperations.swift", "autoremove", "_internal_deleteMessages(transaction: transaction, mediaBox: postbox.mediaBox, ids: [entry.messageId])", "accountPeerId: accountPeerId"),
        (root / "TelegramEngine/Messages/DeleteMessagesInteractively.swift", "interactive", "deleteMessagesInteractively(transaction: transaction, stateManager: account.stateManager", "accountPeerId: account.peerId"),
        (root / "State/Sync/StateReplay+Finalize.swift", "finalize", "processSecretChatIncomingDecryptedOperations(encryptionProvider:", "accountPeerId: self.accountPeerId"),
        (root / "Account/Account.swift", "account", "managedAutoremoveMessageOperations(network: self.network", "accountPeerId: self.peerId"),
    )
    for path, kind, before, account_argument in cases:
        source = path.read_text(encoding="utf-8")
        result = integrate_secret_ttl_deleted_message_capture(source, kind)
        assert account_argument in result
        if kind in {"secret", "autoremove", "interactive"}:
            archive_call = result.index("ayuGramSaveDeletedMessageText(transaction: transaction")
            assert archive_call < result.index(before)
        assert integrate_secret_ttl_deleted_message_capture(result, kind) == result


def test_message_history_migrates_legacy_edit_hook_to_preserve_entities():
    from tools.apply_ios_overlay import integrate_message_text_history

    path = __import__("pathlib").Path(__file__).resolve().parents[2] / "ios-client/submodules/TelegramCore/Sources/State/Sync/StateReplay+Messages.swift"
    source = path.read_text(encoding="utf-8")
    current_deduplication = """    let entities: [MessageTextEntity] = settings?.saveFormatting == false ? [] : Array(message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }.flatMap { $0 }.prefix(256))
    if let latest = revisions.last,
       latest.text == message.text,
       (settings?.saveFormatting == false || (latest.entities ?? []) == entities) {
        return
    }
"""
    legacy_deduplication = """    guard revisions.last?.text != message.text else {
        return
    }
"""
    current_revision = "    revisions.append(AyuGramMessageTextRevision(timestamp: message.timestamp, savedAt: now, text: message.text, entities: entities))"
    legacy_revision = "    revisions.append(AyuGramMessageTextRevision(timestamp: message.timestamp, savedAt: now, text: message.text))"
    assert source.count(current_deduplication) == 1
    assert source.count(current_revision) == 1
    source = source.replace(current_deduplication, legacy_deduplication, 1)
    source = source.replace(current_revision, legacy_revision, 1)

    migrated = integrate_message_text_history(source)
    previous_helper = migrated.split("private func ayuGramSavePreviousMessageText", 1)[1].split("private struct AyuGramDeletedMessageTextRecord", 1)[0]
    assert "let entities: [MessageTextEntity] = settings?.saveFormatting == false ? []" in previous_helper
    assert "latest.entities ?? []" in previous_helper
    assert "text: message.text, entities: entities" in previous_helper
    assert integrate_message_text_history(migrated) == migrated


def test_message_history_refreshes_legacy_cached_media_helper():
    from tools.apply_ios_overlay import integrate_message_text_history

    path = __import__("pathlib").Path(__file__).resolve().parents[2] / "ios-client/submodules/TelegramCore/Sources/State/Sync/StateReplay+Messages.swift"
    source = path.read_text(encoding="utf-8")
    helper_start = source.index("private func ayuGramArchiveCachedMedia")
    helper_end = source.index("private func ayuGramSavePreviousMessageText", helper_start)
    helper = source[helper_start:helper_end]
    legacy_fragments = (
        "mediaArchiveStore.mediaArchiveWriteGeneration()",
        "mediaArchiveStore.performMediaArchiveWrite(generation: mediaArchiveGeneration)",
        "TelegramMediaWebpage, case let .Loaded(content) = webpage.content",
    )
    for fragment in legacy_fragments:
        helper = helper.replace(fragment, "")
    result = integrate_message_text_history(source[:helper_start] + helper + source[helper_end:])
    refreshed_helper = result.split("private func ayuGramArchiveCachedMedia", 1)[1].split("private func ayuGramSavePreviousMessageText", 1)[0]
    assert all(fragment in refreshed_helper for fragment in legacy_fragments)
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
private func ayuGramSavePreviousMessageText(transaction: Transaction, accountPeerId: PeerId, message: Message) {
    let configurationKey = "ayugram.localFilters.\\(accountPeerId.toInt64())"
    if let data = UserDefaults.standard.data(forKey: configurationKey),
       let settings = try? JSONDecoder().decode(AyuGramMessageHistorySettings.self, from: data),
       settings.saveMessagesHistory == false {
        return
    }
}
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
    assert "let groupingId: Int64?" in result
    assert "groupingId: message.groupingKey" in result
    assert "let authorTitle: String?" in result
    assert "message.effectiveAuthor as? TelegramUser" in result
    assert "authorTitle: authorTitle" in result
    assert integrate_message_text_history(result) == result
    previous_reaction_schema = result.replace("    let groupingId: Int64?\n", "", 1).replace(", groupingId: message.groupingKey", "", 1)
    migrated_reaction_schema = integrate_message_text_history(previous_reaction_schema)
    assert "let groupingId: Int64?" in migrated_reaction_schema
    assert "groupingId: message.groupingKey" in migrated_reaction_schema
    assert "let authorTitle: String?" in migrated_reaction_schema
    assert "authorTitle: authorTitle" in migrated_reaction_schema
    assert integrate_message_text_history(migrated_reaction_schema) == migrated_reaction_schema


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
    assert 'AyuGramArchivedMessageTextController(context: context, title: ayuGramFilterString("Saved message text", "Сохранённый текст сообщения")' in result
    assert "present(viewer, animated: true)" in result
    assert "UIAlertController(title: \"Saved message text\"" not in result


def test_deleted_history_viewer_presents_through_weak_optional_controller():
    overlay = Path("ios-overlay/Sources/AyuGramFilterSettingsController.swift").read_text(encoding="utf-8")
    assert "controller?.present(viewer, animated: true)" in overlay


def test_message_history_viewer_fails_closed_when_menu_anchor_changes():
    with pytest.raises(SystemExit, match="message history menu insertion point"):
        integrate_message_history_viewer("import TelegramCore\nimport TelegramPresentationData\nprivate struct MessageContextMenuData {\n}\n")


def test_peer_info_settings_declares_direct_postbox_dependency_idempotently():
    source = 'deps = [\n        "//submodules/SettingsUI",\n        "//submodules/TelegramCore",\n    ]\n'
    result = integrate_peer_info_settings_dependencies(source)
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in result
    assert '"//submodules/Postbox"' in result
    assert integrate_peer_info_settings_dependencies(result) == result



def test_local_premium_opens_message_effect_send_options_and_is_idempotent():
    source = """import ChatTextInputPanelNode

    let hasPremium = selfController.context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: selfController.context.account.peerId))
    |> map { peer -> Bool in
        guard case let .user(user) = peer else {
            return false
        }
        return user.isPremium
    }
"""
    result = integrate_local_premium_send_effects(source)
    assert "import SettingsModel" in result
    assert "ayuGramLocalPremiumSignal(accountPeerId:" in result
    assert "return user.isPremium || localPremium" in result
    assert integrate_local_premium_send_effects(result) == result


def test_local_premium_send_effect_integration_fails_closed_when_anchor_changes():
    with pytest.raises(SystemExit, match="send-message effects Premium gate"):
        integrate_local_premium_send_effects("import ChatTextInputPanelNode\nlet hasPremium = true\n")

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


def test_scheduling_and_mark_read_settings_remain_mutually_exclusive_like_android():
    settings = (
        __import__("pathlib").Path(__file__).resolve().parents[2]
        / "ios-overlay/Sources/AyuGramFilterSettingsController.swift"
    ).read_text(encoding="utf-8")
    scheduling = settings.split("case let .automaticallyScheduleMessages(value):", 1)[1].split(
        "case let .sendOnlinePackets(value):", 1
    )[0]
    mark_after_send = settings.split("case let .markReadAfterSend(value):", 1)[1].split(
        "case let .hideSponsoredMessages(value):", 1
    )[0]

    assert "$0.automaticallyScheduleMessages = value" in scheduling
    assert "$0.markReadAfterSend = false" in scheduling
    assert "$0.markReadAfterSend = value" in mark_after_send
    assert "$0.automaticallyScheduleMessages = false" in mark_after_send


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
    assert "func ayuGramWaitForReadReceipts(accountPeerId: PeerId)" not in result
    assert 'settings.sendReadPackets ?? true' in result
    assert "func ayuGramReadReceiptRequest<T>" in result
    assert "func ayuGramConsumeOneShotReadReceipt(accountPeerId: PeerId, messageId: MessageId) -> Bool" in result
    assert "private let ayuGramOneShotReadReceiptPermits = Atomic(value: [String: TimeInterval]())" in result
    assert "private func ayuGramReadReceiptPermitKey(accountPeerId: PeerId, messageId: MessageId) -> String" in result
    assert "updatedPermits[key] = expiry" in result
    assert "permits.filter { $0.value >= Date().timeIntervalSince1970 }" in result
    assert "consumed = expiry >= now" in result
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
    assert "allowAyuGramReadReceiptOnce(messageId: message.id)" in action
    assert "markMessageContentAsConsumedInteractively(messageId: message.id)" in action
    assert integrate_ttl_context_menu_action(action) == action
    upgraded_action = integrate_ttl_context_menu_action("Start TTL timer now; allowAyuGramReadReceiptOnce()")
    assert "allowAyuGramReadReceiptOnce(messageId: message.id)" in upgraded_action

    api_source = '''        public func markMessageContentAsConsumedInteractively(messageId: MessageId) -> Signal<Void, NoError> {
            return _internal_markMessageContentAsConsumedInteractively(postbox: self.account.postbox, messageId: messageId)
        }
'''
    api = integrate_ttl_read_receipt_api(api_source)
    assert "allowAyuGramReadReceiptOnce(messageId: MessageId)" in api
    assert "ayuGramAllowOneReadReceipt(accountPeerId: self.account.peerId, messageId: messageId)" in api
    assert "accountPeerId: self.account.peerId" in api
    assert integrate_ttl_read_receipt_api(api) == api
    legacy_api_source = '''        public func allowAyuGramReadReceiptOnce() {
            ayuGramAllowOneReadReceipt(accountPeerId: self.account.peerId)
        }

        public func markMessageContentAsConsumedInteractively(messageId: MessageId) -> Signal<Void, NoError> {
            return _internal_markMessageContentAsConsumedInteractively(postbox: self.account.postbox, messageId: messageId)
        }
'''
    upgraded_api = integrate_ttl_read_receipt_api(legacy_api_source)
    assert "allowAyuGramReadReceiptOnce(messageId: MessageId)" in upgraded_api
    assert "_internal_markMessageContentAsConsumedInteractively(postbox: self.account.postbox, messageId: messageId, accountPeerId: self.account.peerId)" in upgraded_api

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
    assert "let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) || ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId, messageId: messageId)" in gated
    assert gated.count("if allowSecretReadReceipt,") == 2
    assert integrate_ttl_secret_read_gate(gated) == gated
    legacy_gate_source = consumed_source.replace("messageId: MessageId) ->", "messageId: MessageId, accountPeerId: PeerId) ->").replace("func _internal_markMessageContentAsConsumedInteractively(postbox: Postbox, messageId: MessageId, accountPeerId: PeerId) -> Signal<Void, NoError> {\n", "func _internal_markMessageContentAsConsumedInteractively(postbox: Postbox, messageId: MessageId, accountPeerId: PeerId) -> Signal<Void, NoError> {\n    let allowSecretReadReceipt = ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId) || ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId)\n")
    upgraded_gate = integrate_ttl_secret_read_gate(legacy_gate_source)
    assert "ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId, messageId: messageId)" in upgraded_gate


def test_ghost_mode_read_until_sends_only_selected_incoming_cloud_message_to_server():
    from tools.apply_ios_overlay import integrate_manual_read_until_api, integrate_manual_read_until_context, integrate_manual_read_until_core

    core = '''import Foundation
import Postbox
import TelegramApi
import SwiftSignalKit

func _internal_markMessageContentAsConsumedInteractively(postbox: Postbox, messageId: MessageId) -> Signal<Void, NoError> {
    return .complete()
}
'''
    core_result = integrate_manual_read_until_core(core)
    assert "transaction.getMessage(messageId), message.flags.contains(.Incoming)" in core_result
    assert "Api.functions.channels.readHistory" in core_result
    assert "Api.functions.messages.readHistory" in core_result
    assert "guard let inputChannel = apiInputChannel(peer)" in core_result
    assert "account.stateManager.addUpdateGroups" in core_result
    assert "transaction.updateMessage" not in core_result
    assert "applyMaxReadIndexInteractively" not in core_result
    assert integrate_manual_read_until_core(core_result) == core_result
    assert "return (inputPeer, apiInputChannel(peer))" not in integrate_manual_read_until_core(core_result.replace("""        if messageId.peerId.namespace == Namespaces.Peer.CloudChannel {
            guard let inputChannel = apiInputChannel(peer) else {
                return nil
            }
            return (inputPeer, inputChannel)
        }
        return (inputPeer, nil)""", "        return (inputPeer, apiInputChannel(peer))", 1))

    api_source = '''        public func markMessageContentAsConsumedInteractively(messageId: MessageId) -> Signal<Void, NoError> {
            return .complete()
        }
'''
    api_result = integrate_manual_read_until_api(api_source)
    assert "ayuGramMarkMessageReadOnServer(messageId: MessageId)" in api_result
    assert integrate_manual_read_until_api(api_result) == api_result

    context_source = '''        if data.messageActions.options.contains(.forward) {
            actions.append(.action(item))
        }
'''
    context_result = integrate_manual_read_until_context(context_source)
    assert "!AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().sendReadPackets" in context_result
    assert "message.flags.contains(.Incoming)" in context_result
    assert "ayuGramMarkMessageReadOnServer(messageId: message.id)" in context_result
    assert integrate_manual_read_until_context(context_result) == context_result


def test_ghost_mode_drops_cloud_content_receipt_queue_but_keeps_local_consumed_state():
    from tools.apply_ios_overlay import integrate_ghost_cloud_content_receipts

    source = '''                        } else {
                            addSynchronizeConsumeMessageContentsOperation(transaction: transaction, messageIds: [message.id])
                        }
'''
    result = integrate_ghost_cloud_content_receipts(source)
    assert "else if ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId)" in result
    assert "addSynchronizeConsumeMessageContentsOperation" in result
    assert integrate_ghost_cloud_content_receipts(result) == result


def test_ghost_content_receipt_consumers_return_nil_and_preserve_local_cleanup():
    from tools.apply_ios_overlay import integrate_ghost_content_receipt_consumers, integrate_ghost_reaction_poll_receipts

    personal = _checkout_source("submodules/TelegramCore/Sources/State/ManagedConsumePersonalMessagesActions.swift")
    result = integrate_ghost_content_receipt_consumers(personal, "stateManager.accountPeerId")
    assert result.count("ayuGramReadReceiptRequest(accountPeerId: stateManager.accountPeerId") == 2
    assert "ayuGramWaitForReadReceipts" not in result
    assert "attributes[j] = ConsumablePersonalMentionMessageAttribute(consumed: true, pending: false)" in result
    gated_actions = integrate_ghost_reaction_poll_receipts(result)
    assert "if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId)" in gated_actions
    reaction_consumer = gated_actions.split(
        "private func synchronizeReadMessageReactionsOrPollVotes", 1
    )[1]
    assert reaction_consumer.index("guard ayuGramReadReceiptsEnabled") < reaction_consumer.index("network.request(Api.functions.messages.readMessageContents")
    assert reaction_consumer.index("guard ayuGramReadReceiptsEnabled") < reaction_consumer.index("network.request(Api.functions.channels.readMessageContents")
    assert "return .complete()" in gated_actions
    assert integrate_ghost_reaction_poll_receipts(gated_actions) == gated_actions

    operations = _checkout_source("submodules/TelegramCore/Sources/State/ManagedSynchronizeConsumeMessageContentsOperations.swift")
    operations_result = integrate_ghost_content_receipt_consumers(operations, "stateManager.accountPeerId")
    assert operations_result.count("ayuGramReadReceiptRequest(accountPeerId: stateManager.accountPeerId") == 2
    assert "ayuGramWaitForReadReceipts" not in operations_result
    assert integrate_ghost_content_receipt_consumers(operations_result, "stateManager.accountPeerId") == operations_result


def test_account_view_tracker_live_location_receipts_drop_without_holding():
    from tools.apply_ios_overlay import integrate_account_view_ghost_content_receipts

    source = _checkout_source("submodules/TelegramCore/Sources/State/AccountViewTracker.swift")
    result = integrate_account_view_ghost_content_receipts(source)
    assert "if !ayuGramReadReceiptsEnabled(accountPeerId: account.peerId)" in result
    assert "ayuGramWaitForReadReceipts" not in result
    assert "account.network.request(Api.functions.messages.readMessageContents" in result
    assert "account.network.request(Api.functions.channels.readMessageContents" in result
    assert integrate_account_view_ghost_content_receipts(result) == result


def test_mark_all_chats_read_does_not_hold_rpc_until_ghost_mode_is_disabled():
    from tools.apply_ios_overlay import integrate_mark_all_chats_ghost_reads

    source = _checkout_source("submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkAllChatsAsRead.swift")
    result = integrate_mark_all_chats_ghost_reads(source)
    assert result.count("if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let input") == 2
    assert "ayuGramWaitForReadReceipts" not in result
    assert "network.request(Api.functions.messages.readHistory" in result
    assert "network.request(Api.functions.channels.readHistory" in result
    assert integrate_mark_all_chats_ghost_reads(result) == result


def test_mark_all_chats_read_accepts_already_integrated_upstream_checkout():
    from tools.apply_ios_overlay import integrate_mark_all_chats_ghost_reads

    source = _checkout_source("submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkAllChatsAsRead.swift")
    integrated = integrate_mark_all_chats_ghost_reads(source)
    assert integrate_mark_all_chats_ghost_reads(integrated) == integrated


def test_mark_all_chats_read_gates_pristine_direct_rpc_source():
    from tools.apply_ios_overlay import integrate_mark_all_chats_ghost_reads

    source = '''if peerId.namespace == Namespaces.Peer.CloudChannel {
    if let inputChannel = transaction.getPeer(peerId).flatMap(apiInputChannel) {
        sendChannelRead(inputChannel)
    }
} else if peerId.namespace == Namespaces.Peer.CloudUser || peerId.namespace == Namespaces.Peer.CloudGroup {
    if let inputPeer = transaction.getPeer(peerId).flatMap(apiInputPeer) {
        sendPeerRead(inputPeer)
    }
}
'''
    result = integrate_mark_all_chats_ghost_reads(source)
    assert "if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let inputChannel" in result
    assert "if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId), let inputPeer" in result
    assert integrate_mark_all_chats_ghost_reads(result) == result


def test_read_state_gates_legacy_and_lean_sync_without_fake_success():
    from tools.apply_ios_overlay import integrate_ghost_read_state

    legacy = '''        if push {
            signal = signal
            |> then(pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate))
        }
'''
    guarded_legacy = integrate_ghost_read_state(legacy, core=False)
    assert "ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId)" in guarded_legacy
    assert "if enabled {" in guarded_legacy
    assert "if enabled || validate" not in guarded_legacy
    assert "confirmSynchronized(postbox: postbox, peerId: peerId)" in guarded_legacy
    assert "return pushPeerReadState" in guarded_legacy
    assert "markDialogUnread" in guarded_legacy
    assert "|> mapToSignalPromotingError { _ -> Signal<Never, PeerReadStateValidationError> in" in guarded_legacy
    assert "return confirmSynchronized(postbox: postbox, peerId: peerId)\n                        |> ignoreValues" in guarded_legacy
    assert "transaction.getPeerReadStates(peerId)" in guarded_legacy
    assert "fake" not in guarded_legacy.lower()

    core = '''        host.readStateInFlight(token).set(signal.start(next: { [weak host] answer in
            queue.async {
                host?.feedReadState(.answered(token: token, answer: answer))
            }
        }))
'''
    guarded_core = integrate_ghost_read_state(core, core=True)
    assert "if case let .push(mark) = request" in guarded_core
    assert "ayuGramReadReceiptsEnabled(accountPeerId: self.accountPeerId)" in guarded_core
    assert "if slot.threadId == nil, case .Push(_, true)? = transaction.getIncomingReadStateSynchronizationOperation(slot.peerId)" not in guarded_core
    assert ".threadPushed(maxId: Int32(clamping: mark))" in guarded_core
    assert "syncCoreLocalReadState(transaction: transaction, peerId: slot.peerId)" in guarded_core
    assert "messages.markDialogUnread" in guarded_core
    assert "gatedSignal = ayuGramWaitForReadReceipts" not in guarded_core
    assert "gatedSignal = signal" in guarded_core
    assert integrate_ghost_read_state(guarded_legacy, core=False) == guarded_legacy
    assert integrate_ghost_read_state(guarded_core, core=True) == guarded_core


def test_legacy_read_state_validation_never_authorizes_a_receipt_when_ghost_is_enabled():
    from tools.apply_ios_overlay import integrate_ghost_read_state

    prior_overlay = '''        if push {
            signal = signal
            |> then(postbox.transaction { _ -> Bool in
                return ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId)
            }
            |> castError(PeerReadStateValidationError.self)
            |> mapToSignal { enabled -> Signal<Never, PeerReadStateValidationError> in
                if enabled || validate {
                    return pushPeerReadState(network: network, postbox: postbox, stateManager: stateManager, peerId: peerId, willValidate: validate)
                }
                return confirmSynchronized(postbox: postbox, peerId: peerId)
                |> ignoreValues
            })
        }
'''
    result = integrate_ghost_read_state(prior_overlay, core=False)
    assert "if enabled {" in result
    assert "if enabled || validate" not in result
    assert integrate_ghost_read_state(result, core=False) == result

    checkout_source = _checkout_source("submodules/TelegramCore/Sources/State/SynchronizePeerReadState.swift")
    migrated_checkout = integrate_ghost_read_state(checkout_source, core=False)
    assert "if enabled || validate" not in migrated_checkout
    assert "guard !enabled, !validate" not in migrated_checkout
    assert "markDialogUnread (Ghost Mode)" in migrated_checkout
    assert integrate_ghost_read_state(migrated_checkout, core=False) == migrated_checkout


def test_lean_read_state_removes_queued_validation_bypass_from_prior_overlay():
    from tools.apply_ios_overlay import integrate_ghost_read_state

    source = _checkout_source("submodules/TelegramCore/Sources/State/Core/SyncCoreReadStateExecutors.swift")
    result = integrate_ghost_read_state(source, core=True)
    assert "if slot.threadId == nil, case .Push(_, true)?" not in result
    assert "guard !ayuGramReadReceiptsEnabled(accountPeerId: self.accountPeerId)" in result
    assert integrate_ghost_read_state(result, core=True) == result


def test_legacy_thread_reads_drop_pending_receipt_when_ghost_mode_is_enabled():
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
    assert "ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId)" in result
    assert "removePendingThreadRead(transaction: transaction, item: item)" in result
    assert "accountPeerId: self.accountPeerId" in result
    assert "stateManager?.accountPeerId" in result
    assert integrate_legacy_thread_read_gate(result) == result


def test_mark_read_after_send_is_success_gated_and_idempotent():
    path = __import__("pathlib").Path(__file__).resolve().parents[2] / "ios-client/submodules/TelegramCore/Sources/State/PendingMessageManager.swift"
    source = path.read_text(encoding="utf-8")
    result = integrate_mark_read_after_send(source)
    assert "ayuGramSendReadAfterMessageAttempt" in result
    assert "ForwardSourceInfoAttribute" in result
    assert "Namespaces.Peer.SecretChat" in result
    assert "guard namespace == Namespaces.Message.Cloud" in result
    assert "channels.readHistory" in result and "messages.readHistory" in result
    assert integrate_mark_read_after_send(result) == result


# Recovered integration coverage after the accidental loss of the expanded test file.
def _checkout_source(relative_path):
    return (__import__("pathlib").Path(__file__).resolve().parents[2] / "ios-client" / relative_path).read_text(encoding="utf-8")


def _pinned_checkout_source(relative_path):
    import subprocess
    from pathlib import Path
    checkout = Path(__file__).resolve().parents[2] / "ios-client"
    return subprocess.check_output(["git", "-C", str(checkout), "show", f"HEAD:{relative_path}"], text=True)


def test_local_premium_profile_story_source_is_idempotent():
    from tools.apply_ios_overlay import integrate_local_premium_profile_story_gates
    source = _checkout_source("submodules/TelegramUI/Components/PeerInfo/PeerInfoData/Sources/PeerInfoData.swift")
    result = integrate_local_premium_profile_story_gates(source)
    assert "ayuGramLocalPremiumSignal" in result and "localPremium" in result
    assert integrate_local_premium_profile_story_gates(result) == result


def test_local_premium_own_profile_badge_is_self_scoped():
    from tools.apply_ios_overlay import integrate_local_premium_own_profile_badge
    source = _checkout_source("submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoHeaderNode.swift")
    result = integrate_local_premium_own_profile_badge(source)
    assert "peer.id == self.context.account.peerId" in result
    assert integrate_local_premium_own_profile_badge(result) == result


def test_local_premium_chatlist_status_preserves_emoji_priority():
    from tools.apply_ios_overlay import integrate_local_premium_chatlist_status
    source = _checkout_source("submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2HeaderModel.swift")
    result = integrate_local_premium_chatlist_status(source)
    assert "if let emojiStatus = user.emojiStatus" in result
    assert "user.isPremium || localPremium" in result
    assert integrate_local_premium_chatlist_status(result) == result


def test_local_premium_enables_self_profile_video_avatar_and_is_idempotent():
    from tools.apply_ios_overlay import integrate_local_premium_chat_avatar_video
    path = "submodules/TelegramUI/Components/Chat/ChatAvatarNavigationNode/Sources/ChatAvatarNavigationNode.swift"
    source = _pinned_checkout_source(path)
    result = integrate_local_premium_chat_avatar_video(source)
    assert "peer.id == context.account.peerId" in result
    assert "context.isPremium || ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())" in result
    assert "if let peer = peer, (peer.isPremium ||" in result
    assert integrate_local_premium_chat_avatar_video(result) == result
    assert integrate_local_premium_chat_avatar_video(_checkout_source(path)) == _checkout_source(path)


def test_local_premium_enables_only_own_message_author_video_avatar():
    from tools.apply_ios_overlay import integrate_local_premium_message_author_avatar_video
    source = _pinned_checkout_source("submodules/TelegramUI/Components/Chat/ChatMessageItemImpl/Sources/ChatMessageDateHeader.swift")
    result = integrate_local_premium_message_author_avatar_video(source)
    assert "peer.id == context.account.peerId && ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())" in result
    assert "(peer.isPremium ||" in result
    assert integrate_local_premium_message_author_avatar_video(result) == result



def test_local_premium_applies_to_inline_emoji_search_gate():
    source = """                        let hasPremium = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
                        |> map { peer -> Bool in
                            guard case let .user(user) = peer else {
                                return false
                            }
                            return user.isPremium
                        }
                        |> distinctUntilChanged
"""
    result = integrate_local_premium_entity_keyboard(source)
    assert "ChatEntityKeyboardInputNode.hasPremium(context: context, chatPeerId: nil, premiumIfSavedMessages: false)" in result
    assert integrate_local_premium_entity_keyboard(result) == result

def test_local_premium_entity_keyboard_gate_is_account_scoped():
    from tools.apply_ios_overlay import integrate_local_premium_entity_keyboard
    source = _checkout_source("submodules/TelegramUI/Components/ChatEntityKeyboardInputNode/Sources/ChatEntityKeyboardInputNode.swift")
    result = integrate_local_premium_entity_keyboard(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert integrate_local_premium_entity_keyboard(result) == result



def test_local_premium_covers_all_entity_keyboard_preview_gates():
    source = _checkout_source("submodules/TelegramUI/Components/ChatEntityKeyboardInputNode/Sources/ChatEntityKeyboardInputNode.swift")
    result = integrate_local_premium_entity_keyboard(source)
    assert "ChatEntityKeyboardInputNode.hasPremium(context: context, chatPeerId: nil, premiumIfSavedMessages: false)" in result
    assert "let accountPeerId = context.account.peerId" not in result
    assert "if !file.isPremiumSticker || hasPremium {" in result
    assert "var hasPremium = false" not in result
    assert "return user.isPremium\n                        }" not in result
    assert integrate_local_premium_entity_keyboard(result) == result

def test_local_premium_inline_emoji_search_gate_is_account_scoped():
    from tools.apply_ios_overlay import integrate_local_premium_emoji_search
    source = _checkout_source("submodules/TelegramUI/Sources/ChatInterfaceStateContextQueries.swift")
    result = integrate_local_premium_emoji_search(source)
    assert "return user.isPremium || localPremium" in result
    assert integrate_local_premium_emoji_search(result) == result


def test_local_premium_app_icon_picker_and_action_are_gated_consistently():
    from tools.apply_ios_overlay import integrate_local_premium_app_icons
    source = _checkout_source("submodules/SettingsUI/Sources/Themes/ThemeSettingsController.swift")
    result = integrate_local_premium_app_icons(source)
    assert "premiumConfiguration.isPremiumDisabled && !localPremium" in result
    assert "peer?.isPremium ?? false) || AyuGramLocalFilterStore" in result
    assert integrate_local_premium_app_icons(result) == result


def test_local_premium_settings_search_folder_creation_limit_is_gated():
    from tools.apply_ios_overlay import integrate_local_premium_folder_create_search_limit
    source = _checkout_source("submodules/SettingsUI/Sources/Search/SettingsSearchableItems.swift")
    result = integrate_local_premium_folder_create_search_limit(source)
    assert "AyuGramLocalFilterStore" in result and "localPremium" in result
    assert integrate_local_premium_folder_create_search_limit(result) == result


def test_local_premium_folder_member_limit_in_menu_is_live():
    from tools.apply_ios_overlay import integrate_local_premium_folder_member_limit
    source = _checkout_source("submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenFolderMenus.swift")
    result = integrate_local_premium_folder_member_limit(source)
    assert "self.context.engine.peers.currentChatListFilters(),\n                                    ayuGramLocalPremiumSignal" in result
    assert ").startStandalone(next: { [weak self] result, presetList, localPremium in" in result
    assert "ayuGramLocalPremiumSignal" in result and "localPremium" in result
    assert integrate_local_premium_folder_member_limit(result) == result


def test_local_premium_chatlist_folder_limits_include_local_setting():
    from tools.apply_ios_overlay import integrate_local_premium_chat_list_folders
    source = _checkout_source("submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenFolders.swift")
    result = integrate_local_premium_chat_list_folders(source)
    assert "accountPeer?.isPremium ?? false" in result and "localPremium" in result
    assert result.count("ayuGramIsLocalPremium(accountPeerId: self.context.account.peerId.toInt64())") == 2
    assert integrate_local_premium_chat_list_folders(result) == result


def test_local_premium_chat_translation_switch_is_available():
    from tools.apply_ios_overlay import integrate_local_premium_chat_translation
    source = _checkout_source("submodules/SettingsUI/Sources/Language Selection/LocalizationListControllerNode.swift")
    result = integrate_local_premium_chat_translation(source)
    assert "AyuGramLocalFilterStore" in result and "localPremium" in result
    assert integrate_local_premium_chat_translation(result) == result


def test_local_premium_speech_to_text_runtime_gates_use_account_local_flag():
    models = '''import AccountContext
func speechToTextAllows(context: AccountContext) -> Bool {
    return SpeechToTextGate(appConfigValue: context.getAppConfigValue(SpeechToTextGate.appConfigKey)).allows(isPremium: context.isPremium)
}
'''
    transcription = '''import AccountContext
func isDevicePath(context: AccountContext) -> Bool {
    let first = ChatInputDictationModels.speechSettings.transcribesLocally(isPremium: context.isPremium)
    let second = ChatInputDictationModels.speechSettings.transcribesLocally(isPremium: context.isPremium)
    return first || second
}
'''
    models, transcription = integrate_local_premium_speech_to_text_runtime(models, transcription)
    assert models.count("ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())") == 1
    assert transcription.count("ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())") == 2
    assert integrate_local_premium_speech_to_text_runtime(models, transcription) == (models, transcription)


def test_local_premium_chat_and_story_upload_limits_are_both_covered():
    from tools.apply_ios_overlay import integrate_local_premium_file_uploads
    chat = _checkout_source("submodules/TelegramUI/Sources/ChatControllerOpenAttachmentMenu.swift")
    story = _checkout_source("submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemSetContainerViewSendMessage.swift")
    chat, story = integrate_local_premium_file_uploads(chat, story)
    assert "AyuGramLocalFilterStore" in chat and "AyuGramLocalFilterStore" in story
    for source in (chat, story):
        assert "premiumLimits.maxUploadFileParts" in source
        assert "limits.maxUploadFileParts) * 512 * 1024 && !isPremium" in source
        assert "accountPeer?.isPremium ?? false) || AyuGramLocalFilterStore" in source
    assert integrate_local_premium_file_uploads(chat, story) == (chat, story)


def test_local_premium_saved_gif_limit_uses_account_flag():
    from tools.apply_ios_overlay import integrate_local_premium_saved_gif_limit
    source = _checkout_source("submodules/TelegramCore/Sources/State/SynchronizeSavedGifsOperation.swift")
    build = _checkout_source("submodules/TelegramCore/BUILD")
    source, build = integrate_local_premium_saved_gif_limit(source, build)
    assert "transaction.getPeer(account.peerId)?.isPremium" in source and "localPremium" in source
    assert integrate_local_premium_saved_gif_limit(source, build) == (source, build)


def test_local_premium_saved_sticker_limit_uses_account_flag():
    from tools.apply_ios_overlay import integrate_local_premium_saved_sticker_limit
    source = _checkout_source("submodules/TelegramCore/Sources/TelegramEngine/Stickers/SavedStickers.swift")
    build = _checkout_source("submodules/TelegramCore/BUILD")
    source, build = integrate_local_premium_saved_sticker_limit(source, build)
    assert "transaction.getPeer(accountPeerId)?.isPremium" in source and "localPremium" in source
    assert integrate_local_premium_saved_sticker_limit(source, build) == (source, build)


def test_local_premium_settings_facts_cover_local_profile_rows():
    from tools.apply_ios_overlay import integrate_local_premium_settings_facts
    source = _checkout_source("submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsRowViews.swift")
    result = integrate_local_premium_settings_facts(source)
    assert "f.isPremium = user.isPremium || localPremium" in result
    assert integrate_local_premium_settings_facts(result) == result


def test_local_premium_settings_component_passes_flag_and_equality():
    from tools.apply_ios_overlay import integrate_local_premium_settings_screen_component
    source = _checkout_source("submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsScreenComponent.swift")
    result = integrate_local_premium_settings_screen_component(source)
    assert "lhs.localPremium == rhs.localPremium" in result
    assert integrate_local_premium_settings_screen_component(result) == result


def test_local_premium_settings_subscription_rebuilds_rows():
    from tools.apply_ios_overlay import integrate_local_premium_settings_subscription
    source = _checkout_source("submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsScreen.swift")
    result = integrate_local_premium_settings_subscription(source)
    assert "localPremiumSignal" in result and "presentationData, localPremium" in result
    assert integrate_local_premium_settings_subscription(result) == result


def test_local_premium_add_account_limit_counts_other_local_accounts():
    from tools.apply_ios_overlay import integrate_local_premium_add_account_limit
    source = _checkout_source("submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsActions.swift")
    result = integrate_local_premium_add_account_limit(source)
    assert "currentLocalPremium" in result and "account.account.peerId" in result
    assert integrate_local_premium_add_account_limit(result) == result


def test_local_premium_voice_message_privacy_gate_is_local():
    from tools.apply_ios_overlay import integrate_local_premium_voice_message_privacy
    source = _checkout_source("submodules/SettingsUI/Sources/Privacy and Security/PrivacyAndSecurityController.swift")
    result = integrate_local_premium_voice_message_privacy(source)
    assert "AyuGramLocalFilterStore" in result and "accountPeerId" in result
    assert integrate_local_premium_voice_message_privacy(result) == result


def test_local_premium_covers_all_selective_privacy_gates():
    from tools.apply_ios_overlay import integrate_local_premium_voice_message_privacy_editor
    source = _checkout_source("submodules/SettingsUI/Sources/Privacy and Security/SelectivePrivacySettingsController.swift")
    result = integrate_local_premium_voice_message_privacy_editor(source)
    assert "let isPremium = (peer?.isPremium ?? false) || localPremium" in result
    assert "if case .presence = kind, peer != nil {" in result
    assert "if case .presence = kind, let peer {" not in result
    assert "isVoiceMessagePrivacy" not in result
    assert "if !isPremium {" in result
    assert "if !peer.isPremium {" not in result
    assert integrate_local_premium_voice_message_privacy_editor(result) == result


def test_local_premium_incoming_paid_message_controls_are_account_local():
    from tools.apply_ios_overlay import integrate_local_premium_incoming_message_privacy
    source = _checkout_source("submodules/SettingsUI/Sources/Privacy and Security/IncomingMessagePrivacyScreen.swift")
    result = integrate_local_premium_incoming_message_privacy(source)
    assert "let ((accountPeer, appConfig), localPremium) = result" in result
    assert "context.isPremium || AyuGramLocalFilterStore" in result
    assert "if !(context.isPremium || AyuGramLocalFilterStore" in result
    assert "TelegramEngine.EngineData.Item.Configuration.App()" in result
    assert integrate_local_premium_incoming_message_privacy(result) == result


def test_manual_archive_action_respects_save_deleted_messages_setting():
    from tools.apply_ios_overlay import integrate_manual_message_archive_action
    source = _checkout_source("submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift")
    result = integrate_manual_message_archive_action(source)
    assert "import SettingsModel\n" in result
    assert "AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().saveDeletedMessages" in result
    assert "archiveMessageIds" in result
    assert 'let saveAndDeleteActionTitle = ayuGramMessageActionLocalizedString(' in result
    for language in ('"en":', '"ru":', '"be":', '"es":', '"pt":', '"uk":'):
        assert language in result
    assert '"Удалить и сохранить в архиве"' in result
    title_index = result.index("let saveAndDeleteActionTitle")
    save_action_start = result.rfind("if AyuGramLocalFilterStore", 0, title_index)
    save_action = result[save_action_start:].split("if !isReplyThreadHead", 1)[0]
    assert "AutoremoveTimeoutMessageAttribute" in save_action
    assert save_action.index("ayuGramArchiveMessageForUserAction(transaction:") < save_action.index("}.start(next:") < save_action.index("interfaceInteraction.deleteMessages(selectAll ? messages : [message], controller, f)")
    assert integrate_manual_message_archive_action(result) == result


def test_manual_archive_integration_adds_save_then_delete_action_to_clean_source():
    from tools.apply_ios_overlay import integrate_manual_message_archive_action
    source = '''import Foundation
import TelegramUIPreferences
        if !isReplyThreadHead, (!data.messageActions.options.intersection([.deleteLocally, .deleteGlobally]).isEmpty || clearCacheAsDelete) {
'''
    result = integrate_manual_message_archive_action(source)
    assert "Save in AyuGram history" in result
    assert "ayuGramMessageActionLocalizedString" in result
    save_action = result.split("let saveAndDeleteActionTitle", 1)[1]
    assert save_action.index("ayuGramArchiveMessageForUserAction(transaction:") < save_action.index("}.start(next:") < save_action.index("interfaceInteraction.deleteMessages(selectAll ? messages : [message], controller, f)")
    assert integrate_manual_message_archive_action(result) == result


def test_local_premium_updates_installed_sticker_quick_reaction():
    from tools.apply_ios_overlay import integrate_local_premium_installed_sticker_quick_reaction
    source = _checkout_source("submodules/SettingsUI/Sources/Stickers/InstalledStickerPacksController.swift")
    result = integrate_local_premium_installed_sticker_quick_reaction(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "map { peer, localPremium, preferencesView" in result
    assert "var hasPremium = localPremium" in result
    assert "hasPremium = user.isPremium || localPremium" in result
    assert integrate_local_premium_installed_sticker_quick_reaction(result) == result


def test_local_premium_unlocks_premium_custom_emoji_context_menu_locally():
    from tools.apply_ios_overlay import integrate_local_premium_custom_emoji_context_menu
    source = _checkout_source("submodules/TelegramUI/Sources/EmojisChatInputContextPanelNode.swift")
    result = integrate_local_premium_custom_emoji_context_menu(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())" in result
    assert "map { peer, localPremium -> Bool" in result
    assert "var hasPremium = localPremium" in result
    assert integrate_local_premium_custom_emoji_context_menu(result) == result


def test_local_premium_exposes_automatic_archive_setting():
    from tools.apply_ios_overlay import integrate_local_premium_archive_settings
    source = _checkout_source("submodules/SettingsUI/Sources/ArchiveSettingsController.swift")
    result = integrate_local_premium_archive_settings(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "accountPeer, localPremium -> (ItemListControllerState" in result
    assert "(accountPeer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_archive_settings(result) == result


def test_local_premium_transcription_progress_covers_audio_nodes():
    from tools.apply_ios_overlay import integrate_local_premium_transcription_progress
    paths = [
        "submodules/TelegramUI/Components/Chat/ChatMessageInteractiveInstantVideoNode/Sources/ChatMessageInteractiveInstantVideoNode.swift",
        "submodules/TelegramUI/Components/Chat/ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift",
    ]
    for path in paths:
        result = integrate_local_premium_transcription_progress(_checkout_source(path))
        assert "AyuGramLocalFilterStore" in result or "isPremium" in result
        assert integrate_local_premium_transcription_progress(result) == result


def test_local_premium_chat_state_updates_limit_signal():
    from tools.apply_ios_overlay import integrate_local_premium_chat_state
    source = _checkout_source("submodules/TelegramUI/Sources/ChatController.swift")
    result = integrate_local_premium_chat_state(source)
    assert "localPremium" in result and "peerView.peers" in result
    assert integrate_local_premium_chat_state(result) == result


def test_deleted_message_mark_uses_postbox_archive_and_transient_chat_notice():
    source = _checkout_source("submodules/TelegramUI/Sources/ChatController.swift")
    result = integrate_deleted_message_mark_toast(source)
    assert "stateManager.deletedMessages" in result
    assert "messageId.peerId == peerId" in result
    assert "case let .global(id)" in result
    assert '"\\(peerId):\\(Namespaces.Message.Cloud)_\\(id)"' in result
    assert 'ValueBoxKey("ayugram.deletedText.v1")' in result
    assert "settings.saveDeletedMessages" in result
    assert "settings.deletedMessageMark" in result
    assert "records.prefix(3).map" in result
    assert "let remaining = records.count - previews.count" in result
    assert 'previews.joined(separator: "\\n") + suffix' in result
    assert "UndoOverlayController" in result
    assert integrate_deleted_message_mark_toast(result) == result


def test_secret_chat_capture_matches_android_still_screenshot_behavior():
    manager = integrate_secret_chat_screenshot_capture(_checkout_source("submodules/ScreenCaptureDetection/Sources/ScreenCaptureDetection.swift"))
    assert "checkVideo: (() -> Bool)? = nil" in manager
    assert "checkVideo?() ?? check()" in manager
    assert integrate_secret_chat_screenshot_capture(manager) == manager

    chat = integrate_secret_chat_video_capture_suppression(_checkout_source("submodules/TelegramUI/Sources/ChatController.swift"))
    assert "addSecretChatMessageScreenshot(peerId: peerId)" in chat
    assert "checkVideo: {" in chat and "return true" in chat
    assert integrate_secret_chat_video_capture_suppression(chat) == chat

    for path in (
        "submodules/GalleryUI/Sources/GalleryController.swift",
        "submodules/GalleryUI/Sources/SecretMediaPreviewController.swift",
    ):
        source = integrate_still_screenshot_only(_checkout_source(path))
        assert "guard case .still = event else {" in source
        assert "addSecretChatMessageScreenshot" in source
        assert integrate_still_screenshot_only(source) == source

    ui_targets = (
        ("submodules/TelegramUI/Sources/ChatControllerNode.swift", "chat_node"),
        ("submodules/TelegramUI/Sources/ChatController.swift", "chat_controller"),
        ("submodules/TelegramUI/Sources/Chat/ChatControllerOpenMessageContextMenu.swift", "message_menu"),
        ("submodules/GalleryUI/Sources/ChatItemGalleryFooterContentNode.swift", "gallery_footer"),
        ("submodules/TelegramUI/Components/Chat/ChatMessageInteractiveMediaNode/Sources/ChatMessageInteractiveMediaNode.swift", "message_media"),
    )
    for path, kind in ui_targets:
        source = integrate_secret_chat_capture_ui(_checkout_source(path), kind)
        assert "Namespaces.Peer.SecretChat" in source
        if kind == "chat_node":
            assert "HistoryNodeContainer(isSecret: (chatPresentationInterfaceState.copyProtectionEnabled" in source
        if kind == "chat_controller":
            assert "let isSecret = strongSelf.presentationInterfaceState.copyProtectionEnabled && strongSelf.chatLocation.peerId?.namespace != Namespaces.Peer.SecretChat" in source
        if kind == "message_menu":
            assert "disableScreenshots: isSecret && self.chatLocation.peerId?.namespace != Namespaces.Peer.SecretChat" in source
        if kind == "message_media":
            assert "captureProtected: message.id.peerId.namespace != Namespaces.Peer.SecretChat &&" in source
        assert integrate_secret_chat_capture_ui(source, kind) == source


def test_local_premium_unlocks_client_premium_required_messaging_panel():
    from tools.apply_ios_overlay import integrate_local_premium_required_messaging_panel
    source = """import Foundation
import UIKit
import AccountContext

func inputPanel(context: AccountContext, chatPresentationInterfaceState: ChatPresentationInterfaceState) {
    if chatPresentationInterfaceState.isPremiumRequiredForMessaging {
        presentPremiumRequiredPanel()
    }
}
"""
    result = integrate_local_premium_required_messaging_panel(source)
    assert "import SettingsModel\n" in result
    assert "chatPresentationInterfaceState.isPremiumRequiredForMessaging && !(chatPresentationInterfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64()).load().localPremium)" in result
    assert integrate_local_premium_required_messaging_panel(result) == result


def test_local_premium_bypasses_empty_chat_gate_and_declares_settings_dependency():
    from tools.apply_ios_overlay import integrate_local_premium_empty_chat_gate

    source = """import Foundation
import AccountContext
if peerIsUser {
                } else if interfaceState.isPremiumRequiredForMessaging {
                    contentType = .premiumRequired
                }
"""
    build = 'deps = [\n        "//submodules/AccountContext",\n    ],\n'
    result, updated_build = integrate_local_premium_empty_chat_gate(source, build)
    assert "import SettingsModel\n" in result
    assert "interfaceState.isPremiumRequiredForMessaging && !(interfaceState.isPremium || AyuGramLocalFilterStore(accountPeerId: self.context.account.peerId.toInt64()).load().localPremium)" in result
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in updated_build
    assert '"//submodules/SettingsModel"' not in updated_build
    assert integrate_local_premium_empty_chat_gate(result, updated_build) == (result, updated_build)

    legacy_build = build.replace('"//submodules/AccountContext",\n', '"//submodules/AccountContext",\n        "//submodules/SettingsModel",\n')
    _, migrated_build = integrate_local_premium_empty_chat_gate(source, legacy_build)
    assert '"//submodules/TelegramUI/Components/Settings/SettingsModel"' in migrated_build
    assert '"//submodules/SettingsModel"' not in migrated_build


def test_local_premium_self_emoji_status_action_is_exposed():
    from tools.apply_ios_overlay import integrate_local_premium_self_emoji_status_action
    source = _checkout_source("submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsItems.swift")
    result = integrate_local_premium_self_emoji_status_action(source)
    assert "peer.id == context.account.peerId && (context.isPremium || localPremium)" in result
    assert integrate_local_premium_self_emoji_status_action(result) == result


def test_local_premium_story_high_quality_prefetch_in_v2_list_is_live():
    from tools.apply_ios_overlay import integrate_local_premium_chat_ui_gates
    source = _checkout_source("submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenStories.swift")
    result = integrate_local_premium_chat_ui_gates(source)
    assert "preferHighQualityStories" in result and "localPremium" in result
    assert integrate_local_premium_chat_ui_gates(result) == result


def test_local_premium_chat_list_story_quality_and_pin_limits_are_account_scoped():
    from tools.apply_ios_overlay import (
        integrate_local_premium_chat_list_node_state,
        integrate_local_premium_chat_list_presentation,
    )

    controller = integrate_local_premium_chat_list_presentation(
        _checkout_source("submodules/ChatListUI/Sources/ChatListController.swift")
    )
    node = integrate_local_premium_chat_list_node_state(
        _checkout_source("submodules/ChatListUI/Sources/Node/ChatListNode.swift")
    )
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in controller
    assert "peer?.isPremium ?? false) || localPremium" in controller
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in node
    assert "accountPeer?.isPremium ?? false) || localPremium" in node
    assert "ayuGramIsLocalPremium(accountPeerId: context.account.peerId.toInt64())" in node
    assert integrate_local_premium_chat_list_presentation(controller) == controller
    assert integrate_local_premium_chat_list_node_state(node) == node


def test_local_premium_chat_list_tab_and_download_menus_are_reactive():
    from tools.apply_ios_overlay import (
        integrate_local_premium_chat_list_tab_menu,
        integrate_local_premium_chat_search_download_menu,
    )

    controller = integrate_local_premium_chat_list_tab_menu(
        _checkout_source("submodules/ChatListUI/Sources/ChatListController.swift")
    )
    search = integrate_local_premium_chat_search_download_menu(
        _checkout_source("submodules/ChatListUI/Sources/ChatListSearchContainerNode.swift")
    )
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in controller
    assert "result, localPremium in" in controller
    assert "accountPeer?.isPremium ?? false) || localPremium" in controller
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in search
    assert "accountPeer, localPremium -> [ContextMenuItem]" in search
    assert "accountPeer?.isPremium ?? false) || localPremium" in search
    assert integrate_local_premium_chat_list_tab_menu(controller) == controller
    assert integrate_local_premium_chat_search_download_menu(search) == search


def test_local_premium_v2_story_posting_uses_reactive_folder_entitlement():
    from tools.apply_ios_overlay import integrate_local_premium_chat_ui_gates
    folders = _checkout_source("submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenFolders.swift")
    folders = integrate_local_premium_chat_ui_gates(folders)
    stories = _checkout_source("submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenStories.swift")

    assert "ayuGramLocalPremiumSignal(accountPeerId: accountPeerId.toInt64())" in folders
    assert "(accountPeer?.isPremium ?? false) || localPremium" in folders
    assert "self.isPremium = isPremium" in folders
    camera = stories.split("func openStoryCamera", 1)[1].split("func displayContinueLiveStream", 1)[0]
    assert "case .premium:" in camera
    assert "if !self.isPremium" in camera
    assert integrate_local_premium_chat_ui_gates(folders) == folders


def test_local_premium_account_context_includes_server_and_local_status():
    from tools.apply_ios_overlay import integrate_local_premium_context
    source = _checkout_source("submodules/TelegramUI/Sources/AccountContext.swift")
    result = integrate_local_premium_context(source)
    assert "peer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_context(result) == result


def test_local_premium_seeds_limits_for_new_account_contexts():
    from tools.apply_ios_overlay import integrate_local_premium_initial_account_limits
    source = _checkout_source("submodules/TelegramUI/Sources/SharedAccountContext.swift")
    result = integrate_local_premium_initial_account_limits(source)
    assert "account.peerId.toInt64()).load().localPremium" in result
    assert "if user.isPremium || AyuGramLocalFilterStore(accountPeerId: primary.account.peerId.toInt64()).load().localPremium" in result
    assert integrate_local_premium_initial_account_limits(result) == result


def test_local_premium_chat_translation_runtime_uses_live_account_signal():
    from tools.apply_ios_overlay import integrate_local_premium_chat_translation_runtime
    source = _checkout_source("submodules/TelegramUI/Sources/ChatControllerContentData.swift")
    result = integrate_local_premium_chat_translation_runtime(source)
    assert "ayuGramLocalPremiumSignal(accountPeerId: context.account.peerId.toInt64())" in result
    assert "(peer?.isPremium ?? false) || localPremium" in result
    assert integrate_local_premium_chat_translation_runtime(result) == result


def test_local_premium_unlocks_recurring_scheduled_messages():
    from tools.apply_ios_overlay import integrate_local_premium_schedule_repeat

    source = _checkout_source("submodules/TelegramUI/Components/ChatScheduleTimeController/Sources/ChatScheduleTimeScreen.swift")
    result = integrate_local_premium_schedule_repeat(source)
    assert "AyuGramLocalFilterStore(accountPeerId: accountPeerId).load().localPremium" in result
    assert "NotificationCenter.default.addObserver(forName: .ayuGramLocalFilterConfigurationDidChange" in result
    assert "isLocked: !(component.context.isPremium || self.ayuGramLocalPremium)" in result
    assert "if component.context.isPremium || self.ayuGramLocalPremium" in result
    assert integrate_local_premium_schedule_repeat(result) == result

def test_delete_confirmation_archive_checkbox_is_opt_in_and_runs_before_delete():
    from tools.apply_ios_overlay import integrate_delete_confirmation_archive_checkbox
    source = _checkout_source("submodules/TelegramUI/Sources/ChatControllerAdminBanUsers.swift")
    result = integrate_delete_confirmation_archive_checkbox(source)
    assert "import SettingsModel\n" in result
    assert "ayuGramArchiveCandidateIds == messageIds" in result
    assert "Namespaces.Peer.SecretChat" in result
    assert "Namespaces.Message.SecretIncoming" in result
    assert "Namespaces.Message.Local" in result
    assert "!message.isCopyProtected()" not in result
    assert "AutoremoveTimeoutMessageAttribute" not in result
    assert "AutoclearTimeoutMessageAttribute" not in result
    assert "EphemeralReplacementMessageAttribute" in result
    assert 'id: "ayuGramArchiveMessages"' in result
    assert "initialValue: false" in result
    assert "deleteWithOptionalAyuGramArchive(true, ayuGramArchiveCheckState.value)" in result
    assert "deleteWithOptionalAyuGramArchive(unsendPersonalMessagesState.value, ayuGramArchiveCheckState.value)" in result
    assert result.index("ayuGramArchiveMessageForUserAction(transaction:") < result.index("}.start(next: { _ in finishDelete() })")
    assert integrate_delete_confirmation_archive_checkbox(result) == result

def test_local_premium_story_context_menu_scopes_compile_variables_per_method():
    from tools.apply_ios_overlay import integrate_local_premium_story_context_menu
    source = _checkout_source("submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemSetContainerComponent.swift")
    result = integrate_local_premium_story_context_menu(source)
    my_start = result.index("private func performMyMoreAction")
    other_start = result.index("private func performOtherMoreAction", my_start)
    my_menu = result[my_start:other_start]
    other_menu = result[other_start:]
    assert my_menu.count("let isAccountPremium = component.context.isPremium || AyuGramLocalFilterStore") == 1
    assert "if case .user = component.slice.effectivePeer, !isLiveStream" in my_menu
    assert "if case let .user(accountUser) = component.slice.effectivePeer, !isLiveStream" not in my_menu
    assert "let isAccountPremium = accountUser.isPremium || AyuGramLocalFilterStore" in other_menu
    assert integrate_local_premium_story_context_menu(result) == result

def test_ghost_typing_gate_covers_cloud_and_secret_rpc_paths():
    from tools.apply_ios_overlay import (
        integrate_ghost_typing,
        integrate_ghost_typing_stop_draft,
        integrate_ghost_typing_stop_draft_call,
    )
    source = _checkout_source("submodules/TelegramCore/Sources/State/ManagedLocalInputActivities.swift")
    result = integrate_ghost_typing(source)
    request_start = result.index("private func requestActivity(")
    request = result[request_start:]
    gate = request.index("guard ayuGramShouldSendTyping(accountPeerId: accountPeerId) else {")
    cloud_rpc = request.index("Api.functions.messages.setTyping(")
    encrypted_rpc = request.index("Api.functions.messages.setEncryptedTyping(")
    assert gate < cloud_rpc and gate < encrypted_rpc
    assert request.count("Api.functions.messages.setTyping(") == 1
    assert request.count("Api.functions.messages.setEncryptedTyping(") == 1
    stop_draft = _checkout_source("submodules/TelegramCore/Sources/State/TypingDraftStop.swift")
    stop_draft = integrate_ghost_typing_stop_draft(stop_draft)
    stop_method = stop_draft[stop_draft.index("func _internal_stopIncomingTypingDraft"):]
    local_stop = stop_method.index("applyTypingDraftStop(transaction:")
    gate = stop_method.index("guard ayuGramShouldSendTyping(accountPeerId: accountPeerId) else {")
    stop_rpc = stop_method.index("Api.functions.messages.setTyping(")
    assert local_stop < gate < stop_rpc
    assert ".sendMessageStopDraftAction" in stop_method
    assert "accountPeerId: PeerId, peerId: PeerId" in stop_method
    assert integrate_ghost_typing_stop_draft(stop_draft) == stop_draft
    engine = _checkout_source("submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift")
    engine = integrate_ghost_typing_stop_draft_call(engine)
    assert "accountPeerId: self.account.peerId, peerId: peerId" in engine
    assert integrate_ghost_typing_stop_draft_call(engine) == engine

def test_online_presence_gate_covers_the_account_status_rpc():
    from tools.apply_ios_overlay import integrate_online_presence
    source = _checkout_source("submodules/TelegramCore/Sources/State/ManagedAccountPresence.swift")
    result = integrate_online_presence(source)
    method = result[result.index("private func updatePresence(_ isOnline: Bool)") :]
    gate = method.index("let shouldBeOnline = isOnline && ayuGramShouldSendOnlineStatus(accountPeerId: self.accountPeerId)")
    online_rpc = method.index("Api.functions.account.updateStatus(offline: .boolFalse)")
    offline_rpc = method.index("Api.functions.account.updateStatus(offline: .boolTrue)")
    assert gate < online_rpc < offline_rpc
    assert method.count("Api.functions.account.updateStatus(") == 2
    assert "AyuGramLocalFilterConfigurationDidChange" in result
    assert "self.updatePresence(self.currentShouldKeepOnlinePresence)" in result


def test_ghost_read_receipt_overlay_covers_all_registered_consumer_paths():
    from tools.apply_ios_overlay import (
        READ_CONSUMERS,
        integrate_account_view_ghost_content_receipts,
        integrate_ghost_content_receipt_consumers,
        integrate_ghost_reaction_poll_receipts,
        integrate_legacy_thread_read_gate,
        integrate_mark_all_chats_ghost_reads,
        integrate_mark_read_after_send,
        integrate_read_consumer,
        integrate_ghost_read_state,
        integrate_ttl_secret_read_gate,
    )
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
    for path, account_expression in READ_CONSUMERS:
        source = _checkout_source(str(path))
        if path == READ_CONSUMERS[2][0]:
            result = integrate_mark_all_chats_ghost_reads(source)
            assert result.count("if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId)") >= 2
        else:
            result = integrate_read_consumer(source, account_expression, read_calls[path])
            result = integrate_ghost_content_receipt_consumers(result, account_expression)
            if path == READ_CONSUMERS[0][0]:
                result = integrate_ghost_reaction_poll_receipts(result)
                assert "if ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId)" in result
            assert "ayuGramReadReceiptRequest(accountPeerId:" in result

    account_view = _checkout_source("submodules/TelegramCore/Sources/State/AccountViewTracker.swift")
    guarded_account_view = integrate_account_view_ghost_content_receipts(account_view)
    guard_index = guarded_account_view.index("if !ayuGramReadReceiptsEnabled(accountPeerId: account.peerId)")
    assert guard_index < guarded_account_view.index("Api.functions.messages.readMessageContents")
    assert guard_index < guarded_account_view.index("Api.functions.channels.readMessageContents")

    legacy = integrate_ghost_read_state(_checkout_source("submodules/TelegramCore/Sources/State/SynchronizePeerReadState.swift"), core=False)
    core = integrate_ghost_read_state(_checkout_source("submodules/TelegramCore/Sources/State/Core/SyncCoreReadStateExecutors.swift"), core=True)
    assert "ayuGramReadReceiptsEnabled(accountPeerId: stateManager.accountPeerId)" in legacy
    assert "markDialogUnread (Ghost Mode)" in legacy
    assert "ayuGramReadReceiptsEnabled(accountPeerId: self.accountPeerId)" in core
    assert "syncCoreLocalReadState(transaction: transaction, peerId: slot.peerId)" in core

    thread_reads = integrate_legacy_thread_read_gate(_checkout_source("submodules/TelegramCore/Sources/State/PendingThreadReads.swift"))
    assert "pushThreadReadEnabled" in thread_reads
    assert "ayuGramReadReceiptsEnabled(accountPeerId: accountPeerId)" in thread_reads

    pending = integrate_mark_read_after_send(_checkout_source("submodules/TelegramCore/Sources/State/PendingMessageManager.swift"))
    assert "(settings.sendReadPackets ?? true) == false && (settings.markReadAfterSend ?? true)" in pending

    consumed = integrate_ttl_secret_read_gate(_checkout_source("submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkMessageContentAsConsumedInteractively.swift"))
    assert "ayuGramConsumeOneShotReadReceipt(accountPeerId: accountPeerId, messageId: messageId)" in consumed
    assert "if allowSecretReadReceipt, let globallyUniqueId" in consumed
