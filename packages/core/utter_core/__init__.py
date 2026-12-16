# SPDX-FileCopyrightText: 2026 FlowX contributors
# SPDX-License-Identifier: Apache-2.0
# FlowX-Origin: urn:uuid:ea62b8c8-902a-4eb4-a42e-e5412ed08466
# Upstream: https://github.com/AIpRoBuilder/FlowX
# Modified 2026-10-16: drop the removed context_builder subpackage from __all__.
# Modified 2026-11-22: export the builder and service packages; the LLM subpackages are gone.
# Modified 2026-12-06: align the package version with the Utter distribution.
# Modified 2026-12-07: retain public origin metadata through the provenance module.
# Modified 2026-12-16: rebrand to Utter for the Utter distribution.
from importlib import import_module

from . import provenance as _provenance

__origin_id__ = _provenance.ORIGIN_ID
__upstream_repository__ = _provenance.UPSTREAM_REPOSITORY
__version__ = "1.0.2"

__all__ = [
    "architect",
    "auditor",
    "builder",
    "service",
    "tools",
]


def __getattr__(name: str):
    if name in __all__:
        module = import_module(f".{name}", __name__)
        globals()[name] = module
        return module
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
