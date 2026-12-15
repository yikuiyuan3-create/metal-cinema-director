"""Synthesize the 7.5 s stereo cue, including the click at 1.95 s."""

import wave

import numpy as np


def write_music(path):

    r = 48000
    t = np.arange(int(r * 7.5)) / r
    rng = np.random.default_rng(43)
    mix = []
    for sign in (-1, 1):
        y = 0 * t
        for k, f in enumerate([73.416, 110, 146.832, 220.0, 329.628, 369.994, 554.365]):
            q = np.maximum(0, t - 0.047 * k)
            y += (
                np.sin(
                    2 * np.pi * (f + sign * k * 0.036) * q + 0.08 * np.sin(q * 3.0 + k)
                )
                * (1.0 - np.exp(-q * 5))
                * (0.07 + 0.022 * np.cos(2 * np.pi * t / 3.6))
                * (1 - 0.10 * k)
            )
        for j, (s, f) in enumerate(
            [
                (0.13, 440),
                (0.45, 554.365),
                (0.76, 659.255),
                (1.04, 880),
                (1.26, 1108.73),
                (1.95, 1174.66),
                (2.18, 369.994),
                (2.50, 554.365),
                (2.88, 739.988),
                (3.33, 880),
                (4.07, 739.988),
                (4.6, 659.255),
                (4.98, 554.365),
                (5.42, 440),
                (5.80, 659.255),
            ]
        ):
            q = np.maximum(0, t - s)
            y += (
                0.094
                * (1 + 0.22 * sign * (-1) ** j)
                * (1 - np.exp(-q * 116))
                * np.exp(-q * 2.15)
                * (np.sin(q * 2 * np.pi * f) + 0.24 * np.sin(q * 2 * np.pi * f * 2.006))
            )
            y += (
                0.021
                * np.exp(-np.maximum(0, q - 0.24) * 3.2)
                * np.sin(2 * np.pi * f * np.maximum(0, q - 0.24))
            )
        for j, s in enumerate([0.12, 0.765, 1.95, 2.87, 3.33, 4.62, 5.42]):
            q = np.maximum(0, t - s)
            y += (
                (1 - np.exp(-q * 139))
                * np.exp(-q * 9)
                * 0.24
                * np.sin(2 * np.pi * (64 * q + 1.7 * (1 - np.exp(-q * 46))))
            )
        for j, s in enumerate([0.4, 1.95, 2.84, 4.99]):
            n = rng.normal(size=len(t))
            low = np.convolve(n, np.ones(27) / 27, "same")
            y += low * 0.21 * np.exp(-(((t - s - sign * 0.03) / 0.34) ** 2))
        y += 0.092 * np.exp(-np.abs(t - 1.95) * 132) * rng.normal(size=len(t))
        y *= np.minimum(1, t / 0.06) * np.minimum(1, (7.5 - t) / 1.48) ** 2
        mix.append(y)
    z = np.stack(mix, axis=-1)
    z *= 0.74 / np.max(abs(z))
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setframerate(r)
        w.setsampwidth(2)
        w.writeframes((32767 * z).astype("<i2").tobytes())
