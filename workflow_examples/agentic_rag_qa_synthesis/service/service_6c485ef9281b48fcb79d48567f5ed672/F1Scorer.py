from __future__ import annotations

import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_LATIN = re.compile(r"[a-z0-9]+")
_CJK = re.compile(r"[\u4e00-\u9fff]")

_LOGGER = logging.getLogger("flowx.F1Scorer")


def _logger() -> logging.Logger:
    if _LOGGER.handlers:
        return _LOGGER
    _LOGGER.setLevel(logging.INFO)
    try:
        log_dir = Path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_dir / "F1Scorer.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _LOGGER.addHandler(handler)
    except OSError:
        _LOGGER.addHandler(logging.NullHandler())
    return _LOGGER


def _normalize(text: Any) -> str:
    lowered = str(text or "").lower().replace("　", " ")
    return " ".join(lowered.split())


def _tokens(text: Any) -> list[str]:
    normalized = _normalize(text)
    return _LATIN.findall(normalized) + _CJK.findall(normalized)


def _f1(candidate: str, golden: str) -> dict[str, Any]:
    candidate_tokens = _tokens(candidate)
    golden_tokens = _tokens(golden)
    if not golden_tokens and not candidate_tokens:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0, "overlap": 0, "candidate_tokens": 0, "golden_tokens": 0}
    if not golden_tokens or not candidate_tokens:
        return {
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "overlap": 0,
            "candidate_tokens": len(candidate_tokens),
            "golden_tokens": len(golden_tokens),
        }
    overlap = sum((Counter(candidate_tokens) & Counter(golden_tokens)).values())
    precision = overlap / len(candidate_tokens)
    recall = overlap / len(golden_tokens)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "overlap": overlap,
        "candidate_tokens": len(candidate_tokens),
        "golden_tokens": len(golden_tokens),
    }


class F1Scorer(WorkflowStepNode):
    STEP_ID = "F1Scorer"
    TITLE = "F1 scorer"
    PROMPT = ""
    DEPENDENCIES = ["AnswerEvaluator"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        log = _logger()
        upstream = dependency_results.get("AnswerEvaluator")
        if upstream is None:
            raise ValueError("F1Scorer requires the AnswerEvaluator step output")
        evaluations = upstream.derived.get("evaluations")
        if not isinstance(evaluations, list) or not evaluations:
            raise ValueError("AnswerEvaluator output is missing evaluations")
        log.info("received evaluations=%s", len(evaluations))

        f1_items: list[dict[str, Any]] = []
        for entry in evaluations:
            qa_id = str(entry.get("qa_id", ""))
            candidate = str(entry.get("candidate_answer", "") or "")
            golden = str(entry.get("golden_document_answer", "") or "")
            if not qa_id:
                continue
            scores = _f1(candidate, golden)
            f1_items.append({"qa_id": qa_id, **scores})

        if not f1_items:
            raise ValueError("no answer pair could be scored by F1Scorer")

        count = len(f1_items)
        mean_precision = sum(item["precision"] for item in f1_items) / count
        mean_recall = sum(item["recall"] for item in f1_items) / count
        mean_f1 = sum(item["f1"] for item in f1_items) / count
        exact_matches = sum(1 for item in f1_items if item["f1"] >= 1.0)
        best = max(f1_items, key=lambda item: item["f1"])
        worst = min(f1_items, key=lambda item: item["f1"])
        log.info("scored=%s mean_f1=%.4f exact=%s", count, mean_f1, exact_matches)

        card = {
            "kind": "text",
            "label": "F1 scores",
            "summary": f"对 {count} 条答案打分，平均 F1 {mean_f1:.4f}，完全匹配 {exact_matches} 条",
            "rows": [
                {"name": "items", "value": str(count)},
                {"name": "meanPrecision", "value": f"{mean_precision:.4f}"},
                {"name": "meanRecall", "value": f"{mean_recall:.4f}"},
                {"name": "meanF1", "value": f"{mean_f1:.4f}"},
                {"name": "exactMatches", "value": str(exact_matches)},
            ],
            "extremes": {
                "best": {"qaId": best["qa_id"], "f1": best["f1"]},
                "worst": {"qaId": worst["qa_id"], "f1": worst["f1"]},
            },
        }
        derived = {
            "f1_items": f1_items,
            "aggregate": {
                "item_count": count,
                "mean_precision": round(mean_precision, 4),
                "mean_recall": round(mean_recall, 4),
                "mean_f1": round(mean_f1, 4),
                "exact_matches": exact_matches,
                "min_f1": round(worst["f1"], 4),
                "max_f1": round(best["f1"], 4),
            },
            "evaluations": evaluations,
        }
        return StepRunOutput(card=card, derived=derived)
