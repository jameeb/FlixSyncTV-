# CreatorOne Git prototype results (gitea)

27 of 27 checks passed.

| ID | Check | Result | Detail |
| --- | --- | --- | --- |
| T00 | Bot account type for Claude | pass | created as a bot (no password, token only) |
| T01 | Private org with 4 teams and 8 repos, a separate public org, branch rules and policy hook on every repo | pass | 9 repos got the policy hook |
| T02 | Repos private by default; strangers get the same 404 as a missing repo | pass | anonymous=403 outsider=404 missing=404 reader=200 |
| T03 | Public repos live in a separate public org; any signed-in account can read them | pass | signed-in outsider=200, anonymous=403 (sign-in stays required; GitHub can stay the world-facing copy) |
| T04 | HTTPS clone with token works; without sign-in it is refused | pass | clone 0.04s |
| T05 | SSH clone and push with a key (built-in SSH server) | pass |  |
| T06 | Direct push to protected main is refused for a developer | pass | error: failed to push some refs to 'http://127.0.0.1:47499/creatorone/c1-platform.git' |
| T07 | Force-push to main is refused even for the owner/admin | pass | error: failed to push some refs to 'http://127.0.0.1:47499/creatorone/c1-platform.git' |
| T08 | Deleting protected main is refused | pass |  |
| T09 | Pull request needs an approval from an owner or core dev before it can merge | pass | no approval=405, reader approval=405, owner approval=200 |
| T10 | Claude bot: can push a branch and open a PR; cannot merge, push main, change settings or delete | pass | push=0 pr=201 merge=405 merge_after_approval=405 main=1 settings=403 delete=403 |
| T11 | Reader can clone but cannot push | pass |  |
| T12 | Studio dev can work on Studios repos only, not VISTA code | pass | studios=True vista=False |
| T13 | Git LFS: 25 MB video pushed and cloned back byte-identical | pass | push 0.43s, clone 0.17s |
| T14 | Push policy: blocks big files, weights/media outside LFS, secrets, .env and protected VISTA paths; allows LFS, pointers and code | pass | big-blob=rejected, weights-in-git=rejected, secret=rejected, dotenv=rejected, protected-path=rejected, v5a-name=rejected, weights-via-lfs=accepted, c1asset-pointer=accepted, normal-code=accepted |
| T15 | Asset store: protected checkpoint is write-once; corruption is detected | pass | overwrite blocked=True, clean verify=True, corrupt detected=True |
| T16 | Audit log records repo creation, tokens, team changes, branch rules and PR merges | pass | 48 audit events; missing=[] |
| T16b | Known gap: SSH keys added through the API are not in the audit log (web UI adds are) | pass | not recorded via API: ['user:key:ssh:add']; covered by CreatorOne's own key-change log |
| T17 | Sealed audit copy: hash chain verifies, and an edited line is caught | pass | 48 audit + 125 activity events sealed; tamper caught at line 25 |
| T17b | CreatorOne credential log covers the gap: SSH key and token adds and removes are sealed | pass | 9 changes logged, chain verifies=True |
| T18 | Backup: full dump + per-repo bundles + checksums | pass | 0.2 s, 26.0 MB |
| T19 | Recovery: an accidentally deleted branch comes back from the backup with the same commit | pass | commit 5e159a87ef |
| T20 | Restore into a brand-new server: every branch and tag matches, LFS video intact, tokens and privacy kept | pass | restore 4.4s; 17 refs compared; mismatched=[]; token=200; anon=403 |
| T21 | Copy of GitHub repo FlixSyncTV-: every branch and tag identical to the snapshot copied, history verified | pass | 20 branches+tags match, 1372 commits and 9425 objects on both sides, fsck clean, 2859 MB on disk, fetch 0.5s + push 40.5s (server peak 167 MB), LFS objects 0; 0 GitHub pull-request refs not copied (PR pages stay on GitHub) |
| T21b | Catch-up sync: after one incremental sync the copy matches GitHub live | pass | sync 1.0s; branches different from GitHub right now: none |
| T22 | After the copy, new pushes follow the rules: a new mp4 outside LFS is refused | pass | developer clone of the copy took 47.7s; server plus git peak memory during it 187 MB |
| T23 | Full backup with the 2.8 GB repo inside, restored to a new server and checked | pass | backup 18.1s, 5743 MB; restore 9.1s; 20 refs match; fsck clean |

```
{
 "binary": "/home/user/bin/gitea28",
 "flavor": "gitea",
 "version": "gitea version development built with go1.27.5",
 "host_cpus": 4,
 "started": "2026-12-24T14:45:27Z",
 "db_migrate_s": 0.2,
 "startup_s": 3.3,
 "idle_rss_mb": {
  "VmHWM": 164.6,
  "VmRSS": 164.6
 },
 "bootstrap_s": 2.8,
 "work_dir_mb": 2894,
 "end_rss_mb": {
  "VmHWM": 156.0,
  "VmRSS": 156.0
 },
 "finished": "2026-12-24T14:48:57Z"
}
```
