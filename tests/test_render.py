import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

from content_factory import build_plan, render
from content_factory.contracts import transition_project, validate
from content_factory.voice import VoiceError, word_times

SOURCE = "# Demo\n## Uno\nLa **red** conecta cada **nodo**.\n## Dos\nEl sistema repite el ciclo."


def words(text, step=0.5):
    return [{"text": word, "t": index * step} for index, word in enumerate(text.split())]


def fake_voice(seconds):
    def synthesize(texts, folder, **options):
        return {"voice": "x", "clips": [
            {"path": folder / f"{i}.wav", "end": end, "words": words(text)}
            for i, (text, end) in enumerate(zip(texts, seconds, strict=True), 1)
        ]}
    return synthesize


class HelperTests(unittest.TestCase):
    def test_allocate(self):
        self.assertEqual(render.allocate([9.5, 8, 7], [10, 10, 10]), [10, 10, 10])
        self.assertEqual(render.allocate([12.1, 5, 5], [10, 10, 10]), [15, 8, 7])
        self.assertIsNone(render.allocate([20, 10.5], [15, 15]))

    def test_word_times(self):
        self.assertEqual(
            word_times("Hola, a/b fin", [[0, 0.1], [6, 0.5], [8, 0.7]]),
            [{"text": "Hola,", "t": 0.1}, {"text": "a/b", "t": 0.5}, {"text": "fin", "t": 0.5}],
        )

    def test_captions_and_subtitles(self):
        lines = render.captions(words("Los edificios cambian, pero la dirección no. Supercalifragilisticoespialidoso va"))
        self.assertEqual([" ".join(w["text"] for w in line) for line in lines], [
            "Los edificios cambian,", "pero la dirección no.", "Supercalifragilisticoespialidoso", "va",
        ])
        scene = {"captions": lines, "seconds": 10, "speech_end": 9.8}
        text = render.subtitles([scene, scene])
        self.assertIn("00:00:04,000 --> 00:00:10,000\nva", text)
        self.assertIn("5\n00:00:10,000 --> 00:00:11,500\nLos edificios cambian,", text)

    def test_key_terms(self):
        terms = render.key_terms(words("La red conecta redes y cada nodo rápidamente."), "Uno", SOURCE)
        self.assertEqual([term["text"] for term in terms], ["red", "nodo"])
        terms = render.key_terms(words("El sistema repite el ciclo de Demo."), "Dos", SOURCE, "Demo")
        self.assertEqual([term["text"] for term in terms], ["sistema", "repite", "ciclo"])
        self.assertEqual(render.key_terms(words("Uno."), "Uno", SOURCE), [])


class ProductionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name) / "v.mp4"
        self.project = transition_project(build_plan(SOURCE, duration_seconds=30), "approved")
        for name in ("draw_frames", "_ffmpeg"):
            patcher = mock.patch.object(render, name)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)
        for name, value in (("_find", "ffmpeg"), ("find_browser", "chrome")):
            patcher = mock.patch.object(render, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def produce(self, seconds, project=None):
        with mock.patch.object(render.local_voice, "synthesize", fake_voice(seconds)):
            return render.make_video(project or self.project, self.output)

    def test_success(self):
        project, notes = self.produce([12, 12])
        self.assertEqual((validate(project), project["state"], notes), ([], "in_review", []))
        self.assertEqual([job["artifacts"] for job in project["jobs"]], [["v.wav"], ["v.mp4", "v.srt"]])
        self.assertEqual(self.draw_frames.call_args.args[0]["frames"], 900)

    def test_60_seconds(self):
        project = transition_project(build_plan(SOURCE, duration_seconds=60), "approved")
        self.produce([20, 20], project)
        self.assertEqual(self.draw_frames.call_args.args[0]["frames"], 1800)

    def test_second_production_and_adjusted_scenes(self):
        project, _ = self.produce([12, 12])
        project, notes = self.produce([18, 5], transition_project(project, "approved"))
        self.assertEqual(validate(project), [])
        self.assertEqual([job["id"] for job in project["jobs"]], ["voice-1", "edit-1", "voice-2", "edit-2"])
        self.assertEqual([job["script_version"] for job in project["jobs"]], [1, 1, 2, 2])
        self.assertEqual(sum(scene["duration_seconds"] for scene in project["script"]["scenes"]), 30)
        self.assertEqual(len(notes), 1)

    def test_warns_about_silence(self):
        self.assertIn("La voz ocupa 4 de 30 s", self.produce([2, 2])[1][0])

    def test_failures_are_recorded(self):
        project, _ = self.produce([20, 20])
        self.assertEqual((validate(project), project["state"]), ([], "failed"))
        self.assertEqual([job["state"] for job in project["jobs"]], ["failed", "cancelled"])
        self.assertIn("no cabe en 30 s", project["jobs"][0]["error"])
        self.draw_frames.side_effect = render.RenderError("sin fotogramas")
        project, _ = self.produce([12, 12])
        self.assertEqual([job["state"] for job in project["jobs"]], ["succeeded", "failed"])
        with mock.patch.object(render.local_voice, "synthesize", side_effect=VoiceError("sin voz")):
            project, _ = render.make_video(self.project, self.output)
        self.assertEqual(project["jobs"][0]["error"], "sin voz")

    def test_command_requires_approval(self):
        path = self.output.with_suffix(".json")
        path.write_text(json.dumps(build_plan(SOURCE, duration_seconds=30)), encoding="utf-8")
        with mock.patch("sys.argv", ["render", str(path)]), self.assertRaisesRegex(SystemExit, "--approve"):
            render.main()
        with mock.patch("sys.argv", ["render", str(path), "--approve"]), redirect_stdout(StringIO()), \
                mock.patch.object(render.local_voice, "synthesize", fake_voice([12, 12])):
            render.main()
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["state"], "in_review")


class DrawingTests(unittest.TestCase):
    def test_every_template_and_format(self):
        try:
            browser = render.find_browser()
        except render.RenderError as error:
            self.skipTest(str(error))
        terms = [{"text": "</script> término extremadamente largo", "t": 0.1}, {"text": "red", "t": 0.2}]
        line = [{"text": "Hola", "t": 0.1}, {"text": "mundo", "t": 0.3}]
        scenes = [{"heading": "Encabezado muy largo " * 9, "seconds": 1, "speech_end": 0.9,
                   "terms": terms if index < 3 else [], "captions": [line]} for index in range(4)]
        for width, height in render.SIZES.values():
            with self.subTest(width=width, height=height), tempfile.TemporaryDirectory() as folder:
                render.draw_frames({"title": "T " * 60, "width": width, "height": height, "fps": 2, "frames": 8,
                                    "workers": 2, "scenes": scenes}, Path(folder), browser)
                images = sorted(Path(folder).iterdir())
                self.assertEqual(len(images), 8)
                self.assertTrue(all(image.read_bytes()[:2] == b"\xff\xd8" for image in images))


if __name__ == "__main__":
    unittest.main()
