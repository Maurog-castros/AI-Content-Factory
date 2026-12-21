import unittest
from content_factory import build_plan

class PipelineTests(unittest.TestCase):
    def test_scene_per_heading(self):
        plan = build_plan("# Kubernetes\n## Pods\n## Services")
        self.assertEqual(plan["title"], "Kubernetes")
        self.assertEqual(len(plan["scenes"]), 2)
        self.assertTrue(plan["requires_human_review"])
        self.assertEqual(plan["mode"], "dry-run")

    def test_empty_source(self):
        with self.assertRaises(ValueError):
            build_plan("  \n")

    def test_fallback_scene(self):
        self.assertEqual(len(build_plan("# RAG")["scenes"]), 1)

if __name__ == "__main__":
    unittest.main()
