#!/usr/bin/env python3
"""The offline test of the demo layout (demo_layout, 2026-10-23): a motion-designed demo after a
reaction hook sits in a drawn phone frame by default, with free space above it for the hook text;
full_screen is a choice. Free: no generation, no network, no ffmpeg. Not shipped.

    python3 tests/demo-layout/run.py
"""
import copy, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "template")
sys.path.insert(0, os.path.join(ROOT, "scripts", "character"))
import demo  # noqa: E402
import assemble  # noqa: E402


def plan():
    """A reaction hook of two beats: a 2 s silent reaction, then a motion-designed demo."""
    return {
        "beats": [
            {"id": "b1", "start_s": 0, "end_s": 2.0, "framing": "face", "app_on_screen": False},
            {"id": "b2", "start_s": 2.0, "end_s": 5.0, "framing": "app_screen", "app_on_screen": True,
             "screen_id": "s1", "viewer_must": "read", "demo_source": "motion_design", "demo_source_reason": "no recording",
             "screen_story": {"screens": ["Chat"], "rebuilt_from": ["app:src/Chat.tsx"], "fit": "pad",
                              "steps": [{"at_s": 0, "screen": "Chat", "action": "appear", "target": None, "shows": ["Ready"]}]}},
        ],
        "hero_strings": {"s1": "Ready"},
        "editorial": {"hook": {"channel": "reaction"}},
    }


def has(msgs, *parts):
    return any(all(p in m for p in parts) for m in msgs)


class DemoLayout(unittest.TestCase):
    def test_the_demo_after_a_reaction_is_framed_by_default(self):
        p = plan()
        self.assertEqual(demo.layout_of(p, p["beats"][1]), "phone_frame")
        st = demo.segment_story(p, ["b2"])
        self.assertEqual((st["fit"], st.get("layout")), ("screen", "phone_frame"))
        self.assertEqual(demo.segment_layout(p, ["b2"]), "phone_frame")

    def test_full_screen_is_a_choice(self):
        p = plan()
        p["beats"][1]["demo_layout"] = "full_screen"
        self.assertEqual(demo.layout_of(p, p["beats"][1]), "full_screen")
        st = demo.segment_story(p, ["b2"])
        self.assertEqual(st["fit"], "pad")
        self.assertNotIn("layout", st, "a full-screen story is the one its render was made from")

    def test_other_videos_keep_the_full_screen_default(self):
        p = plan()
        p["editorial"]["hook"]["channel"] = "text_visual"
        self.assertEqual(demo.layout_of(p, p["beats"][1]), "full_screen")
        self.assertIsNone(demo.layout_of(p, p["beats"][0]))
        self.assertIsNone(demo.segment_layout(p, ["b1"]))
        q = plan()
        q["editorial"]["hook"]["channel"] = "text_visual"
        q["beats"][1]["demo_layout"] = "phone_frame"
        self.assertEqual(demo.segment_story(q, ["b2"])["layout"], "phone_frame")

    def test_a_segment_has_one_layout(self):
        p = plan()
        b3 = copy.deepcopy(p["beats"][1])
        b3.update({"id": "b3", "start_s": 5.0, "end_s": 6.0, "demo_layout": "full_screen"})
        p["beats"].append(b3)
        self.assertEqual(demo.segment_layout(p, ["b2", "b3"]), "mixed")

    def test_the_layout_is_checked(self):
        def check(b):
            bad = []
            demo.check_beat(ROOT, plan(), b, {}, bad.append, lambda m: None, screens={"Chat": "Ready"})
            return bad
        b = copy.deepcopy(plan()["beats"][1])
        self.assertEqual(check(b), [])
        b["demo_layout"] = "corner"
        self.assertTrue(has(check(b), "demo_layout 'corner'"))
        b["demo_layout"] = "phone_in_hand"
        self.assertTrue(has(check(b), "demo_layout 'phone_in_hand'"), "the hand plate is not in UGC Kit")
        b["demo_layout"], b["framing"] = "phone_frame", "hands_only"
        self.assertTrue(has(check(b), "demo_layout is the layout of a full-screen demo"))
        b = copy.deepcopy(plan()["beats"][1])
        b.update({"demo_source": "recording", "screen_story": None, "demo_layout": "phone_frame"})
        self.assertTrue(has(check(b), "demo_layout belongs to demo_source motion_design"))

    def test_the_phone_frame_leaves_room_for_the_hook(self):
        sw, sh, sx, sy, bw, bh, bx, by = assemble.framed_geometry([1080, 2338])
        self.assertGreaterEqual(by, int(assemble.PHONE_TOP * assemble.H) - 1, "free space above the phone")
        self.assertLessEqual(by + bh, assemble.H)
        self.assertAlmostEqual(sh / sw, 2338 / 1080, delta=0.01)
        self.assertEqual((sx - bx, sy - by), (assemble.BEZEL, assemble.BEZEL))
        k = sw / 1080
        self.assertEqual(assemble.framed_rect([1080, 2338], [0, 0, 1080, 100]), [sx, sy, sw, round(100 * k)])


if __name__ == "__main__":
    unittest.main()
