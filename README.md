# Sarth Trades — Trading in 30 seconds

**One command → one finished 9:16 short.**

```bash
python make.py "why 90% of traders blow their first account"
```

→ `output/2026-12-16-why-90-of-traders-blow-their-first-account.mp4`

**Niche:** one trading concept a day for beginner traders, in about 30 seconds. Page: **Sarth Trades**.

## What it does

| Step | Tool | Notes |
|---|---|---|
| 1. Script | `claude -p` | Returns JSON: 2-second hook, 4 lines with one idea, CTA, and a visual keyword per line. If the CLI is missing or not logged in, a built-in script is used, so the run never fails. |
| 2. Voice | `edge-tts` (free, no key) | `en-US-AndrewNeural` at +8% speed. Each line is spoken separately to get exact word timings. |
| 3. Visuals | Pexels API, or generated charts | Portrait stock clips for each keyword with a slow zoom. **With no key:** branded candlestick charts that pan (red for the problem, green for the fix), so there is always motion and never a static frame. |
| 4. Captions | Pillow + ffmpeg | Burned in, 3 words at a time, big bold uppercase with a heavy black outline, key word highlighted. Shown from the first frame. |
| 5. Brand | Pillow | "SARTH TRADES" logo pill and "TRADING IN 30 SECONDS" at the top, `@sarthtrades` at the bottom. |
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
python make.py "the 1% risk rule that keeps you in the game"
```

Each run takes about 20–40 seconds on an M-series Mac. Intermediate files go to `build/` (git-ignored). The script JSON is saved next to the MP4.

## Example output

[`output/2026-12-16-why-90-of-traders-blow-their-first-account.mp4`](output/)

## Schedule it

**Locally (cron, 9:00 every day):**
```
0 9 * * * cd /path/to/sarth-trades && .venv/bin/python make.py "$(sed -n "$(( $(date +\%j) \% 10 + 1 ))p" topics.txt)"
```

**GitHub Actions:** [`.github/workflows/daily.yml`](.github/workflows/daily.yml) runs every day at 09:00 IST. It picks the day's topic from `topics.txt`, renders the video and commits it to `output/`. Add the repo secrets `PEXELS_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`). You can also run it by hand with a custom topic from the Actions tab.

---
Educational content, not financial advice.
