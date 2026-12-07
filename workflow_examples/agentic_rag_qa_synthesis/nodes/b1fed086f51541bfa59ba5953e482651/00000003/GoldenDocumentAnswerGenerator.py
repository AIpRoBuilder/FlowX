from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

MAX_GOLDEN_CHARS = 160
MAX_EVIDENCE_SENTENCES = 2
SECOND_EVIDENCE_GAIN = 0.05

_ZH_PREDICATES = [
    "被称为",
    "被称作",
    "指的是",
    "是指",
    "包括",
    "包含",
    "分为",
    "位于",
    "属于",
    "采用",
    "使用",
    "支持",
    "用于",
    "具有",
    "称为",
    "由",
    "是",
    "为",
    "有",
]
_EN_PREDICATES = [
    "is defined as",
    "refers to",
    "consists of",
    "is used for",
    "includes",
    "contains",
    "supports",
    "uses",
    "are",
    "is",
]
_TRAILING_PUNCT = "。．.！!？?；;，,、：: \t\n"
_CJK = re.compile(r"[\u4e00-\u9fff]")
_LATIN = re.compile(r"[a-z0-9]+")

_LOGGER = logging.getLogger("flowx.GoldenDocumentAnswerGenerator")


def _logger() -> logging.Logger:
    if _LOGGER.handlers:
        return _LOGGER
    _LOGGER.setLevel(logging.INFO)
    try:
        log_dir = Path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_dir / "GoldenDocumentAnswerGenerator.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _LOGGER.addHandler(handler)
    except OSError:
        _LOGGER.addHandler(logging.NullHandler())
    return _LOGGER


def _strip_punct(text: Any) -> str:
    return str(text or "").strip().strip(_TRAILING_PUNCT).strip()


def _tokens(text: Any) -> list[str]:
    lowered = str(text or "").lower()
    return _LATIN.findall(lowered) + _CJK.findall(lowered)


def _overlap(left: list[str], right: set[str]) -> float:
    if not left:
        return 0.0
    return sum(1 for token in left if token in right) / len(left)


def _is_english(text: str) -> bool:
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    return latin >= len(_CJK.findall(text))


def _extract_core(evidence: str, refined: str) -> str:
    body = _strip_punct(evidence)
    if refined:
        position = body.lower().find(refined.lower())
        if position >= 0:
            return body[position: position + len(refined)]
    for predicate in _ZH_PREDICATES:
        match = re.match(rf"^.{{2,60}}?{re.escape(predicate)}(?P<obj>.{{1,200}})$", body)
        if match:
            span = _strip_punct(match.group("obj"))
            if span:
                return span[:MAX_GOLDEN_CHARS]
    for predicate in _EN_PREDICATES:
        match = re.match(rf"^.{{2,60}}?\s+{re.escape(predicate)}\s+(?P<obj>.{{1,200}})$", body, re.IGNORECASE)
        if match:
            span = _strip_punct(match.group("obj"))
            if span:
                return span[:MAX_GOLDEN_CHARS]
    return body[:MAX_GOLDEN_CHARS]


def _best_evidence(sentences: list[str], answer: str, question: str) -> tuple[list[int], float]:
    answer_tokens = _tokens(answer)
    question_tokens = _tokens(question)
    scored: list[tuple[float, int]] = []
    for index, sentence in enumerate(sentences):
        sentence_tokens = set(_tokens(sentence))
        score = 2.0 * _overlap(answer_tokens, sentence_tokens) + 1.0 * _overlap(question_tokens, sentence_tokens)
        scored.append((score, index))
    if not scored:
        return [], 0.0
    scored.sort(key=lambda entry: (-entry[0], entry[1]))
    chosen = [scored[0][1]]
    covered = set(_tokens(sentences[chosen[0]]))
    base = _overlap(answer_tokens, covered)
    if len(scored) > 1 and base < 0.95:
        candidate_tokens = covered | set(_tokens(sentences[scored[1][1]]))
        if _overlap(answer_tokens, candidate_tokens) - base >= SECOND_EVIDENCE_GAIN:
            chosen.append(scored[1][1])
            covered = candidate_tokens
    return chosen[:MAX_EVIDENCE_SENTENCES], _overlap(answer_tokens, covered)


class GoldenDocumentAnswerGenerator(WorkflowStepNode):
    STEP_ID = "GoldenDocumentAnswerGenerator"
    TITLE = "Golden document answer"
    PROMPT = ""
    DEPENDENCIES = ["AtomicQAGenerator"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        log = _logger()
        upstream = dependency_results.get("AtomicQAGenerator")
        if upstream is None:
            raise ValueError("GoldenDocumentAnswerGenerator requires the AtomicQAGenerator step output")
        qa_items = upstream.derived.get("qa_items")
        sentences = upstream.derived.get("sentences")
        if not isinstance(qa_items, list) or not qa_items:
            raise ValueError("AtomicQAGenerator output is missing qa_items")
        if not isinstance(sentences, list):
            raise ValueError("AtomicQAGenerator output is missing sentences")
        log.info("received qa_items=%s sentences=%s", len(qa_items), len(sentences))

        document_tokens: set[str] = set()
        for sentence in sentences:
            document_tokens.update(_tokens(sentence))

        golden_items: list[dict[str, Any]] = []
        for item in qa_items:
            qa_id = str(item.get("qa_id", ""))
            question = str(item.get("question", ""))
            answer = str(item.get("answer", ""))
            refined = _strip_punct(item.get("refined_answer", ""))
            if not qa_id or not question:
                continue
            evidence_indices, evidence_coverage = _best_evidence(sentences, answer, question)
            evidence_sentences = [_strip_punct(sentences[index]) for index in evidence_indices]
            if evidence_sentences:
                primary = sentences[evidence_indices[0]]
                golden = _extract_core(primary, refined)
                if not golden:
                    golden = refined or _strip_punct(primary)
            else:
                golden = refined or _strip_punct(answer)
            if not golden:
                raise ValueError(f"cannot build a golden document answer for {qa_id}")
            grounding = _overlap(_tokens(answer), document_tokens)
            golden_items.append(
                {
                    "qa_id": qa_id,
                    "question": question,
                    "answer": answer,
                    "refined_answer": str(item.get("refined_answer", "")),
                    "optional_answer": str(item.get("optional_answer", "")),
                    "qa_type": str(item.get("qa_type", "")),
                    "golden_document_answer": golden,
                    "evidence_sentences": evidence_sentences,
                    "evidence_indices": evidence_indices,
                    "evidence_coverage": round(evidence_coverage, 4),
                    "grounding_score": round(grounding, 4),
                    "confidence": round(min(1.0, 0.6 * evidence_coverage + 0.4 * grounding), 4),
                }
            )

        if not golden_items:
            raise ValueError("no golden document answer could be generated from the atomic QA items")

        mean_grounding = sum(entry["grounding_score"] for entry in golden_items) / len(golden_items)
        log.info("golden items=%s mean_grounding=%.4f", len(golden_items), mean_grounding)
        card = {
            "kind": "text",
            "label": "Golden document answers",
            "summary": f"为 {len(golden_items)} 条问答生成 Golden 答案，平均文档支撑度 {mean_grounding:.2f}",
            "rows": [
                {"name": "goldenItems", "value": str(len(golden_items))},
                {"name": "meanGrounding", "value": f"{mean_grounding:.4f}"},
                {"name": "withEvidence", "value": str(sum(1 for entry in golden_items if entry["evidence_sentences"]))},
            ],
            "samples": [
                {"qaId": entry["qa_id"], "goldenAnswer": entry["golden_document_answer"]}
                for entry in golden_items[:3]
            ],
        }
        derived = {
            "golden_items": golden_items,
            "golden_count": len(golden_items),
            "mean_grounding": round(mean_grounding, 4),
            "sentences": sentences,
        }
        return StepRunOutput(card=card, derived=derived)
