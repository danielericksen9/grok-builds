# Daniel Ericksen — Everyday Grok Bot Builds
*Staged GitHub showcase README draft, 2026-12-29. Source: verified local project notes and live public links checked Dec 29, 2026. Nothing published yet — Daniel reviews and creates the repo himself.*

> I'm not a software engineer. I'm an installation manager during the day, and a pretty normal guy who uses Grok Bots for a lot of stuff. My bots help me keep an eye on my money, make maps, and put together posts and Shorts for X and YouTube. I asked to join a program like this before just as a test user, because I figured I'm the kind of average person you're building this for. I'd love some help, and I'm happy to show you everything I'm building and tell you honestly what works and what doesn't.

## At a glance
- **X:** [@Erickdanielson9](https://x.com/Erickdanielson9) ("The Map Info Guy") — 48 unique vault maps rendered and 49 posts logged as of Dec 29, 2026
- **YouTube:** [@BorderlineDan](https://www.youtube.com/@BorderlineDan) — Maps & Geopolitics Shorts (4 Shorts live as of Dec 29, 2026)
- **Bot fleet:** 11+ specialized Grok Bots (14 profiles on disk as of Dec 27, 2026) governed by one shared rules file, explicit anti-jobs, automated $0 QA gates, and zero silent external sends

## What I'm building with Grok Bots

### 1. X Map Kit & 3D Globe Engine (`@Erickdanielson9`)
- Reusable Python + Pillow + Natural Earth templates that turn a small JSON spec into a 1620x2025 4:5 data map with source credits, automatic layout/margin checks, and a phone-feed preview.
- A local Three.js + NASA Black Marble + Natural Earth 10m + FFmpeg 3D globe renderer for animated flyovers and maritime chokepoint explainers.
- Live examples:
  - [Breaking-news world map post](https://x.com/Erickdanielson9/status/2137541125661442390)
  - [Cuba maritime chokepoints 3D globe post](https://x.com/Erickdanielson9/status/2137261706300842185)
  - [2026 Ukraine frontline animated year-in-review](https://x.com/Erickdanielson9/status/2137541405241196888)

### 2. Local $0 YouTube Shorts Pipeline (`@BorderlineDan`)
- Local Python + faster-whisper + FFmpeg workflow turning raw voice recordings and maps into captioned 1080x1920 vertical Shorts with a 12-check automated video/audio QA gate.
- Live example: [Reno, Nevada Is Farther West Than Los Angeles](https://youtube.com/shorts/yXKkWIsVxi4)

### 3. General Field-Operations Workflow Helpers (Private, Draft-Only)
- In my day job as an installation manager, I use strictly separated, draft-only bot workflows for general operational prep:
  - **Morning crew-ETA check-in summaries:** gathering morning status updates into one scannable list so nothing falls through the cracks.
  - **Compliance sheet audits:** read-only checks on tracking spreadsheets to flag missing entries or formula drift before review.
  - **Service work order prep:** organizing open service items and drafting clean summaries for human review.
- Every workflow is draft-first and human-approved. Zero employer, customer, crew, address, or internal-system data is ever placed in public repos or shared with creative bots.

### 4. World of Aewrun Cartography & Paper-Trading Lab (Private)
- **World of Aewrun:** Layered Tolkien-style topographical fantasy maps built from my own hand-drawn D&D campaign sketches, checked 1:1 against originals (private and unpublished).
- **Paper-Trading Lab:** Strictly paper-only, educational rules test (5 open paper entries logged Dec 21, 2026 before fill; 0 closed yet) that logs every trade pre-entry and grades it dollar-for-dollar against buying SPY the same day. No real money moved.

## What's in this repository (planned layout)
- `bot_team_setup_guide.md` — how a non-coder organizes 11+ Grok Bots with clear lanes, 0%-idle rules, and human-approval gates
- `x_map_kit_template/` — cleaned, MIT-licensed Python template (`dark_geo_map.py`, `core.py`, `run_template.py`, sample JSON) for 4:5 data maps
- `youtube_shorts_pipeline.md` — architecture write-up of the $0 local voice-to-Short pipeline and QA gate

## Honest feedback I can offer the Grok team
- Where non-developers get stuck (like baked raster text edits vs. layered vector/font workflows).
- Why automated QA scripts are only a floor and where 1:1 visual checks still catch flaws.
- How shared weekly usage behaves across 11+ bots and why 0%-idle discipline matters.
- Willingness to test early models and features on real daily tasks and report clear, plain-English feedback.
