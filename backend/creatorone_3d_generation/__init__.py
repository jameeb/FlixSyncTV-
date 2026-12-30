"""CreatorOne 3D generation: one runtime (runtime/), one contract (contracts.py), one site API (router.py).

Nothing here is switched on in production until the server mounts it and the model folders
are configured; the catalog reports honestly what is ready on the machine.
"""
from .contracts import GenerationRequest, GenerationResult, SCHEMA, SCHEMA_VERSION, TASKS

__all__ = ["GenerationRequest", "GenerationResult", "SCHEMA", "SCHEMA_VERSION", "TASKS"]
