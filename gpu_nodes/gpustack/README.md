# GPUStack — bundled reference drop

Curated snapshot of the upstream [gpustack/gpustack](https://github.com/gpustack/gpustack)
`main` branch (2026-07-10 refresh). CreatorOne uses GPUStack as its
**Script Intelligence** node: an OpenAI-compatible LLM cluster manager
that lets you self-host any model (Qwen, Llama, Mistral, Deepseek…) on
one or many GPU boxes.

**Attribution:** all files here are Copyright © the GPUStack authors,
distributed under the Apache License 2.0 (see `LICENSE`). Nothing modified.

## What's inside

| File | What it is |
|------|-----------|
| `UPSTREAM_README.md` | Full project overview — features, architecture, install commands |
| `quickstart.md` | Fastest path to a live LLM endpoint (single-command install + first model deploy) |
| `installation.md` | Multi-machine cluster install (main box + workers) |
| `LICENSE` | Apache 2.0 |

## CreatorOne integration

GPUStack backs the **Script Intelligence** node (env `SCRIPT_INTEL_ENDPOINT`).
Once you deploy a model in the GPUStack UI, paste the base URL into
**Studio → Nodes → Script Intelligence** and CreatorOne will:

* discover the served model automatically (or pin one via `SCRIPT_INTEL_MODEL`),
* authenticate with `SCRIPT_INTEL_API_KEY` if you created an API key,
* run scene breakdown / shot planning on YOUR self-hosted LLM instead of any
  third-party service.

The `install.sh` one-command installer runs `curl -sfL https://get.gpustack.ai | sh -`
automatically unless `--skip-llm` is set.

## Fast path

```bash
# On your main GPU box:
curl -sfL https://get.gpustack.ai | sh -
# UI at http://YOUR_IP:80 — deploy a model (e.g. Qwen2.5-7B-Instruct)
# Grab the API key from Settings → API Keys
# Attach in Studio → Nodes → Script Intelligence
```

To scale across multiple boxes, `installation.md` shows the exact
`--server-url` + `--token` incantation for adding workers.
