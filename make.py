#!/usr/bin/env python3
"""CashChief Trades — one command -> one finished vertical short.

    python make.py "triangle"                      # animated A-or-B trading challenge (default)
    python make.py --lesson "why 90% of traders blow their first account"

Pipeline: script (claude -p) -> voice (edge-tts) -> visuals (Pexels or generated
candlestick charts) -> burned-in captions -> ambient music -> output/<name>.mp4
"""
import asyncio
import json
import os
import random
import re
import shutil
import subprocess
import sys
import wave
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
W, H, FPS = 1080, 1920, 30
PAGE = os.getenv("PAGE_NAME", "CASHCHIEF TRADES")
TAGLINE = os.getenv("TAGLINE", "Trading in 30 seconds")
VOICE = os.getenv("VOICE", "en-US-AndrewMultilingualNeural")
RATE = os.getenv("VOICE_RATE", "+8%")
GREEN, RED, GOLD = (0, 230, 118), (255, 61, 87), (255, 214, 0)
BG = (8, 12, 24)
GAP = 0.22  # pause between script lines (seconds)


def log(msg):
    print(f"[make] {msg}", flush=True)


def ffmpeg_bin():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


FF = ffmpeg_bin()


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit(f"ffmpeg failed: {' '.join(cmd[:6])} ...")
    return r


from functools import lru_cache


@lru_cache(None)
def font(size):
    for p in [os.getenv("FONT_PATH", ""),
              "/System/Library/Fonts/Supplemental/Arial Black.ttf",
              "/System/Library/Fonts/Supplemental/Impact.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
              "C:/Windows/Fonts/ariblk.ttf"]:
        if p and Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


# ---------------------------------------------------------------- 1. SCRIPT
PROMPT = """You write viral 30-second vertical videos for the page "CashChief Trades" \
(one trading lesson a day for BEGINNER traders). Topic: "{topic}".
Return ONLY minified JSON, no markdown, with this shape:
{{"title":"<=6 words","hook":"...","lines":[{{"text":"...","keyword":"..."}}],"cta":"...","hook_keyword":"..."}}
Rules:
- hook: max 12 words, a punchy pattern-interrupt (shocking stat, bold claim or question). Must grab in 2 seconds.
- lines: exactly 4 lines, each max 18 words, plain spoken English, ONE idea that builds to a concrete takeaway/rule the viewer can use today.
- cta: "Follow CashChief Trades for one trading lesson a day." (you may add a 3-5 word lead-in).
- keyword: 1-2 word stock-footage search term for that line (e.g. "stock chart", "stressed man laptop", "money").
- Total spoken length 25-35 seconds. No emojis. Not financial advice tone, educational.
"""


def find_claude():
    for c in [os.getenv("CLAUDE_BIN", ""), shutil.which("claude") or "",
              str(Path.home() / ".claude/local/claude")]:
        if c and Path(c).exists():
            return c
    hits = sorted(Path.home().glob(
        "Library/Application Support/Claude/claude-code/*/*/claude.app/Contents/MacOS/claude"))
    return str(hits[-1]) if hits else None


def fallback_script(topic):
    t = topic.strip().rstrip("?.!")
    return {
        "title": t[:40],
        "hook": "90 percent of new traders blow their first account. Here's why.",
        "hook_keyword": "stock market crash",
        "lines": [
            {"text": "It's not the strategy. It's position size. They bet way too much on one trade.",
             "keyword": "trader screens"},
            {"text": "Two or three losses in a row, and half the account is gone.",
             "keyword": "red chart"},
            {"text": "Then they revenge trade to win it back, and the hole gets deeper.",
             "keyword": "stressed man laptop"},
            {"text": "The fix: never risk more than one percent of your account on a single trade.",
             "keyword": "calculator money"},
        ],
        "cta": "Save this, and follow CashChief Trades for one trading lesson a day.",
    }


def get_script(topic):
    claude = find_claude()
    if claude:
        log(f"writing script with claude -p ...")
        try:
            r = subprocess.run([claude, "-p", PROMPT.format(topic=topic)],
                               capture_output=True, text=True, timeout=150,
                               cwd=str(ROOT))
            m = re.search(r"\{.*\}", r.stdout, re.S)
            data = json.loads(m.group(0))
            assert data["hook"] and len(data["lines"]) >= 3 and data["cta"]
            return data
        except Exception as e:
            log(f"claude failed ({e!r}); using fallback script")
    else:
        log("claude CLI not found; using fallback script")
    return fallback_script(topic)


# ---------------------------------------------------------------- 2. VOICE
async def tts_one(text, mp3, rate=None, pitch=None):
    import edge_tts
    kw = {"rate": rate or RATE, "pitch": pitch or "+0Hz"}
    try:
        comm = edge_tts.Communicate(text, VOICE, boundary="WordBoundary", **kw)
    except TypeError:
        comm = edge_tts.Communicate(text, VOICE, **kw)
    words = []
    with open(mp3, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7, ch["text"]))
    return words


def wav_len(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def make_voice(parts, work):
    # each part: "text"  or  (text, rate, pitch, gap_after_seconds)
    parts = [(p, None, None, GAP) if isinstance(p, str) else p for p in parts]

    async def all_parts():
        sem = asyncio.Semaphore(3)  # the free TTS service rate-limits bursts

        async def one(i, t, r, pi):
            async with sem:
                for attempt in range(6):
                    try:
                        return await tts_one(t, work / f"v{i}.mp3", r, pi)
                    except Exception as e:
                        if attempt == 5:
                            raise
                        log(f"tts retry {attempt + 1} for clip {i}: {type(e).__name__}")
                        await asyncio.sleep(2 + attempt * 3)
        return await asyncio.gather(*[one(i, t, r, pi) for i, (t, r, pi, _) in enumerate(parts)])
    words_per = asyncio.run(all_parts())
    segs, t0 = [], 0.0
    for i, words in enumerate(words_per):
        wv = work / f"v{i}.wav"
        run([FF, "-y", "-i", str(work / f"v{i}.mp3"), "-af", f"areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse,apad=pad_dur={parts[i][3]}",
             "-ar", "44100", "-ac", "2", str(wv)])
        d = wav_len(wv)
        segs.append({"start": t0, "dur": d, "words": [(a + t0, b + t0, w) for a, b, w in words]})
        t0 += d
    lst = work / "voice.txt"
    lst.write_text("".join(f"file '{work / f'v{i}.wav'}'\n" for i in range(len(parts))))
    run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(work / "voice.wav")])
    return segs, t0


# ---------------------------------------------------------------- 3. VISUALS
def pexels_clip(keyword, out):
    key = os.getenv("PEXELS_API_KEY", "").strip()
    if not key:
        return None
    try:
        import requests
        r = requests.get("https://api.pexels.com/videos/search",
                         params={"query": keyword, "orientation": "portrait", "per_page": 8},
                         headers={"Authorization": key}, timeout=15)
        vids = r.json().get("videos", [])
        random.shuffle(vids)
        for v in vids:
            files = [f for f in v["video_files"] if f.get("height") and f["height"] > f["width"]
                     and f["height"] >= 1280 and f.get("file_type") == "video/mp4"]
            if not files:
                continue
            best = min(files, key=lambda f: abs(f["height"] - 1920))
            data = requests.get(best["link"], timeout=60).content
            out.write_bytes(data)
            return out
    except Exception as e:
        log(f"pexels failed for '{keyword}': {e!r}")
    return None


def chart_image(out, seed, trend):
    """Wide branded candlestick chart we pan across (no-key fallback)."""
    rnd = random.Random(seed)
    cw, ch = 2600, 2200
    img = Image.new("RGB", (cw, ch), BG)
    d = ImageDraw.Draw(img)
    for x in range(0, cw, 120):
        d.line([(x, 0), (x, ch)], fill=(20, 28, 48), width=2)
    for y in range(0, ch, 120):
        d.line([(0, y), (cw, y)], fill=(20, 28, 48), width=2)
    n, price, pts = 52, 0.0, []
    for i in range(n):
        o = price
        c = o + rnd.gauss(trend, 1.0)
        hi, lo = max(o, c) + abs(rnd.gauss(0, .5)), min(o, c) - abs(rnd.gauss(0, .5))
        pts.append((o, c, hi, lo))
        price = c
    lo_all = min(p[3] for p in pts); hi_all = max(p[2] for p in pts)
    sy = lambda v: int(ch * 0.82 - (v - lo_all) / (hi_all - lo_all + 1e-6) * ch * 0.62)
    step = cw / n
    glow = Image.new("RGB", (cw, ch), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    for i, (o, c, hi, lo) in enumerate(pts):
        x = int(i * step + step / 2)
        col = GREEN if c >= o else RED
        for dd in (d, g):
            dd.line([(x, sy(hi)), (x, sy(lo))], fill=col, width=6)
            dd.rectangle([x - step * .32, min(sy(o), sy(c)), x + step * .32, max(sy(o), sy(c)) + 3], fill=col)
    # moving-average line
    ma = [sum(p[1] for p in pts[max(0, i - 5):i + 1]) / len(pts[max(0, i - 5):i + 1]) for i in range(n)]
    line = [(int(i * step + step / 2), sy(v)) for i, v in enumerate(ma)]
    for dd in (d, g):
        dd.line(line, fill=GOLD, width=8, joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    img = Image.blend(img, Image.composite(glow, img, glow.convert("L")), 0.0)
    img = Image.eval(Image.merge("RGB", [Image.eval(a, lambda v: v) for a in img.split()]), lambda v: v)
    from PIL import ImageChops
    img = ImageChops.add(img, glow.point(lambda v: int(v * 0.6)))
    img.save(out)
    return out


def make_segment(i, seg, keyword, trend, work):
    out = work / f"seg{i}.mp4"
    D = seg["dur"]
    clip = pexels_clip(keyword, work / f"clip{i}.mp4")
    if clip:
        vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"scale=w='trunc({W}*(1+0.12*t/{D:.3f})/2)*2':h=-2:eval=frame,crop={W}:{H},"
              f"eq=brightness=-0.06:saturation=1.1,setsar=1,fps={FPS},format=yuv420p")
        inp = ["-stream_loop", "-1", "-i", str(clip)]
    else:
        img = chart_image(work / f"chart{i}.png", seed=i * 7 + len(keyword), trend=trend)
        vf = (f"crop={W}:{H}:x='(iw-{W})*(0.05+0.9*t/{D:.3f})':y='(ih-{H})*(0.5+0.4*sin(t/2))',"
              f"setsar=1,fps={FPS},format=yuv420p")
        inp = ["-loop", "1", "-framerate", str(FPS), "-i", str(img)]
    run([FF, "-y", *inp, "-t", f"{D:.3f}", "-vf", vf, "-an", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "20", "-r", str(FPS), str(out)])
    return out


# ---------------------------------------------------------------- 4. CAPTIONS + BRAND
def caption_png(text, path, accent):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    words = text.upper().split()
    maxw = W - 140
    size = 136
    while True:  # greedy wrap at big size; shrink only if a single word is too wide
        f = font(size)
        lines, cur = [], ""
        for wd in words:
            cand = (cur + " " + wd).strip()
            if cur and d.textlength(cand, font=f) > maxw:
                lines.append(cur); cur = wd
            else:
                cur = cand
        lines.append(cur)
        if (len(lines) <= 2 and max(d.textlength(l, font=f) for l in lines) <= maxw) or size <= 70:
            break
        size -= 8
    key = max(words, key=len)
    y = int(H * 0.64)
    for ln in lines:
        lw = d.textlength(ln, font=f)
        x = (W - lw) / 2
        for wd in ln.split():
            col = accent if wd == key else (255, 255, 255)
            d.text((x, y), wd, font=f, fill=col, stroke_width=12, stroke_fill=(0, 0, 0))
            x += d.textlength(wd + " ", font=f)
        y += int(size * 1.2)
    img.save(path)


def caption_track(segs, total, work):
    chunks = []
    for s in segs:
        ws = s["words"]
        for j in range(0, len(ws), 3):
            grp = ws[j:j + 3]
            chunks.append([grp[0][0], grp[-1][1], " ".join(w for _, _, w in grp)])
    for k in range(len(chunks) - 1):  # hold each caption until the next one
        if chunks[k + 1][0] - chunks[k][1] < 0.6:
            chunks[k][1] = chunks[k + 1][0]
    blank = work / "blank.png"
    Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank)
    entries, t = [], 0.0
    if chunks and chunks[0][0] > 0:
        chunks[0][0] = 0.0  # hook text on screen from frame one
    for k, (a, b, txt) in enumerate(chunks):
        if a > t + 0.01:
            entries.append((blank, a - t))
        p = work / f"cap{k}.png"
        caption_png(txt, p, GOLD if k % 2 == 0 else GREEN)
        entries.append((p, max(b - a, 0.05)))
        t = b
    entries.append((blank, max(total - t, 0.1)))
    lst = work / "captions.txt"
    lst.write_text("".join(f"file '{p}'\nduration {d:.3f}\n" for p, d in entries) + f"file '{blank}'\n")
    return lst


def brand_png(path, title):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # top & bottom shade for readability
    shade = Image.new("L", (1, H))
    for y in range(H):
        a = 0
        if y < 380: a = int(200 * (1 - y / 380))
        if y > H * 0.55: a = int(170 * min(1, (y - H * 0.55) / (H * 0.3)))
        shade.putpixel((0, y), a)
    img.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), shade.resize((W, H)))
    d = ImageDraw.Draw(img)
    f1, f2 = font(58), font(34)
    # logo pill
    pw = d.textlength(PAGE, font=f1) + 120
    x0 = (W - pw) / 2
    d.rounded_rectangle([x0, 110, x0 + pw, 200], radius=45, fill=(0, 0, 0, 200), outline=GREEN, width=5)
    d.polygon([(x0 + 38, 175), (x0 + 58, 140), (x0 + 78, 175)], fill=GREEN)
    d.text((x0 + 92, 122), PAGE, font=f1, fill=(255, 255, 255))
    tw = d.textlength(TAGLINE.upper(), font=f2)
    d.text(((W - tw) / 2, 222), TAGLINE.upper(), font=f2, fill=GOLD, stroke_width=4, stroke_fill=(0, 0, 0))
    hw = d.textlength("@" + PAGE.lower().replace(" ", ""), font=f2)
    d.text(((W - hw) / 2, H - 150), "@" + PAGE.lower().replace(" ", ""), font=f2,
           fill=(255, 255, 255, 220), stroke_width=4, stroke_fill=(0, 0, 0))
    img.save(path)


# ---------------------------------------------------------------- 5. ASSEMBLE
def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50] or "short"


def main():
    args = sys.argv[1:]
    if "--lesson" not in args:
        import challenge
        (ROOT / "output").mkdir(exist_ok=True)
        challenge.render(" ".join(args) or "daily", ROOT / "output")
        return
    args.remove("--lesson")
    if not args:
        raise SystemExit('usage: python make.py --lesson "topic"')
    topic = " ".join(args)
    name = f"{date.today():%Y-%m-%d}-{slugify(topic)}"
    work = ROOT / "build" / name
    work.mkdir(parents=True, exist_ok=True)
    (ROOT / "output").mkdir(exist_ok=True)

    script = get_script(topic)
    (work / "script.json").write_text(json.dumps(script, indent=2))
    parts = [script["hook"]] + [l["text"] for l in script["lines"]] + [script["cta"]]
    keys = [script.get("hook_keyword", "stock market")] + [l.get("keyword", "stock chart") for l in script["lines"]] + ["stock chart green"]
    trends = [-0.6] + [rnd for rnd in [-0.2, 0.15, -0.3, 0.4][:len(script["lines"])]] + [0.6]
    log("HOOK: " + script["hook"])

    log("voice ...")
    segs, total = make_voice(parts, work)
    log(f"voice = {total:.1f}s")

    log("visuals ...")
    seg_files = [make_segment(i, s, keys[i], trends[i] if i < len(trends) else 0.2, work) for i, s in enumerate(segs)]
    lst = work / "segs.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in seg_files))
    run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(work / "bg.mp4")])

    log("captions + branding ...")
    cap = caption_track(segs, total, work)
    brand_png(work / "brand.png", script.get("title", topic))

    log("final mix ...")
    out = ROOT / "output" / f"{name}.mp4"
    music = ("aevalsrc='0.5*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*0.25*t))"
             "+0.35*sin(2*PI*164.81*t)*(0.6+0.4*sin(2*PI*0.18*t+1))"
             "+0.3*sin(2*PI*220*t)*(0.5+0.5*sin(2*PI*0.5*t))"
             "+0.2*sin(2*PI*277.18*t)*(0.5+0.5*sin(2*PI*0.33*t+2))"
             f"':s=44100:d={total:.2f},aformat=channel_layouts=stereo")
    fc = (f"[0:v][2:v]overlay=0:0[b];[b][1:v]overlay=0:0:eof_action=pass,"
          f"fade=t=in:st=0:d=0.25[c];"
          f"color=c=0x00E676:s={W}x14:r={FPS}[bar];"
          f"[c][bar]overlay=x='-{W}+{W}*t/{total:.3f}':y=0:shortest=1,format=yuv420p[v];"
          f"{music},lowpass=f=900,volume=0.045,afade=t=in:d=1,afade=t=out:st={max(total-1.5,0):.2f}:d=1.5[m];"
          f"[3:a]volume=1.0,loudnorm=I=-15:TP=-1.5:LRA=11[vo];"
          f"[vo][m]amix=inputs=2:duration=first:normalize=0[a]")
    run([FF, "-y", "-i", str(work / "bg.mp4"), "-f", "concat", "-safe", "0", "-i", str(cap),
         "-loop", "1", "-i", str(work / "brand.png"), "-i", str(work / "voice.wav"),
         "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(FPS), "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", str(out)])
    (ROOT / "output" / f"{name}.json").write_text(json.dumps(script, indent=2))
    log(f"DONE -> {out.relative_to(ROOT)}  ({total:.1f}s, {W}x{H})")


if __name__ == "__main__":
    main()
