import pytest

from tools.apply_ios_overlay import set_main_app_display_name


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
