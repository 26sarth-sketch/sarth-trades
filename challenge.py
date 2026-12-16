"""'A or B?' trading challenge format — fully animated, rendered frame by frame.

Two charts draw themselves, viewer picks A or B, 3-2-1 countdown, reveal
(one breaks out, one is a trap), pattern explained, follow CTA.
"""
import math
import random
import subprocess
import wave
from array import array
from datetime import date
from pathlib import Path

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

import make as M

W, H, FPS = M.W, M.H, M.FPS
GREEN, RED, GOLD = M.GREEN, M.RED, M.GOLD
WHITE, CYAN = (255, 255, 255), (64, 196, 255)
PANEL_BG, PANEL_EDGE = (13, 19, 36), (44, 60, 98)
PANELS = {"A": (50, 320, 1030, 870), "B": (50, 960, 1030, 1510)}
N_SETUP, N_AFTER = 34, 12

# ------------------------------------------------------------------ pattern library
PAIRS = {
    "triangle": {
        "win": [78, 100, 84, 100, 89, 100, 93, 100, 96, 99],
        "win_after": [99, 106, 103, 112, 118],
        "lose": [100, 78, 96, 79, 91, 78, 87, 79, 83, 80],
        "lose_after": [80, 74, 77, 69, 64],
        "hook": "One of these charts is about to explode. The other is a trap. Chart A, or chart B?",
        "setup": "Both are stuck in a range. Look closely at the lows.",
        "explain": "Chart {W} made higher lows into the same ceiling. That's an ascending triangle. "
                   "Buyers kept stepping in earlier, until it broke out.",
        "name": "ascending triangle",
    },
    "flag": {
        "win": [60, 74, 88, 100, 96, 98, 94, 96, 92, 94],
        "win_after": [94, 101, 106, 113],
        "lose": [60, 72, 67, 81, 77, 89, 86, 95, 93, 99, 98, 100],
        "lose_after": [100, 93, 88, 82],
        "hook": "Both of these charts just pumped. Only one keeps going. Chart A, or chart B?",
        "setup": "Same rally. Now watch how each one pulls back.",
        "explain": "Chart {W} rested in a tight channel while sellers faded. That's a bull flag. "
                   "Chart {L} was a rising wedge. Buyers running out of gas.",
        "name": "bull flag",
    },
    "bottom": {
        "win": [100, 90, 95, 76, 83, 89, 81, 77, 84, 89],
        "win_after": [89, 94, 99, 104],
        "lose": [100, 87, 93, 79, 86, 73, 80, 67, 74, 64],
        "lose_after": [64, 59, 61, 55, 51],
        "hook": "Both stocks crashed. One is a bargain. One is a falling knife. Chart A, or chart B?",
        "setup": "Same drop. Look where each one finds support.",
        "explain": "Chart {W} tested the same low twice and held. That's a double bottom. "
                   "Chart {L} kept making lower lows. Never catch a falling knife.",
        "name": "double bottom",
    },
}


PAIRS["sweep"] = {
    "hook": "If you don't know this pattern, you're a donut. Chart A, or chart B?",
    "setup": "Both charts have equal lows. That's a buffet of stop losses, and smart money is hungry.",
    "reveal": "It's chart {W}! If you picked chart {L}, sorry, you're a donut.",
    "explain": "Chart {W} swept the lows, ate everyone's stops, and closed back above. "
               "Then it ripped through the fair value gap. That's an inverse FVG. "
               "Chart {L} closed below the lows. That's a real breakdown.",
    "cta": "Got it right? Congrats, you're not a donut. Follow CashChief Trades for a new challenge every day.",
    "lose_tag": "DONUT",
    "name": "liquidity sweep + IFVG",
}
HYPE, NORM, DEAD, COUNT = ("+18%", "+2Hz"), ("+14%", "+0Hz"), ("+2%", "-3Hz"), ("-4%", "+0Hz")
PAIRS["sweep"]["clips"] = [  # (phase, text, delivery, pause after)
    (0, "Stop scrolling!", HYPE, 0.05),
    (0, "If you get this wrong, you're officially a donut.", NORM, 0.1),
    (0, "Chart A, or chart B?", HYPE, 0.15),
    (1, "Both charts have equal lows. That's an all you can eat buffet of stop losses.", NORM, 0.3),
    (1, "And smart money skipped breakfast.", DEAD, 0.2),
    (2, "Which one are you buying? Lock it in!", HYPE, 0.1),
    (2, "Three. Two. One.", COUNT, 0.1),
    (3, "It's chart {W}!", HYPE, 0.4),
    (3, "If you picked chart {L}, congratulations. You're a donut. With sprinkles.", DEAD, 0.3),
    (4, "Chart {W} swept the lows, ate everybody's stop losses, then closed right back above. Yoink!", NORM, 0.15),
    (4, "Then it ripped straight through the fair value gap. That's an inverse FVG. Chef's kiss.", NORM, 0.15),
    (4, "Chart {L} closed below the lows. That's not a sweep.", NORM, 0.3),
    (4, "That's just falling. With style.", DEAD, 0.2),
    (5, "Got it right? Certified not a donut!", HYPE, 0.1),
    (5, "Follow CashChief Trades for a new challenge every day.", NORM, 0.25),
    (5, "Donuts welcome.", DEAD, 0.3),
]
LIQ = 80.0


def build_sweep(win, rnd):
    pts = [100, 87, 95, 80.3, 91, 80.5, 89]
    n, legs = N_SETUP - 5, 6
    cs, o = [], pts[0]
    for i in range(n):
        x = (i + 1) / n * legs; j = min(int(x), legs - 1); f = x - j
        c = max(pts[j] + (pts[j + 1] - pts[j]) * f + rnd.gauss(0, 0.7), LIQ + 0.3)
        cs.append((o, c, max(o, c) + abs(rnd.gauss(0, 0.9)), max(min(o, c) - abs(rnd.gauss(0, 0.9)), LIQ)))
        o = c
    p = o
    if win:
        cs += [(p, 86, p + 0.5, 85.5), (86, 81, 86.2, 80.8), (81, 81.8, 82.5, 80.6),
               (81.8, 81.6, 82.2, 76.3), (81.6, 83, 83.4, 81.2)]
        after = [83, 86.5, 85, 90, 88.5, 95, 99]
    else:
        cs += [(p, 86, p + 0.5, 85.5), (86, 81, 86.2, 80.8), (81, 80.4, 82.5, 80.1),
               (80.4, 78.1, 80.6, 77.7), (78.1, 78.8, 79.7, 77.8)]
        after = [78.8, 76, 77.5, 72, 73.5, 68, 66]
    o, legs = cs[-1][1], len(after) - 1
    for i in range(N_AFTER):
        x = (i + 1) / N_AFTER * legs; j = min(int(x), legs - 1); f = x - j
        c = after[j] + (after[j + 1] - after[j]) * f + rnd.gauss(0, 0.6)
        cs.append((o, c, max(o, c) + abs(rnd.gauss(0, .8)), min(o, c) - abs(rnd.gauss(0, .8))))
        o = c
    ann = {"liq": LIQ}
    if win:
        ann.update(fvg=(82.5, 85.5, N_SETUP - 5), sweep_i=N_SETUP - 2)
    else:
        ann.update(below_i=N_SETUP - 2)
    return cs, ann


def donut(size):
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([s * .04, s * .04, s * .96, s * .96], fill=(214, 150, 80), outline=(110, 62, 25), width=max(3, int(s * .03)))
    pts = [(s / 2 + s * (0.40 + 0.025 * math.sin(7 * a)) * math.cos(a), s / 2 + s * (0.40 + 0.025 * math.sin(7 * a)) * math.sin(a))
           for a in [2 * math.pi * k / 72 for k in range(72)]]
    d.polygon(pts, fill=(255, 120, 190))
    rnd = random.Random(3)
    cols = [(255, 255, 255), (255, 214, 0), (64, 196, 255), (0, 230, 118), (255, 61, 87)]
    for _ in range(28):
        a = rnd.uniform(0, 2 * math.pi); r = rnd.uniform(s * .2, s * .37)
        x, y = s / 2 + r * math.cos(a), s / 2 + r * math.sin(a)
        b = rnd.uniform(0, math.pi); dx, dy = math.cos(b) * s * .03, math.sin(b) * s * .03
        d.line([(x - dx, y - dy), (x + dx, y + dy)], fill=rnd.choice(cols), width=max(3, int(s * .02)))
    d.ellipse([s * .37, s * .37, s * .63, s * .63], fill=(0, 0, 0, 0), outline=(110, 62, 25), width=max(3, int(s * .02)))
    for ex in (0.36, 0.64):  # silly eyes
        cx, cy = s * ex, s * 0.24
        d.ellipse([cx - s * .07, cy - s * .07, cx + s * .07, cy + s * .07], fill=WHITE, outline=(0, 0, 0), width=3)
        d.ellipse([cx - s * .03 + s * .02, cy - s * .03, cx + s * .03 + s * .02, cy + s * .03], fill=(0, 0, 0))
    d.arc([s * .33, s * .66, s * .67, s * .86], 200, 340, fill=(0, 0, 0), width=max(3, int(s * .02)))
    return img


def pick_pair(topic):
    t = topic.lower()
    if any(x in t for x in ("sweep", "liquidity", "ifvg", "fvg", "ict", "donut")):
        return "sweep"
    for k in PAIRS:
        if k in t or (k == "bottom" and "knife" in t) or (k == "flag" and "pump" in t):
            return k
    return list(PAIRS)[date.today().toordinal() % len(PAIRS)]


def build(points, after, rnd):
    def path(pts, n):
        legs = len(pts) - 1
        out = []
        for i in range(n):
            x = (i + 1) / n * legs
            j = min(int(x), legs - 1)
            f = x - j
            out.append(pts[j] + (pts[j + 1] - pts[j]) * f + rnd.gauss(0, 0.8))
        return out
    closes = path(points, N_SETUP) + path(after, N_AFTER)
    candles, o = [], points[0]
    for c in closes:
        candles.append((o, c, max(o, c) + abs(rnd.gauss(0, 1.3)), min(o, c) - abs(rnd.gauss(0, 1.3))))
        o = c + rnd.gauss(0, 0.3)
    return candles


# ------------------------------------------------------------------ drawing helpers
def text_img(text, size, fill=WHITE, stroke=12, accent=None, maxw=W - 120):
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    words = text.split()
    while True:  # shrink until the longest line fits the frame
        f = M.font(size)
        lines, cur = [], ""
        for wd in words:
            cand = (cur + " " + wd).strip()
            if cur and tmp.textlength(cand, font=f) > maxw:
                lines.append(cur); cur = wd
            else:
                cur = cand
        lines.append(cur)
        if max(tmp.textlength(l, font=f) for l in lines) + stroke * 2 <= maxw or size <= 50:
            break
        size -= 6
    img = Image.new("RGBA", (W, int(size * 1.25 * len(lines) + stroke * 4)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    key = max(words, key=len) if accent else None
    y = stroke * 2
    for ln in lines:
        x = (W - d.textlength(ln, font=f)) / 2
        for wd in ln.split():
            d.text((x, y), wd, font=f, fill=accent if wd == key else fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
            x += d.textlength(wd + " ", font=f)
        y += int(size * 1.25)
    return img.crop(img.getbbox())


def pill(text, size, fg, bg, pad=(34, 16), outline=None):
    f = M.font(size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw = tmp.textlength(text, font=f)
    w, h = int(tw + pad[0] * 2), int(size * 1.2 + pad[1] * 2)
    img = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, w + 4, h + 4], radius=h // 2, fill=bg, outline=outline, width=5 if outline else 0)
    d.text((4 + pad[0], 4 + pad[1] - size * 0.08), text, font=f, fill=fg)
    return img


def paste_center(canvas, img, cx, cy, scale=1.0):
    if abs(scale - 1) > 0.01:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BILINEAR)
    canvas.paste(img, (int(cx - img.width / 2), int(cy - img.height / 2)), img)


def ease_out_back(x):
    x = max(0.0, min(1.0, x))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def clamp(x):
    return max(0.0, min(1.0, x))


def background():
    bg = Image.new("RGB", (W, H + 120), (0, 0, 0))
    d = ImageDraw.Draw(bg)
    for y in range(H + 120):
        k = y / (H + 120)
        d.line([(0, y), (W, y)], fill=(int(6 + 10 * k), int(9 + 8 * k), int(22 + 22 * (1 - abs(k - .5) * 2))))
    for x in range(0, W, 60):
        d.line([(x, 0), (x, H + 120)], fill=(18, 26, 46), width=1)
    for y in range(0, H + 120, 60):
        d.line([(0, y), (W, y)], fill=(18, 26, 46), width=1)
    return bg


def brand_layer():
    img = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f1, f2 = M.font(56), M.font(34)
    name = M.PAGE
    pw = d.textlength(name, font=f1) + 140
    x0 = (W - pw) / 2
    d.rounded_rectangle([x0, 70, x0 + pw, 160], radius=45, fill=(0, 0, 0, 220), outline=GOLD, width=5)
    d.ellipse([x0 + 22, 88, x0 + 76, 142], fill=GOLD)
    d.text((x0 + 36, 88), "$", font=M.font(42), fill=(0, 0, 0))
    d.text((x0 + 96, 82), name, font=f1, fill=WHITE)
    tag = "TRADING CHALLENGE"
    tw = d.textlength(tag, font=f2)
    d.rounded_rectangle([(W - tw) / 2 - 22, 182, (W + tw) / 2 + 22, 236], radius=14, fill=(255, 61, 87, 235))
    d.text(((W - tw) / 2, 186), tag, font=f2, fill=WHITE)
    return img


TV_BG, TV_GRID, INK, AXIS = (201, 192, 174), (189, 179, 160), (22, 22, 22), (72, 68, 60)
UP_BODY, SW_UP, SW_DN, LIQ_COL = (246, 244, 238), (28, 150, 80), (205, 45, 45), (25, 80, 200)


@lru_cache(None)
def rfont(size):
    for fp in ["/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return M.font(size)


def px(v):
    """map synthetic price -> realistic NQ futures price string"""
    return f"{round((26000 + v * 4) * 4) / 4:,.2f}"


def dashed_h(d, xa, xb, y, col, w=2, on=10, off=8):
    x = xa
    while x < xb:
        d.line([(x, y), (min(x + on, xb), y)], fill=col, width=w); x += on + off


def dashed_v(d, x, ya, yb, col, w=2, on=10, off=8):
    y = ya
    while y < yb:
        d.line([(x, y), (x, min(y + on, yb))], fill=col, width=w); y += on + off


def draw_panel(cv, d, letter, candles, n_vis, state, t_state, t, show_q, lines_k, pct, ann=None, marks=None, show_liq=False):
    x0, y0, x1, y1 = PANELS[letter]
    edge, ew = (60, 56, 50), 4
    if state == "win":
        edge, ew = GREEN, 12
    elif state == "lose":
        edge, ew = RED, 12
    d.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=TV_BG, outline=edge, width=ew)
    # header: letter badge + symbol line like a real platform
    lc = INK if state == "neutral" else (SW_UP if state == "win" else SW_DN)
    d.ellipse([x0 + 22, y0 + 18, x0 + 100, y0 + 96], fill=lc)
    d.text((x0 + 40, y0 + 22), letter, font=M.font(56), fill=WHITE)
    d.text((x0 + 116, y0 + 26), f"NQ1! \u00b7 Nasdaq 100 \u00b7 1m", font=rfont(30), fill=INK)
    # geometry
    cx0, cy0, cx1, cy1 = x0 + 20, y0 + 108, x1 - 150, y1 - 52
    lo = min(c[3] for c in candles); hi = max(c[2] for c in candles)
    pad = (hi - lo) * 0.08; lo -= pad; hi += pad
    sy = lambda v: cy1 - (v - lo) / (hi - lo) * (cy1 - cy0)
    slot = (cx1 - cx0) / (N_SETUP + N_AFTER)
    # grid + price axis
    step = next(st for st in (1, 2, 2.5, 5, 10, 20) if st >= (hi - lo) / 6)
    v = math.ceil(lo / step) * step
    while v < hi:
        y = sy(v)
        d.line([(cx0, y), (cx1, y)], fill=TV_GRID, width=1)
        d.text((cx1 + 14, y - 14), px(v), font=rfont(25), fill=AXIS)
        v += step
    for k in range(0, N_SETUP + N_AFTER, 10):  # time axis
        xx = cx0 + slot * (k + .5)
        d.text((xx - 30, cy1 + 14), f"0{3 + (15 + k) // 60}:{(15 + k) % 60:02d}", font=rfont(24), fill=AXIS)
    # future zone divider
    fx = cx0 + slot * N_SETUP
    dashed_v(d, fx, cy0, cy1, (95, 88, 76), w=2)
    if show_q:
        s = 1 + 0.08 * math.sin(t * 7)
        d.text((fx + (cx1 - fx) / 2 - 40 * s, (cy0 + cy1) / 2 - 95 * s), "?", font=M.font(int(150 * s)), fill=GOLD,
               stroke_width=8, stroke_fill=INK)
    # generic pattern level (non-sweep patterns)
    if lines_k > 0:
        tail = candles[int(N_SETUP * 0.4):N_SETUP]
        if state == "win":
            lvl = max(c[1] for c in tail); col, lab = (215, 140, 0), "BREAKOUT"
        else:
            lvl = min(c[1] for c in tail); col, lab = SW_DN, "BREAKDOWN"
        xe = cx0 + (cx1 - cx0) * lines_k
        dashed_h(d, cx0, xe, sy(lvl), col, w=6, on=22, off=14)
        if lines_k > 0.6:
            d.text((cx0 + 8, sy(lvl) - (54 if state == "win" else -10)), lab, font=M.font(36), fill=col,
                   stroke_width=5, stroke_fill=WHITE)
    if ann and show_liq:
        yl = sy(ann["liq"])
        dashed_h(d, cx0, cx1, yl, LIQ_COL, w=4, on=16, off=10)
        d.text((cx0 + 10, yl + 8), "$$$ EQUAL LOWS", font=M.font(30), fill=LIQ_COL, stroke_width=4, stroke_fill=WHITE)
    if ann and marks and "fvg" in ann and t >= marks["fvg"]:
        flo, fhi, fi = ann["fvg"]
        inv = t >= marks["ifvg"]
        e2 = SW_UP if inv else SW_DN
        fx0 = cx0 + slot * (fi + 1)
        d.rectangle([fx0, sy(fhi), cx1, sy(flo)], fill=e2 + (85,), outline=e2, width=3)
        d.text((fx0 + slot * 7, sy(fhi) - 50), "IFVG" if inv else "FVG", font=M.font(40), fill=e2,
               stroke_width=6, stroke_fill=WHITE)
    # candles (white up / black down, black wicks)
    full = int(n_vis); frac = n_vis - full
    vis, last = [], None
    for i in range(min(full + 1, len(candles))):
        o, c, h, l = candles[i]
        if i == full:
            if frac <= 0.02:
                break
            c = o + (c - o) * frac
            h, l = max(o, c), min(o, c)
        x = cx0 + slot * (i + 0.5)
        d.line([(x, sy(h)), (x, sy(l))], fill=INK, width=2)
        bt, bb = sy(max(o, c)), max(sy(min(o, c)), sy(max(o, c)) + 2)
        if c >= o:
            d.rectangle([x - slot * .3, bt, x + slot * .3, bb], fill=UP_BODY, outline=INK, width=2)
        else:
            d.rectangle([x - slot * .3, bt, x + slot * .3, bb], fill=INK)
        vis.append((x, h, l)); last = (x, c)
    # swing markers (fractals) like the screenshot
    for i in range(2, len(vis) - 2):
        x, h, l = vis[i]
        if h >= max(vis[j][1] for j in (i - 2, i - 1, i + 1, i + 2)):
            yy = sy(h) - 16
            d.polygon([(x - 8, yy), (x + 8, yy), (x, yy - 12)], fill=SW_UP)
        if l <= min(vis[j][2] for j in (i - 2, i - 1, i + 1, i + 2)):
            yy = sy(l) + 16
            d.polygon([(x - 8, yy), (x + 8, yy), (x, yy + 12)], fill=SW_DN)
    if ann and marks:
        for key, idx, col, lab in (("sweep", "sweep_i", (215, 140, 0), "STOPS GRABBED"), ("below", "below_i", SW_DN, "CLOSED BELOW")):
            if idx in ann and t >= marks[key]:
                i = ann[idx]; x = cx0 + slot * (i + .5)
                y = sy(candles[i][3]) if key == "sweep" else sy(candles[i][1])
                r = 46 * max(0.1, ease_out_back((t - marks[key]) / 0.3))
                d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=7)
                d.text((x + 56 if key == "sweep" else x - 210, y - 22 if key == "sweep" else y - 118), lab,
                       font=M.font(32), fill=col, stroke_width=5, stroke_fill=WHITE)
    if last:  # crosshair-style live price + axis tag
        x, c = last
        dashed_h(d, cx0, cx1, sy(c), (95, 88, 76), w=2)
        tag = px(c)
        d.rectangle([cx1 + 4, sy(c) - 20, x1 - 10, sy(c) + 20], fill=INK)
        d.text((cx1 + 12, sy(c) - 15), tag, font=rfont(26), fill=WHITE)
    if state == "lose":
        d.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=(60, 0, 10, int(80 * clamp(t_state / 0.4))))
    return (x1 - 210, y0 + 58)


# ------------------------------------------------------------------ audio
def sfx_track(path, total, ticks, ding, booms=(), trombone=None, pops=()):
    sr = 44100
    n = int(total * sr) + sr
    buf = [0.0] * n

    def add(t0, dur, fn):
        s = int(t0 * sr)
        for k in range(int(dur * sr)):
            if s + k < n:
                buf[s + k] += fn(k / sr)
    for tt in ticks:
        add(tt, 0.09, lambda x: 0.5 * math.sin(2 * math.pi * 1500 * x) * math.exp(-x * 45))
    add(ding, 1.2, lambda x: 0.45 * (math.sin(2 * math.pi * 880 * x) + 0.6 * math.sin(2 * math.pi * 1320 * x))
        * math.exp(-x * 4))
    add(ding - 0.35, 0.35, lambda x: 0.25 * random.uniform(-1, 1) * (x / 0.35) ** 2)  # whoosh
    for tb in booms:  # deep comedy thud
        add(tb, 0.9, lambda x: 0.9 * math.sin(2 * math.pi * (38 * x + 6 * (1 - math.exp(-x * 9)))) * math.exp(-x * 4.5)
            + 0.3 * random.uniform(-1, 1) * math.exp(-x * 60))
    for tp in pops:  # cartoon pop
        add(tp, 0.1, lambda x: 0.4 * math.sin(2 * math.pi * (400 * x + 3000 * x * x)) * math.exp(-x * 25))
    if trombone is not None:  # sad trombone: wah wah wah waaah
        t0 = trombone
        for f0, dur in ((233, 0.36), (220, 0.36), (208, 0.36), (196, 1.0)):
            def brass(x, f0=f0, dur=dur):
                f = f0 * (1 - 0.06 * max(0, x - 0.4) / 0.6) * (1 + 0.012 * math.sin(2 * math.pi * 5.5 * x))
                env = min(1, x / 0.04) * min(1, (dur - x) / 0.12)
                return 0.16 * env * sum(math.sin(2 * math.pi * f * h * x) / h for h in (1, 2, 3, 4, 5))
            add(t0, dur, brass)
            t0 += dur + 0.03
    pcm = array("h", (int(max(-1, min(1, v)) * 32000) for v in buf))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ------------------------------------------------------------------ main render
def render(topic, out_dir):
    kind = pick_pair(topic)
    P = PAIRS[kind]
    rnd = random.Random(date.today().toordinal() + len(topic))
    win = rnd.choice("AB")
    lose = "B" if win == "A" else "A"
    anns = {"A": None, "B": None}
    if kind == "sweep":
        cw, aw = build_sweep(True, rnd)
        cl, al = build_sweep(False, rnd)
        charts, anns = {win: cw, lose: cl}, {win: aw, lose: al}
    else:
        charts = {win: build(P["win"], P["win_after"], rnd), lose: build(P["lose"], P["lose_after"], rnd)}
    parts = [
        P["hook"],
        P["setup"],
        "Which one do you buy? Lock it in. Three. Two. One.",
        P.get("reveal", "It's chart {W}! Chart {L} was the trap.").format(W=win, L=lose),
        P["explain"].format(W=win, L=lose),
        P.get("cta", "Got it right? Follow CashChief Trades for a new challenge every day."),
    ]
    name = f"{date.today():%Y-%m-%d}-challenge-{kind}"
    work = M.ROOT / "build" / name
    work.mkdir(parents=True, exist_ok=True)
    M.log(f"challenge: {kind} | winner = {win}")
    styles = [HYPE, NORM, NORM, HYPE, NORM, HYPE]
    clips = P.get("clips") or [(i, t, styles[i], 0.2) for i, t in enumerate(parts)]
    clips = [(ph, tx.format(W=win, L=lose), st, gap) for ph, tx, st, gap in clips]
    M.log("HOOK: " + " ".join(c[1] for c in clips if c[0] == 0))
    raw, total = M.make_voice([(tx, st[0], st[1], gap) for _, tx, st, gap in clips], work)
    segs = []
    for ph in range(6):  # merge clips back into the 6 story phases
        mine = [r for r, c in zip(raw, clips) if c[0] == ph]
        segs.append({"start": mine[0]["start"], "dur": sum(m["dur"] for m in mine),
                     "words": [w for m in mine for w in m["words"]]})
    M.log(f"voice = {total:.1f}s")

    # timeline
    t_draw_end = segs[1]["start"] + segs[1]["dur"] * 0.9
    q = segs[2]
    nums = [w for w in q["words"] if w[2].lower().strip(".,!") in ("three", "two", "one")][-3:]
    count_times = [w[0] for w in nums] if len(nums) == 3 else [q["start"] + q["dur"] - 2.4 + i * 0.7 for i in range(3)]
    t_rev = segs[3]["words"][0][0] if segs[3]["words"] else segs[3]["start"]
    t_exp, t_cta = segs[4]["start"], segs[5]["start"]

    def word_t(seg, w, nth, default):
        hits = [x[0] for x in seg["words"] if x[2].lower().strip(".,!?'") == w]
        return hits[nth - 1] if len(hits) >= nth else default
    e = segs[4]
    marks = {"sweep": word_t(e, "swept", 1, e["start"] + 0.3), "fvg": word_t(e, "gap", 1, e["start"] + 3.5),
             "ifvg": word_t(e, "inverse", 1, e["start"] + 5.5), "below": word_t(e, "closed", 2, e["start"] + 8)}
    t_donut = word_t(segs[0], "donut", 1, 1.5)
    donut_s, donut_b = donut(230), donut(300)
    donut_lab = pill("DONUT", 58, WHITE, (255, 120, 190, 255), pad=(40, 14))

    # captions
    chunks = []
    for s in raw:
        ws = s["words"]
        for j in range(0, len(ws), 3):
            g = ws[j:j + 3]
            chunks.append([g[0][0], g[-1][1], " ".join(w for _, _, w in g).upper()])
    for k in range(len(chunks) - 1):
        if chunks[k + 1][0] - chunks[k][1] < 0.6:
            chunks[k][1] = chunks[k + 1][0]
    chunks[0][0] = 0.0
    cap_imgs = [text_img(c[2], 104, accent=(GOLD if i % 2 == 0 else GREEN)) for i, c in enumerate(chunks)]

    bg = background()
    brand = brand_layer()
    aorb = pill("A  OR  B ?", 84, (0, 0, 0), GOLD + (255,), pad=(50, 18))
    follow = pill("FOLLOW FOR DAILY CHALLENGES", 50, (0, 0, 0), GOLD + (255,), pad=(40, 16))
    pct_w = round((charts[win][-1][1] / charts[win][N_SETUP - 1][1] - 1) * 100)
    pct_l = round((charts[lose][-1][1] / charts[lose][N_SETUP - 1][1] - 1) * 100)
    stamp = {win: pill(f"WINNER +{pct_w}%", 44, (0, 0, 0), GREEN + (255,)),
             lose: pill(f"{P.get('lose_tag', 'TRAP')} {pct_l}%", 44, WHITE, RED + (255,))}
    handle = text_img("@" + M.PAGE.lower().replace(" ", ""), 34, fill=(220, 225, 235), stroke=4)
    nums_img = {n: text_img(str(n), 210, fill=WHITE, stroke=14) for n in (3, 2, 1)}

    sfx = work / "sfx.wav"
    if kind == "sweep":
        d1 = word_t(segs[3], "donut", 1, t_rev + 2.5)
        sfx_track(sfx, total, count_times, t_rev, booms=[d1], pops=[t_donut, segs[2]["start"], t_cta])
    else:
        sfx_track(sfx, total, count_times, t_rev, pops=[0.05, segs[2]["start"], t_cta])

    M.out_dir = out_dir
    out = out_dir / f"{name}.mp4"
    music = ("aevalsrc='0.35*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*0.25*t))"
             "+0.25*sin(2*PI*164.81*t)*(0.6+0.4*sin(2*PI*0.18*t+1))"
             "+0.2*sin(2*PI*220*t)*(0.5+0.5*sin(2*PI*0.5*t))"
             "+0.5*sin(2*PI*55*t)*exp(-12*mod(t,0.6))"
             "+0.15*sin(2*PI*329.6*t)*(0.5+0.5*sin(2*PI*0.4*t))'"
             f":s=44100:d={total:.2f},aformat=channel_layouts=stereo")
    fc = (f"{music},lowpass=f=2500,volume=0.09,afade=t=in:d=0.8,afade=t=out:st={max(total-2,0):.2f}:d=2[m];"
          f"[1:a]highpass=f=85,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3500:t=q:w=1.5:g=2,"
          f"acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2,"
          f"loudnorm=I=-15:TP=-1.5:LRA=9,asplit=2[vo][key];"
          f"[m][key]sidechaincompress=threshold=0.03:ratio=5:attack=30:release=350[md];"
          f"[2:a]volume=0.32,aformat=channel_layouts=stereo[fx];"
          f"[vo][fx][md]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95[a]")
    cmd = [M.FF, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(work / "voice.wav"), "-i", str(sfx), "-filter_complex", fc,
           "-map", "0:v", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium",
           "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    nframes = int(total * FPS)
    M.log(f"rendering {nframes} frames ...")
    ci = 0
    for fi in range(nframes):
        t = fi / FPS
        off = int((t * 24) % 60)
        cv = bg.crop((0, off, W, off + H))
        d = ImageDraw.Draw(cv, "RGBA")
        revealed = t >= t_rev
        n_setup = N_SETUP * (1 - (1 - clamp(t / t_draw_end)) ** 2)
        n_after = N_AFTER * clamp((t - t_rev) / 1.1) if revealed else 0
        stamp_pos = {}
        for L in "AB":
            state = "neutral"
            if revealed and t >= t_rev + 1.0:
                state = "win" if L == win else "lose"
            lines_k = clamp((t - t_exp) / 1.2) if (t >= t_exp and not anns[L]) else 0
            show_q = (t_draw_end * 0.6 < t < t_rev)
            stamp_pos[L] = draw_panel(cv, d, L, charts[L], n_setup + n_after, state,
                                      t - t_rev - 1.0, t, show_q, lines_k, 0,
                                      anns[L], marks, t > t_draw_end * 0.45)
        # stamps
        if revealed and t >= t_rev + 1.0:
            k = ease_out_back((t - t_rev - 1.0) / 0.35)
            for L in "AB":
                x, y = stamp_pos[L]
                paste_center(cv, stamp[L], x + 30, y, 0.3 + 0.7 * k)
        if kind == "sweep" and t_rev + 1.0 <= t < t_exp + 0.6:
            px0, py0, px1, py1 = PANELS[lose]
            k = ease_out_back((t - t_rev - 1.0) / 0.4)
            paste_center(cv, donut_b.rotate(14 * math.sin(t * 7), resample=Image.BICUBIC),
                         (px0 + px1) / 2, (py0 + py1) / 2 - 30, 0.2 + 0.8 * k)
            paste_center(cv, donut_lab, (px0 + px1) / 2, (py0 + py1) / 2 + 155, 0.2 + 0.8 * k)
        # center badge: A OR B / countdown / follow
        cy = 915
        if t < segs[1]["start"] or (q["start"] <= t < count_times[0]):
            t0 = 0 if t < segs[1]["start"] else q["start"]
            k = ease_out_back((t - t0) / 0.4)
            paste_center(cv, aorb, W / 2, cy, (0.2 + 0.8 * k) * (1 + 0.03 * math.sin(t * 8)))
            if kind == "sweep" and t_donut <= t < segs[1]["start"]:
                kd = ease_out_back((t - t_donut) / 0.35)
                paste_center(cv, donut_s.rotate(t * 90 % 360, resample=Image.BICUBIC), W - 150, cy, 0.2 + 0.8 * kd)
        elif count_times[0] <= t < t_rev:
            idx = sum(1 for ct in count_times if t >= ct) - 1
            n = 3 - idx
            k = ease_out_back((t - count_times[idx]) / 0.25)
            r = 125
            d.ellipse([W / 2 - r, cy - r, W / 2 + r, cy + r], fill=(0, 0, 0, 230), outline=GOLD, width=10)
            frac = clamp((t - count_times[idx]) / 0.7)
            d.arc([W / 2 - r + 5, cy - r + 5, W / 2 + r - 5, cy + r - 5], -90, -90 + 360 * frac, fill=RED, width=12)
            paste_center(cv, nums_img[n], W / 2, cy, 0.5 + 0.5 * k)
        elif t >= t_cta:
            k = ease_out_back((t - t_cta) / 0.4)
            paste_center(cv, follow, W / 2, cy, (0.2 + 0.8 * k) * (1 + 0.04 * math.sin(t * 9)))
            if kind == "sweep" and t < t_cta + 2.5:
                paste_center(cv, donut_s.rotate(-t * 120 % 360, resample=Image.BICUBIC), W / 2, cy - 330,
                             ease_out_back((t - t_cta) / 0.35) * 0.9)
        # flash on reveal
        if t_rev + 1.0 <= t < t_rev + 1.25:
            a = int(140 * (1 - (t - t_rev - 1.0) / 0.25))
            d.rectangle([0, 0, W, H], fill=(255, 255, 255, a))
        # brand + progress
        cv.paste(brand, (0, 0), brand)
        d.rectangle([0, 0, int(W * t / total), 14], fill=GOLD)
        paste_center(cv, handle, W / 2, H - 70)
        # captions
        while ci + 1 < len(chunks) and t >= chunks[ci + 1][0]:
            ci += 1
        a, b, _ = chunks[ci]
        if a <= t < b + 0.05:
            k = ease_out_back((t - a) / 0.18)
            paste_center(cv, cap_imgs[ci], W / 2, 1660, 0.75 + 0.25 * k)
        proc.stdin.write(cv.tobytes())
        if fi % 150 == 0:
            M.log(f"  frame {fi}/{nframes}")
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg encode failed")
    meta = {"format": "challenge", "pattern": kind, "winner": win, "script": parts}
    (out_dir / f"{name}.json").write_text(__import__("json").dumps(meta, indent=2))
    M.log(f"DONE -> output/{out.name}  ({total:.1f}s, {W}x{H})")
    return out
