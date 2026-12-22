"""Plays a tune (tune.py) along with the film, made only from sine waves and noise: no samples, no AI model, no downloads.

Every card change gets a splat on the beat, and some cards change the arrangement.
"""
import wave

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR, STEP = 48000, 0.2
LEVEL = {"drums": 1.0, "bass": .42, "keys": 1.25, "lead": 2.1, "fx": 1.2}      # the mix the default tune was balanced with
OVERTONES = {"square": (1, 3, 5, 7), "saw": (1, 2, 3, 4, 5, 6), "soft": (1, 2)}
MUFFLED = {"cover", "night"}                                    # these sound like the party next door
QUIET = {"cover", "night", "outro"}                             # no full beat
NO_LEAD = {"cover", "guess", "tokens", "outro", "manners"}


def T(sec):
    return np.arange(int(sec * SR)) / SR


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def filt(x, kind, f):
    return sosfilt(butter(2, f, kind, fs=SR, output="sos"), x)


def render(film, tune, path):
    """film = {"total": seconds, "starts": [...], "ids": [...]} from timeline.js. Writes a stereo wav."""
    total, cuts, ids = film["total"], [round(c, 6) for c in film["starts"]], film["ids"]
    N = int(round(total, 6) * SR)
    rng = np.random.default_rng(7)                              # fixed, so every export is identical
    bus = {k: np.zeros((N, 2)) for k in LEVEL}
    chords, kicks, snares = tune["chords"], set(tune["kick"]), set(tune["snare"])
    late = tune["swing"] / 100 * STEP                           # odd steps come a bit late: that is swing
    when = lambda s: s * STEP + (late if s % 2 else 0)
    scene = lambda s: ids[max(i for i, c in enumerate(cuts) if s * STEP >= c - 1e-6)]

    def put(name, t, x, gain=1.0, pan=0.0):
        a = int(t * SR)
        x = x[:max(0, N - a)]
        if len(x):
            bus[name][a:a + len(x)] += np.stack([x * np.sqrt((1 - pan) / 2), x * np.sqrt((1 + pan) / 2)], 1) * gain

    # the drum kit
    def kick():                                                 # a sine that falls from 160 Hz to 48 Hz
        t = T(.38)
        return np.sin(2 * np.pi * np.cumsum(48 + 112 * np.exp(-t * 32)) / SR) * np.exp(-t * 9) + .25 * rng.normal(size=len(t)) * np.exp(-t * 400)

    def snare():                                                # noise plus a short 190 Hz tone
        t = T(.28)
        return .75 * filt(rng.normal(size=len(t)), "band", [900, 8500]) * np.exp(-t * 17) + .55 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28)

    def hat(open_=False):                                       # only the top of the noise
        t = T(.3 if open_ else .07)
        return filt(rng.normal(size=len(t)), "high", 7500) * np.exp(-t * (13 if open_ else 65))

    def crash():
        t = T(1.6)
        return filt(rng.normal(size=len(t)), "high", 4500) * np.exp(-t * 2.8)

    def tick(f):
        t = T(.05)
        return np.sin(2 * np.pi * f * t) * np.exp(-t * 90)

    # the instruments
    def keys(note, d):                                          # soft electric piano: one sine bends another
        t, f = T(d + .5), hz(note)
        x = np.sin(2 * np.pi * f * t + 1.5 * np.exp(-t * 4) * np.sin(2 * np.pi * f * t) + .25 * np.exp(-t * 18) * np.sin(2 * np.pi * 7 * f * t))
        return x * np.exp(-t * 1.3) * np.minimum(1, t / .006) * np.clip((d + .5 - t) / .4, 0, 1)

    def bass(note, d, wobble=0.0, slide=0):
        t = T(d)
        p = np.cumsum(hz(note) * 2 ** (slide / 12 * np.exp(-t * 14))) / SR
        x = np.sin(2 * np.pi * p) + .5 * np.tanh(3 * np.sin(2 * np.pi * p))
        if wobble:                                              # slop: a buzzy layer that opens and closes
            w = .5 - .5 * np.cos(2 * np.pi * wobble * t)
            x = x * .8 + 1.1 * w * sum(np.sin(2 * np.pi * p * k) / k * np.exp(-((k - 1) / (1.5 + 7 * w)) ** 2) for k in range(2, 14))
        return np.tanh(x) * np.minimum(1, t / .005) * np.clip((d - t) / .03, 0, 1)

    def lead(note, d=.45, bend=0):                              # cartoon voice with a little vibrato
        t = T(d)
        f = hz(note) * 2 ** ((bend * np.exp(-t * 22) + .12 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / .25)) / 12)
        p = 2 * np.pi * np.cumsum(f) / SR
        x = sum(np.sin(p * k) / k * np.exp(-t * 2.2 * k) for k in OVERTONES[tune["lead"]])
        return x * np.exp(-t * 5) * np.minimum(1, t / .004) * np.clip((d - t) / .05, 0, 1)

    def splat():                                                # the slop landing on each card change
        t = T(.5)
        f = 90 + 420 * np.exp(-t * 11) * (1 + .35 * np.sin(2 * np.pi * 19 * t))
        return .8 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) + .5 * filt(rng.normal(size=len(t)), "band", [250, 1800]) * np.exp(-t * 13)

    def whoosh(d=.45):
        t = T(d)
        return filt(rng.normal(size=len(t)), "band", [500, 5000]) * (t / d) ** 3

    # the arrangement, one step at a time
    reveal = cuts[ids.index("guess")] + 3.0 if "guess" in ids else None      # when timeline.js shows the quiz answer
    hush = lambda s: reveal is not None and reveal - .8 - 1e-6 <= s * STEP < reveal - 1e-6
    last = round(cuts[-1] / STEP)
    home = chords[0]
    major = (home[0] + 4) % 12 in {n % 12 for n in home}
    climb = [0, 2, 4, 7, 9, 12, 14, 16] if major else [0, 3, 5, 7, 10, 12, 15, 17]
    for s in range(last):
        bar, b, sc, t = s // 16, s % 16, scene(s), when(s)
        chord = chords[bar % len(chords)]
        if hush(s):                                             # hold your breath: only a clock
            put("fx", s * STEP, tick(1900 if s % 2 else 1400), .5)
            continue
        if b in (0, 7, 10) and not (sc == "slop" and b == 7):
            for i, n in enumerate(chord[1:]):
                put("keys", t + i * .012, keys(n, 1.3 if b == 0 else .45), .16 if b == 0 else .09, (i - 1.5) * .35)
        if b in kicks and (sc not in QUIET or sc == "night" and b == 0):
            put("drums", t, kick(), .95 if b in (0, 10) else .65)
        if b in snares and (sc not in QUIET or sc == "night" and b == 12):
            put("drums", t, snare(), .62, .05)
        if sc not in QUIET:
            if b in tune["hats"]:
                put("drums", t, hat(b == 14), (.2 if b % 4 == 2 else .12) * rng.uniform(.8, 1.1), .3)
                if sc in ("memes", "eras") and b in (3, 11):    # little hat rolls
                    put("drums", t + STEP / 2, hat(), .1, .3)
            if b in (9, 15) and bar % 2 and snares:             # ghost notes
                put("drums", t, snare(), .1)
        if sc != "cover":
            for at, up, length, *slide in tune["bass"]:
                if b == at and not (sc in ("night", "trade") and at not in (0, 8)):
                    n = chord[0] - 12 + up
                    put("bass", t, bass(n - 12 if n > 47 else n, length * STEP * .92, 5 if sc == "slop" else 0, slide[0] if slide else 0), .5)
        if sc not in NO_LEAD:
            for at, n, *bend in tune["melody"][bar % len(tune["melody"])]:
                if b == at:
                    put("lead", t, lead(n, .8 if sc == "night" else .45, -bend[0] if bend else 0), .13 if sc == "night" else .2, -.25)
        if sc == "manners" and b % 4 == 2:                      # polite little steps
            put("lead", t, lead(chord[1:][b // 4 % len(chord[1:])] + 12, .3), .15, .3)
        if sc == "tokens" and b % 2 == 0:                       # a counter ticking up
            put("fx", t, tick(hz(home[0] + 24 + climb[s // 2 % 8])), .22, .4)

    for c in cuts[1:]:                                          # every card change: whoosh in, splat on the beat
        put("fx", c - .45, whoosh(), .22)
        put("fx", c, splat(), .5)
        put("drums", c, crash(), .13, -.3)
    for k in range(4):                                          # a fill into the second card
        put("drums", cuts[1] - (4 - k) * STEP, snare(), .2 + .1 * k)
    if reveal:                                                  # the wrong answer buzzer
        t = T(.5)
        put("fx", reveal, np.tanh(4 * (np.sin(2 * np.pi * 116 * t) + np.sin(2 * np.pi * 123 * t))) * np.clip((.5 - t) / .06, 0, 1), .2)
    end = cuts[-1]                                              # outro: the first chord again, and one last cheeky answer
    for i, n in enumerate([*home, home[1] + 12]):
        put("keys", end + i * .03, keys(n, 2.7), .17, (i - 2.5) * .25)
    put("bass", end, bass(home[0] - 12, 2.2), .45)
    put("drums", end, kick(), .95)
    for s, n in ((3, home[1] + 12), (4, home[2] + 12), (6, home[0] + 24), (9, home[0] + 12)):
        put("lead", end + s * STEP, lead(n, .6, -2), .2, -.2)

    # the mix
    t = np.arange(N) / SR
    for k in bus:
        bus[k] *= LEVEL[k] * tune["levels"][k]
    duck = np.ones(N)                                           # keys and bass step back whenever the kick hits
    for s in range(last):
        if s % 16 in kicks and scene(s) not in QUIET and not hush(s):
            a = int(when(s) * SR)
            n = min(int(.22 * SR), N - a)
            duck[a:a + n] = np.minimum(duck[a:a + n], .45 + .55 * np.arange(n) / n)
    bus["keys"] *= duck[:, None]
    bus["bass"] *= (.35 + .65 * duck)[:, None]
    m = np.zeros(N)
    for i, name in enumerate(ids):
        if name in MUFFLED:
            m[int(cuts[i] * SR):int((cuts + [total])[i + 1] * SR)] = 1
    m = np.clip(np.convolve(m, np.ones(2400) / 2400, "same"), 0, 1)[:, None]
    bus["keys"] = bus["keys"] * (1 - m) + 1.7 * filt(bus["keys"].T, "low", 700).T * m
    room = T(1.3)
    echo = np.stack([filt(rng.normal(size=len(room)), "band", [300, 5000]) * np.exp(-room * 5) for _ in "LR"], 1)
    echo /= np.sqrt((echo ** 2).sum(0))
    send = .5 * bus["keys"] + .8 * bus["lead"] + .12 * bus["drums"] + .3 * bus["fx"]
    wet = np.stack([fftconvolve(send[:, c], echo[:, c])[:N] for c in (0, 1)], 1)
    dust = filt(rng.normal(size=N), "band", [800, 6000]) * .0035 + filt((rng.random(N) < 5 / SR) * rng.normal(size=N), "band", [1200, 6000]) * 1.2
    mix = filt((sum(bus.values()) + .28 * wet + dust[:, None]).T, "high", 28).T
    mix = np.tanh(mix / np.percentile(np.abs(mix), 99.7) * .8)
    mix *= np.minimum(1, np.minimum(t / .02, (total - t) / .7))[:, None]
    mix *= .84 / np.abs(mix).max()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
