"""Bloodshot as an OmniRender backend. Skips when the CLI isn't installed (BLOODSHOT_BIN)."""
import os, tempfile, unittest
import numpy as np
from omnirender.engines import ENGINES
from studio3d import bloodshot as B


@unittest.skipIf(B.check(), "Bloodshot CLI not installed")
class T(unittest.TestCase):
    def test_registered(self):
        self.assertIn("bloodshot", ENGINES)

    def test_split_frames(self):
        got = {}
        ENGINES["bloodshot"].render({"film": "copper_relay"}, {"width": 320, "height": 180}, {}, [0, 45, 90],
                                     lambda i, im: got.__setitem__(i, im), lambda: False)
        self.assertEqual(sorted(got), [0, 45, 90])
        self.assertEqual(got[0].shape, (180, 320, 3))

    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            import cv2
            x, _ = B.stills("copper_relay", [30], a, size=(320, 180)); y, _ = B.stills("copper_relay", [30], b, size=(320, 180))
            self.assertTrue(np.array_equal(cv2.imread(x[30]), cv2.imread(y[30])))

    def test_stop(self):
        got = {}
        ENGINES["bloodshot"].render({"film": "copper_relay"}, {"width": 320, "height": 180}, {}, [0, 1], lambda i, im: got.__setitem__(i, im), lambda: True)
        self.assertEqual(got, {})

    def test_unknown_film(self):
        with self.assertRaises(ValueError):
            B.stills("not_a_film", [0], tempfile.mkdtemp())


    @unittest.skipUnless(os.environ.get("BLOODSHOT_FFMPEG_DIR") and os.environ.get("TEST_CLIPS"), "needs FFmpeg 8 and TEST_CLIPS")
    def test_timeline_picture_and_sound(self):
        import subprocess
        d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); pj = os.path.join(d, "p.json"); mj = os.path.join(d, "m.json"); out = os.path.join(d, "cut.mp4")
        B.timeline(os.environ["TEST_CLIPS"].split(":"), pj); B.master(pj, mj)
        r = B.project_render(mj, out, engine="ffmpeg")
        s = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", out], capture_output=True, text=True, env=B._env()).stdout
        self.assertIn("video", s); self.assertIn("audio", s)


if __name__ == "__main__":
    unittest.main()
