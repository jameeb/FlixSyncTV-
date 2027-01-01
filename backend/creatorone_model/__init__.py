"""The connection between C1 VISTA AGI and the CreatorOne Video Generation Model.

VISTA decides WHAT to make and judges the result; the model makes the pixels. They meet only here:
  contract.py  the request VISTA sends and the reply the model gives back (checked both ways)
  worker.py    runs the model in its own process: python3 -m creatorone_model.worker request.json reply.json
  client.py    what VISTA calls (also a VISTA engine: vista.engines.CreatorOneModel)

The model's code and weights are not in this repository. The worker finds them through
  CREATORONE_MODEL_BUNDLE  the trained bundle (.pt) to load, read-only, never written
  CREATORONE_MODEL_PATHS   folders holding the model's own code, separated by ':'
A request the model cannot honour (a kind of reference it has no input for) is never silently dropped: the reply lists it
under "ignored" with the reason, so VISTA knows what was and was not used."""
from .contract import Request, check_reply, ContractError  # noqa: F401
from .client import generate  # noqa: F401
