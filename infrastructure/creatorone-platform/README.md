# CreatorOne platform

One self-hosted CreatorOne infrastructure: private Git hosting and local AI on
one CPU-only PC, managed from one dashboard (CreatorOne Control). Prototype;
nothing here is deployed.

## What runs

| Service | Job | Reachable from |
| --- | --- | --- |
| Caddy | HTTPS front door for git., control. and chat. names | the network (443) |
| CreatorOne Git (Gitea 28.5, MIT) | Repos, branches, pull requests, branch rules, LFS, audit log | HTTPS, and Git SSH on 2222 |
| PostgreSQL 17 | Gitea's database | private network only |
| Ollama (MIT) | Runs quantized language and embedding models on the CPU | private network only |
| Qdrant (Apache-2.0) | Vector search; one collection per project with read-only tokens | private network only |
| CreatorOne Control (ours) | Dashboard, sign-in through CreatorOne Git, jobs, backups, audit | HTTPS |
| Open WebUI (optional, "chat" profile) | Chat screen for people; keeps its branding as its licence asks | HTTPS |

Ollama is only a model runtime. It does not replace C1 VISTA AGI or the
CreatorOne video model, and the platform adds no AI agent.

Model weights, datasets, checkpoints, creator media and generated video live in
the protected asset store (data/assets), never in Git. The push policy refuses
weights, media and secrets in Git, and blocks any change to protected VISTA paths
such as v5a_PRODUCTION.pt.

## Start

```
bash scripts/setup.sh
docker compose up -d --build
bash scripts/bootstrap.sh
```

Restore everything from a backup:

```
bash scripts/restore.sh 20261224T153000Z
```

## Jobs (our own scheduler; n8n is not used because its licence is internal-use only)

- backup: every night, Git database and repos, LFS, vectors, models, assets and control state, with a checksum manifest
- verify-backup: re-checks every file of the newest backup
- asset-verify: re-hashes the protected asset store
- index-docs: embeds these docs into the vector store for search
