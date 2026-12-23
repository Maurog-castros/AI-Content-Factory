import copy
import unittest

from content_factory import build_plan
from content_factory.contracts import (
    JOB_TRANSITIONS, PROJECT_TRANSITIONS, SCHEMA, ContractError,
    transition_job, transition_project, validate,
)

JOB = {
    "id": "job-1", "kind": "visual", "provider": "mock", "scene_id": "scene-1", "script_version": 1,
    "state": "pending", "attempts": 0, "cost": {"amount": 0, "currency": "USD"}, "error": None, "artifacts": [],
}


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.project = build_plan("# Kubernetes\n## Pods\n## Services")

    def assertProblem(self, text, *project):
        errors = validate(project[0] if project else self.project)
        self.assertTrue(any(text in error for error in errors), errors)

    def with_job(self, **changes):
        self.project["jobs"] = [{**copy.deepcopy(JOB), **changes}]

    def test_valid_project_and_job(self):
        self.assertEqual(validate(self.project), [])
        self.with_job()
        self.assertEqual(validate(self.project), [])

    def test_not_an_object(self):
        for value in (None, [], "x", 1):
            self.assertProblem("$: debe ser de tipo object", value)

    def test_structure(self):
        cases = [
            (lambda p: p.pop("brief"), "$.brief: falta"),
            (lambda p: p.update(api_key="x"), "$.api_key: campo desconocido"),
            (lambda p: p.update(schema_version=1), "$.schema_version"),
            (lambda p: p.update(requires_human_review=False), "$.requires_human_review"),
            (lambda p: p.update(id="a\n"), "$.id"),
            (lambda p: p["brief"].update(title="  "), "$.brief.title"),
            (lambda p: p["brief"].update(source="x" * 30001), "$.brief.source: supera"),
            (lambda p: p["brief"].update(duration_seconds=45), "uno de 30, 60"),
            (lambda p: p["brief"].update(duration_seconds="30"), "uno de 30, 60"),
            (lambda p: p["brief"].update(format="4:3"), "$.brief.format"),
            (lambda p: p["brief"].update(references=["ftp://x"]), "$.brief.references[0]"),
            (lambda p: p["script"]["scenes"][0].update(source_lines={"start": 3, "end": 2}), "fuera del material"),
            (lambda p: p["script"]["scenes"][0].update(source_lines={"start": 1, "end": 9}), "fuera del material"),
            (lambda p: p["script"].update(scenes=[]), "al menos 1"),
            (lambda p: p["script"].update(scenes=p["script"]["scenes"] * 7), "hasta 12"),
        ]
        for change, expected in cases:
            with self.subTest(expected):
                project = copy.deepcopy(self.project)
                change(project)
                self.assertProblem(expected, project)

    def test_scene_rules(self):
        scenes = self.project["script"]["scenes"]
        scenes[0]["duration_seconds"] -= 1
        self.assertProblem("suman 59 s")
        scenes[0]["duration_seconds"] += 1
        scenes[1]["id"] = scenes[0]["id"]
        self.assertProblem("id repetido scene-1")

    def test_job_rules(self):
        cases = [
            ({"scene_id": "otra"}, "no existe"),
            ({"scene_id": None}, "obligatorio en trabajos visuales"),
            ({"script_version": 2}, "posterior"),
            ({"state": "failed"}, ".error"),
            ({"error": "falló"}, ".error"),
            ({"state": "succeeded"}, ".artifacts"),
            ({"cost": {"amount": 1, "currency": "USD"}}, "dry-run"),
            ({"cost": {"amount": -1, "currency": "USD"}}, "mínimo 0"),
            ({"cost": {"amount": float("nan"), "currency": "USD"}}, "tipo number"),
        ]
        for changes, expected in cases:
            with self.subTest(expected):
                self.with_job(**changes)
                self.assertProblem(expected)

    def test_job_from_previous_script_may_reference_removed_scene(self):
        self.project["script"]["version"] = 2
        self.with_job(scene_id="eliminada")
        self.assertEqual(validate(self.project), [])

    def test_live_projects_may_have_cost(self):
        self.project["mode"] = "live"
        self.with_job(cost={"amount": 0.5, "currency": "USD"})
        self.assertEqual(validate(self.project), [])

    def test_every_state_has_transitions(self):
        self.assertEqual(set(SCHEMA["properties"]["state"]["enum"]), set(PROJECT_TRANSITIONS))
        self.assertEqual(set(SCHEMA["$defs"]["job"]["properties"]["state"]["enum"]), set(JOB_TRANSITIONS))
        for table in (PROJECT_TRANSITIONS, JOB_TRANSITIONS):
            self.assertLessEqual(set().union(*table.values()), set(table))

    def test_project_transitions(self):
        approved = transition_project(self.project, "approved")
        self.assertEqual((self.project["state"], approved["state"]), ("draft", "approved"))
        with self.assertRaises(ContractError):
            transition_project(self.project, "done")

    def test_blank_scene_allowed_only_in_draft(self):
        self.project["script"]["scenes"][0]["narration"] = " "
        self.assertEqual(validate(self.project), [])
        with self.assertRaises(ContractError):
            transition_project(self.project, "approved")

    def test_job_transitions(self):
        running = transition_job(JOB, "running", attempts=1)
        self.with_job(**transition_job(running, "failed", error="Tiempo agotado"))
        self.assertEqual(validate(self.project), [])
        with self.assertRaises(ContractError):
            transition_job(JOB, "succeeded")


if __name__ == "__main__":
    unittest.main()
