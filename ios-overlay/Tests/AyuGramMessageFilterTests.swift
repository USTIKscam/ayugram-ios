import XCTest
@testable import AyuGramFilterModel

final class AyuGramMessageFilterTests: XCTestCase {
    func testFilterConfigurationPersistsPerAccount() {
        let suiteName = "AyuGramFilterTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suiteName)!
        defer { defaults.removePersistentDomain(forName: suiteName) }
        let first = AyuGramLocalFilterStore(accountPeerId: 100, defaults: defaults)
        let second = AyuGramLocalFilterStore(accountPeerId: 200, defaults: defaults)
        let configuration = AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, caseInsensitive: false, patterns: ["spoiler"], editedMessageLabel: "Modified")
        var changedAccountKey: String?
        let observer = NotificationCenter.default.addObserver(forName: .ayuGramLocalFilterConfigurationDidChange, object: nil, queue: nil) { notification in
            changedAccountKey = notification.object as? String
        }
        defer { NotificationCenter.default.removeObserver(observer) }

        XCTAssertTrue(first.save(configuration))
        XCTAssertEqual(changedAccountKey, "ayugram.localFilters.100")
        XCTAssertEqual(first.load(), configuration)
        XCTAssertEqual(first.loadEditedMessageLabel(), "Modified")
        XCTAssertEqual(second.load(), AyuGramLocalFilterConfiguration())
        XCTAssertNil(second.loadEditedMessageLabel())
    }

    func testFiltersAreDisabledByDefault() throws {
        let filter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: ["spoiler"]))
        XCTAssertFalse(filter.shouldHideMessage(text: "spoiler", isSponsoredMessage: false))
    }

    func testClearingFiltersPreservesEditedMessageLabel() {
        var configuration = AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, caseInsensitive: false, patterns: ["spoiler"], editedMessageLabel: "Modified")
        configuration.clearMessageFilters()
        XCTAssertFalse(configuration.isEnabled)
        XCTAssertFalse(configuration.filterChatMessages)
        XCTAssertTrue(configuration.caseInsensitive)
        XCTAssertTrue(configuration.patterns.isEmpty)
        XCTAssertEqual(configuration.editedMessageLabel, "Modified")
    }

    func testCachedCompiledFilterUpdatesAfterSavingSettings() throws {
        let suiteName = "AyuGramCompiledFilterTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suiteName)!
        defer { defaults.removePersistentDomain(forName: suiteName) }
        let store = AyuGramLocalFilterStore(accountPeerId: Int64.random(in: 1...Int64.max), defaults: defaults)

        XCTAssertFalse(try XCTUnwrap(store.loadMessageFilter()).shouldHideMessage(text: "spoiler", isSponsoredMessage: false))
        XCTAssertTrue(store.save(AyuGramLocalFilterConfiguration(isEnabled: true, patterns: ["spoiler"])))
        XCTAssertTrue(try XCTUnwrap(store.loadMessageFilter()).shouldHideMessage(text: "spoiler", isSponsoredMessage: false))
    }

    func testMatchesCaseInsensitivelyAcrossLines() throws {
        let configuration = AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, patterns: ["^secret$"])
        let filter = try AyuGramMessageFilter(configuration: configuration)
        XCTAssertTrue(filter.shouldHideMessage(text: "first line\nSECRET\nlast line", isSponsoredMessage: false))
    }

    func testHonorsCaseSensitivityAndChatScope() throws {
        let sensitive = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, caseInsensitive: false, patterns: ["secret"]))
        XCTAssertFalse(sensitive.shouldHideMessage(text: "SECRET", isSponsoredMessage: false))
        XCTAssertTrue(sensitive.shouldHideMessage(text: "secret", isSponsoredMessage: false))

        let previewsOnly = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: false, patterns: ["secret"]))
        XCTAssertTrue(previewsOnly.shouldHideMessage(text: "secret", isSponsoredMessage: false))
        XCTAssertFalse(previewsOnly.shouldHideMessage(text: "secret", isSponsoredMessage: false, isChatMessage: true))
    }

    func testSponsoredMessagesAlwaysRemainVisible() throws {
        let filter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, patterns: [".*"]))
        XCTAssertFalse(filter.shouldHideMessage(text: "matching sponsored text", isSponsoredMessage: true))
        XCTAssertTrue(filter.shouldHideMessage(text: "matching ordinary text", isSponsoredMessage: false))
    }

    func testAutoDownloadFilteringUsesPatternsWhenChatRenderingFilterIsOff() throws {
        let filter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: false, patterns: ["spoiler"]))
        XCTAssertTrue(filter.shouldPreventAutomaticDownload(text: "spoiler ahead", isSponsoredMessage: false))
        XCTAssertFalse(filter.shouldPreventAutomaticDownload(text: "spoiler ahead", isSponsoredMessage: true))
        XCTAssertFalse(filter.shouldPreventAutomaticDownload(text: "ordinary message", isSponsoredMessage: false))
    }

    func testRejectsInvalidAndUnsafeExpressions() {
        XCTAssertThrowsError(try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: ["("]))) { error in
            XCTAssertEqual(error as? AyuGramLocalFilterError, .invalidPattern)
        }
        XCTAssertThrowsError(try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: ["(.+)+"]))) { error in
            XCTAssertEqual(error as? AyuGramLocalFilterError, .unsafePattern)
        }
        XCTAssertThrowsError(try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: ["(a|aa)+"]))) { error in
            XCTAssertEqual(error as? AyuGramLocalFilterError, .unsafePattern)
        }
        XCTAssertThrowsError(try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: ["(a)\\1"]))) { error in
            XCTAssertEqual(error as? AyuGramLocalFilterError, .unsafePattern)
        }
    }

    func testAllowsNonGreedyPatternsWithoutNestedRepetition() throws {
        let filter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, patterns: ["a.+?b"]))
        XCTAssertTrue(filter.shouldHideMessage(text: "a text b", isSponsoredMessage: false))
    }

    func testBoundsPatternCountLengthAndMessageLength() throws {
        XCTAssertThrowsError(try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: Array(repeating: "x", count: 33)))) { error in
            XCTAssertEqual(error as? AyuGramLocalFilterError, .tooManyPatterns)
        }
        XCTAssertThrowsError(try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: [String(repeating: "x", count: 129)]))) { error in
            XCTAssertEqual(error as? AyuGramLocalFilterError, .patternTooLong)
        }

        let filter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, patterns: ["x"]))
        XCTAssertFalse(filter.shouldHideMessage(text: "x" + String(repeating: "a", count: 4096), isSponsoredMessage: false))
    }

    func testRejectsEmptyPatterns() {
        XCTAssertThrowsError(try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: [""]))) { error in
            XCTAssertEqual(error as? AyuGramLocalFilterError, .emptyPattern)
        }
    }
}
