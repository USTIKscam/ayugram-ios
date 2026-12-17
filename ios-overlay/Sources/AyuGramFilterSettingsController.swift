import Foundation
import UIKit
import Display
import SwiftSignalKit
import TelegramCore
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

private final class AyuGramFilterSettingsArguments {
    let update: ((inout AyuGramLocalFilterConfiguration) -> Void) -> Void
    let editPattern: (Int?) -> Void
    let editEditedMessageLabel: () -> Void
    let clearFilters: () -> Void
    let showAbout: () -> Void

    init(update: @escaping ((inout AyuGramLocalFilterConfiguration) -> Void) -> Void, editPattern: @escaping (Int?) -> Void, editEditedMessageLabel: @escaping () -> Void, clearFilters: @escaping () -> Void, showAbout: @escaping () -> Void) {
        self.update = update
        self.editPattern = editPattern
        self.editEditedMessageLabel = editEditedMessageLabel
        self.clearFilters = clearFilters
        self.showAbout = showAbout
    }
}

private enum AyuGramFilterSettingsEntry: ItemListNodeEntry {
    case enabled(Bool)
    case chats(Bool)
    case caseInsensitive(Bool)
    case automaticallyScheduleMessages(Bool)
    case sendOnlinePackets(Bool)
    case editedMessageLabel(String)
    case pattern(Int, String)
    case add
    case clear
    case explanation(String)
    case about

    var section: ItemListSectionId { 0 }

    var stableId: Int {
        switch self {
        case .enabled: return 0
        case .chats: return 1
        case .caseInsensitive: return 2
        case .automaticallyScheduleMessages: return 4
        case .sendOnlinePackets: return 5
        case .editedMessageLabel: return 3
        case let .pattern(index, _): return 100 + index
        case .add: return 1000
        case .clear: return 1001
        case .explanation: return 1002
        case .about: return 1003
        }
    }

    static func == (lhs: AyuGramFilterSettingsEntry, rhs: AyuGramFilterSettingsEntry) -> Bool {
        switch (lhs, rhs) {
        case let (.enabled(a), .enabled(b)), let (.chats(a), .chats(b)), let (.caseInsensitive(a), .caseInsensitive(b)), let (.automaticallyScheduleMessages(a), .automaticallyScheduleMessages(b)), let (.sendOnlinePackets(a), .sendOnlinePackets(b)):
            return a == b
        case let (.editedMessageLabel(a), .editedMessageLabel(b)):
            return a == b
        case let (.pattern(ai, ap), .pattern(bi, bp)):
            return ai == bi && ap == bp
        case (.add, .add): return true
        case (.clear, .clear): return true
        case let (.explanation(a), .explanation(b)): return a == b
        case (.about, .about): return true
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
                arguments.update { $0.automaticallyScheduleMessages = value }
            })
        case let .sendOnlinePackets(value):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: ayuGramFilterString("Show online status", "Показывать статус «в сети»"), value: value, sectionId: self.section, style: .blocks, updated: { value in
                arguments.update { $0.sendOnlinePackets = value }
            })
        case let .pattern(index, pattern):
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Filter \(index + 1)", "Фильтр \(index + 1)"), label: pattern, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.editPattern(index)
            })
        case let .editedMessageLabel(value):
            return ItemListDisclosureItem(presentationData: presentationData, title: ayuGramFilterString("Edited message label", "Метка изменённого сообщения"), label: value.isEmpty ? ayuGramFilterString("Telegram default", "По умолчанию Telegram") : value, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: {
                arguments.editEditedMessageLabel()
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
    entries.append(.automaticallyScheduleMessages(configuration.automaticallyScheduleMessages))
    entries.append(.sendOnlinePackets(configuration.sendOnlinePackets))
    for (index, pattern) in configuration.patterns.enumerated() {
        entries.append(.pattern(index, pattern))
    }
    if configuration.patterns.count < 32 {
        entries.append(.add)
    }
    if !configuration.patterns.isEmpty || configuration.isEnabled || configuration.filterChatMessages {
        entries.append(.clear)
    }
    entries.append(.explanation(ayuGramFilterString("Filters, scheduling, and online-status preference are stored only on this device for this account. Turning off online status sends Telegram an offline status update while the app is active. Automatic scheduling sends ordinary messages through Telegram's scheduled queue after 11 seconds. Sponsored messages remain visible. Patterns use a safe regular-expression subset, up to 128 characters each.", "Фильтры, отложенная отправка и настройка статуса хранятся только на этом устройстве отдельно для аккаунта. При выключении статуса клиент сообщает Telegram, что пользователь не в сети, пока приложение активно. Обычные сообщения можно отправлять через очередь запланированных сообщений Telegram через 11 секунд. Рекламные сообщения остаются видимыми. Поддерживается безопасный набор регулярных выражений длиной до 128 символов.")))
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
    var clearFiltersImpl: (() -> Void)?
    var showAboutImpl: (() -> Void)?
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
    }, clearFilters: {
        clearFiltersImpl?()
    }, showAbout: {
        showAboutImpl?()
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
