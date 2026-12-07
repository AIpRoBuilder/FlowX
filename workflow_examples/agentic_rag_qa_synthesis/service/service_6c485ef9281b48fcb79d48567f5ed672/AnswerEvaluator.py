from __future__ import annotations

import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

CORRECT_PRECISION = 0.75
CORRECT_RECALL = 0.75
PARTIAL_F1 = 0.35
MAX_KEY_POINTS = 20

STOPWORDS = {
    "的", "了", "是", "和", "与", "及", "在", "对", "把", "被", "为", "也", "就", "都", "而", "或",
    "上", "中", "下", "里", "个", "一", "一种", "一个", "这个", "那个", "它", "他", "她", "们",
    "a", "an", "the", "is", "are", "was", "were", "of", "to", "in", "on", "and", "or", "for",
    "it", "this", "that", "with", "as", "by", "be", "at", "from",
}

_LATIN = re.compile(r"[a-z0-9]+")
_CJK = re.compile(r"[\u4e00-\u9fff]")

_LOGGER = logging.getLogger("flowx.AnswerEvaluator")


def _logger() -> logging.Logger:
    if _LOGGER.handlers:
        return _LOGGER
    _LOGGER.setLevel(logging.INFO)
    try:
        log_dir = Path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_dir / "AnswerEvaluator.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _LOGGER.addHandler(handler)
    except OSError:
        _LOGGER.addHandler(logging.NullHandler())
    return _LOGGER


def _tokens(text: Any) -> list[str]:
    lowered = str(text or "").lower()
    return _LATIN.findall(lowered) + _CJK.findall(lowered)


def _prf(candidate: str, golden: str) -> tuple[float, float, float, int]:
    candidate_tokens = _tokens(candidate)
    golden_tokens = _tokens(golden)
    if not golden_tokens:
        return (1.0, 1.0, 1.0, 0) if not candidate_tokens else (0.0, 0.0, 0.0, 0)
    if not candidate_tokens:
        return 0.0, 0.0, 0.0, 0
    common = Counter(candidate_tokens) & Counter(golden_tokens)
    same = sum(common.values())
    precision = same / len(candidate_tokens)
    recall = same / len(golden_tokens)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return precision, recall, f1, same


def _key_points(source: str, reference: set[str]) -> list[str]:
    seen: set[str] = set()
    points: list[str] = []
    for token in _tokens(source):
        if token in STOPWORDS or token in seen:
            continue
        seen.add(token)
        if token in reference:
            points.append(token)
        if len(points) >= MAX_KEY_POINTS:
            break
    return points


def _judge(precision: float, recall: float, f1: float) -> str:
    if precision >= CORRECT_PRECISION and recall >= CORRECT_RECALL:
        return "correct"
    if f1 >= PARTIAL_F1:
        return "partial"
    return "incorrect"


class AnswerEvaluator(WorkflowStepNode):
    STEP_ID = "AnswerEvaluator"
    TITLE = "Answer evaluator"
    PROMPT = ""
    DEPENDENCIES = ["GoldenDocumentAnswerGenerator"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        log = _logger()
        upstream = dependency_results.get("GoldenDocumentAnswerGenerator")
        if upstream is None:
            raise ValueError("AnswerEvaluator requires the GoldenDocumentAnswerGenerator step output")
        golden_items = upstream.derived.get("golden_items")
        if not isinstance(golden_items, list) or not golden_items:
            raise ValueError("GoldenDocumentAnswerGenerator output is missing golden_items")
        log.info("received golden_items=%s", len(golden_items))

        evaluations: list[dict[str, Any]] = []
        for entry in golden_items:
            qa_id = str(entry.get("qa_id", ""))
            golden = str(entry.get("golden_document_answer", "") or "")
            refined = str(entry.get("refined_answer", "") or "").strip()
            answer = str(entry.get("answer", "") or "").strip()
            if not qa_id:
                continue
            if not golden:
                raise ValueError(f"golden document answer is missing for {qa_id}")
            candidate = refined or answer
            if not candidate:
                raise ValueError(f"candidate answer is missing for {qa_id}")
            candidate_source = "refined_answer" if refined else "answer"

            precision, recall, f1, same = _prf(candidate, golden)
            judgment = _judge(precision, recall, f1)
            golden_tokens = set(_tokens(golden))
            candidate_tokens = set(_tokens(candidate))
            matched = _key_points(golden, candidate_tokens)
            missed = _key_points(golden, golden_tokens - candidate_tokens)
            reason = (
                f"候选答案命中 {same} 个词元，precision={precision:.2f}、recall={recall:.2f}、F1={f1:.2f}，"
                f"判定为 {judgment}。"
            )
            if missed:
                reason += f" 未覆盖要点：{'、'.join(missed[:5])}。"
            evaluations.append(
                {
                    "qa_id": qa_id,
                    "question": entry.get("question", ""),
                    "answer": answer,
                    "refined_answer": refined,
                    "optional_answer": entry.get("optional_answer", ""),
                    "qa_type": entry.get("qa_type", ""),
                    "candidate_answer": candidate,
                    "candidate_source": candidate_source,
                    "golden_document_answer": golden,
                    "evidence_sentences": entry.get("evidence_sentences", []),
                    "grounding_score": entry.get("grounding_score", 0.0),
                    "judgment": judgment,
                    "matched_key_points": matched,
                    "missed_key_points": missed,
                    "precision": round(precision, 4),
                    "recall": round(recall, 4),
                    "f1": round(f1, 4),
                    "reason": reason,
                }
            )

        if not evaluations:
            raise ValueError("no answer could be evaluated from the golden document answers")

        counts = {"correct": 0, "partial": 0, "incorrect": 0}
        for item in evaluations:
            counts[item["judgment"]] += 1
        mean_f1 = sum(item["f1"] for item in evaluations) / len(evaluations)
        accuracy = counts["correct"] / len(evaluations)
        log.info("evaluated=%s counts=%s mean_f1=%.4f", len(evaluations), counts, mean_f1)
        card = {
            "kind": "text",
            "label": "Answer evaluation",
            "summary": f"评估 {len(evaluations)} 条答案，正确率 {accuracy:.2f}，平均 F1 {mean_f1:.2f}",
            "rows": [
                {"name": "correct", "value": str(counts["correct"])},
                {"name": "partial", "value": str(counts["partial"])},
                {"name": "incorrect", "value": str(counts["incorrect"])},
                {"name": "meanF1", "value": f"{mean_f1:.4f}"},
            ],
            "samples": [
                {"qaId": item["qa_id"], "judgment": item["judgment"], "reason": item["reason"]}
                for item in evaluations[:3]
            ],
        }
        derived = {
            "evaluations": evaluations,
            "evaluation_count": len(evaluations),
            "judgment_counts": counts,
            "accuracy": round(accuracy, 4),
        }
        return StepRunOutput(card=card, derived=derived)
