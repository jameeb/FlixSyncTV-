"""FlixSync ecosystem layer (Dec 22, 2026).

Two separate products in one ecosystem, joined only by publishing:
  * CreatorOne Studios  - web production platform (creates the entertainment)
  * FlixSyncTV          - viewer + distribution platform (distributes and presents it)

Modules:
  product       which product a deployment runs (FLIXSYNC_PRODUCT=studios|viewer|all) and which routers it mounts
  maturity      ratings, After Dark rules, the 10 PM-5 AM promotional window
  universe      Persistent Universe + Continuity Engine (studios)
  story         Story Intelligence Engine (studios)
  director      Director AI: script -> shot list -> camera plan (studios, uses creatorone_camera)
  production    shared production record + the IDEA -> PUBLISH workflow (studios)
  publishing    publish packages + signed hand-off to FlixSyncTV (studios)
  distribution  ingest, review/approval, release scheduling, destinations, catalog (viewer)
  viewer_safety age verification, profile visibility, parental controls (viewer)
"""
