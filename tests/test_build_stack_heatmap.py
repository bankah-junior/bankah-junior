import unittest
from datetime import datetime, timezone
from xml.etree import ElementTree
from unittest.mock import patch

from scripts import build_stack_heatmap


class StackHeatmapTests(unittest.TestCase):
    def test_detects_languages_technologies_and_workflow_files(self):
        found = build_stack_heatmap.detect_technologies(
            ["src/App.tsx", ".github/workflows/ci.yml", "Dockerfile", "pubspec.yaml"],
            '{"dependencies":{"react":"18","tailwindcss":"3","express":"5"}}',
        )

        self.assertIn(("LANGUAGES", "TypeScript"), found)
        self.assertIn(("FRONTEND & MOBILE", "React"), found)
        self.assertIn(("FRONTEND & MOBILE", "Tailwind"), found)
        self.assertIn(("FRONTEND & MOBILE", "Flutter"), found)
        self.assertIn(("BACKEND & APIs", "Express"), found)
        self.assertIn(("CLOUD & DEVOPS", "GitHub Actions"), found)
        self.assertIn(("CLOUD & DEVOPS", "Docker"), found)

    def test_json_files_do_not_count_as_javascript(self):
        found = build_stack_heatmap.detect_technologies(["data/package.json"], "")

        self.assertNotIn(("LANGUAGES", "JavaScript"), found)
        self.assertIn(("BACKEND & APIs", "Node.js"), found)

    def test_empty_repository_tree_is_skipped_but_other_conflicts_fail(self):
        repo = {"owner": {"login": "example"}, "name": "empty", "default_branch": "main"}
        empty_error = build_stack_heatmap.GitHubAPIError(409, "Git Repository is empty.")
        with patch.object(build_stack_heatmap, "api_json", side_effect=empty_error):
            self.assertEqual(build_stack_heatmap.repository_tree(repo), [])

        conflict = build_stack_heatmap.GitHubAPIError(409, "Conflict")
        with patch.object(build_stack_heatmap, "api_json", side_effect=conflict):
            with self.assertRaises(build_stack_heatmap.GitHubAPIError):
                build_stack_heatmap.repository_tree(repo)

    def test_rendered_themes_are_valid_svg(self):
        now = datetime(2026, 12, 23, tzinfo=timezone.utc)
        counts = {
            ("LANGUAGES", "TypeScript"): {
                "repos": 4, "recent": 2, "this_year": 3, "old": True,
            },
        }

        for theme in build_stack_heatmap.THEMES.values():
            with self.subTest(theme=theme["bg"]):
                svg = build_stack_heatmap.render_svg(theme, 4, counts, now)
                root = ElementTree.fromstring(svg)
                self.assertIn("4 repositories", root.find("{http://www.w3.org/2000/svg}title").text)
                self.assertIn("TypeScript", svg)
                self.assertIn("4 repos scanned", svg)


if __name__ == "__main__":
    unittest.main()
