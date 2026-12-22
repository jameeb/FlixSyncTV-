# Secrets-at-rest (SOPS + age) — bootstrap only

- `age-recipient.pub` — age PUBLIC key (recipient). Safe to commit.
- `.sops.yaml` — SOPS policy; encrypts `*.secrets.{yaml,json,env}` to the recipient above.
- `flixsynctv.secrets.enc.yaml` — EXAMPLE encrypted secrets (TEST-ONLY placeholder values).

The age PRIVATE identity is NOT in this repo. It is held in OpenBao and an offline copy.
These SOPS files are bootstrap-only; runtime secrets come from OpenBao once it is unsealed.
