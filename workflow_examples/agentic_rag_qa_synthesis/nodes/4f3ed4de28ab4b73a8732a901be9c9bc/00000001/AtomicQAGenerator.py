from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

MAX_ITEMS = 40
MAX_REFINED_CHARS = 60
MIN_SENTENCE_CHARS = 6

_ZH_PREDICATES: list[tuple[str, str]] = [
    ("被称为", "definition"),
    ("被称作", "definition"),
    ("指的是", "definition"),
    ("是指", "definition"),
    ("包括", "enumeration"),
    ("包含", "enumeration"),
    ("分为", "enumeration"),
    ("位于", "location"),
    ("属于", "category"),
    ("采用", "method"),
    ("使用", "method"),
    ("支持", "capability"),
    ("用于", "purpose"),
    ("具有", "attribute"),
    ("称为", "definition"),
    ("由", "composition"),
    ("是", "definition"),
    ("为", "definition"),
    ("有", "attribute"),
]

_EN_PREDICATES: list[tuple[str, str]] = [
    ("is defined as", "definition"),
    ("refers to", "definition"),
    ("consists of", "composition"),
    ("is used for", "purpose"),
    ("includes", "enumeration"),
    ("contains", "enumeration"),
    ("supports", "capability"),
    ("uses", "method"),
    ("are", "definition"),
    ("is", "definition"),
]

_LEAD_CONNECTIVES = ("是一种", "是一个", "是一类", "指的是", "是指", "被称为", "称为", "是", "为", "a ", "an ", "the ", "is ", "are ")
_TRAILING_PUNCT = "。．.！!？?；;，,、：: \t\n"
_CJK = re.compile(r"[\u4e00-\u9fff]")

_LOGGER = logging.getLogger("flowx.AtomicQAGenerator")


def _logger() -> logging.Logger:
    if _LOGGER.handlers:
        return _LOGGER
    _LOGGER.setLevel(logging.INFO)
    try:
        log_dir = Path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_dir / "AtomicQAGenerator.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _LOGGER.addHandler(handler)
    except OSError:
        _LOGGER.addHandler(logging.NullHandler())
    return _LOGGER


def _strip_punct(text: str) -> str:
    return str(text).strip().strip(_TRAILING_PUNCT).strip()


def _is_english(text: str) -> bool:
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    return latin >= len(_CJK.findall(text))


def _refine(text: str) -> str:
    value = _strip_punct(text)
    for lead in sorted(_LEAD_CONNECTIVES, key=len, reverse=True):
        if value.lower().startswith(lead.lower()):
            value = _strip_punct(value[len(lead):])
            break
    if len(value) > MAX_REFINED_CHARS:
        for separator in ("，", ",", "；", ";"):
            if separator in value:
                first = _strip_punct(value.split(separator, 1)[0])
                if len(first) >= 2:
                    value = first
                break
    return value or _strip_punct(text)


def _analyze(sentence: str) -> tuple[str, str, str, str]:
    body = _strip_punct(sentence)
    for predicate, kind in _ZH_PREDICATES:
        match = re.match(rf"^(?P<subject>.{{2,60}}?){re.escape(predicate)}(?P<obj>.{{1,200}})$", body)
        if not match:
            continue
        subject = match.group("subject").strip()
        obj = _strip_punct(match.group("obj"))
        if any(mark in subject for mark in ("，", ",", "；", ";")) or len(subject) < 2 or not obj:
            continue
        return subject, predicate, obj, kind
    for predicate, kind in _EN_PREDICATES:
        match = re.match(
            rf"^(?P<subject>[A-Za-z0-9][\w\-.' ]{{1,60}}?)\s+{re.escape(predicate)}\s+(?P<obj>.{{1,200}})$",
            body,
            re.IGNORECASE,
        )
        if not match:
            continue
        subject = match.group("subject").strip()
        obj = _strip_punct(match.group("obj"))
        if len(subject) < 2 or not obj:
            continue
        return subject, predicate, obj, kind
    return "", "", "", "statement"


def _build_question(subject: str, kind: str, english: bool) -> str:
    if english:
        templates = {
            "definition": f"What is {subject}?",
            "enumeration": f"What does {subject} include?",
            "composition": f"What is {subject} made of?",
            "location": f"Where is {subject} located?",
            "category": f"What category does {subject} belong to?",
            "method": f"What method does {subject} use?",
            "capability": f"What does {subject} support?",
            "purpose": f"What is {subject} used for?",
            "attribute": f"What are the characteristics of {subject}?",
        }
        return templates.get(kind, f"What does the document say about {subject}?")
    templates = {
        "definition": f"{subject}是什么？",
        "enumeration": f"{subject}包括哪些内容？",
        "composition": f"{subject}由什么组成？",
        "location": f"{subject}位于哪里？",
        "category": f"{subject}属于哪一类？",
        "method": f"{subject}使用什么方法？",
        "capability": f"{subject}支持什么？",
        "purpose": f"{subject}用于什么？",
        "attribute": f"{subject}有什么特点？",
    }
    return templates.get(kind, f"关于{subject}，原文说明了什么？")


def _leading_topic(sentence: str) -> str:
    body = _strip_punct(sentence)
    for separator in ("的", "，", ",", "：", ":"):
        if separator in body:
            head = _strip_punct(body.split(separator, 1)[0])
            if 2 <= len(head) <= 20:
                return head
    return body[:12]


def _optional_for_generated(subject: str, predicate: str, obj: str, english: bool) -> str:
    if english:
        return f"It {predicate.lower()} {obj}"
    return f"它{predicate}{obj}"


def _optional_for_explicit(answer: str) -> str:
    body = _strip_punct(answer)
    if len(body) > MAX_REFINED_CHARS:
        for separator in ("，", ",", "；", ";"):
            if separator in body:
                shortened = _strip_punct(body.split(separator, 1)[0])
                if shortened and shortened != body:
                    return shortened
    return f"原文表述为：{body}"


class AtomicQAGenerator(WorkflowStepNode):
    STEP_ID = "AtomicQAGenerator"
    TITLE = "Atomic QA generator"
    PROMPT = ""
    DEPENDENCIES = ["ReadContents"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        log = _logger()
        upstream = dependency_results.get("ReadContents")
        if upstream is None:
            raise ValueError("AtomicQAGenerator requires the ReadContents step output")
        sentences = upstream.derived.get("sentences")
        explicit_qa = upstream.derived.get("explicit_qa")
        contents = upstream.derived.get("contents", "")
        if not isinstance(sentences, list):
            raise ValueError("ReadContents output is missing sentences")
        if not isinstance(explicit_qa, list):
            raise ValueError("ReadContents output is missing explicit_qa")
        if not isinstance(contents, str):
            raise ValueError("ReadContents output is missing contents")
        log.info("received sentences=%s explicit_qa=%s", len(sentences), len(explicit_qa))

        items: list[dict[str, Any]] = []

        for pair in explicit_qa:
            if len(items) >= MAX_ITEMS:
                break
            question = _strip_punct(pair.get("question", ""))
            answer = _strip_punct(pair.get("answer", ""))
            if not question or not answer:
                continue
            items.append(
                {
                    "qa_id": f"qa-{len(items) + 1:03d}",
                    "question": f"{question}？" if not question.endswith(("？", "?")) else question,
                    "answer": answer,
                    "refined_answer": _refine(answer),
                    "optional_answer": _optional_for_explicit(answer),
                    "qa_type": "explicit",
                    "source_sentence": answer,
                    "source_index": -1,
                    "language": "en" if _is_english(question) else "zh",
                }
            )

        for index, raw_sentence in enumerate(sentences):
            if len(items) >= MAX_ITEMS:
                break
            sentence = _strip_punct(raw_sentence)
            if len(sentence) < MIN_SENTENCE_CHARS:
                continue
            english = _is_english(sentence)
            subject, predicate, obj, kind = _analyze(sentence)
            if subject and obj and kind != "statement":
                refined = obj
                optional = _optional_for_generated(subject, predicate, obj, english)
                question = _build_question(subject, kind, english)
            else:
                subject = _leading_topic(sentence)
                refined = _refine(sentence)
                optional = _optional_for_explicit(sentence)
                question = _build_question(subject, "statement", english)
                kind = "statement"
            items.append(
                {
                    "qa_id": f"qa-{len(items) + 1:03d}",
                    "question": question,
                    "answer": sentence,
                    "refined_answer": refined,
                    "optional_answer": optional,
                    "qa_type": kind,
                    "source_sentence": sentence,
                    "source_index": index,
                    "language": "en" if english else "zh",
                }
            )

        if not items:
            log.warning("no atomic qa generated")
            raise ValueError("no atomic question-answer item could be generated from the contents")

        log.info("generated qa items=%s", len(items))
        card = {
            "kind": "text",
            "label": "Atomic QA generated",
            "summary": f"生成 {len(items)} 条原子问答",
            "rows": [
                {"name": "qaItems", "value": str(len(items))},
                {"name": "fromExplicitQa", "value": str(sum(1 for item in items if item["qa_type"] == "explicit"))},
                {"name": "fromDocuments", "value": str(sum(1 for item in items if item["qa_type"] != "explicit"))},
            ],
            "questions": [item["question"] for item in items[:5]],
        }
        derived = {
            "qa_items": items,
            "qa_count": len(items),
            "contents": contents,
            "sentences": sentences,
        }
        return StepRunOutput(card=card, derived=derived)
