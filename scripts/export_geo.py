"""Writes backend/geo/data.json from countrystatecity-countries, a dev dependency (ADR 0012).

Countries keep their ISO 3166-1 code, English name and translated names; states their ISO
3166-2 code and English name. Cities are left out, so the app never loads the 81 MB package.
"""

import json
import sys
from pathlib import Path

import countrystatecity_countries as csc

OUT = Path(__file__).resolve().parent.parent / "backend" / "geo" / "data.json"


def main() -> int:
    countries = []
    states: dict[str, list[dict[str, str]]] = {}
    for country in sorted(csc.get_countries(), key=lambda c: c.iso2):
        countries.append(
            {
                "code": country.iso2,
                "name": country.name,
                "translations": dict(sorted((country.translations or {}).items())),
            }
        )
        rows = [
            {"code": state.iso3166_2, "name": state.name}
            for state in csc.get_states_of_country(country.iso2)
            if state.iso3166_2
        ]
        if rows:
            states[country.iso2] = sorted(rows, key=lambda s: s["code"])
    OUT.write_text(
        json.dumps({"countries": countries, "states": states}, ensure_ascii=False, indent=1)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote {len(countries)} countries and {sum(map(len, states.values()))} states to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
