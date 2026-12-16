# SPDX-FileCopyrightText: 2026 FlowX contributors
# SPDX-License-Identifier: Apache-2.0
# FlowX-Origin: urn:uuid:ea62b8c8-902a-4eb4-a42e-e5412ed08466
# Upstream: https://github.com/AIpRoBuilder/FlowX
# Added 2026-12-11: auditor coverage for the shared host ACTION protocol.
# Modified 2026-12-16: rebrand to Utter for the Utter distribution.
"""Static ACTION template checks in NodeAuditor."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from utter_core.architect.graph import NodeMeta
from utter_core.auditor import NodeAuditor

ACTION_RULES = {
    "action_template_invalid",
    "action_ref_invalid",
    "action_secret_literal",
    "action_path_invalid",
    "action_response_invalid",
    "action_engine_unsupported",
}

VALID_ACTION = {
    "schema_version": 1,
    "source": "host_tool",
    "capability": "toonflow",
    "tool": "utterGenerateVideo",
    "arguments": {
        "topic": {"$ref": "input.topic"},
        "prompt": {"$ref": "step.ShotPrompt.derived.value"},
        "outputDirectory": {"$literal": "comic/shots"},
    },
    "response": {
        "type": "object",
        "required": ["status", "artifacts"],
        "properties": {
            "status": {"enum": ["completed", "failed"]},
            "artifacts": {"type": "array", "items": {"$artifact": True}},
        },
    },
    "policy": {"max_attempts": 2, "accepts_progress": True},
}


def node_source(name: str, action: Any = None, dependencies: list[str] | None = None, *, raw_action: str = "") -> str:
    action_line = f"    ACTION = {raw_action}\n" if raw_action else (f"    ACTION = {action!r}\n" if action is not None else "")
    return (
        "from __future__ import annotations\nfrom typing import Any\n"
        "from ag_ui_workflow.nodes import WorkflowStepNode\nfrom ag_ui_workflow.workflow_types import StepRunOutput\n\n"
        f'class {name}(WorkflowStepNode):\n    STEP_ID = "{name}"\n    TITLE = "{name}"\n    PROMPT = "{name}"\n'
        f"    DEPENDENCIES = {dependencies or []!r}\n    INPUT_REQUIRED = False\n{action_line}\n"
        "    def process_input(self, user_input: str, dependency_results: dict[str, StepRunOutput], session_state: dict[str, Any]) -> StepRunOutput:\n"
        '        return StepRunOutput(card={}, derived={"value": user_input})\n'
    )


def audit(tmp_path: Path, source: str, *, name: str = "GenerateVideo", depends: list[str] | None = None) -> set[str]:
    depends = depends or []
    if "ShotPrompt" in depends:
        (tmp_path / "ShotPrompt.py").write_text(node_source("ShotPrompt"), encoding="utf-8")
    path = tmp_path / f"{name}.py"
    path.write_text(source, encoding="utf-8")
    meta = NodeMeta.from_dict({"name": name, "type": name, "desc": name, "inputs_format": {"topic": "string"}, "depends": depends})
    return {v.rule for v in NodeAuditor().audit_file(str(path), node_meta=meta)[1]}


@pytest.fixture(autouse=True)
def _supported_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("utter_core.auditor.node_auditor.action_protocol_version", lambda: 1)


def test_valid_action_passes(tmp_path: Path) -> None:
    assert audit(tmp_path, node_source("GenerateVideo", VALID_ACTION, ["ShotPrompt"]), depends=["ShotPrompt"]) & ACTION_RULES == set()


@pytest.mark.parametrize("action, expected_rule", [
    (["host_tool"], "action_template_invalid"),
    ({"schema_version": 1}, "action_template_invalid"),
    ({**VALID_ACTION, "schema_version": 2}, "action_template_invalid"),
    ({k: v for k, v in VALID_ACTION.items() if k != "response"}, "action_template_invalid"),
    ({**VALID_ACTION, "arguments": {"prompt": {"$ref": "input.undeclared"}}}, "action_ref_invalid"),
    ({**VALID_ACTION, "arguments": {"prompt": {"$ref": "step.ShotPrompt.derived.missing"}}}, "action_ref_invalid"),
    ({**VALID_ACTION, "arguments": {"prompt": {"$ref": "step.Other.derived.prompt"}}}, "action_ref_invalid"),
    ({**VALID_ACTION, "arguments": {"prompt": {"$ref": "os.environ.PROMPT"}}}, "action_ref_invalid"),
    ({**VALID_ACTION, "arguments": {"apiKey": {"$literal": "plain"}}}, "action_secret_literal"),
    ({**VALID_ACTION, "arguments": {"header": {"$literal": "Bearer abc"}}}, "action_secret_literal"),
    ({**VALID_ACTION, "arguments": {"outputDirectory": {"$literal": "/tmp/shots"}}}, "action_path_invalid"),
    ({**VALID_ACTION, "arguments": {"outputDirectory": {"$literal": "../shots"}}}, "action_path_invalid"),
    ({**VALID_ACTION, "response": {"type": "object", "additionalProperties": False}}, "action_response_invalid"),
])
def test_invalid_action_rules(tmp_path: Path, action: Any, expected_rule: str) -> None:
    assert expected_rule in audit(tmp_path, node_source("GenerateVideo", action, ["ShotPrompt"]), depends=["ShotPrompt"])


def test_non_literal_action_is_template_invalid(tmp_path: Path) -> None:
    assert "action_template_invalid" in audit(tmp_path, node_source("GenerateVideo", raw_action="dict(schema_version=1)"))


def test_old_engine_is_engine_unsupported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("utter_core.auditor.node_auditor.action_protocol_version", lambda: 0)
    assert "action_engine_unsupported" in audit(tmp_path, node_source("GenerateVideo", VALID_ACTION, ["ShotPrompt"]), depends=["ShotPrompt"])
