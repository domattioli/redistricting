"""Machine-readable map rules for every state (added 2026-12-18; drafted by Claude from docs/StateRules2032.md).

In short (for people): one table, per state, of what its congressional and state legislative maps must satisfy:
who draws them, the population limits, nesting, prisoner counting, and the shape, partisan and race rules in words.
The population limits are numbers a program can check; ``audit_rules.py`` checks every stored map against them.
The words are there so a person can see which rules the code does not check yet. Rules marked ``binding: "guideline"``
or ``"practice"`` are committee or court habits, not law. Anything in ``unverified`` came from secondary sources and
must be checked against the constitution or statute before it is relied on. Not legal advice.

For AI agents (detailed):
- ``python -m redistricting_addons.state_rules`` writes ``site/data/rules/state_rules.json`` (``RULES`` below plus the
  federal defaults). ``rules(st)`` returns one state's entry with defaults filled in.
- Congress: federal law (Karcher v. Daggett, Wesberry) means "as nearly equal as practicable", in practice a range of
  0-1 person; ``CONGRESS_TARGET_RANGE_PERSONS`` = 1. Block-group plans cannot meet it; block-level plans
  (``blocks.py``, ``blocks_consensus.py``) can.
- Legislatures: federal presumption (Brown v. Thomson) is a total range under 10% of the ideal; Harris v. Arizona IRC
  and Larios v. Cox show deviations under 10% can still fail. State numbers override when stricter:
  ``max_abs_pct`` (each district within +/- this of ideal), ``max_range_pct`` (largest minus smallest, as % of ideal),
  ``mean_abs_pct`` (mean absolute deviation, Iowa). ``binding`` is "law" (constitution, statute or binding court
  rule), "rule" (legislative rule), "guideline" or "practice".
- ``nesting``: House districts per Senate district where law requires it; "same" = representatives are elected from
  the Senate districts (no separate House map). Kept consistent with ``legislative.NESTED_HOUSE``/``NESTED_SPLIT``.
- Text fields are summaries of docs/StateRules2032.md Tables 1-2; update both together (add-only: append a dated note
  rather than deleting an older rule when the law changes).
"""
from __future__ import annotations

import json

from .ensemble import ROOT

OUT = ROOT / "site" / "data" / "rules" / "state_rules.json"
CONGRESS_TARGET_RANGE_PERSONS = 1
FEDERAL_LEG = {"max_range_pct": 10.0, "binding": "federal presumption (Brown v. Thomson)"}
AT_LARGE = {"AK", "DE", "ND", "SD", "VT", "WY"}

# st: congress drawn by, legislature drawn by, congress population, legislative population (text),
#     legislative numeric limits (None = federal presumption), prisoners counted at home, nesting,
#     shape/boundary rules, partisan rule, race rule beyond federal, mid-decade, partisan data barred, unverified
_ = None
RULES = {
 "AL": ("Statute, veto", "Statute, veto", "Federal", 'Senate "as nearly equal as may be"; +/-5% guideline',
        {"max_abs_pct": 5, "binding": "guideline"}, "No", _,
        "Legislative contiguity; Senate follows counties; the rest guideline", "None",
        "None; federal cases vacated 2026", "Legislative barred (art. IX); Congress allowed", False, ["legislative +/-5%"]),
 "AK": ("at-large", "5-member Redistricting Board", "n/a", "Stricter than federal: minimize deviation (2002 ruling)",
        _, "None found", 2, "Compact, contiguous, socio-economic integration where compactness allows; Senate = 2 House",
        "Courts struck a Senate pairing as a partisan gerrymander (2022)", "VRA applied after state criteria", "n/a",
        False, []),
 "AZ": ("5-member IRC", "5-member IRC", '"Practicable"', "No state number found", _, "None found", "same",
        "Grid start; contiguity, compactness, COI, boundaries, tracts; competitiveness where no significant detriment",
        "Competitiveness favored; party data not used in the grid phase", "VRA first", "Barred", False, []),
 "AR": ("Statute, veto", "Board of Apportionment (Governor, SoS, AG)", "Federal", '"As nearly as practicable"', _,
        "None found", _, "Senate contiguity and county lines; the rest Board practice", "Board practice: no party favoring",
        "None; no private Section 2 suits in the 8th Circuit", "n/a", False, []),
 "CA": ("Citizens commission (legislature map 2026-30 under Prop 50; commission resumes 2031)", "Citizens commission",
        "Federal", "Federal", _, "Yes, both", "where practicable",
        "Ranked: population, VRA, contiguity, cities/counties/neighborhoods/COI, compactness (do not bypass nearby "
        "population), nesting", "No favoring a party, incumbent or candidate; incumbent residence not considered",
        "VRA ranks second", "Barred; Prop 50 an exception", False, ["exact Prop 50 text", "COI wording"]),
 "CO": ("12-member commission", "Separate 12-member commission", '"Precise mathematical equality", variances justified',
        "Good-faith equality; max 5% range", {"max_range_pct": 5, "binding": "law"}, "Yes", _,
        'Contiguous; compact "as reasonably possible"; COI and subdivisions; minimize legislative splits',
        "Maximize competitive districts (ranked last); no incumbent protection", "No dilution by intent or effect",
        "Seems barred", False, []),
 "CT": ("2/3 legislative vote, then 9-member commission, then state supreme court", "Same", "Federal", "Federal", _,
        "Legislative only", _, "Legislative contiguity; House keeps towns whole", "None", "None", "Barred", False, []),
 "DE": ("at-large", "Statute, veto", "n/a", '"Nearly equal"', _, "Legislative only", _,
        "Legislative contiguous, bounded by roads and streams", "No unduly favoring a person or party (statute)", "None",
        "Barred by statute", False, []),
 "FL": ("Statute, veto", "Joint resolution; automatic Florida Supreme Court review", "Federal",
        '"As nearly equal as is practicable" (Tier 2)', _, "No", _,
        "Tier 1: no partisan or incumbent intent, minority protection, contiguity; Tier 2: population, compactness, "
        "boundaries", "Intent ban", "Non-diminishment clause (under strain)", "Congress redrawn 2026", False, []),
 "GA": ("Statute, veto", "Statute, veto", "+/-1 person (guideline)", "Federal; +/-1% Senate, +/-1.5% House (guideline)",
        {"max_abs_pct": 1.5, "senate_max_abs_pct": 1, "binding": "guideline"}, "No", _,
        "Legislative contiguity only; the rest guideline", "None", "None; federal remedies vacated 2026",
        "Redraw declined 2026", False, []),
 "HI": ("9-member Reapportionment Commission", "Same", '"As nearly equally populated as practicable"',
        "Permanent residents (non-resident military and students excluded); drawn within four island units", _,
        "Base excludes non-resident military and students", "where practicable",
        "Contiguous, compact, permanent features, tracts, no submergence; multimember up to 4", "No unduly favoring",
        "None", "n/a", False, ["whether Congress uses the permanent-resident base"]),
 "ID": ("6-member commission", "Same", "Federal", '"Substantially equal"; census data only', _, "None found", "same",
        "Minimize county splits; multi-county districts linked by highway; whole precincts; census data only",
        "No county split to protect a party or incumbent", "None", "n/a", True, []),
 "IL": ("Statute, veto", "Legislature; 8-member backup commission; Illinois Supreme Court", "Federal", "Federal", _,
        "Legislative from 2025", 2, "Legislative contiguous, reasonably compact", "None",
        "Illinois VRA 2021 (federal challenge pending)", "Legislative barred", False, ["Senate = 2 House"]),
 "IN": ("Statute, veto", "Statute, veto", "Federal", "Federal", _, "None found", _, "Legislative contiguity", "None",
        "None", "Congress redraw failed 2025", False, []),
 "IA": ("LSA drafts; legislature votes up or down", "Same; Iowa Supreme Court backup",
        "Each district within 1% (whole counties)", "Mean absolute deviation <= 1%; range <= 5% per chamber",
        {"mean_abs_pct": 1, "max_range_pct": 5, "binding": "law"}, "Census population", 2,
        "Ranked: population, subdivisions, contiguity, compactness (length-width, perimeter), nesting",
        "No favoring; no party, incumbent, election or demographic data", "No dilution or augmentation", "n/a", True, []),
 "KS": ("Statute, veto, override", "Statute; automatic Kansas Supreme Court review", "~0% (guideline)", "Federal", _,
        "Stopped adjusting military and students", _, "Guidelines only", "None; claims nonjusticiable", "None",
        "Legislative barred", False, ["legislative deviation figure"]),
 "KY": ("Statute, veto, override", "Same", "Federal", "+/-5% (Fischer)", {"max_abs_pct": 5, "binding": "law"}, "No", _,
        "Legislative: fewest counties divided", 'Justiciable, "clear, flagrant" test', "None", "Legislative barred",
        False, []),
 "LA": ("Statute", "Statute; state supreme court backup", "As near ideal as practicable", "+/-5% (Joint Rule 21)",
        {"max_abs_pct": 5, "binding": "rule"}, "None found", _, "Joint Rule 21: contiguity, whole precincts", "None",
        "Federal Section 2 cases vacated 2026", "SB 121 new congressional map 2026", False, ["current Joint Rule 21 text"]),
 "ME": ("2/3 vote; advisory commission; Supreme Judicial Court backup", "Same", '"As equally populated as possible"',
        '"As nearly as practicable"', _, "None listed", _,
        "Compact (few travel barriers), contiguous, few subdivision crossings", "None", "None", "Unclear", False, []),
 "MD": ("Statute, veto", "Governor's plan unless legislature passes a joint resolution", "Federal",
        '"Substantially equal"', _, "Yes, both", "same (3 delegates per Senate district)",
        "Legislative compact, adjoining, due regard to boundaries", "None; congressional criteria removed by Question 3",
        "None", "Question 3 applies from 2028", False, []),
 "MA": ("Statute, veto", "Statute, veto", "Federal", '"As may be"', _, "None listed", _,
        "Legislative contiguous; counties, towns, cities whole where possible", "None", "None", "Apparently barred",
        False, []),
 "MI": ("13-member MICRC", "Same", "Federal", "Federal", _, "None found", _,
        "Ranked: population and VRA, contiguity, COI, partisan fairness, incumbents, subdivisions, compactness",
        "No disproportionate advantage by accepted measures of partisan fairness", "VRA first; Agee v. Benson", "n/a",
        False, []),
 "MN": ("Statute; court special panel backup", "Same", "Federal", "~2% max in court-drawn plans",
        {"max_range_pct": 2, "binding": "practice"}, "Yes, both (2030 data)", 2,
        "Contiguity; House nested in Senate; subdivisions", "Court practice: neutral", "None; tribal lands as COI", "n/a",
        False, []),
 "MS": ("Statute, veto", "Joint resolution, no veto; backup commission", "Federal", "None numeric", _, "None found", _,
        "Statute: compact, minimize crossing counties and election districts", "None", "Federal cases vacated 2026",
        "Legislative redraw Dec. 2026", False, []),
 "MO": ("Statute (citizen referendum available)", "Two 20-member commissions; appellate-judge panel backup",
        '"As nearly equal as may be"', "+/-1%, up to 3% to follow boundaries",
        {"max_abs_pct": 3, "target_abs_pct": 1, "binding": "law"}, "None found", _,
        "Legislative: contiguous, compact (square, rectangular, hexagonal), county rules; Congress contiguous, compact",
        "Legislative efficiency gap <= 15%, ranked last", "Legislative protected-communities clause",
        "Referendum available", False, ['"1-5% vote swing" wording']),
 "MT": ("5-member commission", "Same", '"As equal as practicable"', "+/-1% (commission criterion, not statute)",
        {"max_abs_pct": 1, "binding": "guideline"}, "None found", 2, "Legislative compact, contiguous; Senate = 2 House",
        "Statutory bans struck as applied to the commission", "None found", "n/a", False, []),
 "NE": ("Statute, veto", "Statute, veto", "<= 1% range (guideline)", "+/-5%, <= 10% range (guideline)",
        {"max_abs_pct": 5, "max_range_pct": 10, "binding": "guideline"}, "None found", _,
        "Legislative contiguous, compact, counties; Congress guidelines", "Unconfirmed", "None", "n/a", False, []),
 "NV": ("Statute, veto", "Statute, veto", "Federal", "Federal", _, "Yes", _, "None", "Nonjusticiable (trial court)",
        "None", "n/a", False, []),
 "NH": ("Statute, veto (court drew 2022)", "Statute; House built from towns and wards", "Federal",
        'Senate "as nearly equal as may be"', _, "None listed", _, "House keeps towns and wards; floterial districts",
        "Nonjusticiable", "None", "Legislative barred", False, []),
 "NJ": ("13-member commission", "10-member commission plus tiebreaker", "Federal", "Assembly within 80-120% of ideal",
        {"max_abs_pct": 20, "binding": "law"}, "Yes, both", "same (1 senator + 2 Assembly)",
        "Assembly compact, contiguous, one-fortieth split rule", "None", "None", "Barred, both maps", False, []),
 "NM": ("Advisory committee; legislature may modify", "Same", "No numeric", "No numeric", _, "None found", _,
        "No precinct splits; contiguous, reasonably compact; COI", "Partisan data barred except for VRA; justiciable",
        "No dilution", "n/a", True, []),
 "NY": ("IRC drafts; legislature votes (override possible)", "Same", '"As nearly as may be"; deviations explained',
        "Same", _, "Legislative only", _, "Contiguous, compact, cores, subdivisions, COI; Senate town and block rules",
        "No favoring or discouraging competition (amendment pending)", 'Minority "less opportunity" rule',
        "Barred; 2027 amendment pending", False, ["amendment would drop compactness"]),
 "NC": ("Statute, no veto", "Statute, no veto", "Federal; 2020 total population sole basis", "+/-5% (Stephenson)",
        {"max_abs_pct": 5, "binding": "law"}, "No", _, "Legislative whole-county clusters (Stephenson order)",
        "Nonjusticiable (2023); partisan data allowed", "VRA districts first", "Congress redrawn 2025", False, []),
 "ND": ("at-large", "Statute, veto", "n/a", '"As nearly equal as practicable"', _, "None found",
        "same (1 senator + 2 representatives)", "Contiguous, compact", "None",
        "Tribal subdistricts; Turtle Mountain remanded", "Unclear", False, []),
 "OH": ("Three-step ladder (3/5 legislature, commission, majority map)", "Redistricting Commission", "Federal",
        "+/-5% each district", {"max_abs_pct": 5, "binding": "law"}, "None found", 3,
        "Congress: county-split caps; Legislature: drawing order, 3 House per Senate",
        "Legislative proportionality; Congress no undue favoring", "None", "Majority plans last 4 years", False, []),
 "OK": ("Statute, veto", "Legislature; 7-member backup commission", "<= 1% (guideline)", "<= 5% total, <= 2.5% each",
        {"max_abs_pct": 2.5, "max_range_pct": 5, "binding": "guideline"}, "None found", _, "Contiguity; the rest guideline",
        "None", "None", "n/a", False, []),
 "OR": ("Statute, veto; judge panel backup", "Legislature; Secretary of State backup", '"As nearly as practicable"',
        "Same", _, "None found", 2, "Contiguity, boundaries, COI, transport links; no compactness rule; Senate = 2 House",
        "No favoring", "No dilution of language or ethnic minorities", "n/a", False, []),
 "PA": ("Statute, veto (court drew 2022)", "5-member Legislative Reapportionment Commission", "Federal",
        '"As nearly equal as practicable"', _, "Legislative (commission resolution)", _,
        'Legislative compact, contiguous, no splits "unless absolutely necessary"',
        "Free and Equal Elections Clause (LWV 2018)", "None", "Legislative barred", False, []),
 "RI": ("Statute, veto; ad hoc advisory commission", "Same", "Federal", '"As possible"',
        _, "Legislative (commission resolution)", _, "Compact (legislative), municipal lines; lines should coincide",
        "None", "None", "Unclear", False, []),
 "SC": ("Statute, veto", "Statute, veto", "Federal", "Federal; +/-5% guideline", {"max_abs_pct": 5, "binding": "guideline"},
        "No", _, "Guideline only", "Nonjusticiable (2025)", "None", "Congress redraw failed 2026", False,
        ["legislative +/-5%"]),
 "SD": ("at-large", "Statute, veto", "n/a", '"As is practicable"', _, "None found",
        "same (1 senator + 2 representatives)", "Contiguous, compact", "None", "None", "Legislative barred", False, []),
 "TN": ("Statute, veto", "Statute, veto", "Federal", "Federal", _, "No", _, "Legislative: counties whole where possible",
        "None", "None", "Congress ban repealed 2026", False, []),
 "TX": ("Statute, veto", "Legislature; 5-member Legislative Redistricting Board backup", "Federal",
        'House "as nearly as may be"', _, "No", _, "House keeps counties whole; contiguity", "None", "None",
        "Legislative limited by art. III s.28", False, []),
 "UT": ("Legislature bound by Prop 4; 7-member advisory commission", "Same", "Federal", "Federal", _, "No", _,
        "Prop 4 ranked: subdivisions, compactness, contiguity, COI, natural features, nesting",
        "No intentional or undue favoring; partisan data barred", "None", "Volatile", True,
        ["exact Prop 4 partisan tests"]),
 "VT": ("at-large", "Statute with Legislative Apportionment Board", "n/a", '"Minimum percentages of deviation"', _,
        "None found", _, 'Subdivisions, "patterns of geography, social interaction", compactness', "None", "None", "n/a",
        False, []),
 "VA": ("16-member commission; Virginia Supreme Court backup", "Same", '"As nearly as practicable"',
        "<= 5% (Va. Code 24.2-304.04; +/- versus total unclear)", {"max_abs_pct": 5, "binding": "law"}, "Yes", _,
        "Contiguous, compact with numerical measures; COI", 'Not "unduly" favor any party',
        "Anti-packing and anti-cracking statute", "2026 amendment voided", False, ["5% is +/- or total"]),
 "WA": ("5-member commission; legislature may amend <= 2%", "Same", "Federal", "Equal, excluding non-resident military",
        _, "Yes", "same (1 senator + 2 representatives)", "Contiguous, compact, convenient; fewest splits; COI",
        "No purposeful favoring; encourage competition", "None; LD 15 case on remand", "Barred", False, []),
 "WV": ("Statute, veto", "Statute, veto", "Federal", "Read as no stricter than federal 10%", _, "No", _,
        "Congress contiguous counties and compact; Senate county lines", "Claims rejected", "None", "Legislative barred",
        False, []),
 "WI": ("Statute, veto (court drew 2022)", "Statute, veto (2024 SB 488 after Clarke)", "Federal", "Federal", _, "No", 3,
        "Legislative compact, contiguous (no detached islands), boundaries; 3 Assembly per Senate", "None; claims dismissed",
        "None", "Legislative barred", False, []),
 "WY": ("at-large", "Statute, veto", "n/a", "Federal", _, "No", _, "Committee principles only; counties need not be whole",
        "None", "None", "n/a", False, []),
}
FIELDS = ("congress_drawn_by", "legislature_drawn_by", "congress_population", "legislative_population",
          "legislative_limits", "prisoners_at_home", "nesting", "shape_rules", "partisan_rule", "race_rule",
          "mid_decade", "partisan_data_barred", "unverified")


def rules(st: str) -> dict:
    r = dict(zip(FIELDS, RULES[st]))
    r["at_large"] = st in AT_LARGE
    r["legislative_limits"] = r["legislative_limits"] or dict(FEDERAL_LEG)
    r["congress_target_range_persons"] = None if r["at_large"] else CONGRESS_TARGET_RANGE_PERSONS
    return r


def main(argv=None) -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = {"v": 1, "source": "docs/StateRules2032.md (drafted by Claude, December 2026; open to critique; not legal advice)",
           "congress_target_range_persons": CONGRESS_TARGET_RANGE_PERSONS, "federal_legislative": FEDERAL_LEG,
           "states": {st: rules(st) for st in sorted(RULES)}}
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(RULES)} states)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
