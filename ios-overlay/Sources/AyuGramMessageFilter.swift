import Foundation

public extension Notification.Name {
    static let ayuGramLocalFilterConfigurationDidChange = Notification.Name("AyuGramLocalFilterConfigurationDidChange")
}

/// Local-only AyuGram-compatible message filters. This model never changes Telegram server state.
public struct AyuGramLocalFilterConfiguration: Equatable, Codable {
    public var isEnabled: Bool
    public var filterChatMessages: Bool
    public var caseInsensitive: Bool
    public var patterns: [String]
    /// Opt-in scheduling of ordinary outgoing messages through Telegram's native scheduled-message queue.
    public var automaticallyScheduleMessages: Bool
    /// Controls whether this account is advertised as online while the app is in the foreground.
    public var sendOnlinePackets: Bool
    /// AyuGram's fourth Ghost Mode flag, used with the other packet flags to define the combined mode.
    public var sendOfflinePacketAfterOnline: Bool
    /// Shows the Ghost Mode quick action in the chat-list edit button's context menu.
    public var showGhostToggleInDrawer: Bool
    /// Once the server accepts an ordinary outgoing message, allow the matching conversation read receipt.
    public var markReadAfterSend: Bool
    /// Controls server read-receipt RPCs. Local read state remains enabled while receipts are paused.
    public var sendReadPackets: Bool
    /// Controls outgoing typing and encrypted-typing indicators.
    public var sendUploadProgress: Bool
    /// Hides official sponsored messages from chat history on this device only.
    public var hideSponsoredMessages: Bool
    /// Keeps a limited on-device text revision history for ordinary cloud messages.
    public var saveMessagesHistory: Bool
    /// Includes text revisions from bot conversations in the local archive.
    public var saveForBots: Bool
    /// Keeps a bounded local text copy when an ordinary cloud message is deleted.
    public var saveDeletedMessages: Bool
    /// Preserves Telegram text entities in saved local message revisions.
    public var saveFormatting: Bool
    /// Preserves reaction counts and selection state in the deleted-message archive.
    public var saveReactions: Bool
    public var saveMedia: Bool
    public var saveMediaInPrivateChats: Bool
    public var saveMediaInPublicChannels: Bool
    public var saveMediaInPrivateChannels: Bool
    public var saveMediaInPublicGroups: Bool
    public var saveMediaInPrivateGroups: Bool
    /// Enables Telegram's locally evaluated Premium interface limits for this account.
    /// Telegram may still reject server operations because this does not change subscription state.
    public var localPremium: Bool
    /// Optional per-account replacement for Telegram's localized edited-message marker.
    /// An empty or nil value keeps Telegram's built-in localized label.
    public var editedMessageLabel: String?
    /// Local marker shown beside entries in the deleted-message archive.
    public var deletedMessageMark: String

    public init(isEnabled: Bool = false, filterChatMessages: Bool = false, caseInsensitive: Bool = true, patterns: [String] = [], editedMessageLabel: String? = nil, automaticallyScheduleMessages: Bool = false, sendOnlinePackets: Bool = true, sendReadPackets: Bool = true, sendUploadProgress: Bool = true, sendOfflinePacketAfterOnline: Bool = false, showGhostToggleInDrawer: Bool = true, markReadAfterSend: Bool = true, hideSponsoredMessages: Bool = true, saveMessagesHistory: Bool = true, saveForBots: Bool = true, saveDeletedMessages: Bool = true, saveFormatting: Bool = true, saveReactions: Bool = true, saveMedia: Bool = true, saveMediaInPrivateChats: Bool = true, saveMediaInPublicChannels: Bool = false, saveMediaInPrivateChannels: Bool = true, saveMediaInPublicGroups: Bool = false, saveMediaInPrivateGroups: Bool = true, deletedMessageMark: String = "🧹", localPremium: Bool = false) {
        self.isEnabled = isEnabled
        self.filterChatMessages = filterChatMessages
        self.caseInsensitive = caseInsensitive
        self.patterns = patterns
        self.editedMessageLabel = editedMessageLabel
        self.automaticallyScheduleMessages = automaticallyScheduleMessages
        self.sendOnlinePackets = sendOnlinePackets
        self.sendReadPackets = sendReadPackets
        self.sendUploadProgress = sendUploadProgress
        self.hideSponsoredMessages = hideSponsoredMessages
        self.saveMessagesHistory = saveMessagesHistory
        self.saveForBots = saveForBots
        self.saveDeletedMessages = saveDeletedMessages
        self.saveFormatting = saveFormatting
        self.saveReactions = saveReactions
        self.saveMedia = saveMedia
        self.saveMediaInPrivateChats = saveMediaInPrivateChats
        self.saveMediaInPublicChannels = saveMediaInPublicChannels
        self.saveMediaInPrivateChannels = saveMediaInPrivateChannels
        self.saveMediaInPublicGroups = saveMediaInPublicGroups
        self.saveMediaInPrivateGroups = saveMediaInPrivateGroups
        self.localPremium = localPremium
        self.deletedMessageMark = deletedMessageMark
        self.sendOfflinePacketAfterOnline = sendOfflinePacketAfterOnline
        self.showGhostToggleInDrawer = showGhostToggleInDrawer
        self.markReadAfterSend = markReadAfterSend
    }

    private enum CodingKeys: String, CodingKey {
        case isEnabled
        case filterChatMessages
        case caseInsensitive
        case patterns
        case editedMessageLabel
        case automaticallyScheduleMessages
        case sendOnlinePackets
        case sendReadPackets
        case sendUploadProgress
        case sendOfflinePacketAfterOnline
        case showGhostToggleInDrawer
        case markReadAfterSend
        case hideSponsoredMessages
        case saveMessagesHistory
        case saveForBots
        case saveDeletedMessages
        case saveFormatting
        case saveReactions
        case saveMedia
        case saveMediaInPrivateChats
        case saveMediaInPublicChannels
        case saveMediaInPrivateChannels
        case saveMediaInPublicGroups
        case saveMediaInPrivateGroups
        case deletedMessageMark
        case localPremium
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        self.isEnabled = try container.decodeIfPresent(Bool.self, forKey: .isEnabled) ?? false
        self.filterChatMessages = try container.decodeIfPresent(Bool.self, forKey: .filterChatMessages) ?? false
        self.caseInsensitive = try container.decodeIfPresent(Bool.self, forKey: .caseInsensitive) ?? true
        self.patterns = try container.decodeIfPresent([String].self, forKey: .patterns) ?? []
        self.editedMessageLabel = try container.decodeIfPresent(String.self, forKey: .editedMessageLabel)
        self.automaticallyScheduleMessages = try container.decodeIfPresent(Bool.self, forKey: .automaticallyScheduleMessages) ?? false
        self.sendOnlinePackets = try container.decodeIfPresent(Bool.self, forKey: .sendOnlinePackets) ?? true
        self.sendReadPackets = try container.decodeIfPresent(Bool.self, forKey: .sendReadPackets) ?? true
        self.sendUploadProgress = try container.decodeIfPresent(Bool.self, forKey: .sendUploadProgress) ?? true
        self.sendOfflinePacketAfterOnline = try container.decodeIfPresent(Bool.self, forKey: .sendOfflinePacketAfterOnline) ?? false
        self.showGhostToggleInDrawer = try container.decodeIfPresent(Bool.self, forKey: .showGhostToggleInDrawer) ?? true
        self.markReadAfterSend = try container.decodeIfPresent(Bool.self, forKey: .markReadAfterSend) ?? true
        self.hideSponsoredMessages = try container.decodeIfPresent(Bool.self, forKey: .hideSponsoredMessages) ?? true
        self.saveMessagesHistory = try container.decodeIfPresent(Bool.self, forKey: .saveMessagesHistory) ?? true
        self.saveForBots = try container.decodeIfPresent(Bool.self, forKey: .saveForBots) ?? true
        self.saveDeletedMessages = try container.decodeIfPresent(Bool.self, forKey: .saveDeletedMessages) ?? true
        self.saveFormatting = try container.decodeIfPresent(Bool.self, forKey: .saveFormatting) ?? true
        self.saveReactions = try container.decodeIfPresent(Bool.self, forKey: .saveReactions) ?? true
        self.saveMedia = try container.decodeIfPresent(Bool.self, forKey: .saveMedia) ?? true
        self.saveMediaInPrivateChats = try container.decodeIfPresent(Bool.self, forKey: .saveMediaInPrivateChats) ?? true
        self.saveMediaInPublicChannels = try container.decodeIfPresent(Bool.self, forKey: .saveMediaInPublicChannels) ?? false
        self.saveMediaInPrivateChannels = try container.decodeIfPresent(Bool.self, forKey: .saveMediaInPrivateChannels) ?? true
        self.saveMediaInPublicGroups = try container.decodeIfPresent(Bool.self, forKey: .saveMediaInPublicGroups) ?? false
        self.saveMediaInPrivateGroups = try container.decodeIfPresent(Bool.self, forKey: .saveMediaInPrivateGroups) ?? true
        self.deletedMessageMark = try container.decodeIfPresent(String.self, forKey: .deletedMessageMark) ?? "🧹"
        self.localPremium = try container.decodeIfPresent(Bool.self, forKey: .localPremium) ?? false
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(self.isEnabled, forKey: .isEnabled)
        try container.encode(self.filterChatMessages, forKey: .filterChatMessages)
        try container.encode(self.caseInsensitive, forKey: .caseInsensitive)
        try container.encode(self.patterns, forKey: .patterns)
        try container.encodeIfPresent(self.editedMessageLabel, forKey: .editedMessageLabel)
        try container.encode(self.automaticallyScheduleMessages, forKey: .automaticallyScheduleMessages)
        try container.encode(self.sendOnlinePackets, forKey: .sendOnlinePackets)
        try container.encode(self.sendReadPackets, forKey: .sendReadPackets)
        try container.encode(self.sendUploadProgress, forKey: .sendUploadProgress)
        try container.encode(self.sendOfflinePacketAfterOnline, forKey: .sendOfflinePacketAfterOnline)
        try container.encode(self.showGhostToggleInDrawer, forKey: .showGhostToggleInDrawer)
        try container.encode(self.markReadAfterSend, forKey: .markReadAfterSend)
        try container.encode(self.hideSponsoredMessages, forKey: .hideSponsoredMessages)
        try container.encode(self.saveMessagesHistory, forKey: .saveMessagesHistory)
        try container.encode(self.saveForBots, forKey: .saveForBots)
        try container.encode(self.saveDeletedMessages, forKey: .saveDeletedMessages)
        try container.encode(self.saveFormatting, forKey: .saveFormatting)
        try container.encode(self.saveReactions, forKey: .saveReactions)
        try container.encode(self.saveMedia, forKey: .saveMedia)
        try container.encode(self.saveMediaInPrivateChats, forKey: .saveMediaInPrivateChats)
        try container.encode(self.saveMediaInPublicChannels, forKey: .saveMediaInPublicChannels)
        try container.encode(self.saveMediaInPrivateChannels, forKey: .saveMediaInPrivateChannels)
        try container.encode(self.saveMediaInPublicGroups, forKey: .saveMediaInPublicGroups)
        try container.encode(self.saveMediaInPrivateGroups, forKey: .saveMediaInPrivateGroups)
        try container.encode(self.deletedMessageMark, forKey: .deletedMessageMark)
        try container.encode(self.localPremium, forKey: .localPremium)
    }

    public var isGhostModeActive: Bool {
        return !self.sendReadPackets && !self.sendOnlinePackets && !self.sendUploadProgress && self.sendOfflinePacketAfterOnline
    }

    public var isLikelyOfflineInProfile: Bool {
        return !self.sendReadPackets || self.sendOfflinePacketAfterOnline
    }

    public mutating func setGhostMode(_ enabled: Bool) {
        self.sendReadPackets = !enabled
        self.sendOnlinePackets = !enabled
        self.sendUploadProgress = !enabled
        self.sendOfflinePacketAfterOnline = enabled
    }

    /// Clears regex filtering while preserving the separately configured edited-message label.
    public mutating func clearMessageFilters() {
        self.isEnabled = false
        self.filterChatMessages = false
        self.caseInsensitive = true
        self.patterns = []
    }
}

/// Decides whether a normal send should enter Telegram's scheduled queue.
/// Existing user-selected schedule times take precedence, and Secret Chats are never scheduled.
public enum AyuGramScheduledMessagePolicy {
    public static func effectiveScheduleTime(requestedTime: Int32?, enabled: Bool, isSecretChat: Bool, isScheduledMessagesView: Bool, now: Int32, delaySeconds: Int32 = 11) -> Int32? {
        if let requestedTime {
            return requestedTime
        }
        guard enabled, !isSecretChat, !isScheduledMessagesView else {
            return nil
        }
        return Int32(clamping: Int64(now) + Int64(max(11, delaySeconds)))
    }
}

/// Local account-scoped persistence. The caller must pass the stable Telegram account peer id.
/// Values are stored only on-device and are not synchronized to Telegram.
public struct AyuGramLocalFilterStore {
    private static let editedMessageLabelCache = NSCache<NSString, NSString>()
    private static let messageFilterCache = NSCache<NSString, AyuGramMessageFilterCacheEntry>()
    private static let mediaArchiveLock = NSRecursiveLock()

    private let defaults: UserDefaults
    private let key: String
    private let accountPeerId: Int64
    private var mediaArchiveGenerationKey: String {
        return "ayugram.localMediaHistoryGeneration.\(self.accountPeerId)"
    }

    public init(accountPeerId: Int64, defaults: UserDefaults = .standard) {
        self.defaults = defaults
        self.accountPeerId = accountPeerId
        self.key = "ayugram.localFilters.\(accountPeerId)"
    }

    public func load() -> AyuGramLocalFilterConfiguration {
        guard let data = self.defaults.data(forKey: self.key),
              let configuration = try? JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: data) else {
            return AyuGramLocalFilterConfiguration()
        }
        return configuration
    }

    public func loadEditedMessageLabel() -> String? {
        if let cached = Self.editedMessageLabelCache.object(forKey: self.key as NSString) {
            let value = cached as String
            return value.isEmpty ? nil : value
        }
        let value = self.load().editedMessageLabel ?? ""
        Self.editedMessageLabelCache.setObject(value as NSString, forKey: self.key as NSString)
        return value.isEmpty ? nil : value
    }

    public func loadMessageFilter() -> AyuGramMessageFilter? {
        if let cached = Self.messageFilterCache.object(forKey: self.key as NSString) {
            return cached.filter
        }
        guard let filter = try? AyuGramMessageFilter(configuration: self.load()) else {
            return nil
        }
        Self.messageFilterCache.setObject(AyuGramMessageFilterCacheEntry(filter: filter), forKey: self.key as NSString)
        return filter
    }

    @discardableResult
    public func save(_ configuration: AyuGramLocalFilterConfiguration) -> Bool {
        guard let data = try? JSONEncoder().encode(configuration) else {
            return false
        }
        self.defaults.set(data, forKey: self.key)
        Self.editedMessageLabelCache.setObject((configuration.editedMessageLabel ?? "") as NSString, forKey: self.key as NSString)
        Self.messageFilterCache.removeObject(forKey: self.key as NSString)
        NotificationCenter.default.post(name: .ayuGramLocalFilterConfigurationDidChange, object: self.key)
        return true
    }

    /// Returns the current account-scoped token for an asynchronous local media archive write.
    public func mediaArchiveWriteGeneration() -> String {
        Self.mediaArchiveLock.lock()
        defer { Self.mediaArchiveLock.unlock() }
        if let generation = self.defaults.string(forKey: self.mediaArchiveGenerationKey) {
            return generation
        }
        let generation = UUID().uuidString
        self.defaults.set(generation, forKey: self.mediaArchiveGenerationKey)
        return generation
    }

    /// Serializes a write with archive clearing and rejects callbacks from before the latest clear.
    @discardableResult
    public func performMediaArchiveWrite(generation: String, _ write: () -> Void) -> Bool {
        Self.mediaArchiveLock.lock()
        defer { Self.mediaArchiveLock.unlock() }
        guard self.defaults.string(forKey: self.mediaArchiveGenerationKey) == generation else {
            return false
        }
        write()
        return true
    }

    /// Invalidates pending writes and removes only this account's archived media and path records.
    public func clearArchivedMedia(mediaRoot: URL? = nil, fileManager: FileManager = .default) {
        Self.mediaArchiveLock.lock()
        defer { Self.mediaArchiveLock.unlock() }
        self.defaults.set(UUID().uuidString, forKey: self.mediaArchiveGenerationKey)
        let mediaPrefix = "ayugram.localMediaHistory.\(self.accountPeerId)."
        for key in self.defaults.dictionaryRepresentation().keys where key.hasPrefix(mediaPrefix) {
            self.defaults.removeObject(forKey: key)
        }

        let root = mediaRoot ?? fileManager.urls(for: .applicationSupportDirectory, in: .userDomainMask).first.map {
            $0.appendingPathComponent("AyuGramMessageHistory", isDirectory: true)
        }
        if let root {
            try? fileManager.removeItem(at: root.appendingPathComponent("\(self.accountPeerId)", isDirectory: true))
        }
        self.defaults.removeObject(forKey: self.mediaArchiveGenerationKey)
    }

    /// Removes AyuGram-only preferences and locally archived media when this account is logged out.
    public func clearAccountData(mediaRoot: URL? = nil, fileManager: FileManager = .default) {
        Self.mediaArchiveLock.lock()
        defer { Self.mediaArchiveLock.unlock() }
        self.defaults.removeObject(forKey: self.key)
        self.clearArchivedMedia(mediaRoot: mediaRoot, fileManager: fileManager)

        Self.editedMessageLabelCache.removeObject(forKey: self.key as NSString)
        Self.messageFilterCache.removeObject(forKey: self.key as NSString)
        NotificationCenter.default.post(name: .ayuGramLocalFilterConfigurationDidChange, object: self.key)
    }
}

private final class AyuGramMessageFilterCacheEntry: NSObject {
    let filter: AyuGramMessageFilter

    init(filter: AyuGramMessageFilter) {
        self.filter = filter
    }
}

public enum AyuGramLocalFilterError: Error, Equatable {
    case tooManyPatterns
    case emptyPattern
    case patternTooLong
    case unsafePattern
    case invalidPattern
}

/// A compiled filter set. Callers create a new value when the configuration changes and reuse it while rendering.
public struct AyuGramMessageFilter {
    private static let maximumPatternCount = 32
    private static let maximumPatternLength = 128
    private static let maximumMessageLength = 4096

    private let configuration: AyuGramLocalFilterConfiguration
    private let expressions: [NSRegularExpression]

    public init(configuration: AyuGramLocalFilterConfiguration) throws {
        guard configuration.patterns.count <= Self.maximumPatternCount else {
            throw AyuGramLocalFilterError.tooManyPatterns
        }

        let options: NSRegularExpression.Options = configuration.caseInsensitive ? [.anchorsMatchLines, .caseInsensitive] : [.anchorsMatchLines]
        var compiled: [NSRegularExpression] = []
        compiled.reserveCapacity(configuration.patterns.count)

        for pattern in configuration.patterns {
            guard !pattern.isEmpty else {
                throw AyuGramLocalFilterError.emptyPattern
            }
            guard pattern.utf16.count <= Self.maximumPatternLength else {
                throw AyuGramLocalFilterError.patternTooLong
            }
            guard let expression = try? NSRegularExpression(pattern: pattern, options: options) else {
                throw AyuGramLocalFilterError.invalidPattern
            }
            guard Self.isSafePattern(pattern) else {
                throw AyuGramLocalFilterError.unsafePattern
            }
            compiled.append(expression)
        }

        self.configuration = configuration
        self.expressions = compiled
    }

    /// Returns whether text or a sponsored message should be hidden on the selected surface.
    public func shouldHideMessage(text: String, isSponsoredMessage: Bool, isChatMessage: Bool = false) -> Bool {
        if isSponsoredMessage && self.configuration.hideSponsoredMessages {
            return true
        }
        guard self.configuration.isEnabled,
              (!isChatMessage || self.configuration.filterChatMessages),
              !isSponsoredMessage,
              !text.isEmpty,
              text.utf16.count <= Self.maximumMessageLength else {
            return false
        }

        return self.matchesPattern(text)
    }

    /// Evaluates a grouped media message using the captions of every album item, matching Android's group filter behavior.
    public func shouldHideMessage(texts: [String], isSponsoredMessage: Bool, isChatMessage: Bool = false) -> Bool {
        guard !isSponsoredMessage,
              self.configuration.isEnabled,
              (!isChatMessage || self.configuration.filterChatMessages) else {
            return isSponsoredMessage && self.configuration.hideSponsoredMessages
        }
        let combinedText = texts.filter { !$0.isEmpty }.joined(separator: "\n")
        guard !combinedText.isEmpty, combinedText.utf16.count <= Self.maximumMessageLength else {
            return false
        }
        return self.matchesPattern(combinedText)
    }

    /// Matches Android's media auto-download hook, which applies configured filters even when chat rendering filters are off.
    public func shouldPreventAutomaticDownload(text: String, isSponsoredMessage: Bool) -> Bool {
        guard !isSponsoredMessage,
              self.configuration.isEnabled,
              !text.isEmpty,
              text.utf16.count <= Self.maximumMessageLength else {
            return false
        }
        return self.matchesPattern(text)
    }

    private func matchesPattern(_ text: String) -> Bool {
        let range = NSRange(text.startIndex..<text.endIndex, in: text)
        return self.expressions.contains { $0.firstMatch(in: text, options: [], range: range) != nil }
    }

    /// Conservative guard against common catastrophic-backtracking forms before passing a user pattern to ICU.
    private static func isSafePattern(_ pattern: String) -> Bool {
        struct GroupState {
            var containsQuantifier = false
            var containsAlternation = false
        }

        let characters = Array(pattern)
        var groups: [GroupState] = []
        var inCharacterClass = false
        var escaped = false
        var previousAtomWasQuantifier = false
        var previousClosedGroupIsAmbiguous = false

        var index = 0
        while index < characters.count {
            let character = characters[index]

            if escaped {
                if character.isNumber {
                    return false // Backreferences can introduce unbounded, data-dependent backtracking.
                }
                escaped = false
                previousAtomWasQuantifier = false
                previousClosedGroupIsAmbiguous = false
                index += 1
                continue
            }

            if character == "\\" {
                escaped = true
                index += 1
                continue
            }

            if inCharacterClass {
                if character == "]" {
                    inCharacterClass = false
                    previousAtomWasQuantifier = false
                    previousClosedGroupIsAmbiguous = false
                }
                index += 1
                continue
            }

            if character == "[" {
                inCharacterClass = true
                previousAtomWasQuantifier = false
                previousClosedGroupIsAmbiguous = false
                index += 1
                continue
            }

            if character == "(" {
                if index + 1 < characters.count, characters[index + 1] == "?" {
                    guard index + 2 < characters.count, characters[index + 2] == ":" else {
                        return false // Lookarounds and special groups are intentionally outside the safe subset.
                    }
                    index += 2 // Allow only a non-capturing group (?:...).
                }
                groups.append(GroupState())
                previousAtomWasQuantifier = false
                previousClosedGroupIsAmbiguous = false
                index += 1
                continue
            }

            if character == ")" {
                guard let group = groups.popLast() else {
                    return false
                }
                if !groups.isEmpty {
                    groups[groups.count - 1].containsQuantifier = groups[groups.count - 1].containsQuantifier || group.containsQuantifier
                    groups[groups.count - 1].containsAlternation = groups[groups.count - 1].containsAlternation || group.containsAlternation
                }
                previousAtomWasQuantifier = false
                previousClosedGroupIsAmbiguous = group.containsQuantifier || group.containsAlternation
                index += 1
                continue
            }

            if character == "|" {
                guard !groups.isEmpty else {
                    return false
                }
                groups[groups.count - 1].containsAlternation = true
                previousAtomWasQuantifier = false
                previousClosedGroupIsAmbiguous = false
                index += 1
                continue
            }

            if character == "*" || character == "+" || character == "?" || character == "{" {
                if character == "?", previousAtomWasQuantifier {
                    // A lazy suffix changes match preference without adding another repetition.
                    index += 1
                    continue
                }
                if previousAtomWasQuantifier || (previousClosedGroupIsAmbiguous && character != "?") {
                    return false
                }
                if !groups.isEmpty {
                    groups[groups.count - 1].containsQuantifier = true
                }
                previousAtomWasQuantifier = true
                previousClosedGroupIsAmbiguous = false
                index += 1
                continue
            }

            previousAtomWasQuantifier = false
            previousClosedGroupIsAmbiguous = false
            index += 1
        }

        return !escaped && !inCharacterClass && groups.isEmpty
    }
}
