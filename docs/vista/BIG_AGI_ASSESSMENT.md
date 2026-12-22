# Big-AGI: what VISTA takes from it
Looked at: github.com/enricoros/big-agi. MIT, (c) 2023-2026 Enrico Ros. It is a TypeScript / Next.js chat program that runs in a browser and talks to outside model companies or a local Ollama.

| Part | Useful to VISTA? | Decision |
|---|---|---|
| Beam "scatter": one question to many models | Yes | Rewritten in Python, `vista/reasoning.py: scatter`. Added: one failing, missing or slow model never stops the rest |
| Beam "gather": compare table, merge, checklist | Yes, the idea | `compare` (table with disagreement), `choose` (weighted), `guard` (for approvals). In Big-AGI a person or another language model decides; VISTA weighs by confidence and by each model's record in this production, and calls a person when unsure |
| Merging several texts into one ("fuse") | Later | Needs a language model; none on this machine. NOT BUILT |
| Model vendor layer (20+ companies) | No | Would make outside paid services the normal path. VISTA keeps one optional address any local server can sit behind |
| Personas, chat windows, attachments, drawing | No | Chat program features |
| Its code | None copied | No attribution is legally needed for an idea; it is credited in the file anyway |

Installing Big-AGI beside CreatorOne was rejected: a second server and language for about 100 lines of method.
