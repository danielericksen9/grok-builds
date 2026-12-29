# Everyday Grok Bot Team Setup Guide
*Staged public-safe draft, 2026-12-29. Source: distilled from Daniel Ericksen's shared bot rules and roster notes (Dec 27, 2026). Nothing private, no work-system details, and no financial balances included.*

## Why I built this
> I'm not a software engineer. I'm an installation manager during the day, and a pretty normal guy who uses Grok Bots for a lot of stuff. My bots help me keep an eye on my money, make maps, and put together posts and Shorts for X and YouTube. I asked to join a program like this before just as a test user, because I figured I'm the kind of average person you're building this for. I'd love some help, and I'm happy to show you everything I'm building and tell you honestly what works and what doesn't.

## The core idea: small specialist bots, one shared rules file
Instead of throwing every task into one giant chat, I split my setup into 11+ focused Grok Bots (14 profiles on disk as of Dec 27, 2026). Every bot reads one short shared rules file so they stay aligned without stepping on each other.

### Public-safe personal, growth, research, and creative lanes
| Bot | Lane | One-line job | Guardrail |
|---|---|---|---|
| **Token-maxxer** | Coordinator | Home base: reads other bots' updates, keeps weekly usage tight, and surfaces finished work | Coordinator only; never sends external messages or approves anything |
| **Grok Bot** | Personal | Personal calendar, inbox reminders, and household admin | Read-only by default; shows drafts before changing anything |
| **X Bot** | Growth | Builds data maps and drafts posts for @Erickdanielson9 | Never posts, replies, likes, or follows without explicit approval |
| **YouTube Bot** | Growth | Turns voice recordings and maps into captioned Shorts for @BorderlineDan | 0% idle (no scheduled runs); never uploads without approval |
| **$ Bot** | Money & Lab | Tracks cashflow ideas and runs a paper-only SPY-benchmarked trading lab | Strictly read-only and educational; never moves money or places trades |
| **Spy Bot** | Research | Daily primary-source public recon written into read-only inbox files | Sole writer of inbox files; never acts on intel or contacts anyone |
| **Map Maker Bot** | Creative | Layered topographical fantasy cartography from hand-drawn D&D sketches | Never overwrites locked finals or patches baked raster text |
| **Animator Bot** | Creative | Turns static vault maps into moving clips and cutaway beats | 0% idle; never uploads or spends on external paid APIs |
| **dr eggbot** | Builder | Designs new single-job bots with clear instructions and explicit anti-jobs | Keeps every new bot focused on one lane |

*(I also use separate, strictly walled-off draft-only helpers for general field-operations prep — such as morning crew-ETA check-in summaries, compliance sheet audits, and service work order prep — kept completely separate from personal and public bots.)*

## Five rules that keep the fleet useful for a non-coder
1. **Judge every job on real value per percent of usage.** If a routine does not save time or create real output, shrink it or pause it.
2. **0% idle for on-demand bots.** Creative and video bots have zero scheduled routines so they never burn weekly usage in the background.
3. **Explicit anti-jobs.** Every bot's profile lists what it is *not* allowed to do, so bots do not duplicate work or cross lanes.
4. **Automated $0 QA gates before human review.** Maps pass pixel/margin checks, videos pass audio loudness and length checks, and reports pass fact/source checks before I ever look at them.
5. **Zero silent sends.** Every external action (post, upload, email, or message) stops at a draft until I approve it myself.

## Honest friction points I've hit
- **Baked raster edits fail.** Asking an AI to pixel-patch text on a finished map creates seams and garbled letters. Splitting base art from programmatic TrueType text fixed it.
- **Automated scores are only a floor.** A script can pass contrast and alignment while a 1:1 eye-check still catches a broken border or awkward label.
- **Home-base visibility matters.** With 11+ bots, finished drafts get buried across separate chats unless one coordinator keeps a single "waiting on me" list.
