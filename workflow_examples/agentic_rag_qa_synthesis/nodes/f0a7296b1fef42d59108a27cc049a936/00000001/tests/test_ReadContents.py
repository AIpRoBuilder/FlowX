import importlib.util
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    parents = [Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent]
    for parent in parents:
        candidate = parent / "ReadContents.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("ReadContents.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("ReadContents_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _run(text):
    node = NODE.ReadContents()
    return node.process_input(text, {}, {})


def test_identity():
    node = NODE.ReadContents
    assert node.__name__ == "ReadContents"
    assert node.STEP_ID == "ReadContents"
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == list(node.DEPENDENCIES)
    assert node.INPUT_REQUIRED is True


def test_chinese_paragraphs_and_sentences():
    text = "检索增强生成是一种把检索结果作为上下文的方法。它可以减少模型幻觉。\n\n向量数据库用于存储嵌入表示。"
    output = _run(text)
    assert isinstance(output, StepRunOutput)
    assert output.derived["paragraph_count"] == 2
    assert output.derived["sentence_count"] == 3
    assert output.derived["sentences"][0].startswith("检索增强生成")
    assert output.card["rows"][1]["name"] == "sentences"
    assert output.card["rows"][1]["value"] == "3"


def test_explicit_qa_pairs_are_extracted_and_removed_from_body():
    text = "Q: 什么是 RAG？\nA: 检索增强生成。\n\nRAG 由检索器与生成器组成。"
    output = _run(text)
    assert output.derived["explicit_qa"] == [{"question": "什么是 RAG？", "answer": "检索增强生成。"}]
    assert output.derived["contents"].startswith("RAG 由检索器与生成器组成")
    assert output.derived["sentence_count"] == 1


def test_inline_qa_pair_is_extracted():
    output = _run("问：FlowX 是什么？ 答：一个工作流构建器。")
    assert output.derived["explicit_qa"] == [{"question": "FlowX 是什么？", "answer": "一个工作流构建器。"}]
    assert output.derived["sentence_count"] == 0


def test_english_sentences_split_on_period():
    output = _run("Retrieval improves grounding. It also increases latency.")
    assert output.derived["sentence_count"] == 2
    assert output.derived["sentences"][1] == "It also increases latency."


def test_empty_contents_rejected():
    with pytest.raises(ValueError, match="contents"):
        _run("   \n\n  ")


def test_blank_punctuation_only_rejected():
    with pytest.raises(ValueError, match="at least one sentence"):
        _run("。！？")
