# CashChief Trades — Trading Challenge: A or B?

**One command → one finished, fully animated 9:16 short.**

▶️ **Watch it on YouTube:** https://youtu.be/NmyP5tRa9P8 (latest version, with the improved audio)

```bash
python make.py "liquidity sweep ifvg"   # or "triangle", "flag", "bottom" — no argument = pattern of the day
```

→ `output/2026-12-16-challenge-sweep.mp4`

**Niche:** a daily "A or B?" chart challenge for beginner traders. Two charts draw themselves, you pick one, then there's a 3-2-1 countdown. The reveal shows which one broke out and which was the trap, and explains the pattern. Page: **CashChief Trades** (@cashchieftrades).

## The challenge format (default)

| Time | What happens on screen |
|---|---|
| 0–2 s | Hook: "One of these charts is about to explode. The other is a trap." An **A OR B?** badge pops in and both candlestick charts start drawing live. |
| setup | The charts finish drawing. A pulsing **?** sits in the "future" zone. |
| question | "Which one do you buy?" then a **3-2-1 countdown** ring with tick sounds. |
| reveal | A whoosh and a ding, a flash, and the future candles play out. **WINNER +x%** (green) and **TRAP −x%** (red) stamps pop on, and the loser dims. |
| explain | The breakout or breakdown level draws itself and the voice names the pattern. |
| CTA | A pulsing **FOLLOW FOR DAILY CHALLENGES** badge and "Follow CashChief Trades…". |

Charts are drawn in a TradingView-style look: beige background, white/black candles, a price axis with a live price tag, swing-high and swing-low arrows, and dashed crosshairs. The voice changes delivery line by line (fast hype lines, slow deadpan punchlines) and the sound effects are synthesized in code: countdown ticks, a reveal ding, cartoon pops and a soft comedy boom. The pattern library is in `challenge.py`: **liquidity sweep + IFVG vs real breakdown** (with the "you're a donut" roast and a donut mascot), ascending triangle vs descending triangle, bull flag vs rising wedge, and double bottom vs falling knife. The winner side (A or B) is randomised. Every frame is rendered in Python with Pillow and piped to ffmpeg, so there is no stock footage, no API key and no static frame.

The original lesson format still works: `python make.py --lesson "why 90% of traders blow their first account"`.

## Lesson format (`--lesson`)


| Step | Tool | Notes |
|---|---|---|
| 1. Script | `claude -p` | Returns JSON: 2-second hook, 4 lines with one idea, CTA, and a visual keyword per line. If the CLI is missing or not logged in, a built-in script is used, so the run never fails. |
| 2. Voice | `edge-tts` (free, no key) | `en-US-AndrewMultilingualNeural` (the most natural free voice), with gentle speed changes per line, light EQ and compression, and music that ducks under the voice. Each line is spoken separately to get exact word timings. |
| 3. Visuals | Pexels API, or generated charts | Portrait stock clips for each keyword with a slow zoom. **With no key:** branded candlestick charts that pan (red for the problem, green for the fix), so there is always motion and never a static frame. |
| 4. Captions | Pillow + ffmpeg | Burned in, 3 words at a time, big bold uppercase with a heavy black outline, key word highlighted. Shown from the first frame. |
| 5. Brand | Pillow | "CASHCHIEF TRADES" logo pill and "TRADING IN 30 SECONDS" at the top, `@cashchieftrades` at the bottom. |
| 6. Audio | ffmpeg | Voice loudness-normalised (−15 LUFS). A soft ambient pad, made in ffmpeg (no copyrighted music), sits quietly under it. |
| 7. Render | ffmpeg | 1080×1920, 30 fps, H.264 + AAC, `+faststart`. |

## Setup

```bash
git clone https://github.com/26sarth-sketch/sarth-trades && cd sarth-trades
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
brew install ffmpeg        # optional: imageio-ffmpeg ships a fallback binary
cp .env.example .env       # optional: add PEXELS_API_KEY (free at pexels.com/api)
claude                     # log in once so `claude -p` can write scripts
```

Keys live only in `.env`, which is git-ignored. `.env.example` shows the variables.

## Run

```bash
python make.py "flag"                                        # challenge
python make.py --lesson "the 1% risk rule that keeps you in the game"   # lesson
```

Each run takes about 20–40 seconds on an M-series Mac. Intermediate files go to `build/` (git-ignored). The script JSON is saved next to the MP4.

## Example output

- Sweep + IFVG challenge: [`output/2026-12-16-challenge-sweep.mp4`](output/2026-12-16-challenge-sweep.mp4)
- Triangle challenge: [`output/2026-12-16-challenge-triangle.mp4`](output/2026-12-16-challenge-triangle.mp4)
- Lesson: [`output/2026-12-16-why-90-of-traders-blow-their-first-account.mp4`](output/2026-12-16-why-90-of-traders-blow-their-first-account.mp4)

## The automatic system

The whole thing runs with nobody touching it:

1. **One command** — `python make.py "topic"` goes from a topic to a finished MP4 with no manual steps (script → voice → animation → captions → sound effects → music → render).
2. **Daily schedule on GitHub** — [`.github/workflows/daily.yml`](.github/workflows/daily.yml) runs every day at 09:00 IST on GitHub's servers. It:
   - picks the topic of the day from [`topics.txt`](topics.txt),
   - runs the same one command,
   - checks with ffprobe that the result is 1080×1920 and has audio,
   - commits the new video to `output/` (look for commits by `cashchief-bot`).
3. **Run it on demand** — Actions tab → *daily-short* → *Run workflow*, with an optional topic.

The challenge format needs **no API keys or secrets**: the voice is edge-tts and every frame is drawn in code. `PEXELS_API_KEY` is only used by the optional `--lesson` format.

**Run it on your own machine every day instead (cron, 09:00):**
```
0 9 * * * cd /path/to/sarth-trades && .venv/bin/python make.py "$(sed -n "$(( $(date +\%j) \% 4 + 1 ))p" topics.txt)"
```

---
Educational content, not financial advice.
