"""Build the standalone, embeddable county map in the site's design.

Reads viz/map_template.html, pastes in the chart theme (viz/d4tp_chart.css) and
the part of viz/fertility_data.json that the map uses, and writes one complete
HTML file. By default it writes viz/dist/map.html; copy that to docs/map.html
to publish it on GitHub Pages.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Only these keys are read by the map, its readout and the state menu.
MAP_KEYS = ["years", "units", "names", "geo", "geoUnit", "states", "stateMeta",
            "gfr", "chg", "births", "allocatedYears", "pooledWithModeled",
            "provisionalYears", "flagged"]


def main() -> None:
    data = json.loads((HERE / "fertility_data.json").read_text())
    trimmed = {k: data[k] for k in MAP_KEYS}
    payload = json.dumps(trimmed, separators=(",", ":"))
    if "</script" in payload.lower():
        raise SystemExit("payload contains a closing script tag")

    tpl = (HERE / "map_template.html").read_text()
    unknown = sorted({k for k in re.findall(r"\bD\.(\w+)", tpl) if k not in trimmed})
    if unknown:
        raise SystemExit(f"map reads payload keys that are not included: {unknown}")
    page = tpl.replace("/*__D4CSS__*/", (HERE / "d4tp_chart.css").read_text()).replace("__DATA__", payload)

    out = HERE / "dist" / "map.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page)
    print(f"wrote {out}  {out.stat().st_size/1e6:.2f} MB")


if __name__ == "__main__":
    main()
