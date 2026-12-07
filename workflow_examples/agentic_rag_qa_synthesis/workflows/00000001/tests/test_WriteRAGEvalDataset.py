import importlib.util
import json
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "WriteRAGEvalDataset.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("WriteRAGEvalDataset.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("WriteRAGEvalDataset_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _evaluation(qa_id, judgment="correct"):
    return {
        "qa_id": qa_id,
        "question": "检索增强生成是什么？",
        "answer": "检索增强生成是一种把检索结果作为上下文的方法",
        "refined_answer": "一种把检索结果作为上下文的方法",
        "optional_answer": "它是一种把检索结果作为上下文的方法",
        "qa_type": "definition",
        "candidate_answer": "一种把检索结果作为上下文的方法",
        "candidate_source": "refined_answer",
        "golden_document_answer": "一种把检索结果作为上下文的方法",
        "evidence_sentences": ["检索增强生成是一种把检索结果作为上下文的方法"],
        "grounding_score": 1.0,
        "judgment": judgment,
        "matched_key_points": ["检索"],
        "missed_key_points": [],
        "precision": 1.0,
        "recall": 1.0,
        "f1": 1.0,
        "reason": "判定为 correct。",
    }


def _f1_item(qa_id, f1=1.0):
    return {"qa_id": qa_id, "precision": f1, "recall": f1, "f1": f1, "overlap": 15, "candidate_tokens": 15, "golden_tokens": 15}


def _run(evaluations, f1_items, tmp_path, aggregate=None):
    upstream = StepRunOutput(
        card={},
        derived={
            "evaluations": evaluations,
            "f1_items": f1_items,
            "aggregate": aggregate or {"item_count": len(evaluations), "mean_precision": 1.0, "mean_recall": 1.0, "mean_f1": 1.0, "exact_matches": 1},
        },
    )
    state = {"__flowx_workflow_root__": str(tmp_path), "__flowx_request_id__": "test-run"}
    node = NODE.WriteRAGEvalDataset()
    return node.process_input("", {"F1Scorer": upstream}, state)


def test_identity():
    node = NODE.WriteRAGEvalDataset
    assert node.STEP_ID == "WriteRAGEvalDataset"
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["F1Scorer"]
    assert node.INPUT_REQUIRED is False


def test_writes_jsonl_dataset_and_summary(tmp_path):
    output = _run([_evaluation("qa-001")], [_f1_item("qa-001")], tmp_path)
    dataset_path = Path(output.derived["dataset_path"])
    assert dataset_path.is_file()
    lines = dataset_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["id"] == "qa-001"
    assert record["golden_document_answer"] == "一种把检索结果作为上下文的方法"
    assert record["judgment"] == "correct"
    assert record["f1"] == 1.0
    assert record["evidence"] == ["检索增强生成是一种把检索结果作为上下文的方法"]

    summary = json.loads(Path(output.derived["summary_path"]).read_text(encoding="utf-8"))
    assert summary["item_count"] == 1
    assert summary["accuracy"] == 1.0
    assert summary["dataset_path"] == str(dataset_path)


def test_multiple_records_and_judgment_counts(tmp_path):
    output = _run(
        [_evaluation("qa-001"), _evaluation("qa-002", "partial"), _evaluation("qa-003", "incorrect")],
        [_f1_item("qa-001"), _f1_item("qa-002", 0.4), _f1_item("qa-003", 0.0)],
        tmp_path,
        {"item_count": 3, "mean_precision": 0.5, "mean_recall": 0.5, "mean_f1": 0.4667, "exact_matches": 1},
    )
    assert output.derived["record_count"] == 3
    assert output.derived["summary"]["judgment_counts"] == {"correct": 1, "partial": 1, "incorrect": 1}
    assert output.card["rows"][1]["value"] == "1"
    assert output.card["rows"][4]["value"] == "0.4667"
    assert output.derived["dataset_relpath"].endswith("rag_eval_dataset.jsonl")


def test_f1_is_merged_by_qa_id(tmp_path):
    output = _run([_evaluation("qa-001")], [_f1_item("qa-001", 0.25)], tmp_path)
    record = output.derived["records"][0]
    assert record["f1"] == 0.25
    assert record["precision"] == 0.25


def test_missing_f1_score_rejected(tmp_path):
    with pytest.raises(ValueError, match="no F1 score"):
        _run([_evaluation("qa-001")], [_f1_item("qa-999")], tmp_path)


def test_missing_dependency_rejected():
    node = NODE.WriteRAGEvalDataset()
    with pytest.raises(ValueError, match="F1Scorer"):
        node.process_input("", {}, {})


def test_empty_evaluations_rejected(tmp_path):
    with pytest.raises(ValueError, match="evaluations"):
        _run([], [], tmp_path)
