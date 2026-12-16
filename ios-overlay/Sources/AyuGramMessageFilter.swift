import Foundation

/// Local-only AyuGram-compatible message filters. This model never changes Telegram server state.
public struct AyuGramLocalFilterConfiguration: Equatable {
    public var isEnabled: Bool
    public var filterChatMessages: Bool
    public var caseInsensitive: Bool
    public var patterns: [String]

    public init(isEnabled: Bool = false, filterChatMessages: Bool = false, caseInsensitive: Bool = true, patterns: [String] = []) {
        self.isEnabled = isEnabled
        self.filterChatMessages = filterChatMessages
        self.caseInsensitive = caseInsensitive
        self.patterns = patterns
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

    /// Returns true only for locally filterable chat messages. Sponsored messages are always left visible.
    public func shouldHideMessage(text: String, isSponsoredMessage: Bool) -> Bool {
        guard self.configuration.isEnabled,
              self.configuration.filterChatMessages,
              !isSponsoredMessage,
              !text.isEmpty,
              text.utf16.count <= Self.maximumMessageLength else {
            return false
        }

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
