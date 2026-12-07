import importlib.util
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "AnswerEvaluator.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("AnswerEvaluator.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("AnswerEvaluator_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _golden(qa_id="qa-001", refined="一种把检索结果作为上下文的方法", golden="一种把检索结果作为上下文的方法", answer=None):
    return {
        "qa_id": qa_id,
        "question": "检索增强生成是什么？",
        "answer": answer if answer is not None else "检索增强生成是一种把检索结果作为上下文的方法",
        "refined_answer": refined,
        "optional_answer": "它是一种把检索结果作为上下文的方法",
        "qa_type": "definition",
        "golden_document_answer": golden,
        "evidence_sentences": ["检索增强生成是一种把检索结果作为上下文的方法"],
        "evidence_indices": [0],
        "evidence_coverage": 1.0,
        "grounding_score": 1.0,
        "confidence": 1.0,
    }


def _run(items):
    upstream = StepRunOutput(card={}, derived={"golden_items": items, "golden_count": len(items), "mean_grounding": 1.0})
    node = NODE.AnswerEvaluator()
    return node.process_input("", {"GoldenDocumentAnswerGenerator": upstream}, {})


def test_identity():
    node = NODE.AnswerEvaluator
    assert node.STEP_ID == "AnswerEvaluator"
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["GoldenDocumentAnswerGenerator"]
    assert node.INPUT_REQUIRED is False


def test_matching_answer_is_correct():
    output = _run([_golden()])
    entry = output.derived["evaluations"][0]
    assert entry["judgment"] == "correct"
    assert entry["precision"] == 1.0
    assert entry["recall"] == 1.0
    assert entry["f1"] == 1.0
    assert entry["candidate_source"] == "refined_answer"
    assert "correct" in entry["reason"]
    assert output.derived["accuracy"] == 1.0


def test_partially_covered_answer_is_partial():
    output = _run([_golden(refined="检索结果")])
    entry = output.derived["evaluations"][0]
    assert entry["judgment"] == "partial"
    assert 0.0 < entry["precision"] <= 1.0
    assert entry["recall"] < 1.0
    assert entry["missed_key_points"]


def test_unrelated_answer_is_incorrect():
    output = _run([_golden(refined="向量数据库用于存储嵌入表示")])
    entry = output.derived["evaluations"][0]
    assert entry["judgment"] == "incorrect"
    assert entry["f1"] == 0.0


def test_empty_refined_answer_falls_back_to_answer():
    output = _run([_golden(refined="", golden="检索增强生成是一种把检索结果作为上下文的方法")])
    entry = output.derived["evaluations"][0]
    assert entry["candidate_source"] == "answer"
    assert entry["candidate_answer"].startswith("检索增强生成")


def test_judgment_counts_and_card():
    output = _run([_golden("qa-001"), _golden("qa-002", refined="检索结果"), _golden("qa-003", refined="向量数据库")])
    assert output.derived["judgment_counts"] == {"correct": 1, "partial": 1, "incorrect": 1}
    assert output.card["rows"][0]["value"] == "1"
    assert len(output.derived["evaluations"]) == 3


def test_missing_dependency_rejected():
    node = NODE.AnswerEvaluator()
    with pytest.raises(ValueError, match="GoldenDocumentAnswerGenerator"):
        node.process_input("", {}, {})


def test_missing_golden_items_rejected():
    with pytest.raises(ValueError, match="golden_items"):
        _run([])
