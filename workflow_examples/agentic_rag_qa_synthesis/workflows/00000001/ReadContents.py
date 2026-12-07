from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

MAX_PREVIEW_CHARS = 240

_Q_LINE = re.compile(r"^\s*(?:Q|Question|问|问题)\s*[:：]\s*(.+?)\s*$", re.IGNORECASE)
_A_LINE = re.compile(r"^\s*(?:A|Answer|答|答案)\s*[:：]\s*(.+?)\s*$", re.IGNORECASE)
_INLINE_QA = re.compile(
    r"^\s*(?:Q|Question|问|问题)\s*[:：]\s*(.+?)\s+(?:A|Answer|答|答案)\s*[:：]\s*(.+?)\s*$",
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"(?<=[。！？!?；;])\s*")
_EN_PERIOD = re.compile(r"(?<=[.])(?=\s+[A-Z0-9\"“])")
_PUNCT_ONLY = re.compile(r"^[\s\W_]+$")

_LOGGER = logging.getLogger("flowx.ReadContents")


def _logger() -> logging.Logger:
    if _LOGGER.handlers:
        return _LOGGER
    _LOGGER.setLevel(logging.INFO)
    try:
        log_dir = Path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_dir / "ReadContents.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _LOGGER.addHandler(handler)
    except OSError:
        _LOGGER.addHandler(logging.NullHandler())
    return _LOGGER


def _as_text(user_input: Any) -> str:
    if isinstance(user_input, str):
        return user_input
    if isinstance(user_input, (bytes, bytearray)):
        return bytes(user_input).decode("utf-8", errors="replace")
    raise ValueError("contents must be plain text")


def _clean(text: str) -> str:
    kept = [ch for ch in text if ch in "\n\t" or ord(ch) >= 32]
    return "".join(kept).replace("\r\n", "\n").replace("\r", "\n").strip()


def _split_sentences(paragraph: str) -> list[str]:
    sentences: list[str] = []
    for chunk in _SENTENCE_END.split(paragraph):
        for piece in _EN_PERIOD.split(chunk):
            sentence = " ".join(piece.split())
            if sentence and not _PUNCT_ONLY.match(sentence):
                sentences.append(sentence)
    return sentences


def _extract_explicit_qa(lines: list[str]) -> tuple[list[dict[str, str]], set[int]]:
    pairs: list[dict[str, str]] = []
    consumed: set[int] = set()
    index = 0
    while index < len(lines):
        line = lines[index]
        inline = _INLINE_QA.match(line)
        if inline:
            pairs.append({"question": inline.group(1).strip(), "answer": inline.group(2).strip()})
            consumed.add(index)
            index += 1
            continue
        question = _Q_LINE.match(line)
        if question:
            nxt = index + 1
            while nxt < len(lines) and not lines[nxt].strip():
                nxt += 1
            if nxt < len(lines):
                answer = _A_LINE.match(lines[nxt])
                if answer:
                    pairs.append({"question": question.group(1).strip(), "answer": answer.group(1).strip()})
                    consumed.update({index, nxt})
                    index = nxt + 1
                    continue
        index += 1
    return pairs, consumed


class ReadContents(WorkflowStepNode):
    STEP_ID = "ReadContents"
    TITLE = "Read contents"
    PROMPT = "Paste the raw document text used to synthesize question-answer pairs"
    DEPENDENCIES: list[str] = []
    INPUT_REQUIRED = True

    def __init__(self):
        super().__init__()
        self.setWaitFunc(self.wait_function)

    def wait_function(self) -> bool:
        param = self.get_workflow_param()
        with param.condition:
            if not param.can_run(self.STEP_ID, self.DEPENDENCIES):
                return True
            raw = param.inputs.get(self.STEP_ID)
            ready = isinstance(raw, (str, bytes, bytearray)) and bool(_clean(_as_text(raw)))
            param.set_state(self.STEP_ID, "running" if ready else "awaiting_input")
            return ready

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del dependency_results, session_state
        log = _logger()
        text = _clean(_as_text(user_input))
        log.info("read raw contents chars=%s", len(text))
        if not text:
            log.warning("empty contents")
            raise ValueError("contents must not be empty: provide the raw document text")

        lines = text.split("\n")
        explicit_qa, consumed = _extract_explicit_qa(lines)
        body_lines = [line for position, line in enumerate(lines) if position not in consumed]
        body_text = "\n".join(body_lines).strip()

        paragraphs: list[str] = []
        for block in re.split(r"\n\s*\n", body_text):
            cleaned = " ".join(block.split())
            if cleaned and not _PUNCT_ONLY.match(cleaned):
                paragraphs.append(cleaned)

        sentences: list[str] = []
        for paragraph in paragraphs:
            sentences.extend(_split_sentences(paragraph))

        if not sentences and not explicit_qa:
            log.warning("no sentences and no explicit qa pairs")
            raise ValueError("contents must contain at least one sentence or one Q/A pair")

        log.info(
            "parsed paragraphs=%s sentences=%s explicit_qa=%s",
            len(paragraphs),
            len(sentences),
            len(explicit_qa),
        )
        card = {
            "kind": "text",
            "label": "Raw contents parsed",
            "summary": f"解析得到 {len(sentences)} 句、{len(explicit_qa)} 组显式问答",
            "rows": [
                {"name": "paragraphs", "value": str(len(paragraphs))},
                {"name": "sentences", "value": str(len(sentences))},
                {"name": "explicitQa", "value": str(len(explicit_qa))},
                {"name": "characters", "value": str(len(body_text))},
            ],
            "preview": body_text[:MAX_PREVIEW_CHARS],
        }
        derived = {
            "contents": body_text,
            "paragraphs": paragraphs,
            "sentences": sentences,
            "explicit_qa": explicit_qa,
            "sentence_count": len(sentences),
            "paragraph_count": len(paragraphs),
            "char_count": len(body_text),
        }
        return StepRunOutput(card=card, derived=derived)
