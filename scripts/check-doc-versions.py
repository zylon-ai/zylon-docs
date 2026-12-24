#!/usr/bin/env python3
"""Check that navigation, links, and snippets stay in their version."""
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
RELEASES = ("1.57", "1.58", "1.59", "2.0")
DEFAULT_RELEASE = "1.59"
UPCOMING_RELEASE = "2.0"
UPCOMING_BADGES = {"en": "Upcoming release", "es": "Próxima versión"}
RELEASE_NOTICE = re.compile(
    r"UpcomingRelease|upcoming-release|upcoming (?:release|version|documentation|guide)|próxima versión",
    re.IGNORECASE,
)
SECTION_LANDINGS = {
    "changelog", "operator-manual", "operator-manual/configuration",
    "operator-manual/configuration/features", "operator-manual/configuration/observability",
    "operator-manual/installation", "operator-manual/instance-hardening",
    "operator-manual/knowledge-base", "operator-manual/auditability-ai-safety",
}


def pages(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "pages":
                for item in value:
                    if isinstance(item, str):
                        yield item
                    else:
                        yield from pages(item)
            else:
                yield from pages(value)
    elif isinstance(node, list):
        for item in node:
            yield from pages(item)


def validate_releases(versions):
    labels = [version["version"] for version in versions]
    expected = {f"{v} (Upcoming release)" if v == UPCOMING_RELEASE else v for v in RELEASES}
    assert len(labels) == len(set(labels)) and set(labels) == expected, ("Unexpected release labels", labels)
    defaults = [version["version"] for version in versions if version.get("default") is True]
    assert defaults == [DEFAULT_RELEASE], ("Incorrect default release", defaults)
    assert labels[0] == DEFAULT_RELEASE, "Default release must be first for Mintlify root navigation"


def validate_published_content(text, path):
    assert not RELEASE_NOTICE.search(text), ("Published docs must not contain pre-release notices", path)


def normalize_redirect_path(value):
    """Mintlify production treats a terminal /index as its directory path."""
    path = unquote(urlsplit(value).path).rstrip("/") or "/"
    return path.removesuffix("/index") or "/"


def validate_normalized_redirects(redirects):
    normalized = {}
    for source, destination in redirects.items():
        source_path = normalize_redirect_path(source)
        target_path = normalize_redirect_path(destination)
        assert source_path != target_path, ("Self redirect after path normalization", source, destination)
        if source_path in normalized:
            assert normalized[source_path] == target_path, ("Conflicting normalized redirect sources", source)
        normalized[source_path] = target_path
    for source, destination in normalized.items():
        assert destination not in normalized, ("Normalized redirect chain or cycle", source, destination)


def validate_equivalents(articles, redirects):
    """The version menu opens the same path in the other release: a page there, or a redirect where it went away."""
    every = set().union(*articles.values())
    for release, own in articles.items():
        missing = sorted(page for page in every - own if "/" + page.replace("/", f"/v{release}/", 1) not in redirects)
        assert not missing, ("Every page needs an equivalent article, availability page or redirect", release, missing)


def validate_references(text, path, slug):
    relative = path.relative_to(ROOT)
    lang = relative.parts[0]
    allowed = set()
    # The 1.57 upgrade guide deliberately pins its original preset list.
    if relative.as_posix() == f"{lang}/{slug}/changelog/guides/1-57-0.mdx":
        presets = f"/{lang}/v1.57/operator-manual/ai-presets/presets"
        assert presets in text, path
        allowed.add(presets)
    # Availability pages may link to the same topic in the release that added it.
    if "version-availability" in text:
        topic = "/".join(relative.with_suffix("").parts[2:])
        allowed.update(f"/{lang}/v{release}/{topic}" for release in RELEASES)

    for target in re.findall(r"""(?:\]\(|href=["'])(/(?:en|es)(?:/[^)"'\s]*)?)(?=[)"'\s])""", text):
        route = urlsplit(target).path
        if route not in allowed:
            assert route.startswith((f"/en/{slug}/", f"/es/{slug}/")), ("Cross-version link", path, target)

    # The frozen 1.57 installation snippets predate versioned directories.
    prefix = "/snippets/" if slug == "v1.57" else f"/snippets/{slug}/"
    for snippet in re.findall(r"""from ["'](/snippets/[^"']+)["']""", text):
        assert snippet.startswith((prefix + "en/", prefix + "es/")), ("Cross-version snippet", path, snippet)
        assert (ROOT / snippet.lstrip("/")).is_file(), (path, snippet)


def main():
    config = json.loads((ROOT / "docs.json").read_text())
    navigation = config["navigation"]
    if "products" in navigation:
        navigation = next(product for product in navigation["products"] if product["product"] == "Zylon")
    versions = navigation["versions"]
    validate_releases(versions)
    counts = {}
    snippet_count = 0
    articles = {}
    for version in versions:
        release = version["version"].removesuffix(" (Upcoming release)")
        slug = "v" + release
        references = list(pages(version))
        for page in references:
            assert any(page.startswith(f"{lang}/{slug}/") for lang in ("en", "es")), page
            assert (ROOT / (page + ".mdx")).is_file(), ("Navigation must match the canonical source filename", page)
        expected = {
            path.relative_to(ROOT).as_posix().removesuffix(".mdx").removesuffix("/index")
            for lang in ("en", "es")
            for path in (ROOT / lang / slug).rglob("*.mdx")
        }
        assert not (expected - set(references)), ("Unregistered pages lose version context", expected - set(references))
        for lang in ("en", "es"):
            base = f"{lang}/{slug}"
            home = (ROOT / base / "overview.mdx").read_text()
            assert f'href="/{base}/developer-manual/get-started/intro-to-zylon"' in home, base
            for path in (ROOT / base).rglob("*.mdx"):
                text = path.read_text()
                if release == UPCOMING_RELEASE and path == ROOT / base / "changelog/overview.mdx":
                    badge = f">{UPCOMING_BADGES[lang]}</Badge>"
                    assert badge in text.partition("</Update>")[0], ("Missing upcoming release badge", path)
                    text = text.replace(badge, "", 1)
                validate_published_content(text, path)
                validate_references(text, path, slug)
            snippet_dir = ROOT / "snippets" / lang if slug == "v1.57" else ROOT / "snippets" / slug / lang
            for path in snippet_dir.rglob("*.mdx"):
                text = path.read_text()
                validate_published_content(text, path)
                validate_references(text, path, slug)
                snippet_count += 1
        assert len(references) == len(set(references)), "Duplicate canonical navigation references"
        assert not any(page.endswith("/index") for page in references), "Navigation must use canonical paths"
        counts[release] = len(references)
        articles[release] = {page.replace(f"/{slug}/", "/", 1) for page in references}

    redirects = {entry["source"]: entry["destination"] for entry in config["redirects"]}
    assert len(redirects) == len(config["redirects"]), "Duplicate redirect sources"
    validate_normalized_redirects(redirects)
    validate_equivalents(articles, redirects)
    for lang in ("en", "es"):
        for release in RELEASES:
            root = f"/{lang}/v{release}"
            for source in (root, root + "/index"):
                assert redirects.get(source) == root + "/overview", ("Missing version home", source)
            presets = root + "/operator-manual/ai-presets"
            assert redirects.get(presets) == presets + "/presets", ("Missing preset list", presets)
            for section in SECTION_LANDINGS:
                old = f"/{lang}/v{release}/{section}"
                for source in (old, old + "/index"):
                    assert redirects.get(source) == old + "/overview", ("Section bookmark must reach its overview", source)
    for source, destination in redirects.items():
        target = ROOT / destination.lstrip("/")
        assert target.with_suffix(".mdx").is_file() or (target / "index.mdx").is_file(), (source, destination)
    for lang in ("en", "es"):
        for path in (ROOT / lang / "v1.57").rglob("*.mdx"):
            relative = path.relative_to(ROOT / lang / "v1.57").as_posix().removesuffix(".mdx")
            legacy = relative.removesuffix("/overview")
            if legacy not in SECTION_LANDINGS:
                legacy = relative
            old = "/" + lang + "/" + legacy
            # Unversioned bookmarks follow the default release.
            assert redirects.get(old) == "/" + lang + "/v" + DEFAULT_RELEASE + "/" + relative, old

    entries = ", ".join(f"{release}: {counts[release]}" for release in RELEASES)
    print(f"OK: navigation entries ({entries}); default {DEFAULT_RELEASE}; "
          f"{sum(counts.values())} pages, {snippet_count} snippets; {len(redirects)} redirects.")


if __name__ == "__main__":
    main()
