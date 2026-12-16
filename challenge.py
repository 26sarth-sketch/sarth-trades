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

from PIL import Image, ImageDraw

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


def pick_pair(topic):
    t = topic.lower()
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
    f = M.font(size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    words, lines, cur = text.split(), [], ""
    for wd in words:
        cand = (cur + " " + wd).strip()
        if cur and tmp.textlength(cand, font=f) > maxw:
            lines.append(cur); cur = wd
        else:
            cur = cand
    lines.append(cur)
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


def draw_panel(cv, d, letter, candles, n_vis, state, t_state, t, show_q, lines_k, pct):
    x0, y0, x1, y1 = PANELS[letter]
    edge, ew = PANEL_EDGE, 4
    if state == "win":
        edge, ew = GREEN, 10
    elif state == "lose":
        edge, ew = RED, 10
    d.rounded_rectangle([x0, y0, x1, y1], radius=36, fill=PANEL_BG + (235,), outline=edge, width=ew)
    # label
    lc = WHITE if state == "neutral" else (GREEN if state == "win" else RED)
    d.ellipse([x0 + 24, y0 + 20, x0 + 114, y0 + 110], fill=lc)
    d.text((x0 + 46, y0 + 25), letter, font=M.font(66), fill=(0, 0, 0))
    # chart area
    cx0, cy0, cx1, cy1 = x0 + 34, y0 + 120, x1 - 34, y1 - 30
    lo = min(c[3] for c in candles); hi = max(c[2] for c in candles)
    pad = (hi - lo) * 0.06; lo -= pad; hi += pad
    sy = lambda v: cy1 - (v - lo) / (hi - lo) * (cy1 - cy0)
    slot = (cx1 - cx0) / (N_SETUP + N_AFTER)
    # future zone
    fx = cx0 + slot * N_SETUP
    for yy in range(int(cy0), int(cy1), 26):
        d.line([(fx, yy), (fx, yy + 12)], fill=(70, 85, 120), width=3)
    if show_q:
        s = 1 + 0.08 * math.sin(t * 7)
        f = M.font(int(150 * s))
        d.text((fx + (cx1 - fx) / 2 - 40 * s, (cy0 + cy1) / 2 - 95 * s), "?", font=f, fill=GOLD,
               stroke_width=8, stroke_fill=(0, 0, 0))
    # pattern lines (explain phase)
    if lines_k > 0:
        setup = candles[:N_SETUP]
        tail = setup[int(N_SETUP * 0.4):]
        if state == "win":
            lvl = max(c[1] for c in tail); col, lab = GOLD, "BREAKOUT"
        else:
            lvl = min(c[1] for c in tail); col, lab = (255, 140, 0), "BREAKDOWN"
        xe = cx0 + (cx1 - cx0) * lines_k
        x = cx0
        while x < xe:
            d.line([(x, sy(lvl)), (min(x + 22, xe), sy(lvl))], fill=col, width=6)
            x += 36
        if lines_k > 0.6:
            d.text((cx0 + 8, sy(lvl) - (58 if state == "win" else -12)), lab, font=M.font(38), fill=col,
                   stroke_width=5, stroke_fill=(0, 0, 0))
    # candles
    full = int(n_vis)
    frac = n_vis - full
    last = None
    for i in range(min(full + 1, len(candles))):
        o, c, h, l = candles[i]
        if i == full:
            if frac <= 0.02:
                break
            c = o + (c - o) * frac
            h, l = max(o, c), min(o, c)
        col = GREEN if c >= o else RED
        x = cx0 + slot * (i + 0.5)
        d.line([(x, sy(h)), (x, sy(l))], fill=col, width=4)
        d.rectangle([x - slot * 0.33, sy(max(o, c)), x + slot * 0.33, sy(min(o, c)) + 3], fill=col)
        last = (x, c)
    if last:  # live price marker
        x, c = last
        d.line([(x + slot, sy(c)), (cx1, sy(c))], fill=(120, 140, 180, 160), width=2)
        d.ellipse([x - 9, sy(c) - 9, x + 9, sy(c) + 9], fill=WHITE)
    # loser dim + stamps
    if state == "lose":
        d.rounded_rectangle([x0, y0, x1, y1], radius=36, fill=(40, 0, 10, int(90 * clamp(t_state / 0.4))))
    return (x1 - 210, y0 + 62)


# ------------------------------------------------------------------ audio
def sfx_track(path, total, ticks, ding):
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
    charts = {win: build(P["win"], P["win_after"], rnd), lose: build(P["lose"], P["lose_after"], rnd)}
    parts = [
        P["hook"],
        P["setup"],
        "Which one do you buy? Lock it in. Three. Two. One.",
        f"It's chart {win}! Chart {lose} was the trap.",
        P["explain"].format(W=win, L=lose),
        "Got it right? Follow CashChief Trades for a new challenge every day.",
    ]
    name = f"{date.today():%Y-%m-%d}-challenge-{kind}"
    work = M.ROOT / "build" / name
    work.mkdir(parents=True, exist_ok=True)
    M.log(f"challenge: {kind} | winner = {win}")
    M.log("HOOK: " + parts[0])
    segs, total = M.make_voice(parts, work)
    M.log(f"voice = {total:.1f}s")

    # timeline
    t_draw_end = segs[1]["start"] + segs[1]["dur"] * 0.9
    q = segs[2]
    nums = [w for w in q["words"] if w[2].lower().strip(".,!") in ("three", "two", "one")][-3:]
    count_times = [w[0] for w in nums] if len(nums) == 3 else [q["start"] + q["dur"] - 2.4 + i * 0.7 for i in range(3)]
    t_rev = segs[3]["words"][0][0] if segs[3]["words"] else segs[3]["start"]
    t_exp, t_cta = segs[4]["start"], segs[5]["start"]

    # captions
    chunks = []
    for s in segs:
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
             lose: pill(f"TRAP {pct_l}%", 44, WHITE, RED + (255,))}
    handle = text_img("@" + M.PAGE.lower().replace(" ", ""), 34, fill=(220, 225, 235), stroke=4)
    nums_img = {n: text_img(str(n), 210, fill=WHITE, stroke=14) for n in (3, 2, 1)}

    sfx = work / "sfx.wav"
    sfx_track(sfx, total, count_times, t_rev)

    M.out_dir = out_dir
    out = out_dir / f"{name}.mp4"
    music = ("aevalsrc='0.35*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*0.25*t))"
             "+0.25*sin(2*PI*164.81*t)*(0.6+0.4*sin(2*PI*0.18*t+1))"
             "+0.2*sin(2*PI*220*t)*(0.5+0.5*sin(2*PI*0.5*t))"
             "+0.9*sin(2*PI*52*t)*exp(-9*mod(t,0.6))'"
             f":s=44100:d={total:.2f},aformat=channel_layouts=stereo")
    fc = (f"{music},lowpass=f=1000,volume=0.06,afade=t=in:d=0.5,afade=t=out:st={max(total-1.5,0):.2f}:d=1.5[m];"
          f"[1:a]loudnorm=I=-15:TP=-1.5:LRA=11[vo];[2:a]volume=0.55,aformat=channel_layouts=stereo[fx];"
          f"[vo][fx][m]amix=inputs=3:duration=first:normalize=0[a]")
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
            lines_k = clamp((t - t_exp) / 1.2) if t >= t_exp else 0
            show_q = (t_draw_end * 0.6 < t < t_rev)
            stamp_pos[L] = draw_panel(cv, d, L, charts[L], n_setup + n_after, state,
                                      t - t_rev - 1.0, t, show_q, lines_k, 0)
        # stamps
        if revealed and t >= t_rev + 1.0:
            k = ease_out_back((t - t_rev - 1.0) / 0.35)
            for L in "AB":
                x, y = stamp_pos[L]
                paste_center(cv, stamp[L], x + 30, y, 0.3 + 0.7 * k)
        # center badge: A OR B / countdown / follow
        cy = 915
        if t < segs[1]["start"] or (q["start"] <= t < count_times[0]):
            t0 = 0 if t < segs[1]["start"] else q["start"]
            k = ease_out_back((t - t0) / 0.4)
            paste_center(cv, aorb, W / 2, cy, (0.2 + 0.8 * k) * (1 + 0.03 * math.sin(t * 8)))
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
