"""Parse Instagram post/reel URLs into a canonical URL and shortcode."""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

SHORTCODE_RE = re.compile(r"^[A-Za-z0-9_-]+$")
PATH_RE = re.compile(
    r"^/(?:p|reel|reels|tv)/(?P<shortcode>[A-Za-z0-9_-]+)/?",
    re.IGNORECASE,
)
SHARE_PATH_RE = re.compile(r"^/share/(?:(?:p|reel|reels|tv)/)?[A-Za-z0-9_-]+/?$", re.IGNORECASE)
# A full browser UA gets a 200 login page; a bare one gets the 302 to the reel.
SHARE_USER_AGENT = "Mozilla/5.0"


@dataclass(frozen=True)
class InstagramRef:
    url: str
    shortcode: str


def parse_instagram_url(raw: str) -> InstagramRef:
    text = (raw or "").strip()
    if not text:
        raise ValueError("Instagram URL is empty")

    if SHORTCODE_RE.match(text) and "/" not in text:
        shortcode = text
        url = f"https://www.instagram.com/p/{shortcode}/"
        return InstagramRef(url=url, shortcode=shortcode)

    parsed = urlparse(text)
    host = (parsed.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if host not in {"instagram.com", "instagr.am"}:
        raise ValueError(f"Not an Instagram URL: {raw}")

    if SHARE_PATH_RE.match(parsed.path or ""):
        return parse_instagram_url(resolve_share_url(text))

    match = PATH_RE.match(parsed.path or "")
    if not match:
        raise ValueError(f"Could not find a post/reel shortcode in: {raw}")

    shortcode = match.group("shortcode")
    kind = "reel" if "/reel" in (parsed.path or "").lower() else "p"
    url = f"https://www.instagram.com/{kind}/{shortcode}/"
    return InstagramRef(url=url, shortcode=shortcode)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


def resolve_share_url(url: str, timeout: float = 20.0) -> str:
    """Follow an iOS share link (instagram.com/share/CODE) to its /reel/ or /p/ URL.

    Redirects are followed by hand so the first hop that is a post or reel wins.
    """
    opener = urllib.request.build_opener(_NoRedirect)
    current = url
    for _ in range(5):
        request = urllib.request.Request(current, headers={"User-Agent": SHARE_USER_AGENT})
        try:
            response = opener.open(request, timeout=timeout)
            response.close()
            break
        except urllib.error.HTTPError as exc:
            location = exc.headers.get("Location") if exc.code in {301, 302, 303, 307, 308} else None
            if not location:
                raise ValueError(f"Could not resolve Instagram share link {url}: HTTP {exc.code}") from exc
            current = urllib.parse.urljoin(current, location)
            if PATH_RE.match(urlparse(current).path or ""):
                return current
        except OSError as exc:
            raise ValueError(f"Could not resolve Instagram share link {url}: {exc}") from exc
    raise ValueError(f"Share link did not lead to a post or reel: {url}")
