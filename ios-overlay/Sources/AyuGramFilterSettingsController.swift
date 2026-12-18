import Foundation
import UIKit
import Display
import SwiftSignalKit
import TelegramCore
import Postbox
import TelegramPresentationData
import ItemListUI
import AccountContext
import SettingsModel

private let ayuGramTelegramSourceSHA = "AYUGRAM_TELEGRAM_SHA_PLACEHOLDER"
private let ayuGramAndroidSourceSHA = "AYUGRAM_ANDROID_SHA_PLACEHOLDER"

func ayuGramFilterString(_ english: String, _ russian: String) -> String {
    return Locale.preferredLanguages.first?.hasPrefix("ru") == true ? russian : english
}

private struct AyuGramFilterSettingsState: Equatable {
    var configuration: AyuGramLocalFilterConfiguration
}

private struct AyuGramDisplayedDeletedMessage: Codable {
    let messageId: String
    let peerTitle: String
    let timestamp: Int32
    let savedAt: Int64
    let text: String
    let entities: [MessageTextEntity]?
    let reactions: [MessageReaction]?
}

public final class AyuGramArchivedMessageTextController: UIViewController {
    private let archivedText: NSAttributedString

    public init(title: String, text: String, entities: [MessageTextEntity]) {
        let value = NSMutableAttributedString(string: text, attributes: [
            .font: UIFont.preferredFont(forTextStyle: .body),
            .foregroundColor: UIColor.label
        ])
        let source = text as NSString
        for entity in entities {
            let lower = min(max(entity.range.lowerBound, 0), source.length)
            let upper = min(max(entity.range.upperBound, lower), source.length)
            guard upper > lower else { continue }
            let range = NSRange(location: lower, length: upper - lower)
            switch entity.type {
            case .Code, .Pre:
                let font = (value.attribute(.font, at: lower, effectiveRange: nil) as? UIFont) ?? UIFont.preferredFont(forTextStyle: .body)
                value.addAttribute(.font, value: UIFont.monospacedSystemFont(ofSize: font.pointSize, weight: .regular), range: range)
            case .Bold, .Italic:
                let font = (value.attribute(.font, at: lower, effectiveRange: nil) as? UIFont) ?? UIFont.preferredFont(forTextStyle: .body)
                var traits = font.fontDescriptor.symbolicTraits
                if entity.type == .Bold { traits.insert(.traitBold) }
                if entity.type == .Italic { traits.insert(.traitItalic) }
                if let descriptor = font.fontDescriptor.withSymbolicTraits(traits) {
                    value.addAttribute(.font, value: UIFont(descriptor: descriptor, size: font.pointSize), range: range)
                }
            case .Underline:
                value.addAttribute(.underlineStyle, value: NSUnderlineStyle.single.rawValue, range: range)
            case .Strikethrough:
                value.addAttribute(.strikethroughStyle, value: NSUnderlineStyle.single.rawValue, range: range)
            case let .BlockQuote(isCollapsed):
                let paragraph = NSMutableParagraphStyle()
                paragraph.firstLineHeadIndent = 12
                paragraph.headIndent = 12
                paragraph.paragraphSpacing = isCollapsed ? 2 : 8
                value.addAttribute(.paragraphStyle, value: paragraph, range: range)
                value.addAttribute(.foregroundColor, value: UIColor.secondaryLabel, range: range)
            case let .TextUrl(url):
                if let parsed = URL(string: url), ["https", "http"].contains(parsed.scheme?.lowercased() ?? "") {
                    value.addAttribute(.link, value: parsed, range: range)
                }
            case .Spoiler:
                value.addAttribute(.foregroundColor, value: UIColor.secondaryLabel, range: range)
                value.addAttribute(.backgroundColor, value: UIColor.secondaryLabel.withAlphaComponent(0.18), range: range)
            default:
                break
            }
        }
        self.archivedText = value
        super.init(nibName: nil, bundle: nil)
        self.title = title
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    public override func viewDidLoad() {
        super.viewDidLoad()
        self.view.backgroundColor = .systemBackground
        self.navigationItem.largeTitleDisplayMode = .never
        self.navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(self.dismissViewer))
        let textView = UITextView()
        textView.translatesAutoresizingMaskIntoConstraints = false
        textView.isEditable = false
        textView.isSelectable = true
        textView.dataDetectorTypes = []
        textView.adjustsFontForContentSizeCategory = true
        textView.backgroundColor = .clear
        textView.attributedText = self.archivedText
        self.view.addSubview(textView)
        NSLayoutConstraint.activate([
            textView.leadingAnchor.constraint(equalTo: self.view.leadingAnchor),
            textView.trailingAnchor.constraint(equalTo: self.view.trailingAnchor),
            textView.topAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.topAnchor),
            textView.bottomAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.bottomAnchor)
        ])
    }

    @objc private func dismissViewer() {
        self.dismiss(animated: true)
    }
}

private final class AyuGramFilterSettingsArguments {
    let update: ((inout AyuGramLocalFilterConfiguration) -> Void) -> Void
    let editPattern: (Int?) -> Void
    let editEditedMessageLabel: () -> Void
    let editDeletedMessageMark: () -> Void
    let clearFilters: () -> Void
    let showAbout: () -> Void
    let showDeletedHistory: () -> Void

    init(update: @escaping ((inout AyuGramLocalFilterConfiguration) -> Void) -> Void, editPattern: @escaping (Int?) -> Void, editEditedMessageLabel: @escaping () -> Void, editDeletedMessageMark: @escaping () -> Void, clearFilters: @escaping () -> Void, showAbout: @escaping () -> Void, showDeletedHistory: @escaping () -> Void) {
        self.update = update
        self.editPattern = editPattern
        self.editEditedMessageLabel = editEditedMessageLabel
        self.editDeletedMessageMark = editDeletedMessageMark
        self.clearFilters = clearFilters
        self.showAbout = showAbout
        self.showDeletedHistory = showDeletedHistory
    }
}

private enum AyuGramFilterSettingsEntry: ItemListNodeEntry {
    case enabled(Bool)
    case chats(Bool)
    case caseInsensitive(Bool)
    case automaticallyScheduleMessages(Bool)
    case sendOnlinePackets(Bool)
    case sendReadPackets(Bool)
    case sendUploadProgress(Bool)
    case sendOfflinePacketAfterOnline(Bool)
    case ghostMode(Bool)
    case showGhostToggleInDrawer(Bool)
    case markReadAfterSend(Bool)
    case hideSponsoredMessages(Bool)
    case saveMessagesHistory(Bool)
    case saveForBots(Bool)
    case saveDeletedMessages(Bool)
    case deletedHistory
    case saveFormatting(Bool)
    case saveReactions(Bool)
    case localPremium(Bool)
    case editedMessageLabel(String)
    case deletedMessageMark(String)
    case pattern(Int, String)
    case add
    case clear
    case explanation(String)
    case localPremiumExplanation
    case about

    var section: ItemListSectionId { 0 }

    var stableId: Int {
        switch self {
        case .enabled: return 0
        case .chats: return 1
        case .caseInsensitive: return 2
        case .automaticallyScheduleMessages: return 4
        case .sendOnlinePackets: return 5
        case .sendReadPackets: return 6
        case .sendUploadProgress: return 7
        case .sendOfflinePacketAfterOnline: return 8
        case .ghostMode: return 9
        case .showGhostToggleInDrawer: return 21
        case .markReadAfterSend: return 10
        case .hideSponsoredMessages: return 11
        case .saveMessagesHistory: return 12
        case .saveForBots: return 13
        case .saveDeletedMessages: return 14
        case .deletedHistory: return 15
        case .saveFormatting: return 16
        case .editedMessageLabel: return 3
        case .deletedMessageMark: return 18
        case .saveReactions: return 19
        case .localPremium: return 20
        case let .pattern(index, _): return 100 + index
        case .add: return 1000
        case .clear: return 1001
        case .explanation: return 1002
        case .localPremiumExplanation: return 1004
        case .about: return 1003
        }
    }

    static func == (lhs: AyuGramFilterSettingsEntry, rhs: AyuGramFilterSettingsEntry) -> Bool {
        switch (lhs, rhs) {
        case let (.enabled(a), .enabled(b)), let (.chats(a), .chats(b)), let (.caseInsensitive(a), .caseInsensitive(b)), let (.automaticallyScheduleMessages(a), .automaticallyScheduleMessages(b)), let (.sendOnlinePackets(a), .sendOnlinePackets(b)), let (.sendReadPackets(a), .sendReadPackets(b)), let (.sendUploadProgress(a), .sendUploadProgress(b)), let (.sendOfflinePacketAfterOnline(a), .sendOfflinePacketAfterOnline(b)), let (.ghostMode(a), .ghostMode(b)), let (.showGhostToggleInDrawer(a), .showGhostToggleInDrawer(b)), let (.markReadAfterSend(a), .markReadAfterSend(b)), let (.hideSponsoredMessages(a), .hideSponsoredMessages(b)), let (.saveMessagesHistory(a), .saveMessagesHistory(b)), let (.saveForBots(a), .saveForBots(b)), let (.saveDeletedMessages(a), .saveDeletedMessages(b)), let (.saveFormatting(a), .saveFormatting(b)), let (.saveReactions(a), .saveReactions(b)), let (.localPremium(a), .localPremium(b)):
            return a == b
        case let (.editedMessageLabel(a), .editedMessageLabel(b)):
            return a == b
        case let (.deletedMessageMark(a), .deletedMessageMark(b)):
            return a == b
        case let (.pattern(ai, ap), .pattern(bi, bp)):
            return ai == bi && ap == bp
        case (.add, .add): return true
        case (.clear, .clear): return true
        case let (.explanation(a), .explanation(b)): return a == b
        case (.about, .about): return true
        case (.localPremiumExplanation, .localPremiumExplanation): return true
        case (.deletedHistory, .deletedHistory): return true
        default: return false
        }
    }

    static func < (lhs: AyuGramFilterSettingsEntry, rhs: AyuGramFilterSettingsEntry) -> Bool {
        lhs.stableId < rhs.stableId
    }

    func item(presentationData: ItemListPresentationData, arguments: Any) -> ListViewItem {
        let arguments = arguments as! AyuGramFilterSettingsArguments
        switch self {
        case let .enabled(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Enable message filters", "Включить фильтры сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.isEnabled = value }
            })
        case let .chats(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Filter messages in chats", "Фильтровать сообщения в чатах"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.filterChatMessages = value }
            })
        case let .caseInsensitive(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Case-insensitive matching", "Без учёта регистра"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.caseInsensitive = value }
            })
        case let .automaticallyScheduleMessages(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Automatically schedule messages", "Автоматически откладывать отправку сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update {
                    $0.automaticallyScheduleMessages = value
                    if value {
                        $0.markReadAfterSend = false
                    }
                }
            })
        case let .sendOnlinePackets(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Show online status", "Показывать статус «в сети»"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendOnlinePackets = value }
            })
        case let .sendReadPackets(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Send read receipts", "Отправлять статусы прочтения"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendReadPackets = value }
            })
        case let .sendUploadProgress(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Send typing status", "Отправлять статус набора текста"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendUploadProgress = value }
            })
        case let .sendOfflinePacketAfterOnline(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Offline-after-online Ghost Mode flag", "Флаг Ghost Mode «не в сети после подключения»"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendOfflinePacketAfterOnline = value }
            })
        case let .ghostMode(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Ghost Mode", "Режим Ghost Mode"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.setGhostMode(value) }
            })
        case let .showGhostToggleInDrawer(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Show Ghost Mode quick action (long-press Edit)", "Быстрый Ghost Mode при удержании «Изменить»"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.showGhostToggleInDrawer = value }
            })
        case let .markReadAfterSend(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Mark conversation as read after sending", "Отмечать переписку прочитанной после отправки"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update {
                    $0.markReadAfterSend = value
                    if value {
                        $0.automaticallyScheduleMessages = false
                    }
                }
            })
        case let .hideSponsoredMessages(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Hide sponsored messages in chats", "Скрывать рекламные сообщения в чатах"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.hideSponsoredMessages = value }
            })
        case let .saveMessagesHistory(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save message text revisions", "Сохранять историю текста сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveMessagesHistory = value }
            })
        case let .saveForBots(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save bot message revisions", "Сохранять историю сообщений ботов"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveForBots = value }
            })
        case let .saveDeletedMessages(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save deleted message text", "Сохранять текст удалённых сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveDeletedMessages = value }
            })
        case .deletedHistory:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Saved deleted messages", "Архив удалённых сообщений"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.showDeletedHistory()
            })
        case let .saveFormatting(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Preserve text formatting in history", "Сохранять форматирование в истории"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveFormatting = value }
            })
        case let .saveReactions(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Save deleted-message reactions", "Сохранять реакции удалённых сообщений"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.saveReactions = value }
            })
        case let .localPremium(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Local Premium limits", "Локальные лимиты Premium"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.localPremium = value }
            })
        case let .pattern(index, pattern):
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Filter \(index + 1)", "Фильтр \(index + 1)"), label: pattern, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.editPattern(index)
            })
        case let .editedMessageLabel(value):
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Edited message label", "Метка изменённого сообщения"), label: value.isEmpty ? ayuGramFilterString("Telegram default", "По умолчанию Telegram") : value, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.editEditedMessageLabel()
            })
        case let .deletedMessageMark(value):
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Deleted message mark", "Метка удалённого сообщения"), label: value, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.editDeletedMessageMark()
            })
        case .add:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Add regular expression", "Добавить регулярное выражение"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .none, action: {
                arguments.editPattern(nil)
            })
        case .clear:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Clear all message filters", "Сбросить все фильтры сообщений"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .none, action: {
                arguments.clearFilters()
            })
        case let .explanation(text):
            return ItemListTextItem(presentationData: presentationData, text: .plain(text), sectionId: self.section)
        case .localPremiumExplanation:
            return ItemListTextItem(presentationData: presentationData, text: .plain(ayuGramFilterString("Local Premium changes interface limits on this device only. It does not grant Telegram Premium, billing benefits, or server authorization. Telegram may reject premium-only operations.", "Локальный Premium меняет только ограничения интерфейса на этом устройстве. Он не предоставляет Telegram Premium, платные преимущества или разрешение сервера. Telegram может отклонить операции, доступные только Premium.")), sectionId: self.section)
        case .about:
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("About AyuGram", "О AyuGram"), label: "", sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.showAbout()
            })
        }
    }
}

private func ayuGramFilterSettingsEntries(_ configuration: AyuGramLocalFilterConfiguration) -> [AyuGramFilterSettingsEntry] {
    var entries: [AyuGramFilterSettingsEntry] = [
        .enabled(configuration.isEnabled),
        .chats(configuration.filterChatMessages),
        .caseInsensitive(configuration.caseInsensitive)
    ]
    entries.append(.editedMessageLabel(configuration.editedMessageLabel ?? ""))
    entries.append(.deletedMessageMark(configuration.deletedMessageMark))
    entries.append(.automaticallyScheduleMessages(configuration.automaticallyScheduleMessages))
    entries.append(.sendOnlinePackets(configuration.sendOnlinePackets))
    entries.append(.sendReadPackets(configuration.sendReadPackets))
    entries.append(.sendUploadProgress(configuration.sendUploadProgress))
    entries.append(.sendOfflinePacketAfterOnline(configuration.sendOfflinePacketAfterOnline))
    entries.append(.ghostMode(configuration.isGhostModeActive))
    entries.append(.showGhostToggleInDrawer(configuration.showGhostToggleInDrawer))
    entries.append(.markReadAfterSend(configuration.markReadAfterSend))
    entries.append(.hideSponsoredMessages(configuration.hideSponsoredMessages))
    entries.append(.saveMessagesHistory(configuration.saveMessagesHistory))
    entries.append(.saveForBots(configuration.saveForBots))
    entries.append(.saveDeletedMessages(configuration.saveDeletedMessages))
    entries.append(.deletedHistory)
    entries.append(.saveFormatting(configuration.saveFormatting))
    entries.append(.saveReactions(configuration.saveReactions))
    entries.append(.localPremium(configuration.localPremium))
    for (index, pattern) in configuration.patterns.enumerated() {
        entries.append(.pattern(index, pattern))
    }
    if configuration.patterns.count < 32 {
        entries.append(.add)
    }
    if !configuration.patterns.isEmpty || configuration.isEnabled || configuration.filterChatMessages {
        entries.append(.clear)
    }
    entries.append(.explanation(ayuGramFilterString("These account-local settings control filtered messages, scheduled sending, online visibility, read receipts, typing indicators, sponsored-message visibility, and text revision history. History is local, limited to 20 text revisions per message and 30 days, and excludes Secret Chats, protected messages, and messages with TTL or ephemeral attributes. Hiding sponsored messages affects display on this device only. Paused read-state operations remain pending locally and resume when re-enabled. Automatic scheduling sends ordinary messages through Telegram's scheduled queue after 11 seconds.", "Эти настройки аккаунта управляют фильтрами, отложенной отправкой, статусом в сети, отметками прочтения, индикатором набора текста, рекламой и историей текста сообщений. История хранится локально, ограничена 20 версиями на сообщение и 30 днями; Secret Chats, защищённые сообщения, TTL и ephemeral-сообщения исключены. Скрытие рекламы действует только на этом устройстве. Отложенные операции read-state хранятся локально и продолжаются после повторного включения. Обычные сообщения можно отправлять через очередь запланированных сообщений Telegram через 11 секунд.")))
    entries.append(.localPremiumExplanation)
    entries.append(.about)
    return entries
}

public func ayuGramFilterSettingsController(context: AccountContext) -> ViewController {
    let store = AyuGramLocalFilterStore(accountPeerId: context.account.peerId.toInt64())
    let initialState = AyuGramFilterSettingsState(configuration: store.load())
    let statePromise = ValuePromise(initialState, ignoreRepeated: true)
    let stateValue = Atomic(value: initialState)
    let updateState: ((AyuGramFilterSettingsState) -> AyuGramFilterSettingsState) -> Void = { f in
        statePromise.set(stateValue.modify(f))
    }

    var editPatternImpl: ((Int?) -> Void)?
    var editEditedMessageLabelImpl: (() -> Void)?
    var editDeletedMessageMarkImpl: (() -> Void)?
    var clearFiltersImpl: (() -> Void)?
    var showAboutImpl: (() -> Void)?
    var showDeletedHistoryImpl: (() -> Void)?
    let arguments = AyuGramFilterSettingsArguments(update: { update in
        updateState { state in
            var state = state
            update(&state.configuration)
            _ = store.save(state.configuration)
            return state
        }
    }, editPattern: { index in
        editPatternImpl?(index)
    }, editEditedMessageLabel: {
        editEditedMessageLabelImpl?()
    }, editDeletedMessageMark: {
        editDeletedMessageMarkImpl?()
    }, clearFilters: {
        clearFiltersImpl?()
    }, showAbout: {
        showAboutImpl?()
    }, showDeletedHistory: {
        showDeletedHistoryImpl?()
    })

    let signal = combineLatest(context.sharedContext.presentationData, statePromise.get())
    |> deliverOnMainQueue
    |> map { presentationData, state -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let controllerState = ItemListControllerState(presentationData: ItemListPresentationData(presentationData), title: .text("AyuGram"), leftNavigationButton: nil, rightNavigationButton: nil, backNavigationButton: ItemListBackButton(title: presentationData.strings.Common_Back), animateChanges: false)
        let listState = ItemListNodeState(presentationData: ItemListPresentationData(presentationData), entries: ayuGramFilterSettingsEntries(state.configuration), style: .blocks, animateChanges: true)
        return (controllerState, (listState, arguments))
    }
    let controller = ItemListController(context: context, state: signal)
    clearFiltersImpl = { [weak controller] in
        guard let controller else { return }
        let confirmation = UIAlertController(title: ayuGramFilterString("Clear message filters?", "Сбросить фильтры сообщений?"), message: ayuGramFilterString("All regular-expression filters will be removed. Your edited-message label will be kept.", "Все регулярные выражения будут удалены. Метка изменённого сообщения сохранится."), preferredStyle: .alert)
        confirmation.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        confirmation.addAction(UIAlertAction(title: ayuGramFilterString("Clear", "Сбросить"), style: .destructive, handler: { _ in
            var updated = stateValue.with { $0.configuration }
            updated.clearMessageFilters()
            _ = store.save(updated)
            updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
        }))
        controller.present(confirmation, animated: true)
    }
    showAboutImpl = { [weak controller] in
        guard let controller else { return }
        let info = Bundle.main.infoDictionary ?? [:]
        let version = info["CFBundleShortVersionString"] as? String ?? "Unknown"
        let build = info["CFBundleVersion"] as? String ?? "Unknown"
        let message = ayuGramFilterString(
            "Version \(version) (\(build))\n\nTelegram-iOS source\n\(ayuGramTelegramSourceSHA)\n\nAyuGram for Android reference\n\(ayuGramAndroidSourceSHA)\n\nBased on Telegram-iOS, licensed under GPL-2.0-or-later.",
            "Версия \(version) (\(build))\n\nИсходный код Telegram-iOS\n\(ayuGramTelegramSourceSHA)\n\nИсходный код AyuGram для Android\n\(ayuGramAndroidSourceSHA)\n\nОсновано на Telegram-iOS, лицензия GPL-2.0-or-later."
        )
        let alert = UIAlertController(title: "AyuGram", message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Telegram source", "Исходный код Telegram"), style: .default, handler: { _ in
            if let url = URL(string: "https://github.com/TelegramMessenger/Telegram-iOS/commit/\(ayuGramTelegramSourceSHA)") {
                UIApplication.shared.open(url)
            }
        }))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("AyuGram source", "Исходный код AyuGram"), style: .default, handler: { _ in
            if let url = URL(string: "https://github.com/AyuGram/AyuGram4A/commit/\(ayuGramAndroidSourceSHA)") {
                UIApplication.shared.open(url)
            }
        }))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Close", "Закрыть"), style: .cancel))
        controller.present(alert, animated: true)
    }
    showDeletedHistoryImpl = { [weak controller] in
        guard let controller else { return }
        let key = NoticeEntryKey(namespace: ValueBoxKey("ayugram.deletedText.v1"), key: ValueBoxKey("records"))
        let signal = context.account.postbox.transaction { transaction -> [AyuGramDisplayedDeletedMessage] in
            let cutoff = Int64(Date().timeIntervalSince1970) - 30 * 24 * 60 * 60
            let records = (transaction.getNoticeEntry(key: key)?.get([AyuGramDisplayedDeletedMessage].self) ?? []).filter { $0.savedAt >= cutoff }
            transaction.setNoticeEntry(key: key, value: CodableEntry(records))
            return records
        }
        |> deliverOnMainQueue
        let _ = signal.start(next: { records in
            guard !records.isEmpty else {
                let alert = UIAlertController(title: ayuGramFilterString("Saved deleted messages", "Архив удалённых сообщений"), message: ayuGramFilterString("No saved messages are available.", "Сохранённых сообщений нет."), preferredStyle: .alert)
                alert.addAction(UIAlertAction(title: ayuGramFilterString("Close", "Закрыть"), style: .default))
                controller.present(alert, animated: true)
                return
            }
            let alert = UIAlertController(title: ayuGramFilterString("Saved deleted messages", "Архив удалённых сообщений"), message: ayuGramFilterString("Up to 100 messages · 30 days", "До 100 сообщений · 30 дней"), preferredStyle: .actionSheet)
            let formatter = DateFormatter()
            formatter.dateStyle = .medium
            formatter.timeStyle = .short
            for record in records.sorted(by: { $0.savedAt > $1.savedAt }) {
                let mark = stateValue.with { $0.configuration.deletedMessageMark }
                let title = "\(mark) \(record.peerTitle) · \(formatter.string(from: Date(timeIntervalSince1970: TimeInterval(record.savedAt))))"
                alert.addAction(UIAlertAction(title: title, style: .default, handler: { _ in
                    let reactionText = (record.reactions ?? []).map { reaction -> String in
                        let selected = reaction.isSelected ? " ✓" : ""
                        switch reaction.value {
                        case let .builtin(emoji): return "\(emoji)\(selected) \(reaction.count)"
                        case let .custom(fileId): return "Custom reaction \(fileId)\(selected) · \(reaction.count)"
                        case .stars: return "⭐️\(selected) \(reaction.count)"
                        }
                    }.joined(separator: "   ")
                    let text = reactionText.isEmpty ? record.text : "\(record.text)\n\n\(reactionText)"
                    let detail = AyuGramArchivedMessageTextController(title: record.peerTitle, text: text, entities: record.entities ?? [])
                    let viewer = UINavigationController(rootViewController: detail)
                    viewer.modalPresentationStyle = .pageSheet
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                        controller.present(viewer, animated: true)
                    }
                }))
            }
            alert.addAction(UIAlertAction(title: ayuGramFilterString("Clear archive", "Очистить архив"), style: .destructive, handler: { _ in
                let confirmation = UIAlertController(title: ayuGramFilterString("Clear saved messages?", "Очистить архив?"), message: nil, preferredStyle: .alert)
                confirmation.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
                confirmation.addAction(UIAlertAction(title: ayuGramFilterString("Clear", "Очистить"), style: .destructive, handler: { _ in
                    let _ = context.account.postbox.transaction { transaction in
                        transaction.setNoticeEntry(key: key, value: nil)
                    }.startStandalone()
                }))
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                    controller.present(confirmation, animated: true)
                }
            }))
            alert.addAction(UIAlertAction(title: ayuGramFilterString("Close", "Закрыть"), style: .cancel))
            if let popover = alert.popoverPresentationController {
                popover.sourceView = controller.view
                popover.sourceRect = CGRect(x: controller.view.bounds.midX, y: controller.view.bounds.midY, width: 1, height: 1)
            }
            controller.present(alert, animated: true)
        })
    }
    editEditedMessageLabelImpl = { [weak controller] in
        guard let controller else { return }
        let current = stateValue.with { $0.configuration }
        let alert = UIAlertController(title: ayuGramFilterString("Edited message label", "Метка изменённого сообщения"), message: ayuGramFilterString("Leave empty to use Telegram's localized label. The value is stored only on this device for this account.", "Оставьте поле пустым, чтобы использовать подпись Telegram. Значение хранится только на этом устройстве отдельно для аккаунта."), preferredStyle: .alert)
        alert.addTextField { field in
            field.placeholder = ayuGramFilterString("Edited", "Изменено")
            field.text = current.editedMessageLabel
            field.autocapitalizationType = .sentences
            field.autocorrectionType = .default
        }
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Save", "Сохранить"), style: .default, handler: { _ in
            let text = alert.textFields?.first?.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            guard text.count <= 32 else {
                let errorAlert = UIAlertController(title: ayuGramFilterString("Label not saved", "Метка не сохранена"), message: ayuGramFilterString("The label must be 32 characters or fewer.", "Метка должна содержать не более 32 символов."), preferredStyle: .alert)
                errorAlert.addAction(UIAlertAction(title: "OK", style: .default))
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) { controller.present(errorAlert, animated: true) }
                return
            }
            var updated = stateValue.with { $0.configuration }
            updated.editedMessageLabel = text.isEmpty ? nil : text
            _ = store.save(updated)
            updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
        }))
        controller.present(alert, animated: true)
    }
    editDeletedMessageMarkImpl = { [weak controller] in
        guard let controller else { return }
        let current = stateValue.with { $0.configuration }
        let alert = UIAlertController(title: ayuGramFilterString("Deleted message mark", "Метка удалённого сообщения"), message: ayuGramFilterString("This local marker appears in the deleted-message archive. Leave empty to restore the default broom mark.", "Эта локальная метка отображается в архиве удалённых сообщений. Оставьте поле пустым, чтобы вернуть метку по умолчанию."), preferredStyle: .alert)
        alert.addTextField { field in
            field.placeholder = "🧹"
            field.text = current.deletedMessageMark
            field.autocapitalizationType = .none
            field.autocorrectionType = .no
        }
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Save", "Сохранить"), style: .default, handler: { _ in
            let text = alert.textFields?.first?.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            guard text.count <= 8, !text.contains("\n") else {
                let errorAlert = UIAlertController(title: ayuGramFilterString("Mark not saved", "Метка не сохранена"), message: ayuGramFilterString("Use up to 8 characters on one line.", "Используйте не более 8 символов в одну строку."), preferredStyle: .alert)
                errorAlert.addAction(UIAlertAction(title: "OK", style: .default))
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) { controller.present(errorAlert, animated: true) }
                return
            }
            var updated = stateValue.with { $0.configuration }
            updated.deletedMessageMark = text.isEmpty ? "🧹" : text
            _ = store.save(updated)
            updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
        }))
        controller.present(alert, animated: true)
    }
    editPatternImpl = { [weak controller] index in
        guard let controller else { return }
        let current = stateValue.with { $0.configuration }
        let alert = UIAlertController(title: index == nil ? ayuGramFilterString("Add filter", "Добавить фильтр") : ayuGramFilterString("Edit filter", "Изменить фильтр"), message: ayuGramFilterString("Enter a regular expression. Unsafe patterns are rejected.", "Введите регулярное выражение. Небезопасные шаблоны отклоняются."), preferredStyle: .alert)
        alert.addTextField { field in
            field.placeholder = ayuGramFilterString("Regular expression", "Регулярное выражение")
            if let index, current.patterns.indices.contains(index) {
                field.text = current.patterns[index]
            }
            field.autocapitalizationType = .none
            field.autocorrectionType = .no
        }
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Cancel", "Отмена"), style: .cancel))
        alert.addAction(UIAlertAction(title: ayuGramFilterString("Save", "Сохранить"), style: .default, handler: { _ in
            guard let text = alert.textFields?.first?.text else { return }
            var updated = stateValue.with { $0.configuration }
            if let index, updated.patterns.indices.contains(index) {
                updated.patterns[index] = text
            } else if updated.patterns.count < 32 {
                updated.patterns.append(text)
            }
            do {
                _ = try AyuGramMessageFilter(configuration: updated)
                _ = store.save(updated)
                updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
            } catch {
                let errorAlert = UIAlertController(title: ayuGramFilterString("Filter not saved", "Фильтр не сохранён"), message: ayuGramFilterString("This expression is invalid, empty, or outside the supported safe subset.", "Выражение пустое, некорректное или не входит в поддерживаемый безопасный набор."), preferredStyle: .alert)
                errorAlert.addAction(UIAlertAction(title: "OK", style: .default))
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                    controller.present(errorAlert, animated: true)
                }
            }
        }))
        if let index, current.patterns.indices.contains(index) {
            alert.addAction(UIAlertAction(title: ayuGramFilterString("Delete", "Удалить"), style: .destructive, handler: { _ in
                var updated = stateValue.with { $0.configuration }
                updated.patterns.remove(at: index)
                _ = store.save(updated)
                updateState { _ in AyuGramFilterSettingsState(configuration: updated) }
            }))
        }
        controller.present(alert, animated: true)
    }
    return controller
}
