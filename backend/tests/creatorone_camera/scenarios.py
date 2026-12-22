"""Test scenes, one or more per directing profile. Generic test content (no film characters), metres."""

H = 1.8


def two_people(a="A", b="B", gap=1.6):
    return {a: {"pos": [0, 0, 0], "height": H, "heading_deg": 0}, b: {"pos": [gap, 0, 0], "height": H, "heading_deg": 180}}


def kaiju_city(genre="kaiju", title="Kaiju harbour fight"):
    return {
        "title": title, "genre": genre, "fps": 24,
        "subjects": {"titan": {"kind": "kaiju", "pos": [0, 0, 0], "height": 100.0},
                     "rival": {"kind": "kaiju", "pos": [180, 0, 0], "height": 80.0},
                     "soldier": {"pos": [40, 0, -320], "height": H, "heading_deg": 90}},
        "foreground": [{"id": "soldier_a", "pos": [-20, 0, -300], "height": H},
                       {"id": "soldier_b", "pos": [150, 0, -260], "height": H},
                       {"id": "bus", "pos": [60, 0, -150], "height": 3.2},
                       {"id": "lamp", "pos": [10, 0, -90], "height": 6.0}],
        "beats": [
            {"id": "k01", "kind": "geography", "subject": "titan", "duration": 5},
            {"id": "k02", "kind": "scale_reveal", "subject": "titan", "duration": 6, "intensity": 0.5},
            {"id": "k03", "kind": "hero_pose", "subject": "titan", "duration": 4},
            {"id": "k04", "kind": "fight", "subjects": ["titan", "rival"], "duration": 5, "intensity": 0.7},
            {"id": "k05", "kind": "impact", "subjects": ["rival", "titan"], "duration": 4, "impact_at": 2.4},
            {"id": "k06", "kind": "destruction", "subject": "titan", "duration": 4},
            {"id": "k07", "kind": "emotional", "subject": "soldier", "duration": 4},
            {"id": "k08", "kind": "fight", "subjects": ["titan", "rival"], "duration": 4},
            {"id": "k09", "kind": "impact", "subjects": ["titan", "rival"], "duration": 4, "impact_at": 2.0},
            {"id": "k10", "kind": "hero_pose", "subject": "titan", "duration": 5},
        ]}


SCENES = {
    "action_superhero": {
        "title": "Rooftop chase and hit", "genre": "action_superhero", "fps": 24,
        "subjects": {"hero": {"pos": [0, 0, 0], "height": H}, "thug": {"pos": [3, 0, 0], "height": H}},
        "beats": [{"id": "a1", "kind": "establish", "subject": "hero"},
                  {"id": "a2", "kind": "chase", "subject": "hero", "move_to": [12, 0, 0], "duration": 3, "intensity": 0.9},
                  {"id": "a3", "kind": "action", "subjects": ["hero", "thug"], "duration": 2.5, "intensity": 0.8},
                  {"id": "a4", "kind": "impact", "subjects": ["hero", "thug"], "duration": 2.0, "impact_at": 1.2},
                  {"id": "a5", "kind": "hero_pose", "subject": "hero"}]},
    "martial_arts": {
        "title": "Courtyard duel", "genre": "martial_arts", "fps": 24, "subjects": two_people("li", "chen", 1.4),
        "beats": [{"id": "m1", "kind": "establish", "subject": "li"},
                  {"id": "m2", "kind": "fight", "subjects": ["li", "chen"], "duration": 8},
                  {"id": "m3", "kind": "impact", "subjects": ["li", "chen"], "duration": 3, "impact_at": 1.8},
                  {"id": "m4", "kind": "fight", "subjects": ["li", "chen"], "duration": 6},
                  {"id": "m5", "kind": "reaction", "subjects": ["chen", "li"]}]},
    "fantasy_epic": {
        "title": "Castle arrival", "genre": "fantasy_epic", "fps": 24,
        "subjects": {"knight": {"pos": [0, 0, 0], "height": H}, "tower": {"kind": "structure", "pos": [0, 0, 60], "height": 70}},
        "beats": [{"id": "f1", "kind": "establish", "subject": "tower"},
                  {"id": "f2", "kind": "scale_reveal", "subject": "tower"},
                  {"id": "f3", "kind": "hero_pose", "subject": "knight"},
                  {"id": "f4", "kind": "emotional", "subject": "knight"}]},
    "sci_fi": {
        "title": "Bridge of the ship", "genre": "sci_fi", "fps": 24, "subjects": two_people("pilot", "captain", 2.5),
        "beats": [{"id": "s1", "kind": "establish", "subject": "pilot"},
                  {"id": "s2", "kind": "dialogue", "subjects": ["pilot", "captain"]},
                  {"id": "s3", "kind": "dialogue", "subjects": ["pilot", "captain"]},
                  {"id": "s4", "kind": "tension", "subject": "pilot"},
                  {"id": "s5", "kind": "emotional", "subject": "captain"}]},
    "kaiju": kaiju_city(),
    "horror": {
        "title": "Hallway", "genre": "horror", "fps": 24, "subjects": {"girl": {"pos": [0, 0, 0], "height": 1.5}},
        "beats": [{"id": "h1", "kind": "establish", "subject": "girl"},
                  {"id": "h2", "kind": "tension", "subject": "girl", "duration": 7},
                  {"id": "h3", "kind": "scare", "subject": "girl", "duration": 2},
                  {"id": "h4", "kind": "psychological", "subject": "girl"}]},
    "thriller": {
        "title": "Interrogation", "genre": "thriller", "fps": 24, "subjects": two_people("detective", "suspect", 1.2),
        "beats": [{"id": "t1", "kind": "dialogue", "subjects": ["detective", "suspect"]},
                  {"id": "t2", "kind": "dialogue", "subjects": ["detective", "suspect"]},
                  {"id": "t3", "kind": "tension", "subject": "suspect"},
                  {"id": "t4", "kind": "psychological", "subject": "detective"}]},
    "drama": {
        "title": "Kitchen argument", "genre": "drama", "fps": 24, "subjects": two_people("maya", "sam", 1.5),
        "beats": [{"id": "d1", "kind": "dialogue", "subjects": ["maya", "sam"]},
                  {"id": "d2", "kind": "dialogue", "subjects": ["maya", "sam"]},
                  {"id": "d3", "kind": "dialogue", "subjects": ["maya", "sam"]},
                  {"id": "d4", "kind": "emotional", "subjects": ["maya", "sam"]},
                  {"id": "d5", "kind": "reaction", "subjects": ["maya", "sam"]}]},
    "crime_gangster": {
        "title": "The boss's table", "genre": "crime_gangster", "fps": 24, "subjects": two_people("boss", "rookie", 1.8),
        "beats": [{"id": "c1", "kind": "establish", "subject": "boss"},
                  {"id": "c2", "kind": "dialogue", "subjects": ["boss", "rookie"]},
                  {"id": "c3", "kind": "tension", "subject": "rookie"},
                  {"id": "c4", "kind": "hero_pose", "subject": "boss"}]},
    "comedy": {
        "title": "Office mix-up", "genre": "comedy", "fps": 24, "subjects": two_people("pam", "jim", 1.6),
        "beats": [{"id": "o1", "kind": "dialogue", "subjects": ["pam", "jim"]},
                  {"id": "o2", "kind": "comedy", "subjects": ["pam", "jim"]},
                  {"id": "o3", "kind": "reaction", "subjects": ["jim", "pam"]},
                  {"id": "o4", "kind": "comedy", "subjects": ["pam", "jim"]}]},
    "tokusatsu": {
        "title": "Henshin", "genre": "tokusatsu", "fps": 24,
        "subjects": {"ranger": {"pos": [0, 0, 0], "height": H}, "monster": {"pos": [5, 0, 0], "height": 2.4}},
        "beats": [{"id": "u1", "kind": "power_up", "subject": "ranger"},
                  {"id": "u2", "kind": "hero_pose", "subject": "ranger", "duration": 2.5},
                  {"id": "u3", "kind": "fight", "subjects": ["ranger", "monster"]},
                  {"id": "u4", "kind": "impact", "subjects": ["ranger", "monster"], "duration": 2.5, "impact_at": 1.5},
                  {"id": "u5", "kind": "hero_pose", "subject": "ranger"}]},
    "pure_anime": {
        "title": "Rooftop rivals", "genre": "pure_anime", "fps": 24, "subjects": two_people("ren", "kai", 4.0),
        "beats": [{"id": "n1", "kind": "dialogue", "subjects": ["ren", "kai"]},
                  {"id": "n2", "kind": "power_up", "subject": "ren"},
                  {"id": "n3", "kind": "fight", "subjects": ["ren", "kai"]},
                  {"id": "n4", "kind": "impact", "subjects": ["ren", "kai"], "duration": 2.0, "impact_at": 1.0},
                  {"id": "n5", "kind": "comedy", "subjects": ["kai", "ren"]},
                  {"id": "n6", "kind": "psychological", "subject": "kai"}]},
    "hybrid_kaiju_anime": kaiju_city("hybrid_kaiju_anime", "Hybrid giant battle"),
    "continuity_long_take": {
        "title": "Long take split for the generator", "genre": "kaiju", "fps": 24, "max_clip_s": 4.0,
        "subjects": {"titan": {"kind": "kaiju", "pos": [0, 0, 0], "height": 100.0},
                     "rival": {"kind": "kaiju", "pos": [200, 0, 0], "height": 80.0}},
        "foreground": [{"id": "soldier", "pos": [-30, 0, -280], "height": H}],
        "beats": [{"id": "L1", "kind": "action", "subject": "titan", "move_to": [60, 0, 0], "duration": 6,
                   "continuous_with_next": True},
                  {"id": "L2", "kind": "fight", "subjects": ["titan", "rival"], "duration": 6, "continuous_with_next": True},
                  {"id": "L3", "kind": "fight", "subjects": ["titan", "rival"], "duration": 4}]},
}
