import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from experiments.adaptive_20.collect_prefix_trajectories_e07 import (
    collect_case_trajectory,
)
from experiments.adaptive_20.runtime_adapters_e07 import (
    AdaptiveDoctorE07Adapter,
    DeterministicPatientE07Adapter,
    FrozenVerifierContract,
    FrozenVerifierE07Adapter,
    canonical_mapping_sha256,
)
from src.llm.llm_tools_api import DoctorCost, PatientCost


class FakePolicy:
    def __init__(self, statistics, *, deadline=2):
        self.statistics = statistics
        self.risk_override = True
        self.risk_screen_deadline = deadline
        self.risk_stage = "pending"
        self.risk_screened = False
        self.risk_final_status = None
        self.asked_topics = set()
        self.question_count = 0
        self.last_topic = None
        self.min_questions = 3
        self._ordinary = iter(("sleep", "function", "mania", "anxiety", "psychosis"))

    def posterior(self):
        confidence = min(0.9, 0.6 + 0.04 * self.question_count)
        return {"F32": confidence, "F41": 1.0 - confidence}

    def information_gain(self, topic):
        return 0.08 if topic not in self.asked_topics else 0.0

    def observe_open_intake(self, response):
        self.question_count += 1
        self.asked_topics.add("depression")

    def observe(self, response):
        self.question_count += 1
        if self.last_topic == "risk_screen":
            self.risk_screened = True
            self.asked_topics.add("risk")
            if response.startswith("没有"):
                self.risk_final_status = "negative"
                self.risk_stage = "closed_negative"
            else:
                self.risk_final_status = "positive"
                self.risk_stage = "closed_positive"
        elif self.last_topic:
            self.asked_topics.add(self.last_topic)

    def select(self):
        if not self.risk_screened and self.question_count >= 1:
            self.last_topic = "risk_screen"
            self.risk_stage = "screen_selected"
            return "risk_screen", {
                "reason_code": "risk_deadline",
                "selected_topic": "risk_screen",
            }
        topic = next(self._ordinary, None)
        self.last_topic = topic
        return topic, {
            "reason_code": "max_information_gain" if topic else "candidate_exhausted",
            "selected_topic": topic,
        }


class FakeDoctor:
    def __init__(self, statistics, *, deadline=2):
        self.policy = FakePolicy(statistics, deadline=deadline)
        self.turn_index = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.rendered = []

    def get_token_usage(self):
        return self.prompt_tokens, self.completion_tokens

    def _render(self, topic, dialogue):
        self.rendered.append((topic, tuple(dialogue)))
        self.prompt_tokens += 3
        self.completion_tokens += 2
        return f"请说明{topic}？"


class FakePatient:
    def __init__(self):
        self._experiment_seed = 7
        self._turn_index = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0

    def get_token_usage(self):
        return self.prompt_tokens, self.completion_tokens

    def patient_response_gen(self, topic, dialogue, question):
        self._turn_index += 1
        # Simulate generation plus Patient V3's post-processing call.
        self.prompt_tokens += 5
        self.completion_tokens += 1
        self.prompt_tokens += 2
        self.completion_tokens += 1
        answer = "没有。" if topic == "risk_screen" else f"回答{topic}。"
        return answer, 0.0, None, ""


class FakeVerifier:
    def __init__(self, result=None, *, max_workers=1):
        self.max_workers = max_workers
        self.result = result or {
            "prediction": "Depression",
            "content": "<box>Depression</box>",
            "reasoning": "evaluation reasoning",
            "prompt": "frozen verifier prompt",
            "tokens": (11, 3),
        }
        self.calls = []

    def verify_single(self, dialogue, classification_type):
        self.calls.append((dialogue, classification_type))
        return dict(self.result)


class RuntimeAdaptersE07Test(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.stats = {
            "training_samples": 830,
            "priors": {"F32": 0.6, "F41": 0.4},
            "likelihoods": {},
            "topics": {
                topic: {} for topic in (
                    "depression", "risk", "sleep", "function", "mania",
                    "anxiety", "psychosis",
                )
            },
        }
        self.stats_path = Path(self.tempdir.name) / "stats.json"
        self.stats_path.write_text(
            json.dumps(self.stats, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )
        self.file_sha = hashlib.sha256(self.stats_path.read_bytes()).hexdigest()
        self.canonical_sha = canonical_mapping_sha256(self.stats)

    def doctor_adapter(self, doctor=None, **kwargs):
        doctor = doctor or FakeDoctor(self.stats)
        return AdaptiveDoctorE07Adapter(
            doctor,
            stats_path=self.stats_path,
            expected_file_sha256=self.file_sha,
            expected_canonical_sha256=self.canonical_sha,
            enforce_component_identity=False,
            **kwargs,
        )

    def test_doctor_rejects_wrong_stats_and_deadline(self):
        with self.assertRaisesRegex(ValueError, "file SHA"):
            AdaptiveDoctorE07Adapter(
                FakeDoctor(self.stats),
                stats_path=self.stats_path,
                expected_file_sha256="0" * 64,
                expected_canonical_sha256=self.canonical_sha,
                enforce_component_identity=False,
            )
        with self.assertRaisesRegex(ValueError, "q2"):
            self.doctor_adapter(FakeDoctor(self.stats, deadline=3))

    def test_frozen_production_stats_match_embedded_hashes(self):
        from experiments.adaptive_20.runtime_adapters_e07 import (
            EXPECTED_STATS_CANONICAL_SHA256,
            EXPECTED_STATS_FILE_SHA256,
        )

        path = Path(
            "experiments/adaptive_20/policy_stats_e07_fit830_candidate.json"
        )
        stats = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            EXPECTED_STATS_FILE_SHA256,
        )
        self.assertEqual(
            canonical_mapping_sha256(stats), EXPECTED_STATS_CANONICAL_SHA256
        )
        self.assertEqual(stats["training_samples"], 830)

    def test_doctor_disables_internal_stop_and_enriches_risk_trace(self):
        doctor = FakeDoctor(self.stats)
        adapter = self.doctor_adapter(doctor)
        self.assertEqual(doctor.policy.min_questions, 7)
        initial = adapter.select_after_observation("")
        self.assertEqual(initial.next_topic, "presenting_problem")
        q1 = adapter.render_question(initial.next_topic, ())
        self.assertEqual(q1.usage.total, 0)
        after_q1 = adapter.select_after_observation("最近情绪低落。")
        self.assertEqual(after_q1.next_topic, "risk_screen")
        self.assertFalse(after_q1.diagnostic_stop_eligible)
        self.assertIn("posterior", after_q1.raw_trace)
        adapter.render_question(after_q1.next_topic, ())
        after_q2 = adapter.select_after_observation("没有。")
        self.assertTrue(after_q2.diagnostic_stop_eligible)

    def test_patient_requires_deterministic_markers_and_counts_both_calls(self):
        class NondeterministicPatient:
            def get_token_usage(self):
                return 0, 0

            def patient_response_gen(self, *args):
                return "回答。",

        with self.assertRaisesRegex(ValueError, "_experiment_seed"):
            DeterministicPatientE07Adapter(
                NondeterministicPatient(), enforce_component_identity=False
            )
        adapter = DeterministicPatientE07Adapter(
            FakePatient(), enforce_component_identity=False
        )
        answer = adapter.answer_question("sleep", "睡眠如何？", ())
        self.assertEqual(answer.usage.prompt_tokens, 7)
        self.assertEqual(answer.usage.completion_tokens, 2)

    def test_cost_classes_track_local_tokens_and_reject_negative_values(self):
        for cost_cls in (DoctorCost, PatientCost):
            cost = cost_cls("Qwen3-8B")
            cost.money_cost(5, 2)
            cost.money_cost(7, 3)
            self.assertEqual(cost.get_token_usage(), (12, 5))
            self.assertEqual(cost.get_cost(), 0)
            with self.assertRaisesRegex(ValueError, "nonnegative"):
                cost.money_cost(-1, 0)

    def test_verifier_contract_errors_fail_closed_and_evidence_is_retained(self):
        with self.assertRaisesRegex(ValueError, "frozen E02c"):
            FrozenVerifierE07Adapter(
                FakeVerifier(),
                contract=FrozenVerifierContract(temperature=0.1),
                verify_runtime_wrappers=False,
            )
        with self.assertRaisesRegex(ValueError, "max_workers"):
            FrozenVerifierE07Adapter(
                FakeVerifier(max_workers=2), verify_runtime_wrappers=False
            )
        with self.assertRaisesRegex(ValueError, "greedy temperature wrapper"):
            FrozenVerifierE07Adapter(FakeVerifier())
        failing = FakeVerifier({
            "prediction": "Others", "content": "", "reasoning": "",
            "prompt": "", "tokens": (0, 0), "error": "server failure",
        })
        adapter = FrozenVerifierE07Adapter(
            failing, verify_runtime_wrappers=False
        )
        with self.assertRaisesRegex(RuntimeError, "server failure"):
            adapter.verify_prefix(("医生: 问题", "患者: 回答"))

        silent_default = FakeVerifier({
            "prediction": "Others", "content": "", "reasoning": "",
            "prompt": "frozen verifier prompt", "tokens": (1, 0),
        })
        adapter = FrozenVerifierE07Adapter(
            silent_default, verify_runtime_wrappers=False
        )
        with self.assertRaisesRegex(ValueError, "nonempty"):
            adapter.verify_prefix(("医生: 问题", "患者: 回答"))

        verifier = FakeVerifier()
        endpoint = FrozenVerifierE07Adapter(
            verifier, verify_runtime_wrappers=False
        ).verify_prefix(("医生: 问题", "患者: 回答"))
        self.assertEqual(endpoint.usage.total, 14)
        self.assertEqual(endpoint.content, "<box>Depression</box>")
        self.assertEqual(len(endpoint.prompt_sha256), 64)
        self.assertEqual(verifier.calls[0][1], "4class")

    def test_complete_collector_integration_renders_six_questions_not_q7(self):
        doctor = FakeDoctor(self.stats)
        doctor_adapter = self.doctor_adapter(doctor)
        patient_adapter = DeterministicPatientE07Adapter(
            FakePatient(), enforce_component_identity=False
        )
        verifier = FakeVerifier()
        verifier_adapter = FrozenVerifierE07Adapter(
            verifier, verify_runtime_wrappers=False
        )
        trajectory = collect_case_trajectory(
            case_id="case-001",
            truth_4class="Depression",
            select_after_observation=doctor_adapter.select_after_observation,
            render_question=doctor_adapter.render_question,
            answer_question=patient_adapter.answer_question,
            verify_prefix=verifier_adapter.verify_prefix,
            is_ordinary_topic=doctor_adapter.is_ordinary_topic,
        )
        self.assertEqual(len(trajectory.prefixes), 6)
        self.assertEqual(len(verifier.calls), 6)
        self.assertEqual(doctor.turn_index, 6)
        self.assertEqual(len(doctor.rendered), 5)  # q1 is fixed; q7 is not rendered.
        self.assertEqual(trajectory.prefixes[-1].ordinary_questions, 5)
        self.assertEqual(
            trajectory.terminal_disposition, "diagnostic_replay_candidate"
        )
        evidence = trajectory.to_dict()["prefixes"][0]["verifier_evaluation_only"]
        self.assertEqual(evidence["endpoint_tokens"], 14)
        self.assertEqual(evidence["cumulative_tokens"], 14)
        self.assertNotIn("truth_4class_evaluation_only", evidence)


if __name__ == "__main__":
    unittest.main()
