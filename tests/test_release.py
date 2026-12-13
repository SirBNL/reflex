from pathlib import Path
import unittest

from tools.compare_results import deterministic
from tools.render_readme import artifacts as readme_artifacts
import verify


class ReleaseGate(unittest.TestCase):
    def test_preserve_legacy_and_inventory(self):
        actual = verify.inventory()
        verify.validate_legacy(actual)
        for path in ("reflex_lab/r3.py", "docs/R2-architecture.md", "reports/R2.json"):
            with self.assertRaises(SystemExit):
                verify.validate_legacy(dict(actual, **{path: "changed"}))
        manifest = (Path(verify.ROOT) / "manifest.json").read_bytes()
        for path in ("reflex_decisions/sdk.py", "reports/V1.json"):
            with self.assertRaises(SystemExit):
                verify.validate(manifest, {k: v for k, v in actual.items() if k != path})

    def test_compare_does_not_ignore_charges_or_sample_count(self):
        data = {"sdk": {"n": 3, "mean_us": 4.2}, "audits": 1}
        self.assertEqual(deterministic(data), {"sdk": {"n": 3}, "audits": 1})

    def test_readme_artifacts_match_sources(self):
        for path, expected in readme_artifacts().items():
            with self.subTest(path=path):
                self.assertEqual((verify.ROOT / path).read_text(encoding="utf-8"), expected)
