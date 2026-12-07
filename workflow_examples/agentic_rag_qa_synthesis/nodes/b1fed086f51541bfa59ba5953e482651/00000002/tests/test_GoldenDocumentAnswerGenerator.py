import importlib.util
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "GoldenDocumentAnswerGenerator.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("GoldenDocumentAnswerGenerator.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("GoldenDocumentAnswerGenerator_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()

SENTENCES = [
    "检索增强生成是一种把检索结果作为上下文的方法。",
    "向量数据库用于存储嵌入表示。",
]


def _run(qa_items, sentences=SENTENCES):
    upstream = StepRunOutput(card={}, derived={"qa_items": qa_items, "sentences": sentences, "contents": "ctx"})
    node = NODE.GoldenDocumentAnswerGenerator()
    return node.process_input("", {"AtomicQAGenerator": upstream}, {})


def _item(**overrides):
    base = {
        "qa_id": "qa-001",
        "question": "检索增强生成是什么？",
        "answer": "检索增强生成是一种把检索结果作为上下文的方法",
        "refined_answer": "一种把检索结果作为上下文的方法",
        "optional_answer": "它是一种把检索结果作为上下文的方法",
        "qa_type": "definition",
        "source_sentence": SENTENCES[0],
        "source_index": 0,
        "language": "zh",
    }
    base.update(overrides)
    return base


def test_identity():
    node = NODE.GoldenDocumentAnswerGenerator
    assert node.STEP_ID == "GoldenDocumentAnswerGenerator"
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["AtomicQAGenerator"]
    assert node.INPUT_REQUIRED is False


def test_golden_answer_is_extracted_from_evidence():
    output = _run([_item()])
    entry = output.derived["golden_items"][0]
    assert entry["golden_document_answer"] == "一种把检索结果作为上下文的方法"
    assert entry["evidence_indices"] == [0]
    assert entry["evidence_sentences"] == ["检索增强生成是一种把检索结果作为上下文的方法"]
    assert entry["grounding_score"] == 1.0
    assert output.derived["mean_grounding"] == 1.0


def test_golden_items_carry_atomic_qa_fields():
    output = _run([_item()])
    entry = output.derived["golden_items"][0]
    assert entry["answer"] == "检索增强生成是一种把检索结果作为上下文的方法"
    assert entry["refined_answer"] == "一种把检索结果作为上下文的方法"
    assert entry["optional_answer"] == "它是一种把检索结果作为上下文的方法"
    assert entry["qa_type"] == "definition"


def test_evidence_selection_uses_answer_overlap():
    items = [
        _item(qa_id="qa-001"),
        _item(
            qa_id="qa-002",
            question="向量数据库用于什么？",
            answer="向量数据库用于存储嵌入表示",
            refined_answer="存储嵌入表示",
            source_index=1,
        ),
    ]
    output = _run(items)
    assert output.derived["golden_items"][1]["evidence_indices"] == [1]
    assert output.derived["golden_items"][1]["golden_document_answer"] == "存储嵌入表示"


def test_golden_falls_back_to_refined_when_no_document_sentence():
    item = _item(answer="一个独立的事实答案", refined_answer="独立的事实答案")
    output = _run([item], sentences=[])
    entry = output.derived["golden_items"][0]
    assert entry["golden_document_answer"] == "独立的事实答案"
    assert entry["evidence_sentences"] == []
    assert entry["grounding_score"] == 0.0


def test_grounding_score_below_one_for_partially_supported_answer():
    item = _item(answer="检索增强生成是一种把检索结果作为上下文的方法并支持多轮对话", refined_answer="把检索结果作为上下文的方法并支持多轮对话")
    output = _run([item])
    entry = output.derived["golden_items"][0]
    assert 0.0 < entry["grounding_score"] < 1.0


def test_missing_dependency_rejected():
    node = NODE.GoldenDocumentAnswerGenerator()
    with pytest.raises(ValueError, match="AtomicQAGenerator"):
        node.process_input("", {}, {})


def test_empty_qa_items_rejected():
    with pytest.raises(ValueError, match="qa_items"):
        _run([])
