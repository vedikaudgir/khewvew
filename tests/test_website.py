from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path


_REPOSITORY = Path(__file__).resolve().parents[1]
_WEBSITE = _REPOSITORY / "website"


class _PageLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.local_assets: list[str] = []
        self.fragments: list[str] = []
        self.pet_ids: list[str] = []
        self.pet_labels: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        attributes = dict(attrs)
        if attributes.get("property") == "og:image":
            image_url = attributes.get("content", "")
            asset_path = image_url.split("/khewvew/", maxsplit=1)
            if len(asset_path) == 2:
                self.local_assets.append(asset_path[1])

        element_id = attributes.get("id")
        if element_id:
            self.ids.add(element_id)

        pet_id = attributes.get("data-pet")
        if pet_id:
            self.pet_ids.append(pet_id)
            label = attributes.get("aria-label", "")
            self.pet_labels.append(label.removeprefix("Select "))

        for attribute in ("src", "href"):
            value = attributes.get(attribute)
            if not value:
                continue
            if value.startswith("assets/"):
                self.local_assets.append(value)
            elif attribute == "href" and value.startswith("#"):
                self.fragments.append(value[1:])


def _read_page() -> tuple[str, str, _PageLinks]:
    markup = (_WEBSITE / "index.html").read_text(encoding="utf-8")
    script = (_WEBSITE / "site.js").read_text(encoding="utf-8")
    page = _PageLinks()
    page.feed(markup)
    return markup, script, page


def test_landing_page_links_and_local_assets_exist() -> None:
    _, _, page = _read_page()

    assert page.fragments
    assert set(page.fragments) <= page.ids
    assert {
        "pets",
        "little-things",
        "desktop-tour",
        "download",
    } <= page.ids
    assert {
        "assets/pets/khewvew/khewvew-idle-00.png",
        "assets/pets/momo/momo-idle-00.png",
        "assets/pets/momo/rat.png",
        "assets/pets/bobo/bobo-idle-00.png",
        "assets/pets/bobo/strawberry.png",
        "assets/pets/piku/piku-idle-00.png",
        "assets/social-card.png",
    } <= set(page.local_assets)
    assert all((_WEBSITE / asset).is_file() for asset in page.local_assets)


def test_page_showcases_exactly_the_four_selectable_pets() -> None:
    markup, script, page = _read_page()

    assert page.pet_ids == ["khewvew", "momo", "bobo", "piku"]
    assert page.pet_labels == ["KhewVew", "Momo", "Bobo", "Piku"]
    for pet_id in page.pet_ids:
        for mood in ("idle", "happy", "curious", "sleeping"):
            assert (_WEBSITE / "assets" / "pets" / pet_id / f"{pet_id}-{mood}-00.png").is_file()
    assert "window.matchMedia" in script
    assert "aria-pressed" in markup


def test_download_links_match_published_artifacts_and_state_unavailable_builds() -> None:
    markup, script, _ = _read_page()
    windows_installer = (
        "https://github.com/vedikaudgir/khewvew/releases/download/"
        "v0.1.0/KhewVew-Setup-0.1.0.exe"
    )

    assert markup.count(windows_installer) == 2
    assert "KhewVew-macos-arm64.zip" in script
    assert "KhewVew-macos-x86_64.zip" in script
    assert "Not available yet" in markup
    assert "neither app bundle is in the latest release." in markup
    assert "browser_download_url" in script
    assert "releases/latest" in script


def test_page_documents_verified_identity_and_accessibility() -> None:
    markup, _, _ = _read_page()
    workflow = (_REPOSITORY / ".github" / "workflows" / "website.yml").read_text(
        encoding="utf-8"
    )

    assert 'rel="canonical"' in markup
    assert 'property="og:image"' in markup
    assert 'name="twitter:card"' in markup
    assert 'type="application/ld+json"' in markup
    assert "No LICENSE file is included in the repository yet." in markup
    assert "vedikaudgir/khewvew/issues" in markup
    assert "macOS 13" in markup
    assert "prefers-reduced-motion" in (_WEBSITE / "styles.css").read_text(
        encoding="utf-8"
    )
    assert 'path: website' in workflow


def test_layout_uses_full_width_sections_and_responsive_pet_cards() -> None:
    markup, _, _ = _read_page()
    styles = (_WEBSITE / "styles.css").read_text(encoding="utf-8")

    assert ".section-wrap { width: 100%;" in styles
    assert ".pet-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));" in styles
    assert "@media (max-width: 960px)" in styles
    assert "@media (max-width: 365px)" in styles
    assert "appearance: none;" in styles
    assert "desktop-window" not in markup
    assert "desktop-window" not in styles
    assert "calc((100vw - 1200px) / 2)" not in styles
