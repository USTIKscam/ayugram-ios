import datetime as dt
import unittest

from tools.create_altstore_signing_profiles import PROFILE_SUFFIXES, rewrite_profile


class RewriteProfileTests(unittest.TestCase):
    def test_remaps_app_team_bundle_and_groups(self):
        now = dt.datetime(2026, 12, 16, 12, 0, 0)
        source = {
            "ApplicationIdentifierPrefix": ["OLDTEAM123"],
            "TeamIdentifier": ["OLDTEAM123"],
            "Entitlements": {
                "application-identifier": "OLDTEAM123.org.example.app.Share",
                "com.apple.developer.team-identifier": "OLDTEAM123",
                "com.apple.security.application-groups": ["group.org.example.app"],
                "keychain-access-groups": ["OLDTEAM123.*", "com.apple.token"],
                "aps-environment": "production",
            },
            "ExpirationDate": dt.datetime(2020, 1, 1),
            "DER-Encoded-Profile": b"old signature",
        }

        result = rewrite_profile(
            source,
            bundle_id="com.example.ayugram",
            team_id="C67CF9S4VU",
            suffix=".Share",
            certificate_der=b"replacement certificate",
            now=now,
        )

        self.assertEqual(result["TeamIdentifier"], ["C67CF9S4VU"])
        self.assertEqual(result["Entitlements"]["application-identifier"], "C67CF9S4VU.com.example.ayugram.Share")
        self.assertEqual(result["Entitlements"]["com.apple.security.application-groups"], ["group.com.example.ayugram"])
        self.assertEqual(result["Entitlements"]["keychain-access-groups"], ["C67CF9S4VU.*", "com.apple.token"])
        self.assertEqual(result["Entitlements"]["aps-environment"], "development")
        self.assertEqual(result["ExpirationDate"], now + dt.timedelta(days=3650))
        self.assertEqual(result["DeveloperCertificates"], [b"replacement certificate"])
        self.assertNotIn("DER-Encoded-Profile", result)
        self.assertEqual(source["TeamIdentifier"], ["OLDTEAM123"])

    def test_pinned_profile_map_covers_source_files(self):
        expected = {
            "Telegram.mobileprovision": "",
            "Share.mobileprovision": ".Share",
            "NotificationService.mobileprovision": ".NotificationService",
            "NotificationContent.mobileprovision": ".NotificationContent",
            "Widget.mobileprovision": ".Widget",
            "Intents.mobileprovision": ".SiriIntents",
            "BroadcastUpload.mobileprovision": ".BroadcastUpload",
            "WatchApp.mobileprovision": ".watchkitapp",
            "WatchExtension.mobileprovision": ".watchkitapp.watchkitextension",
        }
        for file_name, suffix in expected.items():
            self.assertEqual(PROFILE_SUFFIXES[file_name], suffix)


if __name__ == "__main__":
    unittest.main()
