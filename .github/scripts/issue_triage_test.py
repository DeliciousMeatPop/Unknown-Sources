#!/usr/bin/env python3
"""Tests for issue_triage.py without network or GitHub: PrivateBin decryption (against an
encryption written the way the app does it), report parsing and the labels and comments chosen.

  python .github/scripts/issue_triage_test.py
"""

from __future__ import annotations

import base64
import json
import os
import sys
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import issue_triage as t  # noqa: E402

B58 = t.B58


def base58(data: bytes) -> str:
    number = int.from_bytes(data, "big")
    out = ""
    while number:
        number, digit = divmod(number, 58)
        out = B58[digit] + out
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + out


def encrypt(text: str, key: bytes, salt: bytes, nonce: bytes) -> dict:
    """What src/common/privatebin.cpp encrypt() produces."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    adata = [[base64.b64encode(nonce).decode(), base64.b64encode(salt).decode(), 100000, 256, 128, "aes", "gcm",
              "zlib"], "plaintext", 0, 0]
    derived = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=100000).derive(key)
    deflate = zlib.compressobj(6, zlib.DEFLATED, -15)
    packed = deflate.compress(json.dumps({"paste": text}).encode()) + deflate.flush()
    aad = json.dumps(adata, separators=(",", ":")).encode()
    sealed = AESGCM(derived).encrypt(nonce, packed, aad)
    return {"v": 2, "adata": adata, "ct": base64.b64encode(sealed).decode()}


REPORT = """Unknown Sources debug report
Created: 2026-12-18 10:00:00 +0000
Unknown Sources: 0.2.5.6
Game: Example Game (com.example.game)
Dev identity: {dev}
Last run: 10:00 to 10:05 (5 min)
Result: The runtime stopped unexpectedly (exit code 134).

=== Likely cause ===
The game crashed.

=== Next steps ===
- Send this report with an issue.

=== System ===
Windows 11

=== runtime-com.example.game.log (12 KiB, written 2026-12-18 10:05) ===
{log}
=== launcher.log (4 KiB, written 2026-12-18 10:05) ===
I [launcher] Launched 1234 with DEV IDENTITY (no Meta account, entitlement not checked).
"""

FORM = """### Game

Example Game

### Was the dev identity on for this game?

{answer}

### What happened

It crashed.

### Debug report

{link}
"""


def issue(answer="Yes, dev identity was on", link="https://privatebin.etisbew.website/?0123456789abcdef#abc"):
    return {"number": 1, "body": FORM.format(answer=answer, link=link), "author_association": "NONE",
            "user": {"login": "someone"}, "labels": [], "comments": 0}


class Triage(unittest.TestCase):
    def test_privatebin_round_trip(self):
        text = "Unknown Sources debug report\ncaf\u00e9 \"quoted\" \\ tab\t\n" + "line\n" * 3000
        key, salt, nonce = bytes(range(32)), bytes(range(100, 108)), bytes(range(200, 212))
        self.assertEqual(t.privatebin_decrypt(encrypt(text, key, salt, nonce), base58(key)), text)
        with self.assertRaises(Exception):
            t.privatebin_decrypt(encrypt(text, key, salt, nonce), base58(bytes(32)))

    def test_base58(self):
        self.assertEqual(t.base58_decode("112"), b"\0\0\1")
        self.assertEqual(t.base58_decode("Cn8eVZg"), b"hello")  # as tests/privatebin_test.cpp

    def test_links_found(self):
        text = "see https://privatebin.etisbew.website/?a64aa4b1a762195b#FMfY22hFSYW1ks6AM773qGPNYXfKK1R8T4Vj4BgpGL2f ok"
        self.assertEqual(t.PRIVATEBIN_RE.search(text).group(1), "a64aa4b1a762195b")
        self.assertEqual(t.DPASTE_RE.search("https://dpaste.com/FSQW639RN").group(1), "FSQW639RN")
        self.assertIsNotNone(t.ATTACHMENT_RE.search(
            "[r](https://github.com/user-attachments/files/36548761/venture-report-x.txt)"))
        self.assertIsNone(t.PRIVATEBIN_RE.search("https://evil.example/?a64aa4b1a762195b#FMfY22hFSYW1ks6AM773qG"))

    def test_parse(self):
        info = t.parse_report(REPORT.format(dev="off", log="I [xr] started"))
        self.assertEqual(info["version"], "0.2.5.6")
        self.assertEqual(info["game"], "Example Game (com.example.game)")
        self.assertFalse(info["dev"])  # launcher.log's line is about the launch, not proof for this game
        self.assertEqual(info["cause"], "The game crashed.")
        self.assertEqual(info["steps"], ["Send this report with an issue."])
        on = REPORT.format(dev="off", log="W [accounts] DEV IDENTITY active for com.example.game: local developer")
        self.assertTrue(t.parse_report(on)["dev"])  # the run's own log wins over the setting now
        self.assertTrue(t.parse_report(REPORT.format(dev="on", log=""))["dev"])
        old = "Venture debug report\nVenture: 0.2.5.4\nGame: com.example.game\n"
        self.assertTrue(t.is_report(old))
        self.assertIsNone(t.parse_report(old)["dev"])
        self.assertEqual(t.parse_report(old)["version"], "0.2.5.4")

    def test_no_report_needs_logs(self):
        labels, comment = t.plan(issue(link="."), None, None, [], "0.2.5.6")
        self.assertEqual(labels, {"needs-logs"})
        self.assertIn(t.MARKER, comment)
        self.assertIn("couldn't find a debug report", comment)

    def test_dev_off_likely_upstream_and_mismatch(self):
        labels, comment = t.plan(issue(), REPORT.format(dev="off", log=""), "L", [], "0.2.5.6")
        self.assertEqual(labels, {"likely-upstream"})
        self.assertIn("The form says it was on", comment)
        self.assertIn("Villagers654/Venture/issues", comment)

    def test_dev_on_and_outdated(self):
        report = REPORT.format(dev="on", log="").replace("Unknown Sources: 0.2.5.6", "Unknown Sources: 0.2.5.4")
        labels, comment = t.plan(issue(), report, "L", [], "0.2.5.6")
        self.assertEqual(labels, {"dev-identity", "needs-update"})
        self.assertIn("latest is 0.2.5.6", comment)

    def test_only_template_issues_from_others(self):
        self.assertTrue(t.is_bug_report(issue()))
        self.assertFalse(t.is_bug_report({**issue(), "author_association": "OWNER"}))
        self.assertFalse(t.is_bug_report({**issue(), "body": "Please rename the fork."}))
        self.assertFalse(t.is_bug_report({**issue(), "pull_request": {}}))

    def test_form_answer(self):
        self.assertEqual(t.form_answer(issue()["body"], "Was the dev identity on for this game?"),
                         "Yes, dev identity was on")
        self.assertIsNone(t.form_answer("### Debug report\n\n_No response_\n", "Debug report"))

    def test_no_em_dashes_in_comments(self):
        for labels, comment in (t.plan(issue(), None, None, [], None),
                                t.plan(issue(), REPORT.format(dev="off", log=""), "L", [], "0.3")):
            self.assertNotIn("\u2014", comment)


if __name__ == "__main__":
    unittest.main()
