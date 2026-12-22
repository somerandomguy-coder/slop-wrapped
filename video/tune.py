"""The tune: what an agent or a person writes in out/tune.json. Anything left out comes from DEFAULT.

One bar is 16 steps, numbered 0 to 15; steps 0, 4, 8 and 12 are the beats. The speed is fixed at 75 beats a minute,
because one step is then 0.2 seconds and every card in timeline.js lasts a whole number of steps.
"""
import json
import re

DEFAULT = {
    "chords": [["D3", "A3", "C4", "E4", "F4"], ["Bb2", "A3", "C4", "D4", "F4"],      # the first note is the bass root
               ["G2", "Bb3", "C4", "D4", "F4"], ["A2", "G3", "C#4", "E4", "G4"]],
    "melody": [[[0, "D5", 2], [3, "C5"], [4, "A4"], [6, "G4"], [7, "A4", 1], [10, "F4"], [12, "G4", 2], [14, "E4"]],
               [[2, "A4", 2], [4, "C5"], [5, "D5"], [8, "F5", 1], [11, "D5"], [13, "A4"]],
               [[0, "D5", 2], [3, "C5"], [4, "A4"], [6, "G4"], [7, "A4", 1], [10, "F4"], [12, "G4", 2], [14, "E4"]],
               [[2, "A4", 2], [4, "C5"], [5, "C#5"], [8, "F5", 1], [11, "C#5"], [13, "A4"]]],
    "bass": [[0, 0, 3], [3, 12, 1], [6, 0, 2], [8, 7, 2, 2], [10, 0, 3, -5], [14, 10, 2]],
    "kick": [0, 6, 7, 10], "snare": [4, 12], "hats": list(range(16)),
    "lead": "square", "swing": 14,
    "levels": {"drums": 1.0, "bass": 1.0, "keys": 1.0, "lead": 1.0, "fx": 1.0},
}
LEADS = ("square", "saw", "soft")


def midi(name):
    """"C4" -> 60. None if it isn't a note name."""
    m = re.fullmatch(r"([A-G])([#b]?)(\d)", name) if isinstance(name, str) else None
    return m and 12 * (int(m[3]) + 1) + "C D EF G A B".index(m[1]) + {"#": 1, "b": -1, "": 0}[m[2]]


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi


def _step(v):
    return isinstance(v, int) and _num(v, 0, 15)


def check(tune):
    """A list of problems; empty means it can be played."""
    if not isinstance(tune, dict):
        return ["the tune must be a JSON object"]
    bad = [f'"{k}" is not a setting. Use: {", ".join(DEFAULT)}' for k in tune if k not in DEFAULT]
    t = {**DEFAULT, **tune}
    chords = t["chords"]
    if not isinstance(chords, list) or not 1 <= len(chords) <= 8:
        bad.append('"chords" needs 1 to 8 chords, one per bar')
    else:
        for i, c in enumerate(chords, 1):
            if not isinstance(c, list) or not 4 <= len(c) <= 6 or None in map(midi, c):
                bad.append(f'chord {i} needs 4 to 6 note names such as "F#3"')
            elif not 40 <= midi(c[0]) <= 52 or not all(48 <= midi(n) <= 76 for n in c[1:]):
                bad.append(f"chord {i}: the first note is the bass root, E2 to E3; the others go from C3 to E5")
    melody = t["melody"]
    if not isinstance(melody, list) or not 1 <= len(melody) <= 8 or not all(isinstance(b, list) for b in melody):
        bad.append('"melody" needs 1 to 8 bars, each a list of notes')
    else:
        for i, bar in enumerate(melody, 1):
            for n in bar:
                if not (isinstance(n, list) and len(n) in (2, 3) and _step(n[0]) and 60 <= (midi(n[1]) or 0) <= 88
                        and all(_num(x, -12, 12) for x in n[2:])):
                    bad.append(f"melody bar {i}: {json.dumps(n)} should be [step 0-15, note C4 to E6, optional slide -12 to 12]")
    if not isinstance(t["bass"], list):
        bad.append('"bass" must be a list of notes')
    else:
        for n in t["bass"]:
            if not (isinstance(n, list) and len(n) in (3, 4) and _step(n[0]) and _num(n[1], 0, 12) and _num(n[2], 1, 16)
                    and all(_num(x, -12, 12) for x in n[3:])):
                bad.append(f"bass: {json.dumps(n)} should be [step 0-15, semitones above the root 0-12, length 1-16, optional slide]")
    for k in ("kick", "snare", "hats"):
        if not isinstance(t[k], list) or not all(map(_step, t[k])):
            bad.append(f'"{k}" must be a list of steps from 0 to 15')
    if t["lead"] not in LEADS:
        bad.append(f'"lead" must be one of: {", ".join(LEADS)}')
    if not _num(t["swing"], 0, 33):
        bad.append('"swing" must be 0 (stiff) to 33 (very loose)')
    levels = t["levels"]
    if not isinstance(levels, dict) or not all(k in DEFAULT["levels"] and _num(v, 0, 2) for k, v in levels.items()):
        bad.append('"levels" can set drums, bass, keys, lead and fx, each from 0 to 2')
    return bad


def load(path):
    """The tune in this file, or the default one if there is no file."""
    tune = {}
    if path.exists():
        try:
            tune = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise SystemExit(f"{path.name} is not valid JSON: {e}")
        if check(tune):
            raise SystemExit(f"Fix {path.name}:\n- " + "\n- ".join(check(tune)))
    t = {**DEFAULT, **tune}
    t["levels"] = {**DEFAULT["levels"], **t["levels"]}
    t["chords"] = [[midi(n) for n in c] for c in t["chords"]]
    t["melody"] = [[[s, midi(n), *rest] for s, n, *rest in bar] for bar in t["melody"]]
    return t
