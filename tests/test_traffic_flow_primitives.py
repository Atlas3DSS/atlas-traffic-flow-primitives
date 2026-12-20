"""Unit tests for V1/V2 traffic-flow primitive falsification suites."""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import traffic_flow_primitives as tf  # noqa: E402
import traffic_remake_v2 as tf2  # noqa: E402


class TestTrafficFlowPrimitives(unittest.TestCase):
    """Verify deterministic behavior and evidence integrity for V1 and V2."""

    def test_t1_lwr(self) -> None:
        """Verify T1 LWR mirror returns a valid verdict."""
        res = tf.eval_t1_lwr_shockwave_mirror(seed=42)
        self.assertIn(res["verdict"], ("SURVIVED", "FALSIFIED"))

    def test_t2_stern(self) -> None:
        """Verify T2 Stern 1-in-12 damper returns a valid verdict."""
        res = tf.eval_t2_stern_string_damper(seed=42)
        self.assertIn(res["verdict"], ("SURVIVED", "FALSIFIED"))

    def test_t4_braess_exact(self) -> None:
        """Verify T4 Braess LOLO gate gets 15/15 TP, 0 FP, and 5/5 Atlas."""
        res = tf.eval_t4_braess_lolo_gate(seed=42)
        self.assertEqual(res["T4A_wardrop_30_networks"]["tp"], 15)
        self.assertEqual(res["T4A_wardrop_30_networks"]["fp"], 0)
        self.assertEqual(res["T4B_real_atlas_lanes"]["correct"], 5)

    def test_t1_v2_and_t2_v2_parity_with_evidence(self) -> None:
        """Verify V2 standalone evaluations reproduce sealed evidence JSON."""
        ev_v2 = json.loads(
            (ROOT / "evidence" / "traffic_remake_v2_results.json").read_text(
                encoding="utf-8"
            )
        )
        t1_v2 = tf2.eval_t1_v2_lwr_with_deadband(seed=20261219)
        t2_v2 = tf2.eval_t2_v2_well_switch(seed=20261219)
        self.assertEqual(t1_v2, ev_v2["primitives"]["T1_V2"])
        self.assertEqual(t2_v2, ev_v2["primitives"]["T2_V2"])

    def test_v1_standalone_parity_with_evidence(self) -> None:
        """Verify V1 standalone evaluations reproduce sealed evidence JSON."""
        ev_v1 = json.loads(
            (
                ROOT / "evidence" / "traffic_flow_primitives_results.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(
            tf.eval_t1_lwr_shockwave_mirror(seed=20261219),
            ev_v1["primitives"]["T1"],
        )
        self.assertEqual(
            tf.eval_t2_stern_string_damper(seed=20261219),
            ev_v1["primitives"]["T2"],
        )
        self.assertEqual(
            tf.eval_t4_braess_lolo_gate(seed=20261219),
            ev_v1["primitives"]["T4"],
        )

    def test_evidence_zero_private_paths(self) -> None:
        """Verify sealed V1/V2 evidence JSONs contain zero private paths."""
        v1_raw = (
            ROOT / "evidence" / "traffic_flow_primitives_results.json"
        ).read_text(encoding="utf-8")
        v2_raw = (
            ROOT / "evidence" / "traffic_remake_v2_results.json"
        ).read_text(encoding="utf-8")
        self.assertNotIn("/home/", v1_raw)
        self.assertNotIn("/home/", v2_raw)
        v1_data = json.loads(v1_raw)
        v2_data = json.loads(v2_raw)
        self.assertEqual(
            v1_data["scorecard"]["T4_BRAESS_LOLO_LANE_CLOSURE_GATE"],
            "SURVIVED",
        )
        self.assertEqual(
            v2_data["scorecard"]["T2_V2_STRING_GAIN_WELL_SWITCH"],
            "SURVIVED",
        )
        self.assertEqual(
            v2_data["scorecard"]["T3_V2_VL_O1_HASH_DECODE_M81"],
            "SURVIVED",
        )


if __name__ == "__main__":
    unittest.main()
