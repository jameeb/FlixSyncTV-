# OmniRender: what is built, who does what (Dec 22, 2026)

Branch `preview-jan7`. Backed up on GitHub. Not merged, not deployed. Phases 1 and 2 are built; Phase 3 engines are not connected yet.

## What was there before
`omnirender_service.py` was a mock-up: `POST /api/omnirender/render` took anyone's word for the tier (no sign-in, `owner_full` allowed), marked the job "rendering" and never drew a frame, and `/infrastructure` listed OpenCue, MoonRay, Ceph and the rest as "ready". None were installed. Those addresses are replaced.

## How it works
CreatorOne / Cinema Studios -> web addresses -> policy (Lite or Core) -> job manager (site's MongoDB) <- render machines call in for pieces -> sealed scenes -> joined film with sound.

| Need | Where | Note |
|---|---|---|
| Submission, validation, limits | `omnirender/manager.py` submit | Unknown settings are refused, not ignored |
| Queue, priority | same, claim | Core and Lite have separate queues and priority ranges |
| Machines | same, add_worker / `worker.py` | One key per machine per mode; only outgoing connections |
| Retry, cancel, recovery, resume | leases in manager.py | A dead machine's finished frames are kept |
| Files | `store.py` | Separate folder tree per mode; raw frames cleared once a scene is sealed; new frames wait when the disk is low |
| Engines | `engines.py` | Interface plus one real engine, `memory_shot` |
| Monitoring | `/api/omnirender/admin/metrics` | Prometheus format; counts only |
| Access | `policy.py` | Every call goes through one gate |

## Lite and Core
Core needs an internal (admin) account AND a place on the Core member list. A creator cannot be added, is refused even if the database is edited to add them, and sees "not found" rather than "forbidden". Checked at the address, service, storage and machine levels.

## Planned job of each outside tool (Phase 3) and what we found
| Tool | Licence | Proposed job | Finding |
|---|---|---|---|
| MoonRay | Apache 2.0 | Core's 3D renderer | Linux/macOS, AVX2 CPU. Needs a Linux machine; does not run natively on the Windows laptop |
| Blender, via our own workers | GPL (used as a separate program) | 3D for both modes | OmniRender already hands out frame ranges, which is what CrowdRender adds |
| CrowdRender | GPL add-on, sold by its maker | Not needed if the above passes | Free version stops at Blender 3.6 per a third-party listing; unverified with the maker |
| OpenCue | Apache 2.0 (from memory, check before use) | Only if a real farm with artists' machines exists | Would be a second queue beside this one |
| Ray | Apache 2.0 (from memory, check) | Simulations, not frame queues | Overlaps with the manager for rendering |
| Docker | already used by the site | Package a render machine | Next step |
| Kubernetes, Argo | Apache 2.0 (from memory, check) | Only with several servers | The hosting is one server today |
| MinIO | AGPLv3 | Undecided: stays in the plan until a replacement is evaluated and tested | Repository archived Apr 25, 2026; no more security fixes |
| Ceph | LGPL (from memory, check) | S3 storage when there are 3+ storage servers | Too heavy for one server |
| Redis | 8+: RSALv2 / SSPLv1 / AGPLv3 | Not needed yet | MongoDB already does the queue safely |
| Prometheus, Grafana | Apache 2.0 / AGPLv3 (from memory, check) | Read the metrics address | Can be added any time |

MinIO and Ceph both speak S3, so storage will be one adapter that works with Ceph, SeaweedFS or a hosted bucket.

## Not done
MoonRay, Blender, CrowdRender, OpenCue, Ray, Kubernetes, S3 storage, Argo, Redis, Grafana. 1440p, 21:9, 4K and 60 fps are switched off until full-length tests pass. No screen in the site yet. Tested on real MongoDB 7. The "anime / live-action layers" in the old mock-up were descriptions only; none exist as effects.
