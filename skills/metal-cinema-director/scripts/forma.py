"""Draw the Forma editor, match its projection to Blender, then composite in RGB."""

import functools
import math
from math import cos, pi, sin, tau

import numpy as np
from motion import cursor_icon
from PIL import Image, ImageDraw, ImageFont

F = 60
W = 1280
H = 720
N = 450
navy = "#0e2039"
slate = "#566980"
blue = "#2057ef"


def ease(x):
    x = max(0, min(1, x))
    return x * x * x * (10 + x * (-15 + x * 6))


def e(t, a, b):
    return ease((t - a) / (b - a))


@functools.lru_cache(None)
def font(sz, strong=False, cn=False):
    if cn:
        return ImageFont.truetype(
            "/System/Library/Fonts/Hiragino Sans GB.ttc", sz, index=2 if strong else 0
        )
    return ImageFont.truetype(
        "/System/Library/Fonts/Supplemental/Arial"
        + (" Bold" if strong else "")
        + ".ttf",
        sz,
    )


def label(d, x, y, txt, sz, c=navy, b=False, an="lm"):
    d.text((x, y), txt, font=font(sz, b, not txt.isascii()), fill=c, anchor=an)


def brand(d, x, y, k=1):
    for i in range(3):
        x0 = x + i * 10 * k
        y0 = y - 13 * k
        d.polygon(
            [
                (x0 + 6 * k, y0),
                (x0 + 13 * k, y0),
                (x0 + 6 * k, y0 + (26 - 5 * i) * k),
                (x0 - k, y0 + (26 - 5 * i) * k),
            ],
            fill=blue,
        )
    label(d, x + 42 * k, y, "Forma", int(31 * k), navy, True)


def title_points(title):
    if not title.strip() or not title.isprintable() or len(title) > 32:
        raise ValueError("Use a short, printable single-line title")
    for size in range(69, 35, -1):
        if font(size, True, not title.isascii()).getlength(title) <= 480:
            return size
    raise ValueError("Title too wide for this layout. Shorten it or redesign the card.")


def compositor(folder, count, title):
    title_size = title_points(title)
    cursor = cursor_icon()
    y, x = np.mgrid[:H, :W]
    rad = np.exp(-((x - 620) ** 2 / 640**2 + (y - 350) ** 2 / 500**2))
    base = Image.fromarray(
        np.uint8(
            np.array([224, 234, 247])
            + (np.array([255, 255, 255]) - np.array([224, 234, 247])) * rad[:, :, None]
        )
    )
    shadow = Image.fromarray(
        np.uint8(np.exp(-((x - 640) ** 2 / 185**2 + (y - 640) ** 2 / 17**2)) * 52)
    )
    grid = Image.new("RGBA", (W, H))
    gd = ImageDraw.Draw(grid)
    for i in range(28, W, 26):
        for j in range(95, H, 26):
            gd.ellipse((i, j, i + 1, j + 1), "#c0cde0")
    gd.rectangle((0, 0, W, 72), "#fcfdff")
    gd.line((0, 72, W, 72), "#d6dfec")
    brand(gd, 53, 36)
    label(gd, 222, 37, "/   形态工作室", 19, slate)
    label(gd, 1226, 36, "概念演示", 17, slate, False, "rm")
    for r in [114, 248]:
        gd.ellipse((455 - r, 378 - r, 455 + r, 378 + r), outline="#bfcde6")
    for a in range(0, 360, 5):
        u = math.radians(a)
        rr = 266 if a % 30 == 0 else 259
        gd.line(
            [
                (455 + 251 * cos(u), 378 + 251 * sin(u)),
                (455 + rr * cos(u), 378 + rr * sin(u)),
            ],
            fill="#829acb",
            width=2,
        )
    gd.rounded_rectangle(
        (845, 128, 1214, 611), radius=27, fill="white", outline="#d5dfef", width=2
    )
    label(gd, 882, 181, "环形阵列", 28, navy, True)
    label(gd, 1176, 181, "01", 18, blue, True, "rm")
    gd.line((882, 218, 1176, 218), fill="#dee5f1")
    for j, (k, v) in enumerate(
        [("叶片数量", ""), ("基准扭转", "540°"), ("表面材质", "钴蓝烤漆")]
    ):
        yy = [262, 358, 437][j]
        label(gd, 882, yy, k, 21, slate)
        if v:
            label(gd, 1177, yy, v, 21, navy, True, "rm")
    gd.ellipse((1042, 426, 1064, 448), fill=blue)
    gd.rounded_rectangle((881, 504, 1177, 572), radius=34, fill=blue)
    label(gd, 1029, 538, "生成预览", 22, "white", True, "mm")
    label(gd, 53, 677, "01   /   PARAMETRIC STUDY", 15, slate, True)

    # Project the first Blender pose into the editor. Keep each blade at its world position.
    def R(x, y, z):
        c, s = cos, sin
        return (
            np.array([[c(z), -s(z), 0], [s(z), c(z), 0], [0, 0, 1]])
            @ np.array([[c(y), 0, s(y)], [0, 1, 0], [-s(y), 0, c(y)]])
            @ np.array([[1, 0, 0], [0, c(x), -s(x)], [0, s(x), c(x)]])
        )

    root = R(0.52, -0.23, -0.37)
    view = np.array([[1, 0, 0], [0, -7, -9], [0, -9, 7]], float)
    view[1:] /= np.sqrt(130)
    blades = []
    for i in range(count):
        a = i * tau / count
        points = np.array(
            [
                [x * 0.58, y * 0.061, z * 0.87]
                for x in (-1, 1)
                for y in (-1, 1)
                for z in (-1, 1)
            ]
        )
        p = points @ R(0.03, 0.21 + 0.29 * sin(2 * a) + a * 1.5, a).T + np.array(
            [1.5 * cos(a), 1.5 * sin(a), 0.39 * sin(2 * a + 0.6)]
        )
        p = p @ root.T @ view.T
        blades.append((p[:, 2].mean(), p[:, :2]))

    @functools.lru_cache(65)
    def wire(n):
        im = Image.new("RGBA", (1040, 1040))
        d = ImageDraw.Draw(im)
        for z, p in sorted(blades[:n], key=lambda a: a[0]):
            q = (p * (1040 / 5.7) + 520).astype(int)
            pts = [tuple(row) for row in q]
            for face in [(0, 4, 5, 1), (2, 3, 7, 6), (0, 1, 3, 2), (4, 5, 7, 6)]:
                d.polygon(
                    [pts[k] for k in face],
                    fill=(224, 237, 255, 200),
                    outline="#2554bd",
                    width=2,
                )
        return im.resize((520, 520), Image.Resampling.LANCZOS)

    def put(im, src, x, y, opacity=1):
        if opacity <= 0:
            return
        if opacity < 1:
            src = src.copy()
            src.putalpha(src.getchannel("A").point(lambda a: int(opacity * a)))
        im.paste(src, (round(x), round(y)), src)

    def sample(i):
        t = i / F
        im = base.copy()
        fade = e(t, 2.17, 2.86)
        if t < 2.87:
            panel = grid.copy()
            d = ImageDraw.Draw(panel)
            n = 1 + round((count - 1) * e(t, 0.04, 1.28))
            d.rounded_rectangle((882, 308, 1177, 313), radius=3, fill="#dae3f3")
            xx = 882 + round((n - 1) * 295 / (count - 1))
            d.rounded_rectangle((882, 308, xx + 1, 313), radius=3, fill=blue)
            d.ellipse((xx - 8, 303, xx + 8, 319), fill=blue)
            label(d, 1176, 262, str(n), 23, navy, True, "rm")
            put(im, panel, 0, 0, 1 - fade)
            put(im, wire(n), 195, 118, 1 - e(t, 2.10, 2.52))
            v = t
            x = 678 + 406 * min(1, max(0, (v - 0.33) / 1.55))
            y = 284 + 255 * e(v, 0.25, 1.94) - 27 * sin(e(v, 0.33, 1.88) * pi)
            if t >= 1.95:
                h = e(t, 1.95, 2.35)
                rad = round(4 + 58 * h)
                g = Image.new("RGBA", im.size)
                ImageDraw.Draw(g).ellipse(
                    (1084 - rad, 539 - rad, 1084 + rad, 539 + rad),
                    outline="white",
                    width=3,
                )
                put(im, g, 0, 0, (1 - h) * 0.9)
            put(im, cursor, x, y, e(t, 0.14, 0.36) * (1 - e(t, 2.06, 2.32)))
        if t >= 2.10:
            show = e(t, 2.10, 2.52)
            m = e(t, 2.35, 3.32)
            end = e(t, 4.68, 5.76)
            zoom = e(t, 5.65, 7.5)
            side = round(520 + 176 * m - 110 * end + 22 * zoom)
            px = 455 + 185 * m + 267 * end
            py = 378 - 42 * m + 8 * end - 6 * zoom
            shade = Image.new("RGBA", im.size, (17, 45, 106, 0))
            shade.putalpha(shadow)
            put(im, shade, px - 640, py + side * 0.45 - 640, show)
            idx = min(119, max(0, i - 174))
            with Image.open(folder / f"{idx:03d}.png") as art:
                mat = art.resize((side, side), Image.Resampling.LANCZOS)
            put(im, mat, px - side / 2, py - side / 2, show)
            if end > 0:
                block = Image.new("RGBA", im.size)
                db = ImageDraw.Draw(block)
                brand(db, 104, 201, 1.3)
                label(db, 100, 320, title, title_size, navy, True)
                label(db, 105, 416, f"{count} 片叶片 · 螺旋阵列", 28, slate)
                label(db, 106, 516, "参数化设计  /  概念演示", 19, blue, True)
                put(im, block, round(-48 * (1 - end)), 0, end)
        return im

    return sample
