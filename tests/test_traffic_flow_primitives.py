import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import traffic_flow_primitives as tf


class TestTrafficFlowPrimitives(unittest.TestCase):
    def test_t1_lwr(self):
        r = tf.eval_t1_lwr_shockwave_mirror(seed=42)
        self.assertIn(r["verdict"], ("SURVIVED", "FALSIFIED"))

    def test_t2_stern(self):
        r = tf.eval_t2_stern_string_damper(seed=42)
        self.assertIn(r["verdict"], ("SURVIVED", "FALSIFIED"))

    def test_t4_braess_exact(self):
        r = tf.eval_t4_braess_lolo_gate(seed=42)
        self.assertEqual(r["T4A_wardrop_30_networks"]["tp"], 15)
        self.assertEqual(r["T4A_wardrop_30_networks"]["fp"], 0)
        self.assertEqual(r["T4B_real_atlas_lanes"]["correct"], 5)

    def test_evidence_zero_private_paths(self):
        raw = (ROOT / "evidence" / "traffic_flow_primitives_results.json").read_text(encoding="utf-8")
        self.assertNotIn("/home/", raw)
        d = json.loads(raw)
        self.assertEqual(d["scorecard"]["T4_BRAESS_LOLO_LANE_CLOSURE_GATE"], "SURVIVED")


if __name__ == "__main__":
    unittest.main()
