"""Comprueba que el Studio produce proyectos que cumplen el mismo contrato que la CLI."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from content_factory import build_plan
from content_factory.contracts import validate
from content_factory.ingest import parse
from tests.test_ingest import SOURCES

HTML = Path(__file__).resolve().parents[1] / "public" / "index.html"
CASES = r"""
const base = {title: 'Demo', source: '# T\n## A\n## B\n## C', audience: 'Equipo', duration: '30', format: '16:9'};
const v1 = {schema_version: 1, id: 'abc-1', mode: 'dry-run', title: 'Viejo', audience: '', duration: 60, format: '1:1',
  source: '# V', requires_human_review: true,
  scenes: [{narration: 'editada', visual_prompt: 'x'.repeat(3000), duration_seconds: 60}]};
const v2 = {...buildPlan(base), id: 'abc-2', schema_version: 2};
v2.brief.duration_seconds = 45;
v2.script.scenes.forEach(s => { s.duration_seconds = 15; });
console.log(JSON.stringify({
  headings: buildPlan(base),
  lines: buildPlan({...base, source: Array(9).fill('Un párrafo.').join('\n\n'), audience: '  '}),
  migrated: migrate([v1, null, {id: 'roto'}, v2]),
  blank: buildPlan({...base, audience: '  '}).brief.audience,
  same: [{}, {source: base.source.replaceAll('\n', '\r\n') + '\n'}, {title: ' Demo '}].map(x => sameBrief(buildPlan(base).brief, {...base, ...x})),
  blankSame: sameBrief(buildPlan({...base, audience: ''}).brief, {...base, audience: ''}),
  changed: [{title: 'Otro'}, {audience: ''}, {duration: '60'}, {format: '1:1'}, {source: base.source + '\n## D'}].map(x => sameBrief(buildPlan(base).brief, {...base, ...x})),
  parsed: SOURCES.map(s => { try { return parseSource(s); } catch (e) { return {error: e.message}; } }),
  plans: SOURCES.map(s => { try { return buildPlan({...base, source: s}).script; } catch { return null; } }),
}));
"""


@unittest.skipUnless(shutil.which("node"), "Requiere Node.js")
class StudioContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = HTML.read_text(encoding="utf-8")
        code = re.search(r"/\* contract:start.*?contract:end \*/", html, re.S).group()
        run = subprocess.run(
            ["node", "-"], input=f"{code}\nconst SOURCES = {json.dumps(SOURCES)};\n{CASES}", capture_output=True, encoding="utf-8", timeout=30
        )
        if run.returncode:
            raise AssertionError(run.stderr)
        cls.out = json.loads(run.stdout)

    def test_new_projects(self):
        for name in ("headings", "lines"):
            with self.subTest(name):
                self.assertEqual(validate(self.out[name]), [])
        self.assertEqual(len(self.out["headings"]["script"]["scenes"]), 3)

    def test_blank_audience_uses_the_visible_default(self):
        default = self.out["blank"]
        self.assertEqual(default, build_plan("# T")["brief"]["audience"])
        self.assertIn(f"Si lo dejas vacío, se usará «{default}»", HTML.read_text(encoding="utf-8"))

    def test_detects_brief_changes_after_generating(self):
        self.assertEqual(self.out["same"], [True] * 3)
        self.assertTrue(self.out["blankSame"])
        self.assertEqual(self.out["changed"], [False] * 5)

    def test_previous_drafts_are_migrated(self):
        self.assertEqual(len(self.out["migrated"]), 2)
        project = self.out["migrated"][0]
        self.assertEqual(validate(project), [])
        self.assertEqual(project["id"], "abc-1")
        self.assertEqual(project["script"]["scenes"][0]["narration"], "editada")
        project = self.out["migrated"][1]
        self.assertEqual(validate(project), [])
        self.assertEqual(project["brief"]["duration_seconds"], 60)

    def test_same_ingestion_as_cli(self):
        for source, parsed, script in zip(SOURCES, self.out["parsed"], self.out["plans"], strict=True):
            with self.subTest(source[:40]):
                try:
                    expected = parse(source)
                except ValueError as error:
                    self.assertEqual(parsed, {"error": str(error)})
                    continue
                self.assertEqual(parsed, expected)
                plan = build_plan(source, duration_seconds=30, video_format="16:9")
                self.assertEqual(script, plan["script"])


if __name__ == "__main__":
    unittest.main()
