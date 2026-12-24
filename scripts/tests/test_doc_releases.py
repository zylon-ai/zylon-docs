"""Guard released navigation and prevent retired pre-release notices returning."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "doc_versions", Path(__file__).resolve().parents[1] / "check-doc-versions.py"
)
doc_versions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(doc_versions)

UPCOMING = {"version": "2.0 (Upcoming release)"}


class DocumentationReleaseTests(unittest.TestCase):
    def test_released_default_is_first_for_mintlify_root_navigation(self):
        doc_versions.validate_releases([
            {"version": "1.59", "default": True}, UPCOMING, {"version": "1.58"}, {"version": "1.57"},
        ])
        with self.assertRaisesRegex(AssertionError, "must be first"):
            doc_versions.validate_releases([
                UPCOMING, {"version": "1.59", "default": True}, {"version": "1.58"}, {"version": "1.57"},
            ])

    def test_invalid_labels_and_defaults_are_rejected(self):
        for versions in (
            [{"version": "1.59", "default": True}, {"version": "1.58"}, {"version": "1.57"}],
            [{"version": "1.59", "default": True}, {"version": "2.0"}, {"version": "1.58"}, {"version": "1.57"}],
            [UPCOMING | {"default": True}, {"version": "1.59"}, {"version": "1.58"}, {"version": "1.57"}],
            [{"version": "1.58", "default": True}, {"version": "1.59"}, UPCOMING, {"version": "1.57"}],
            [{"version": "1.59", "default": True}, UPCOMING, {"version": "1.58", "default": True}, {"version": "1.57"}],
            [{"version": "1.59"}, UPCOMING, {"version": "1.58"}, {"version": "1.57"}],
            [{"version": "1.59", "default": True}, UPCOMING, {"version": "2.0"}, {"version": "1.58"}, {"version": "1.57"}],
        ):
            with self.subTest(versions=versions), self.assertRaises(AssertionError):
                doc_versions.validate_releases(versions)

    def test_preview_rejects_stable_links_and_imports(self):
        path = doc_versions.ROOT / "es/v2.0/operator-manual/installation/online.mdx"
        for text in (
            "[Logging](/en/v1.59/developer-manual/logging)",
            '<Card href="/es/operator-manual/installation" />',
            'import Config from "/snippets/v1.59/es/installation/installation-config.mdx"',
        ):
            with self.subTest(text=text), self.assertRaisesRegex(AssertionError, "Cross-version"):
                doc_versions.validate_references(text, path, "v2.0")
        doc_versions.validate_references("[Logging](/en/v2.0/developer-manual/logging)", path, "v2.0")

    def test_availability_link_is_limited_to_the_matching_article(self):
        path = doc_versions.ROOT / "en/v1.57/operator-manual/backoffice/quotas.mdx"
        text = "{/* version-availability */} [1.58 guide](/en/v1.58/operator-manual/backoffice/quotas)"
        doc_versions.validate_references(text, path, "v1.57")
        with self.assertRaisesRegex(AssertionError, "Cross-version"):
            doc_versions.validate_references(text.replace("quotas", "other"), path, "v1.57")

    def test_a_page_of_one_release_has_a_page_or_a_redirect_in_the_others(self):
        articles = {"1.59": {"en/installation/legacy"}, "2.0": {"en/installation/online"}}
        redirects = {"/en/v2.0/installation/legacy": "/en/v2.0/installation/online"}
        with self.assertRaisesRegex(AssertionError, "equivalent article.*'1.59'.*en/installation/online"):
            doc_versions.validate_equivalents(articles, redirects)
        articles["1.59"].add("en/installation/online")
        doc_versions.validate_equivalents(articles, redirects)
        with self.assertRaisesRegex(AssertionError, "equivalent article.*'2.0'.*en/installation/legacy"):
            doc_versions.validate_equivalents(articles, {})

    def test_retired_notices_and_localized_prose_are_rejected(self):
        for text in ("<UpcomingRelease />", 'import Notice from "/snippets/v1.58/en/upcoming-release.mdx"',
                     "Upcoming release", "the upcoming guide", "Próxima versión"):
            with self.subTest(text=text), self.assertRaisesRegex(AssertionError, "pre-release notices"):
                doc_versions.validate_published_content(text, "fixture.mdx")
        doc_versions.validate_published_content("Read the 1.58 API migration guide.", "fixture.mdx")


if __name__ == "__main__":
    unittest.main()
