from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path


_WEBSITE = Path(__file__).resolve().parents[1] / "website"


class _PageLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.local_assets: list[str] = []
        self.fragments: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        attributes = dict(attrs)
        element_id = attributes.get("id")
        if element_id:
            self.ids.add(element_id)

        for attribute in ("src", "href"):
            value = attributes.get(attribute)
            if not value:
                continue
            if value.startswith("assets/"):
                self.local_assets.append(value)
            elif attribute == "href" and value.startswith("#"):
                self.fragments.append(value[1:])


def test_landing_page_links_and_local_character_assets_exist() -> None:
    page = _PageLinks()
    page.feed((_WEBSITE / "index.html").read_text(encoding="utf-8"))

    assert page.fragments
    assert set(page.fragments) <= page.ids
    assert {
        "about",
        "features",
        "privacy",
        "how-it-works",
        "gallery",
        "download",
    } <= page.ids
    assert {
        "assets/idle.png",
        "assets/happy.png",
        "assets/curious.png",
        "assets/sleeping.png",
        "assets/eating.png",
    } <= set(page.local_assets)
    assert all((_WEBSITE / asset).is_file() for asset in page.local_assets)


def test_download_controls_require_a_published_release_asset() -> None:
    markup = (_WEBSITE / "index.html").read_text(encoding="utf-8")
    script = (_WEBSITE / "site.js").read_text(encoding="utf-8")

    assert 'data-download-button disabled' in markup
    assert "releases/latest" in script
    assert "KhewVew-Setup-" in script
    assert "KhewVew-macos-" in script
    assert "installer.browser_download_url" in script
    assert "Choose a macOS build" in script
    assert "Apple Silicon (arm64) or Intel (x86_64)" in script
