import copy
import json
import tempfile
import unittest
from pathlib import Path

from experiments.adaptive_20.audit_stop_gate_e07 import run_audit, write_csv


ROOT = Path(__file__).resolve().parents[1]
E05 = ROOT / "evaluation_results" / "adaptive_20" / "E05_20260814"


def frozen_payloads():
    return [
        json.loads((E05 / f"repeat_{repeat}.json").read_text(encoding="utf-8"))
        for repeat in (1, 2)
    ]


class AuditStopGateE07Test(unittest.TestCase):
    def test_frozen_e05_d_arm_has_expected_visible_dispositions(self):
        report, cases = run_audit(frozen_payloads())
        self.assertEqual(report["representative_disposition_counts"], {
            "escalate_positive_risk": 8,
            "escalate_unresolved_risk": 8,
            "stop_complete": 16,
        })
        self.assertEqual(report["repeat_signature_mismatches"], [])
        self.assertEqual(
            report["regular_stops_with_known_hidden_surface_divergence"], 8
        )
        self.assertEqual(len(cases), 64)
        self.assertFalse(report["diagnostic_threshold_selected"])
        self.assertFalse(report["dynamic_stopping_effect_estimated"])
        self.assertFalse(report["model_called"])

    def test_data_boundary_flag_is_fail_closed(self):
        payloads = frozen_payloads()
        broken = copy.deepcopy(payloads)
        broken[0]["internal_holdout_used"] = True
        with self.assertRaises(ValueError):
            run_audit(broken)

    def test_case_csv_uses_lf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.csv"
            write_csv(path, [{"a": "x", "b": "y"}])
            self.assertEqual(path.read_bytes(), b"a,b\nx,y\n")


if __name__ == "__main__":
    unittest.main()
