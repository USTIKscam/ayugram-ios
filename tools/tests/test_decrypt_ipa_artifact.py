import unittest

from tools.decrypt_ipa_artifact import normalize_openssl_passphrase


class OpenSSLPassphraseTests(unittest.TestCase):
    def test_strips_file_line_ending(self):
        self.assertEqual(normalize_openssl_passphrase(b"secret\n"), b"secret")
        self.assertEqual(normalize_openssl_passphrase(b"secret\r\n"), b"secret")

    def test_keeps_passphrase_without_line_ending(self):
        self.assertEqual(normalize_openssl_passphrase(b"secret"), b"secret")


if __name__ == "__main__":
    unittest.main()
