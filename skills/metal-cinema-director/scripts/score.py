"""Shared camera clock and a small, reproducible stereo synthesizer."""

import math
import random
import sys
import wave
from array import array

MOTIONS = ("glide", "rush", "settle")
RATE = 48000


def position(u, motion):
    """Normalized distance along the path at normalized time u."""
    if motion == "rush":
        # Keep moving at the ends even for long, slow shots.
        return 0.16 * u + 0.84 * u * u * (3 - 2 * u)
    if motion == "settle":
        return 0.16 * u + 0.84 * (1 - (1 - u) ** 2)
    return 0.36 * u + 0.64 * u * u * (3 - 2 * u)


def cues(seconds, motion):
    def crossing(distance):
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if position(mid, motion) < distance:
                lo = mid
            else:
                hi = mid
        return seconds * (lo + hi) / 2

    # Estimated last visible inner rims for this specific 16:9 camera.
    # Re-measure these fractions when changing the projection or geometry.
    result = []
    for j, frame in enumerate((86, 143, 195)):
        rim = crossing(position(frame / 287, "glide"))
        hit = crossing((8.7 + j * 6.4) / 24.5)
        result.append({"rim_s": round(rim, 5), "crossing_s": round(hit, 5)})
    return result


def write_score(path, seconds, motion):
    events = cues(seconds, motion)
    rng = random.Random(581)
    tau = math.tau
    sine = math.sin
    envelope = min(1, seconds / 6)
    notes = (440.0, 554.365, 659.255)
    slow = air = 0.0
    with wave.open(str(path), "wb") as track:
        track.setparams((2, 2, RATE, 0, "NONE", "PCM"))
        for sec in range(seconds):
            block = array("h")
            for i in range(RATE):
                t = sec + i / RATE
                phase = t * tau
                fade = min(1, t / (0.24 * envelope), (seconds - t) / (0.87 * envelope))
                fade = fade * fade * (3 - 2 * fade)
                # Centred bass, two gently detuned upper partials and water.
                dry = 0.128 * sine(phase * 73.416) + 0.082 * sine(phase * 110)
                dry += (0.082 + 0.035 * sine(phase * 0.25)) * sine(phase * 146.832)
                dry += 0.045 * sine(phase * 220 + 0.21 * sine(phase * 0.44))
                air += 0.32 * (rng.uniform(-1, 1) - air)
                slow += 0.05 * (air - slow)
                dry += 0.028 * air
                side = 0.038 * sine(phase * 220.17) + 0.023 * sine(phase * 329.4)
                for j, cue in enumerate(events):
                    delta = t - cue["crossing_s"]
                    lead = t - cue["rim_s"]
                    # Start at the visible sweep, accent at the geometric crossing.
                    if -0.42 * envelope < lead and delta < 0.45 * envelope:
                        edge = max(-lead, delta, 0) / (0.17 * envelope)
                        breeze = math.exp(-edge * edge)
                        dry += breeze * (0.32 * slow + 0.044 * air)
                        side += breeze * (0.065 if j % 2 else -0.065) * air
                    if abs(delta) < 0.60 * envelope:
                        dry += (
                            0.152
                            * math.exp(-((delta / (0.212 * envelope)) ** 2))
                            * sine(tau * (82 * delta - 18 * delta**2))
                        )
                    if 0 <= delta < 3:
                        bell = (1 - math.exp(-delta * 78)) * math.exp(-delta * 1.87)
                        dry += 0.079 * bell * sine(tau * notes[j] * delta)
                for sample in (dry - side, dry + side):
                    block.append(round(32000 * math.tanh(1.32 * fade * sample)))
            if sys.byteorder == "big":
                block.byteswap()
            track.writeframesraw(block.tobytes())
