# X Map Kit — Dark Geo Map Template

*Staged draft, 2026-12-29. Source: cleaned extract from Daniel Ericksen's local X Map Kit templates (built with Grok Bot for @Erickdanielson9).*

Turn a small JSON spec into a finished **4:5 (1620x2025) JPG under 5 MB** with a source footer, automatic layout/bounds check, and an optional phone-feed preview.

## Why this exists
I am not a software engineer. I direct Grok Bots in plain English to build reusable Python map templates so I can fact-check data, keep typography crisp, and avoid hand-editing raster images.

## Requirements
- Python 3.10+
- `Pillow`, `numpy`, `scipy` (no `geopandas` or `shapely` required)
- Public-domain [Natural Earth](https://www.naturalearthdata.com/) GeoJSON country/state files placed in `./data/` (or set `X_MAP_KIT_DATA_DIR`)
- TrueType fonts (defaults to Barlow / Barlow Condensed / Inter in `./fonts/`, or set `X_MAP_KIT_FONT_DIR`; check font licenses before redistributing fonts)

## Quick start
```bash
python3 run_template.py map samples/sample_dark_geo_map_japan.json --no-phone
```

Flags:
- `--out PATH` — output path stem
- `--no-phone` — skip phone preview mock
- `--png` — also save PNG
- `--strict` — exit non-zero if automated layout checks report an issue

## Files
- `core.py` — shared 2x supersampled PIL canvas, font fitting, theme colors, header/footer helpers, and layout QA bounds check
- `dark_geo_map.py` — regional and Equal Earth world map renderer using Natural Earth polygons
- `run_template.py` — single CLI entry point
- `samples/sample_dark_geo_map_japan.json` — demo JSON spec

## Sample output
![Sample Japan map](samples/sample_output_japan.jpg)

## Data & license notes
- Map geometry is intended for public-domain Natural Earth data (not bundled here; download from naturalearthdata.com).
- Suggested license for the template code: MIT (see `LICENSE`; confirm before publishing).
