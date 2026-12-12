import json
import unittest

import verify


class FrozenBaseline(unittest.TestCase):
    def setUp(self):
        self.manifest = (verify.ROOT / "manifest.json").read_bytes()
        self.inventory = json.loads(self.manifest)
        self.inventory.update(dict.fromkeys(verify.EDITABLE | verify.R2, "r2"))

    def test_only_milestone_files_mutable(self):
        verify.validate(self.manifest, self.inventory)
        for path in json.loads(self.manifest).keys() - verify.EDITABLE:
            with self.subTest(path=path), self.assertRaises(SystemExit):
                verify.validate(self.manifest, dict(self.inventory, **{path: "changed"}))

    def test_manifest_and_unexpected_files(self):
        with self.assertRaises(SystemExit):
            verify.validate(self.manifest + b" ", self.inventory)
        with self.assertRaises(SystemExit):
            verify.validate(self.manifest, dict(self.inventory, **{"reflex_lab/candidate.py": "new"}))
        del self.inventory["reports/R2.json"]
        with self.assertRaises(SystemExit):
            verify.validate(self.manifest, self.inventory)
