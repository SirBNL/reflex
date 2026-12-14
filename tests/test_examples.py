from contextlib import redirect_stdout
from io import StringIO
import inspect
import json
from textwrap import dedent
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from examples import minimal, openai_compatible, structured, workflow
from reflex_decisions.__main__ import main
from tools.render import ROOT, artifacts


def cli(*args):
    with patch.object(sys, "argv", ["reflex-decisions", *args]), redirect_stdout(StringIO()) as out:
        main()
    return out.getvalue()


class Examples(unittest.TestCase):
    def test_examples_offline(self):
        with patch.object(openai_compatible, "send", side_effect=AssertionError), \
                patch.object(sys, "argv", ["example"]), redirect_stdout(StringIO()) as out:
            minimal.main()
            structured.main()
            openai_compatible.main()
        self.assertIn("automatic priority", out.getvalue())
        self.assertIn("fallback accounts\nautomatic accounts", out.getvalue())
        self.assertIn("--live", out.getvalue())
        rows = list(workflow.run())
        self.assertEqual(rows[0][2], "billing form")
        self.assertEqual(rows[-1][1:3], ("automatic", "desk form"))
        self.assertTrue(any(r[1] == "fallback" and r[-1] == "verified" for r in rows))

    def test_provider_rejects_bad_label(self):
        def broken(payload):
            return {"choices": [{"message": {"content": '{"queue":"other"}'}}]}

        with self.assertRaises(ValueError):
            structured.provider(broken, "local", {"topic": "outage"})

    def test_cli_and_transcript(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = ["--db", str(Path(tmp) / "demo.db")]
            output = cli("demo", "--non-interactive", *db)
            self.assertEqual(output, (ROOT / "reports/demo.txt").read_text())
            self.assertNotIn("\033", output)
            self.assertTrue(json.loads(cli("inspect", *db))["rules"])
            stats = json.loads(cli("stats", *db))["support.route"]
            self.assertEqual(stats["total"], stats["automatic"] + stats["fallback"])
            self.assertTrue(json.loads(cli("explain", *db))["label"])
            history = json.loads(cli("audit", *db))
            self.assertEqual(sum(r["event"] == "quarantined" for r in history), 2)

    def test_generated_assets_and_links(self):
        for path, content in artifacts().items():
            self.assertEqual((ROOT / path).read_text(), content)
        from tools.render_readme import artifacts as readme_artifacts
        for path, content in readme_artifacts().items():
            self.assertEqual((ROOT / path).read_text(), content)
        for path in (ROOT / "assets").glob("*.svg"):
            ElementTree.parse(path)
        for path in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("reports/*.md")]:
            for image in re.findall(r'(?:src|srcset)="(assets/[^"]+)"', path.read_text()):
                self.assertTrue((path.parent / image).is_file(), (path, image))
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                if not link.startswith(("https://", "#")):
                    self.assertTrue((path.parent / link).exists(), (path, link))

    def test_readme_quickstart(self):
        blocks = re.findall(r"```python\n(.*?)```", (ROOT / "README.md").read_text(), re.S)
        snippet = inspect.getsource(minimal).split('"""')[-1].strip()
        preamble, rest = snippet.split("def main():\n")
        body = dedent(rest.split('if __name__')[0]).strip()
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0].strip(), preamble.rstrip() + "\n\n" + body)
        for block in blocks:
            with redirect_stdout(StringIO()) as out:
                namespace = {}
                exec(compile(block, "README.md", "exec"), namespace)
            if block == blocks[0]:
                self.assertEqual(out.getvalue().strip(), "automatic priority")
            else:
                self.assertEqual(namespace["result"].source, "fallback")
                self.assertEqual(namespace["result"].label, "queue")
                self.assertIn("queue", out.getvalue())
        with redirect_stdout(StringIO()) as out:
            minimal.main()
        self.assertIn("automatic priority", out.getvalue())
