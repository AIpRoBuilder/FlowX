import importlib.util
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "F1Scorer.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("F1Scorer.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("F1Scorer_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _evaluation(qa_id, candidate, golden, judgment="correct"):
    return {
        "qa_id": qa_id,
        "question": "q",
        "answer": candidate,
        "refined_answer": candidate,
        "optional_answer": candidate,
        "qa_type": "definition",
        "candidate_answer": candidate,
        "candidate_source": "refined_answer",
        "golden_document_answer": golden,
        "evidence_sentences": [],
        "grounding_score": 1.0,
        "judgment": judgment,
        "matched_key_points": [],
        "missed_key_points": [],
        "precision": 1.0,
        "recall": 1.0,
        "f1": 1.0,
        "reason": "reason",
    }


def _run(evaluations):
    upstream = StepRunOutput(
        card={},
        derived={"evaluations": evaluations, "evaluation_count": len(evaluations), "judgment_counts": {}, "accuracy": 1.0},
    )
    node = NODE.F1Scorer()
    return node.process_input("", {"AnswerEvaluator": upstream}, {})


def test_identity():
    node = NODE.F1Scorer
    assert node.STEP_ID == "F1Scorer"
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["AnswerEvaluator"]
    assert node.INPUT_REQUIRED is False


def test_perfect_match_scores_one():
    output = _run([_evaluation("qa-001", "一种把检索结果作为上下文的方法", "一种把检索结果作为上下文的方法")])
    item = output.derived["f1_items"][0]
    assert item["precision"] == 1.0
    assert item["recall"] == 1.0
    assert item["f1"] == 1.0
    assert item["candidate_tokens"] == 15
    assert output.derived["aggregate"]["exact_matches"] == 1


def test_partial_overlap_computes_precision_and_recall():
    output = _run([_evaluation("qa-001", "检索结果", "一种把检索结果作为上下文的方法")])
    item = output.derived["f1_items"][0]
    assert item["overlap"] == 4
    assert item["precision"] == 1.0
    assert item["recall"] == round(4 / 15, 4)
    assert 0.0 < item["f1"] < 1.0
    assert item["golden_tokens"] == 15


def test_english_tokenization_is_case_and_punctuation_insensitive():
    output = _run([_evaluation("qa-001", "A Grounding Technique!", "a grounding technique")])
    item = output.derived["f1_items"][0]
    assert item["f1"] == 1.0
    assert item["candidate_tokens"] == 3


def test_empty_candidate_scores_zero():
    output = _run([_evaluation("qa-001", "", "一种方法")])
    item = output.derived["f1_items"][0]
    assert item["precision"] == 0.0
    assert item["recall"] == 0.0
    assert item["f1"] == 0.0


def test_aggregate_is_macro_average():
    output = _run(
        [
            _evaluation("qa-001", "一种方法", "一种方法"),
            _evaluation("qa-002", "检索结果", "一种把检索结果作为上下文的方法"),
        ]
    )
    aggregate = output.derived["aggregate"]
    assert aggregate["item_count"] == 2
    assert aggregate["mean_f1"] == round((1.0 + round(2 * 1.0 * (4 / 15) / (1.0 + 4 / 15), 4)) / 2, 4)
    assert aggregate["min_f1"] == round(2 * 1.0 * (4 / 15) / (1.0 + 4 / 15), 4)
    assert aggregate["max_f1"] == 1.0
    assert output.card["rows"][4]["value"] == "1"


def test_evaluations_are_passed_through():
    output = _run([_evaluation("qa-001", "一种方法", "一种方法")])
    assert output.derived["evaluations"][0]["judgment"] == "correct"


def test_missing_dependency_rejected():
    node = NODE.F1Scorer()
    with pytest.raises(ValueError, match="AnswerEvaluator"):
        node.process_input("", {}, {})


def test_empty_evaluations_rejected():
    with pytest.raises(ValueError, match="evaluations"):
        _run([])
