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
    /// Optional per-account replacement for Telegram's localized edited-message marker.
    /// An empty or nil value keeps Telegram's built-in localized label.
    public var editedMessageLabel: String?

    public init(isEnabled: Bool = false, filterChatMessages: Bool = false, caseInsensitive: Bool = true, patterns: [String] = [], editedMessageLabel: String? = nil, automaticallyScheduleMessages: Bool = false, sendOnlinePackets: Bool = true) {
        self.isEnabled = isEnabled
        self.filterChatMessages = filterChatMessages
        self.caseInsensitive = caseInsensitive
        self.patterns = patterns
        self.editedMessageLabel = editedMessageLabel
        self.automaticallyScheduleMessages = automaticallyScheduleMessages
        self.sendOnlinePackets = sendOnlinePackets
    }

    private enum CodingKeys: String, CodingKey {
        case isEnabled
        case filterChatMessages
        case caseInsensitive
        case patterns
        case editedMessageLabel
        case automaticallyScheduleMessages
        case sendOnlinePackets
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
    public static func effectiveScheduleTime(requestedTime: Int32?, enabled: Bool, isSecretChat: Bool, isScheduledMessagesView: Bool, now: Int32) -> Int32? {
        if let requestedTime {
            return requestedTime
        }
        guard enabled, !isSecretChat, !isScheduledMessagesView else {
            return nil
        }
        return Int32(clamping: Int64(now) + 11)
    }
}

/// Local account-scoped persistence. The caller must pass the stable Telegram account peer id.
/// Values are stored only on-device and are not synchronized to Telegram.
public struct AyuGramLocalFilterStore {
    private static let editedMessageLabelCache = NSCache<NSString, NSString>()
    private static let messageFilterCache = NSCache<NSString, AyuGramMessageFilterCacheEntry>()

    private let defaults: UserDefaults
    private let key: String

    public init(accountPeerId: Int64, defaults: UserDefaults = .standard) {
        self.defaults = defaults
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

    /// Returns whether text should be filtered on the selected surface. Sponsored messages always remain visible.
    public func shouldHideMessage(text: String, isSponsoredMessage: Bool, isChatMessage: Bool = false) -> Bool {
        guard self.configuration.isEnabled,
              (!isChatMessage || self.configuration.filterChatMessages),
              !isSponsoredMessage,
              !text.isEmpty,
              text.utf16.count <= Self.maximumMessageLength else {
            return false
        }

        let range = NSRange(text.startIndex..<text.endIndex, in: text)
        return self.expressions.contains { $0.firstMatch(in: text, options: [], range: range) != nil }
    }

    /// Matches Android's media auto-download hook, which applies configured filters even when chat rendering filters are off.
    public func shouldPreventAutomaticDownload(text: String, isSponsoredMessage: Bool) -> Bool {
        return self.shouldHideMessage(text: text, isSponsoredMessage: isSponsoredMessage)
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
