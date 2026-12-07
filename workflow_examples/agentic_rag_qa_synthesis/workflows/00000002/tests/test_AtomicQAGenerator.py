import importlib.util
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "AtomicQAGenerator.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("AtomicQAGenerator.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("AtomicQAGenerator_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _run(sentences, explicit_qa=None, contents="ctx"):
    upstream = StepRunOutput(
        card={},
        derived={
            "contents": contents,
            "paragraphs": ["p"],
            "sentences": sentences,
            "explicit_qa": explicit_qa or [],
        },
    )
    node = NODE.AtomicQAGenerator()
    return node.process_input("", {"ReadContents": upstream}, {})


def test_identity():
    node = NODE.AtomicQAGenerator
    assert node.STEP_ID == "AtomicQAGenerator"
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["ReadContents"]
    assert node.INPUT_REQUIRED is False


def test_chinese_definition_question():
    output = _run(["检索增强生成是一种把检索结果作为上下文的方法。"])
    item = output.derived["qa_items"][0]
    assert item["question"] == "检索增强生成是什么？"
    assert item["answer"] == "检索增强生成是一种把检索结果作为上下文的方法"
    assert item["refined_answer"] == "一种把检索结果作为上下文的方法"
    assert item["optional_answer"] == "它是一种把检索结果作为上下文的方法"
    assert item["qa_type"] == "definition"
    assert item["source_index"] == 0


def test_english_definition_question():
    output = _run(["Retrieval augmented generation is a grounding technique."])
    item = output.derived["qa_items"][0]
    assert item["question"] == "What is Retrieval augmented generation?"
    assert item["refined_answer"] == "a grounding technique"
    assert item["language"] == "en"


def test_english_year_builds_when_question():
    output = _run(["The North branch opened in 2018."])
    item = output.derived["qa_items"][0]
    assert item["question"] == "When did The North branch open?"
    assert item["refined_answer"] == "2018"
    assert item["optional_answer"] == "The North branch opened in 2018"
    assert item["qa_type"] == "time"


def test_english_location_resolves_pronoun_to_previous_subject():
    output = _run(["The North branch opened in 2018.", "It is located in Osaka."])
    second = output.derived["qa_items"][1]
    assert second["question"] == "Where is The North branch located?"
    assert second["refined_answer"] == "Osaka"
    assert second["optional_answer"] == "The North branch is located in Osaka"
    assert second["qa_type"] == "location"


def test_english_statement_topic_does_not_cut_words():
    output = _run(["The North branch opened successfully yesterday."])
    question = output.derived["qa_items"][0]["question"]
    assert "The North branch" in question
    assert question.endswith("?")


def test_explicit_qa_pair_preserved():
    output = _run(["无关的句子需要足够长才能保留。"], [{"question": "什么是 RAG？", "answer": "一种检索增强生成方法。"}])
    items = output.derived["qa_items"]
    assert items[0]["qa_id"] == "qa-001"
    assert items[0]["question"] == "什么是 RAG？"
    assert items[0]["answer"] == "一种检索增强生成方法"
    assert items[0]["qa_type"] == "explicit"
    assert items[0]["optional_answer"] == "原文表述为：一种检索增强生成方法"
    assert len(items) == 2


def test_short_sentences_are_skipped():
    output = _run(["短句。", "这是 一个 足够长的句子用于测试。", "另一个足够长的句子包含更多内容。"])
    assert output.derived["qa_count"] == 2


def test_numbered_ids_are_sequential():
    output = _run(["系统支持多种检索方式。", "该框架采用两阶段训练。"])
    ids = [item["qa_id"] for item in output.derived["qa_items"]]
    assert ids == ["qa-001", "qa-002"]
    assert output.card["rows"][0]["value"] == "2"


def test_missing_dependency_rejected():
    node = NODE.AtomicQAGenerator()
    with pytest.raises(ValueError, match="ReadContents"):
        node.process_input("", {}, {})


def test_no_generatable_item_rejected():
    with pytest.raises(ValueError, match="no atomic"):
        _run([])
