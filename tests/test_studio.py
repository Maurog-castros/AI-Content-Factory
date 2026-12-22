"""Comprueba que el Studio produce proyectos que cumplen el mismo contrato que la CLI."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from content_factory.contracts import validate

HTML = Path(__file__).resolve().parents[1] / "public" / "index.html"
CASES = r"""
const base = {title: 'Demo', source: '# T\n## A\n## B\n## C', audience: 'Equipo', duration: '45', format: '16:9'};
const v1 = {schema_version: 1, id: 'abc-1', mode: 'dry-run', title: 'Viejo', audience: '', duration: 60, format: '1:1',
  source: '# V', requires_human_review: true,
  scenes: [{narration: 'editada', visual_prompt: 'x'.repeat(3000), duration_seconds: 60}]};
console.log(JSON.stringify({
  headings: buildPlan(base),
  lines: buildPlan({...base, source: 'y'.repeat(30000), audience: '  '}),
  migrated: migrateV1([v1, null, {id: 'roto'}]),
}));
"""


@unittest.skipUnless(shutil.which("node"), "Requiere Node.js")
class StudioContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = HTML.read_text(encoding="utf-8")
        code = re.search(r"/\* contract:start.*?contract:end \*/", html, re.S).group()
        run = subprocess.run(
            ["node", "-"], input=code + CASES, capture_output=True, encoding="utf-8", timeout=30
        )
        if run.returncode:
            raise AssertionError(run.stderr)
        cls.out = json.loads(run.stdout)

    def test_new_projects(self):
        for name in ("headings", "lines"):
            with self.subTest(name):
                self.assertEqual(validate(self.out[name]), [])
        self.assertEqual(len(self.out["headings"]["script"]["scenes"]), 3)

    def test_v1_drafts_are_migrated(self):
        self.assertEqual(len(self.out["migrated"]), 1)
        project = self.out["migrated"][0]
        self.assertEqual(validate(project), [])
        self.assertEqual(project["id"], "abc-1")
        self.assertEqual(project["script"]["scenes"][0]["narration"], "editada")


if __name__ == "__main__":
    unittest.main()
