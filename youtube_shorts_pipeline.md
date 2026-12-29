# Local $0 YouTube Shorts Pipeline (@BorderlineDan)
*Staged public-safe draft, 2026-12-29. Source: distilled from Daniel Ericksen's Channel A video studio notes and QA logs (Dec 23–28, 2026). No private recordings, unpublished scripts, or channel revenue data included.*

## What it does
I run a maps and geopolitics YouTube channel (**@BorderlineDan**) with 4 Shorts published live as of Dec 29, 2026, including [Reno, Nevada Is Farther West Than Los Angeles](https://youtube.com/shorts/yXKkWIsVxi4). Because I am not a video editor or software engineer, I had my Grok Bots build a 100% local, $0 pipeline on a Linux box that turns my raw voice recording and a finished map into a captioned, vertical 9:16 Short ready for my review.

## Stack (all local, $0)
- **Python 3 + Pillow + NumPy** for map compositing, callouts, and frame generation
- **faster-whisper** (local CPU int8) for word-level transcript timestamps
- **FFmpeg / ffprobe** for audio cleanup, loudness normalization, silence trimming, animated pan/zoom, ASS subtitle burn-in, and H.264/AAC encoding
- **Natural Earth** public-domain geographic vector data for clean borders and coastlines

## Step-by-step workflow
1. **Voice memo input:** I record a 30–55 second voiceover on my phone or desktop USB dynamic mic, paired with the exact script text so captions match my real words.
2. **Audio polish:** A local script trims dead air, reduces room noise, and runs two-pass FFmpeg loudness normalization to target broadcast-friendly Short levels (about -15 LUFS, estimated target range).
3. **Layered map motion:** Clean map layers are animated into 1080x1920 vertical frames, keeping the bottom 20% and right 15% clear of YouTube's Shorts UI buttons.
4. **Caption burn-in:** Word-timed captions are styled for phone readability and burned in via FFmpeg `libass`.
5. **Automated QA gate (12 checks):** Before I even watch a cut, local QA scripts verify resolution, frame rate, codec, audio loudness (LUFS / true peak), loudness range (LRA), duration cap, motion continuity, and zero black bars, and export a contact sheet for visual inspection.
6. **Human approval only:** Nothing ever uploads automatically. If a cut fails QA — for example, an earlier 71.47-second draft that ran too long with flat audio — the gate holds it back for fixes.

## Why this matters for everyday creators
- **Zero paid video SaaS or cloud render fees.** Everything runs locally on open-source tools.
- **Keeps my real voice.** The bots handle the tedious timing, encoding, and quality checks while the narration and editorial approval stay human.
