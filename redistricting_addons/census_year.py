"""Which census the pipeline reads: one setting instead of "2020" written into every downloader (added 2026-12-18).

In short (for people): every input (population, block-group outlines, census blocks, race counts) comes from Census
Bureau files whose names carry the year. This module lists those files per census, so moving to the 2030 census is a
setting (``REDISTRICTING_CENSUS_YEAR=2030``) rather than a hunt through the code. The 2020 entries are the files the
project has always used. The 2030 entries follow the 2020 naming pattern and are guesses until the Bureau publishes
the files (redistricting data are due by April 1, 2031); each is marked ``confirmed: False`` and has no checksum.
Also expected to change for 2030 (docs/StateRules2032.md): the Bureau was ordered in June 2026 to stop adding noise
and to round, group or suppress small counts instead; a proposed rule would change who is counted for apportionment
and drop race questions from the form. Check every 2030 entry against the real release before use.

For AI agents (detailed):
- ``year()`` reads ``$REDISTRICTING_CENSUS_YEAR`` (default 2020). ``src(key)`` returns the entry for the current year;
  ``fmt(key, **kw)`` fills its URL template. Keys: ``cenpop`` (block-group population centres, the unit order),
  ``bg_shapes`` (cartographic block-group boundaries), ``blocks`` (TIGER/Line blocks; ``pop_field``, ``geoid_field``,
  ``lat_field``, ``lon_field``), ``pl94`` (P.L. 94-171 summary file).
- Wired into ``cenpop.path``, ``graphs.boundary_files`` and ``blocks.block_files`` (and so ``blocks_consensus``): with
  the default year they use exactly the old constants, file names and checksums. ``race.py`` and ``geo_layers.py``
  still name 2020 directly; ``site/data`` is built for 2020 only (a 2030 build needs its own output folder).
- A non-2020 year refuses to run while its entries are unconfirmed unless ``REDISTRICTING_ALLOW_UNCONFIRMED=1``.
"""
from __future__ import annotations

import os

SOURCES = {
    2020: {
        "cenpop": {"url": "https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG.txt",
                   "name": "CenPop2020_Mean_BG.census.txt",
                   "sha256": "e4a7ebbf07a8a8d846cea9d2daeb600dea50b1ec2d7703909e40d45c013cd63a", "confirmed": True},
        "bg_shapes": {"url": "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_bg_500k.zip",
                      "name": "cb_2020_us_bg_500k",
                      "sha256": "318e550249833310f32b4752961f3f557d19db5fb199aa9b4316b548dd5fee46", "confirmed": True},
        "blocks": {"url": "https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/tl_2020_{fips}_tabblock20.zip",
                   "name": "tl_2020_{fips}_tabblock20", "pop_field": "POP20", "geoid_field": "GEOID20",
                   "lat_field": "INTPTLAT20", "lon_field": "INTPTLON20", "sha256": None, "confirmed": True},
        "pl94": {"url": "https://www2.census.gov/programs-surveys/decennial/2020/data/01-Redistricting_File--PL_94-171",
                 "name": "{st}2020.pl.zip", "sha256": None, "confirmed": True},
    },
    2030: {  # pattern guesses: unconfirmed until the Bureau publishes (redistricting data due by 2031-04-01)
        "cenpop": {"url": "https://www2.census.gov/geo/docs/reference/cenpop2030/blkgrp/CenPop2030_Mean_BG.txt",
                   "name": "CenPop2030_Mean_BG.census.txt", "sha256": None, "confirmed": False},
        "bg_shapes": {"url": "https://www2.census.gov/geo/tiger/GENZ2030/shp/cb_2030_us_bg_500k.zip",
                      "name": "cb_2030_us_bg_500k", "sha256": None, "confirmed": False},
        "blocks": {"url": "https://www2.census.gov/geo/tiger/TIGER2030/TABBLOCK30/tl_2030_{fips}_tabblock30.zip",
                   "name": "tl_2030_{fips}_tabblock30", "pop_field": "POP30", "geoid_field": "GEOID30",
                   "lat_field": "INTPTLAT30", "lon_field": "INTPTLON30", "sha256": None, "confirmed": False},
        "pl94": {"url": "https://www2.census.gov/programs-surveys/decennial/2030/data/01-Redistricting_File--PL_94-171",
                 "name": "{st}2030.pl.zip", "sha256": None, "confirmed": False},
    },
}


def year() -> int:
    y = int(os.environ.get("REDISTRICTING_CENSUS_YEAR") or 2020)
    if y not in SOURCES:
        raise ValueError(f"census year {y}: no sources listed (known: {sorted(SOURCES)})")
    return y


def src(key: str) -> dict:
    y = year()
    s = SOURCES[y][key]
    if not s["confirmed"] and os.environ.get("REDISTRICTING_ALLOW_UNCONFIRMED") != "1":
        raise RuntimeError(f"census {y} {key}: the file name is a guess until the Bureau publishes it; check it "
                           "against the release, update census_year.SOURCES, or set REDISTRICTING_ALLOW_UNCONFIRMED=1")
    return s


def fmt(key: str, **kw) -> tuple[str, str]:
    """(url, name) for the current year with ``kw`` (fips, st) filled in."""
    s = src(key)
    return s["url"].format(**kw), s["name"].format(**kw)
