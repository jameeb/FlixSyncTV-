"""Unit checks for the ecosystem layer (no server needed). Run: python3 tests/ecosystem/test_units.py from backend/."""
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, ".")
from ecosystem import maturity, product, story  # noqa: E402

R = []


def check(n, c):
    R.append((n, bool(c)))
    print(("PASS " if c else "FAIL ") + n)


utc = ZoneInfo("UTC")
chi = ZoneInfo("America/Chicago")
at = lambda h, m=0: datetime(2026, 12, 22, h, m, tzinfo=chi).astimezone(utc)
check("window: 11:30 PM Chicago is peak", maturity.after_dark_window(at(23, 30))["peak"])
check("window: 4:59 AM is peak", maturity.after_dark_window(at(4, 59))["peak"])
check("window: 5:00 AM is not peak", not maturity.after_dark_window(at(5, 0))["peak"])
check("window: 9:59 PM is not peak", not maturity.after_dark_window(at(21, 59))["peak"])
check("window: 10:00 PM is peak", maturity.after_dark_window(at(22, 0))["peak"])
check("window: indicator text", maturity.after_dark_window(at(23))["indicator"] == "\U0001F319 After Dark Peak")
check("window: bad timezone falls back to Chicago", maturity.after_dark_window(at(23), tz="Not/AZone")["timezone"] == "America/Chicago")
check("rating: missing rating counts as adult (fails closed)", maturity.rating_age(None) == 18)
check("rating: PG-13 = 13", maturity.rating_age("pg-13") == 13)
check("rating: TV-MA = 17, not adult", maturity.rating_age("TV-MA") == 17 and not maturity.is_adult_rating("TV-MA"))
try:
    maturity.rating_age("XYZ")
    check("rating: unknown label refused", False)
except ValueError:
    check("rating: unknown label refused", True)
check("age: birthday tomorrow not counted yet",
      maturity.age_from_dob("2008-12-23", datetime(2026, 12, 22)) == 17)
check("age: birthday today counted", maturity.age_from_dob("2008-12-22", datetime(2026, 12, 22)) == 18)
sc = story.parse_script("INT. ROOM - NIGHT\n\nANA\nHello.\n\nBEN\n(softly)\nHi.\n\nEXT. ROOF - DAY\n\nANA runs.\n")
check("story: two scenes from sluglines", len(sc) == 2 and sc[0]["location"] == "ROOM" and sc[1]["time_of_day"] == "DAY")
check("story: parenthetical kept apart from dialogue",
      [e["type"] for e in sc[0]["elements"]] == ["dialogue", "parenthetical", "dialogue"])
a = story.analyze("INT. ROOM - NIGHT\n\nANA\nHello.\n\nANNA\nHi.\n")
check("story: flags near-identical speaker names", any(c["kind"] == "name_variant" for c in a["consistency"]))
check("story: adds nothing (every shot text comes from the script)",
      all(s["description"].split(": ", 1)[-1] in "ANA Hello. ANNA Hi. Establish ROOM ANA and ANNA in conversation"
          for s in a["scenes"][0]["shots"]))
import os
os.environ["FLIXSYNC_PRODUCT"] = "viewer"
check("product: viewer blocks studio routers", not product.allows("routes.director_routes") and product.allows("routes.profile_routes"))
os.environ["FLIXSYNC_PRODUCT"] = "studios"
check("product: studios blocks viewer routers", not product.allows("routes.iptv_routes") and product.allows("ecosystem.routes_studios"))
os.environ["FLIXSYNC_PRODUCT"] = "all"
check("product: all keeps everything", product.allows("routes.iptv_routes") and product.allows("routes.director_routes"))
print(f"{sum(c for _, c in R)}/{len(R)} passed")
sys.exit(0 if all(c for _, c in R) else 1)
