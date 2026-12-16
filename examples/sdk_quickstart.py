# SPDX-License-Identifier: Apache-2.0
# Modified 2026-11-02: remove a hardcoded credential and clarify interactive repair.
# Modified 2026-11-22: the builder hands tasks to a coding agent; no LLM key is needed.
# Modified 2026-12-16: rebrand to Utter for the Utter distribution.
"""Build and run a Utter workflow with the Python SDK.

Setup (from the repository root):

    pip install -e .
    python examples/sdk_quickstart.py

``UtterClient.build(workflow_id, intent, solve)`` opens a build and answers every task Utter sends with
``solve(task) -> artifacts``. Here ``solve`` is a scripted stand-in (see ``_demo_agent.py``); in a real
setup it calls your coding agent. Generated workflows are written under ``$UTTER_DEFAULT_WORKSPACE``
(default ``./.utter_workspaces``).
"""

from __future__ import annotations

import socket

from _demo_agent import INTENT, solve
from utter_sdk import UtterClient


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def main() -> None:
    with UtterClient() as utter:  # stops any service it started on exit
        workflow_id = utter.create_workflow()

        # 1. Build. Each task is requirement -> graph -> one per node; Utter audits and tests every artifact.
        state = utter.build(workflow_id, INTENT, solve, fastapi_host="127.0.0.1", fastapi_port=free_port())
        print(f"build {state['status']}: {state['summary']}")
        for node in state["nodes"]:
            print(f"  {node['step_id']}: {node['status']} (version {node.get('version')})")
        if state["status"] != "completed":
            raise SystemExit(f"build failed: {state['error'] or state['errors']}")

        # 2. Inspect what was published.
        print("artifacts:", utter.artifacts(workflow_id)["main_entrypoint"]["path"])

        # 3. Run it as a service and drive one step; run_service waits until the service answers.
        service = utter.run_service(workflow_id)
        print(f"service running at {service['base_url']} (pid {service['pid']})")
        result = utter.run_step(workflow_id, "Greeter", "")
        print("step status:", result["status"])

        # 4. Evolve: see sdk_evolve.py. Stopping happens automatically when the client closes.
        utter.stop_service(workflow_id)


if __name__ == "__main__":
    main()
