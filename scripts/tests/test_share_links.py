"""iOS share links resolve to the real reel URL."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from lib.instagram_urls import extract_instagram_urls  # noqa: E402
from lib.parse import parse_instagram_url  # noqa: E402

RESOLVED = "https://www.instagram.com/reel/Dg5BhgpAI1Y/?jplx=abc"


class ShareLinkTests(unittest.TestCase):
    def test_share_link_resolves_to_reel(self) -> None:
        with mock.patch("lib.parse.resolve_share_url", return_value=RESOLVED) as resolve:
            ref = parse_instagram_url("https://www.instagram.com/share/BAT3LekSug")
        resolve.assert_called_once()
        self.assertEqual(ref.shortcode, "Dg5BhgpAI1Y")
        self.assertEqual(ref.url, "https://www.instagram.com/reel/Dg5BhgpAI1Y/")

    def test_share_reel_form(self) -> None:
        with mock.patch("lib.parse.resolve_share_url", return_value=RESOLVED):
            ref = parse_instagram_url("https://www.instagram.com/share/reel/BAT3LekSug/")
        self.assertEqual(ref.shortcode, "Dg5BhgpAI1Y")

    def test_extract_finds_share_links(self) -> None:
        with mock.patch("lib.parse.resolve_share_url", return_value=RESOLVED):
            urls = extract_instagram_urls("Jingle bell rock tab https://www.instagram.com/share/BAT3LekSug")
        self.assertEqual(urls, ["https://www.instagram.com/reel/Dg5BhgpAI1Y/"])


if __name__ == "__main__":
    unittest.main()
