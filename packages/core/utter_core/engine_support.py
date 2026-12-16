# SPDX-FileCopyrightText: 2026 FlowX contributors
# SPDX-License-Identifier: Apache-2.0
# FlowX-Origin: urn:uuid:ea62b8c8-902a-4eb4-a42e-e5412ed08466
# Upstream: https://github.com/AIpRoBuilder/FlowX
# Added 2026-12-11: detect the installed engine's ACTION protocol support at build time.
# Modified 2026-12-16: rebrand to Utter for the Utter distribution.
"""Capabilities of the installed ``ag_ui_workflow`` engine."""

from __future__ import annotations

import ast


def action_protocol_version() -> int:
    """Detected engine protocol version; 0 when the installed engine predates it."""
    try:
        from ag_ui_workflow import ACTION_PROTOCOL_VERSION

        return int(ACTION_PROTOCOL_VERSION)
    except Exception:
        return 0


def declares_action(source: str) -> bool:
    """True when a node module defines a class-level ``ACTION`` constant (best effort)."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    return any(
        isinstance(target, ast.Name) and target.id == "ACTION"
        for cls in tree.body if isinstance(cls, ast.ClassDef)
        for stmt in cls.body if isinstance(stmt, (ast.Assign, ast.AnnAssign))
        for target in (stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target])
    )


__all__ = ["action_protocol_version", "declares_action"]
