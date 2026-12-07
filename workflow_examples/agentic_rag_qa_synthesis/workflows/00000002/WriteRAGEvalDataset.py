from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput
from flowx_core.service.media import media_space

DATASET_FILENAME = "rag_eval_dataset.jsonl"
SUMMARY_FILENAME = "rag_eval_summary.json"

_LOGGER = logging.getLogger("flowx.WriteRAGEvalDataset")


def _logger() -> logging.Logger:
    if _LOGGER.handlers:
        return _LOGGER
    _LOGGER.setLevel(logging.INFO)
    try:
        log_dir = Path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_dir / "WriteRAGEvalDataset.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _LOGGER.addHandler(handler)
    except OSError:
        _LOGGER.addHandler(logging.NullHandler())
    return _LOGGER


def _as_list(value: Any, field: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"F1Scorer output is missing {field}")
    return value


def _build_records(evaluations: list[dict[str, Any]], f1_by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for entry in evaluations:
        qa_id = str(entry.get("qa_id", ""))
        scores = f1_by_id.get(qa_id)
        if not qa_id or scores is None:
            raise ValueError(f"no F1 score found for qa item {qa_id!r}")
        records.append(
            {
                "id": qa_id,
                "question": str(entry.get("question", "")),
                "answer": str(entry.get("answer", "")),
                "refined_answer": str(entry.get("refined_answer", "")),
                "optional_answer": str(entry.get("optional_answer", "")),
                "qa_type": str(entry.get("qa_type", "")),
                "candidate_answer": str(entry.get("candidate_answer", "")),
                "candidate_source": str(entry.get("candidate_source", "")),
                "golden_document_answer": str(entry.get("golden_document_answer", "")),
                "evidence": [str(item) for item in entry.get("evidence_sentences", [])],
                "grounding_score": float(entry.get("grounding_score", 0.0) or 0.0),
                "judgment": str(entry.get("judgment", "")),
                "matched_key_points": [str(item) for item in entry.get("matched_key_points", [])],
                "missed_key_points": [str(item) for item in entry.get("missed_key_points", [])],
                "reason": str(entry.get("reason", "")),
                "precision": float(scores.get("precision", 0.0)),
                "recall": float(scores.get("recall", 0.0)),
                "f1": float(scores.get("f1", 0.0)),
            }
        )
    return records


class WriteRAGEvalDataset(WorkflowStepNode):
    STEP_ID = "WriteRAGEvalDataset"
    TITLE = "Write RAG eval dataset"
    PROMPT = ""
    DEPENDENCIES = ["F1Scorer"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input
        log = _logger()
        upstream = dependency_results.get("F1Scorer")
        if upstream is None:
            raise ValueError("WriteRAGEvalDataset requires the F1Scorer step output")
        evaluations = _as_list(upstream.derived.get("evaluations"), "evaluations")
        f1_items = _as_list(upstream.derived.get("f1_items"), "f1_items")
        aggregate = upstream.derived.get("aggregate")
        if not isinstance(aggregate, dict):
            raise ValueError("F1Scorer output is missing aggregate")
        if not evaluations:
            raise ValueError("F1Scorer output has no evaluations to write")

        f1_by_id = {str(item.get("qa_id", "")): item for item in f1_items}
        records = _build_records(evaluations, f1_by_id)

        space = media_space(self.STEP_ID, session_state)
        directory = Path(space.directory)
        directory.mkdir(parents=True, exist_ok=True)
        dataset_path = directory / DATASET_FILENAME
        summary_path = directory / SUMMARY_FILENAME

        with dataset_path.open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

        judgments = {"correct": 0, "partial": 0, "incorrect": 0}
        for record in records:
            if record["judgment"] in judgments:
                judgments[record["judgment"]] += 1
        summary = {
            "item_count": len(records),
            "judgment_counts": judgments,
            "accuracy": round(judgments["correct"] / len(records), 4),
            "mean_precision": aggregate.get("mean_precision", 0.0),
            "mean_recall": aggregate.get("mean_recall", 0.0),
            "mean_f1": aggregate.get("mean_f1", 0.0),
            "exact_matches": aggregate.get("exact_matches", 0),
            "dataset_path": str(dataset_path),
        }
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

        try:
            dataset_relpath = str(dataset_path.relative_to(space.workflow_root))
        except ValueError:
            dataset_relpath = str(dataset_path)
        log.info("wrote records=%s to %s", len(records), dataset_path)

        card = {
            "kind": "text",
            "label": "RAG eval dataset",
            "summary": f"写出 {len(records)} 条 RAG 评估样本，平均 F1 {summary['mean_f1']}",
            "rows": [
                {"name": "records", "value": str(len(records))},
                {"name": "correct", "value": str(judgments["correct"])},
                {"name": "partial", "value": str(judgments["partial"])},
                {"name": "incorrect", "value": str(judgments["incorrect"])},
                {"name": "meanF1", "value": str(summary["mean_f1"])},
                {"name": "datasetPath", "value": dataset_relpath},
            ],
            "preview": records[0],
        }
        derived = {
            "dataset_path": str(dataset_path),
            "dataset_relpath": dataset_relpath,
            "summary_path": str(summary_path),
            "record_count": len(records),
            "records": records,
            "summary": summary,
        }
        return StepRunOutput(card=card, derived=derived)
