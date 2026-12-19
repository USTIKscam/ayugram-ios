import XCTest
@testable import AyuGramFilterModel

final class AyuGramMessageFilterTests: XCTestCase {
    func testGhostModeQuickActionPreferenceDefaultsAndBackwardCompatibleDecoding() throws {
        let defaults = AyuGramLocalFilterConfiguration()
        XCTAssertTrue(defaults.showGhostToggleInDrawer)
        let legacy = try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{\"isEnabled\":false,\"showKillButtonInDrawer\":true}".utf8))
        XCTAssertTrue(legacy.showGhostToggleInDrawer)
        var changed = defaults
        changed.showGhostToggleInDrawer = false
        let roundTrip = try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: JSONEncoder().encode(changed))
        XCTAssertFalse(roundTrip.showGhostToggleInDrawer)
    }

    func testMessageHistorySettingDefaultsOnAndCanBeDisabled() throws {
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveMessagesHistory)
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveForBots)
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveDeletedMessages)
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveFormatting)
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveReactions)
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveMedia)
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveMediaInPrivateChats)
        XCTAssertFalse(AyuGramLocalFilterConfiguration().saveMediaInPublicChannels)
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveMediaInPrivateChannels)
        XCTAssertFalse(AyuGramLocalFilterConfiguration().saveMediaInPublicGroups)
        XCTAssertTrue(AyuGramLocalFilterConfiguration().saveMediaInPrivateGroups)
        XCTAssertEqual(AyuGramLocalFilterConfiguration().deletedMessageMark, "🧹")
        XCTAssertTrue(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).saveMessagesHistory)
        XCTAssertTrue(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).saveForBots)
        XCTAssertTrue(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).saveDeletedMessages)
        XCTAssertTrue(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).saveFormatting)
        XCTAssertTrue(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).saveReactions)
        XCTAssertTrue(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).saveMedia)
        XCTAssertFalse(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).saveMediaInPublicChannels)
        XCTAssertFalse(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).saveMediaInPublicGroups)
        XCTAssertEqual(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: Data("{}".utf8)).deletedMessageMark, "🧹")
        var configuration = AyuGramLocalFilterConfiguration()
        configuration.saveMessagesHistory = false
        configuration.saveForBots = false
        configuration.saveDeletedMessages = false
        configuration.saveFormatting = false
        configuration.saveReactions = false
        let data = try JSONEncoder().encode(configuration)
        let decoded = try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: data)
        XCTAssertFalse(decoded.saveMessagesHistory)
        XCTAssertFalse(decoded.saveForBots)
        XCTAssertFalse(decoded.saveDeletedMessages)
        XCTAssertFalse(decoded.saveFormatting)
        XCTAssertFalse(decoded.saveReactions)
        var markedConfiguration = decoded
        markedConfiguration.deletedMessageMark = "🗑️"
        let markedData = try JSONEncoder().encode(markedConfiguration)
        XCTAssertEqual(try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: markedData).deletedMessageMark, "🗑️")
    }

    func testSponsoredMessagesAreHiddenLocallyByDefaultAndCanBeShown() throws {
        let defaultFilter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration())
        XCTAssertTrue(defaultFilter.shouldHideMessage(text: "Sponsored", isSponsoredMessage: true, isChatMessage: true))
        XCTAssertFalse(defaultFilter.shouldPreventAutomaticDownload(text: "Sponsored", isSponsoredMessage: true))

        let visibleFilter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(hideSponsoredMessages: false))
        XCTAssertFalse(visibleFilter.shouldHideMessage(text: "Sponsored", isSponsoredMessage: true, isChatMessage: true))
        XCTAssertFalse(defaultFilter.shouldHideMessage(text: "Ordinary message", isSponsoredMessage: false, isChatMessage: true))
    }

    func testFilterConfigurationPersistsPerAccount() {
        let suiteName = "AyuGramFilterTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suiteName)!
        defer { defaults.removePersistentDomain(forName: suiteName) }
        let first = AyuGramLocalFilterStore(accountPeerId: 100, defaults: defaults)
        let second = AyuGramLocalFilterStore(accountPeerId: 200, defaults: defaults)
        let configuration = AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, caseInsensitive: false, patterns: ["spoiler"], editedMessageLabel: "Modified", automaticallyScheduleMessages: true, sendOnlinePackets: false, sendReadPackets: false, sendUploadProgress: false, sendOfflinePacketAfterOnline: true, markReadAfterSend: false, deletedMessageMark: "🗑️")
        var changedAccountKey: String?
        let observer = NotificationCenter.default.addObserver(forName: .ayuGramLocalFilterConfigurationDidChange, object: nil, queue: nil) { notification in
            changedAccountKey = notification.object as? String
        }
        defer { NotificationCenter.default.removeObserver(observer) }

        XCTAssertTrue(first.save(configuration))
        XCTAssertEqual(changedAccountKey, "ayugram.localFilters.100")
        XCTAssertEqual(first.load(), configuration)
        XCTAssertFalse(first.load().sendOnlinePackets)
        XCTAssertFalse(first.load().sendReadPackets)
        XCTAssertFalse(first.load().sendUploadProgress)
        XCTAssertTrue(first.load().sendOfflinePacketAfterOnline)
        XCTAssertFalse(first.load().markReadAfterSend)
        XCTAssertEqual(first.loadEditedMessageLabel(), "Modified")
        XCTAssertEqual(second.load(), AyuGramLocalFilterConfiguration())
        XCTAssertNil(second.loadEditedMessageLabel())
    }

    func testFiltersAreDisabledByDefault() throws {
        let filter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(patterns: ["spoiler"]))
        XCTAssertFalse(filter.shouldHideMessage(text: "spoiler", isSponsoredMessage: false))
    }

    func testClearingFiltersPreservesEditedMessageLabel() {
        var configuration = AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, caseInsensitive: false, patterns: ["spoiler"], editedMessageLabel: "Modified", automaticallyScheduleMessages: true, sendOnlinePackets: false, sendReadPackets: false, sendUploadProgress: false, sendOfflinePacketAfterOnline: true, markReadAfterSend: false)
        configuration.clearMessageFilters()
        XCTAssertFalse(configuration.isEnabled)
        XCTAssertFalse(configuration.filterChatMessages)
        XCTAssertTrue(configuration.caseInsensitive)
        XCTAssertTrue(configuration.patterns.isEmpty)
        XCTAssertEqual(configuration.editedMessageLabel, "Modified")
        XCTAssertTrue(configuration.automaticallyScheduleMessages)
        XCTAssertFalse(configuration.sendOnlinePackets)
        XCTAssertFalse(configuration.sendReadPackets)
        XCTAssertFalse(configuration.sendUploadProgress)
        XCTAssertTrue(configuration.sendOfflinePacketAfterOnline)
        XCTAssertFalse(configuration.markReadAfterSend)
    }

    func testOlderSavedConfigurationsDecodeWithSchedulingDisabled() throws {
        let data = Data(#"{"isEnabled":true,"filterChatMessages":false,"caseInsensitive":true,"patterns":["test"],"editedMessageLabel":null}"#.utf8)
        let configuration = try JSONDecoder().decode(AyuGramLocalFilterConfiguration.self, from: data)
        XCTAssertTrue(configuration.isEnabled)
        XCTAssertEqual(configuration.patterns, ["test"])
        XCTAssertFalse(configuration.automaticallyScheduleMessages)
        XCTAssertTrue(configuration.sendOnlinePackets)
        XCTAssertTrue(configuration.sendReadPackets)
        XCTAssertTrue(configuration.sendUploadProgress)
        XCTAssertFalse(configuration.sendOfflinePacketAfterOnline)
        XCTAssertTrue(configuration.markReadAfterSend)
    }

    func testCombinedGhostModeMatchesAndroidFlags() {
        var configuration = AyuGramLocalFilterConfiguration()
        XCTAssertFalse(configuration.isGhostModeActive)
        configuration.setGhostMode(true)
        XCTAssertTrue(configuration.isGhostModeActive)
        XCTAssertFalse(configuration.sendReadPackets)
        XCTAssertFalse(configuration.sendOnlinePackets)
        XCTAssertFalse(configuration.sendUploadProgress)
        XCTAssertTrue(configuration.sendOfflinePacketAfterOnline)

        configuration.sendReadPackets = true
        XCTAssertFalse(configuration.isGhostModeActive)
        configuration.setGhostMode(false)
        XCTAssertTrue(configuration.sendReadPackets)
        XCTAssertTrue(configuration.sendOnlinePackets)
        XCTAssertTrue(configuration.sendUploadProgress)
        XCTAssertFalse(configuration.sendOfflinePacketAfterOnline)
    }

    func testLikelyOfflineProfileIndicatorMatchesAndroidCondition() {
        var configuration = AyuGramLocalFilterConfiguration()
        XCTAssertFalse(configuration.isLikelyOfflineInProfile)

        configuration.sendReadPackets = false
        XCTAssertTrue(configuration.isLikelyOfflineInProfile)

        configuration.sendReadPackets = true
        configuration.sendOfflinePacketAfterOnline = true
        XCTAssertTrue(configuration.isLikelyOfflineInProfile)
    }

    func testLocalPremiumIsOptInAndRoundTripsPerAccount() throws {
        XCTAssertFalse(AyuGramLocalFilterConfiguration().localPremium)
        let suiteName = "AyuGramLocalPremiumTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suiteName)!
        defer { defaults.removePersistentDomain(forName: suiteName) }
        let store = AyuGramLocalFilterStore(accountPeerId: 1234, defaults: defaults)
        var configuration = store.load()
        configuration.localPremium = true
        XCTAssertTrue(store.save(configuration))
        XCTAssertTrue(store.load().localPremium)
        XCTAssertFalse(AyuGramLocalFilterStore(accountPeerId: 5678, defaults: defaults).load().localPremium)
    }

    func testAccountCleanupRemovesOnlyThatAccountsAyuGramData() throws {
        let suiteName = "AyuGramAccountCleanupTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suiteName)!
        defer { defaults.removePersistentDomain(forName: suiteName) }
        let accountPeerId: Int64 = 123456
        let otherAccountPeerId: Int64 = 654321
        let store = AyuGramLocalFilterStore(accountPeerId: accountPeerId, defaults: defaults)
        var configuration = store.load()
        configuration.localPremium = true
        XCTAssertTrue(store.save(configuration))
        let mediaKey = "ayugram.localMediaHistory.\(accountPeerId).cloud_1"
        let otherMediaKey = "ayugram.localMediaHistory.\(otherAccountPeerId).cloud_2"
        defaults.set(["stale-path"], forKey: mediaKey)
        defaults.set(["preserved-path"], forKey: otherMediaKey)

        let root = FileManager.default.temporaryDirectory.appendingPathComponent("AyuGramAccountCleanupTests.\(UUID().uuidString)", isDirectory: true)
        let accountDirectory = root.appendingPathComponent("\(accountPeerId)", isDirectory: true)
        let mediaFile = accountDirectory.appendingPathComponent("media/archived.bin")
        try FileManager.default.createDirectory(at: mediaFile.deletingLastPathComponent(), withIntermediateDirectories: true)
        try Data([1, 2, 3]).write(to: mediaFile)
        defer { try? FileManager.default.removeItem(at: root) }

        store.clearAccountData(mediaRoot: root)

        XCTAssertNil(defaults.data(forKey: "ayugram.localFilters.\(accountPeerId)"))
        XCTAssertNil(defaults.object(forKey: mediaKey))
        XCTAssertEqual(defaults.stringArray(forKey: otherMediaKey), ["preserved-path"])
        XCTAssertFalse(FileManager.default.fileExists(atPath: accountDirectory.path))
        XCTAssertFalse(store.load().localPremium)
        XCTAssertFalse(try XCTUnwrap(store.loadMessageFilter()).shouldHideMessage(text: "x", isSponsoredMessage: false))
    }

    func testMediaArchiveWriteFromBeforeClearIsRejected() {
        let suiteName = "AyuGramMediaArchiveGenerationTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suiteName)!
        defer { defaults.removePersistentDomain(forName: suiteName) }
        let accountPeerId: Int64 = 1234567
        let store = AyuGramLocalFilterStore(accountPeerId: accountPeerId, defaults: defaults)
        let generation = store.mediaArchiveWriteGeneration()
        var writeWasInvoked = false
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("AyuGramMediaArchiveGenerationTests.\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: root) }

        store.clearArchivedMedia(mediaRoot: root)
        let wasCurrent = store.performMediaArchiveWrite(generation: generation) {
            writeWasInvoked = true
        }

        XCTAssertFalse(wasCurrent)
        XCTAssertFalse(writeWasInvoked)
        XCTAssertNil(defaults.string(forKey: "ayugram.localMediaHistoryGeneration.\(accountPeerId)"))
    }

    func testMediaArchiveWriteRunsForCurrentGeneration() {
        let suiteName = "AyuGramMediaArchiveCurrentGenerationTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suiteName)!
        defer { defaults.removePersistentDomain(forName: suiteName) }
        let store = AyuGramLocalFilterStore(accountPeerId: 7654321, defaults: defaults)
        let generation = store.mediaArchiveWriteGeneration()
        var writeWasInvoked = false

        let wasCurrent = store.performMediaArchiveWrite(generation: generation) {
            writeWasInvoked = true
        }

        XCTAssertTrue(wasCurrent)
        XCTAssertTrue(writeWasInvoked)
    }

    func testAutomaticSchedulingPolicyPreservesExplicitScheduleAndSkipsSecretChats() {
        XCTAssertEqual(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: nil, enabled: true, isSecretChat: false, isScheduledMessagesView: false, now: 1_000), 1_011)
        XCTAssertEqual(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: nil, enabled: true, isSecretChat: false, isScheduledMessagesView: false, now: 1_000, delaySeconds: 21), 1_021)
        XCTAssertEqual(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: nil, enabled: true, isSecretChat: false, isScheduledMessagesView: false, now: 1_000, delaySeconds: 26), 1_026)
        XCTAssertEqual(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: nil, enabled: true, isSecretChat: false, isScheduledMessagesView: false, now: 1_000, delaySeconds: 4), 1_011)
        XCTAssertEqual(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: 1_500, enabled: true, isSecretChat: false, isScheduledMessagesView: false, now: 1_000), 1_500)
        XCTAssertNil(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: nil, enabled: true, isSecretChat: true, isScheduledMessagesView: false, now: 1_000))
        XCTAssertNil(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: nil, enabled: true, isSecretChat: false, isScheduledMessagesView: true, now: 1_000))
        XCTAssertNil(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: nil, enabled: false, isSecretChat: false, isScheduledMessagesView: false, now: 1_000))
        XCTAssertEqual(AyuGramScheduledMessagePolicy.effectiveScheduleTime(requestedTime: nil, enabled: true, isSecretChat: false, isScheduledMessagesView: false, now: Int32.max), Int32.max)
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

    func testGroupedMessageFilterMatchesAnyAlbumCaption() throws {
        let filter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, patterns: ["blocked"]))
        XCTAssertTrue(filter.shouldHideMessage(texts: ["first caption", "blocked caption"], isSponsoredMessage: false, isChatMessage: true))
        XCTAssertFalse(filter.shouldHideMessage(texts: ["first caption", "another caption"], isSponsoredMessage: false, isChatMessage: true))
    }

    func testSponsoredMessagesAlwaysRemainVisible() throws {
        let filter = try AyuGramMessageFilter(configuration: AyuGramLocalFilterConfiguration(isEnabled: true, filterChatMessages: true, patterns: [".*"], hideSponsoredMessages: false))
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
