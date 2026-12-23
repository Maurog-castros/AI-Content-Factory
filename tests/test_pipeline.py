import unittest
from content_factory import build_plan

class PipelineTests(unittest.TestCase):
    def test_scene_per_heading(self):
        plan = build_plan("# Kubernetes\n## Pods\n## Services")
        self.assertEqual(plan["brief"]["title"], "Kubernetes")
        self.assertEqual(len(plan["script"]["scenes"]), 2)
        self.assertTrue(plan["requires_human_review"])
        self.assertEqual(plan["mode"], "dry-run")

    def test_empty_source(self):
        with self.assertRaises(ValueError):
            build_plan("  \n")

    def test_fallback_scene(self):
        self.assertEqual(len(build_plan("# RAG")["script"]["scenes"]), 1)
    def test_deterministic_and_exact_duration(self):
        source = "# K\n" + "## T\n" * 7
        plan = build_plan(source, duration_seconds=30)
        self.assertEqual(plan, build_plan(source, duration_seconds=30))
        self.assertEqual(sum(s["duration_seconds"] for s in plan["script"]["scenes"]), 30)

    def test_rejects_invalid_options(self):
        for duration in (5, 45, 61):
            with self.assertRaises(ValueError):
                build_plan("# K", duration_seconds=duration)

if __name__ == "__main__":
    unittest.main()
