"""Client for a separate CreatorOne 3D Runtime on another machine (for example a GPU box), same contract.

Each ML repository stays in its own environment. The CreatorOne API never imports their
conflicting torch/CUDA stacks; it sends versioned jobs to a local worker and receives
normalized artifact descriptors.
"""
from __future__ import annotations
import os, time
from typing import Any
import httpx
from .contracts import GenerationRequest

class GenerationWorkerClient:
    def __init__(self, provider_id: str, base_url: str | None = None, timeout: float = 7200):
        self.provider_id = provider_id
        self.base_url = (base_url or "").rstrip("/")
        self.timeout = timeout
        if not self.base_url:
            raise RuntimeError(f"No worker URL configured for {provider_id}")

    def health(self) -> dict[str, Any]:
        response = httpx.get(self.base_url + "/api/creatorone/3d-runtime/health", timeout=5)
        response.raise_for_status()
        body = response.json()
        if body.get("runtime") != "creatorone-3d-runtime" or body.get("contract_version") != "1.0":
            raise RuntimeError("CreatorOne 3D Runtime identity/contract mismatch")
        if self.provider_id not in body.get("providers", []):
            raise RuntimeError(f"{self.provider_id} adapter is not enabled in CreatorOne 3D Runtime")
        if body.get("status") != "healthy":
            raise RuntimeError(f"{self.provider_id} worker is not healthy")
        return body

    def submit_and_wait(self, request: GenerationRequest) -> dict[str, Any]:
        self.health()
        body = {
            "schema": request.schema,
            "schema_version": request.schema_version,
            "job_id": request.job_id,
            "project_id": request.project_id,
            "task": request.task,
            "prompt": request.prompt,
            "image_paths": request.image_paths,
            "reference_ids": request.reference_ids,
            "options": request.options,
        }
        with httpx.Client(timeout=httpx.Timeout(60, connect=10)) as client:
            submitted = client.post(self.base_url + "/api/creatorone/3d-runtime/jobs", json=body)
            submitted.raise_for_status()
            job = submitted.json()
            worker_job_id = job.get("job_id")
            if not worker_job_id:
                raise RuntimeError(f"{self.provider_id} worker returned no job_id")
            deadline = time.monotonic() + self.timeout
            while time.monotonic() < deadline:
                response = client.get(self.base_url + f"/api/creatorone/3d-runtime/jobs/{worker_job_id}")
                response.raise_for_status()
                state = response.json()
                status = state.get("status")
                if status == "completed":
                    artifacts = state.get("artifacts")
                    if not isinstance(artifacts, list) or not artifacts:
                        raise RuntimeError(f"{self.provider_id} completed without artifacts")
                    return {"provider_job_id": worker_job_id, "status": status, "artifacts": artifacts,
                            "metadata": state.get("metadata", {})}
                if status in {"failed", "cancelled"}:
                    raise RuntimeError(state.get("error") or f"{self.provider_id} job {status}")
                time.sleep(2)
        raise TimeoutError(f"{self.provider_id} job {worker_job_id} exceeded {self.timeout:g}s")
