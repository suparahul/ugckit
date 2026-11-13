#!/usr/bin/env python3
"""The offline test of two reaction-hook rules (ported from the factory). Free: no generation,
no network. Not shipped.

    python3 tests/reaction-hook/run.py

  - the hook text of a reaction hook stays up at least 3 s and its reading time, and into the
    second beat: a refusal in video_plan.py and in bridge.py (2026-10-23);
  - the first frame of a reaction on the motion or animate route is an edit of the clip's own
    first frame, the pose picture (shots.py edit_base, 2026-10-30).
"""
import os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(os.path.dirname(os.path.dirname(HERE)), "template", "scripts")
sys.path.insert(0, os.path.join(T, "planning"))
sys.path.insert(0, os.path.join(T, "character"))
import video_plan  # noqa: E402
import bridge  # noqa: E402
import shots  # noqa: E402

HOOK = "Bringing my cat home tomorrow and I just found this??"   # 10 words: 3.3 s to read


def plan(end=4.0, channel="reaction"):
    return {
        "format": {"length_s": 6.0},
        "editorial": {"recipe_id": "discovery_demo", "app_presence": "result", "lane": "discovery",
                      "filming_format": "hook_to_demo", "hook": {"channel": channel}},
        "beats": [{"id": "b1", "start_s": 0, "end_s": 2.0}, {"id": "b2", "start_s": 2.0, "end_s": 6.0}],
        "overlays": [{"id": "o1", "role": "hook", "text": HOOK, "start_s": 0, "end_s": end, "placement": "top"}],
    }


def contract_bad(p):
    out = video_plan.Out(quiet=True)
    video_plan.check_contract(p, out)
    return [m for m in out.bad if "overlay o1" in m]


def held(p):
    return bridge.hook_hold(p, p["beats"], p["overlays"], p["editorial"], bridge.BEAT_TOL_S)


class HookHold(unittest.TestCase):
    def test_a_long_enough_hook_into_the_second_beat_passes(self):
        self.assertEqual(held(plan(4.0)), [])
        self.assertFalse(any("reaction hook" in m for m in contract_bad(plan(4.0))))

    def test_a_short_hook_is_refused(self):
        p = plan(3.0)            # 3 s, but 10 words need 3.3 s
        self.assertTrue(any("stays up 3.3 s" in why for _, why in held(p)))
        self.assertTrue(any("stays up 3.3 s" in m for m in contract_bad(p)))

    def test_a_hook_that_ends_with_the_reaction_is_refused(self):
        p = plan(2.0)
        self.assertTrue(any("continues into the" in why for _, why in held(p)))
        self.assertTrue(any("continues into the second" in m for m in contract_bad(p)))

    def test_another_hook_keeps_the_note(self):
        p = plan(2.0, channel="text_visual")
        self.assertEqual(held(p), [])
        self.assertFalse(any("reaction hook" in m for m in contract_bad(p)))


class EditBase(unittest.TestCase):
    PLAN = {"handle": "@t"}

    def shot(self, **kw):
        s = {"segment_type": "X", "motion_copy": {"route": "motion"},
             "keyframe_references": [{"kind": "hero", "file": "hero.png"},
                                     {"kind": "pose_frame", "file": "segments/01-x/source/first-frame.png"}]}
        s.update(kw)
        return s

    def test_the_pose_picture_is_the_base_by_default(self):
        b = shots.edit_base("v", self.PLAN, self.shot())
        self.assertTrue(b.endswith("segments/01-x/source/first-frame.png"))

    def test_false_turns_it_off_and_other_shots_have_none(self):
        self.assertIsNone(shots.edit_base("v", self.PLAN, self.shot(keyframe_base=False)))
        self.assertIsNone(shots.edit_base("v", self.PLAN, self.shot(segment_type="T")))
        self.assertIsNone(shots.edit_base("v", self.PLAN, self.shot(motion_copy={"route": "written"})))

    def test_a_named_base_wins(self):
        b = shots.edit_base("v", self.PLAN, self.shot(keyframe_base="keyframes/base.png"))
        self.assertTrue(b.endswith("keyframes/base.png"))


if __name__ == "__main__":
    unittest.main()
