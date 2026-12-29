#!/usr/bin/env python3
"""Entry point for the X Map Kit dark_geo_map template.

Usage:
  python3 run_template.py map samples/sample_dark_geo_map_japan.json [--out PATH] [--no-phone] [--png] [--strict]
  python3 run_template.py phone <image.jpg> [out.jpg] ["post text"]

Prints output metadata JSON (jpg path, size, phone preview path, layout check).
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import core
import dark_geo_map


def main(argv):
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 1
    kind = argv[0].lower()
    if kind == "phone":
        img = argv[1]
        out = argv[2] if len(argv) > 2 else os.path.splitext(img)[0] + "_phone.jpg"
        text = argv[3] if len(argv) > 3 else ""
        print(core.phone_preview(img, out, text))
        return 0
    if kind not in ("map", "dark", "dark_geo_map", "geo"):
        print("unknown template %r; choose map or phone" % kind)
        return 2
    spec_path = argv[1]
    spec = core.load_spec(spec_path)
    rest = argv[2:]
    if "--out" in rest:
        spec["output"] = os.path.abspath(rest[rest.index("--out") + 1])
    if "--no-phone" in rest:
        spec["phone"] = False
    if "--png" in rest:
        spec["png"] = True
    if "--strict" in rest:
        spec["strict"] = True
    meta = dark_geo_map.render(spec, spec_path=spec_path)
    print(json.dumps(meta, indent=2))
    return 0 if meta["layout_ok"] or "--strict" not in rest else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
