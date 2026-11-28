# Style baseline: backend/learnanything against docs/CODE_STYLE.md

Produced by `python3 tools/stylecheck.py backend/learnanything --summary` (checker: `tools/stylecheck.py`, tests: `tools/test_stylecheck.py`, 55 passing). Date: 21 Nov 2026. The backend was not edited for this baseline.

Scope: 69 Python files, 19,345 lines. Totals: 7,934 violations, 62 of the 69 files have at least one violation; 7 are clean.

## Counts per rule

| Rule | Count |
|---|---|
| camel-case | 1597 |
| type-hint | 3773 |
| comprehension | 794 |
| lambda | 55 |
| dataclass | 39 |
| docstring | 366 |
| eol-comment | 295 |
| comment-space | 603 |
| comment-plain | 201 |
| one-statement | 5 |
| long-line | 197 |
| file-length | 9 |
| parse-error | 0 |
| read-error | 0 |

## Top 20 files by violations

| # | File | Total | Breakdown |
|---|---|---|---|
| 1 | backend/learnanything/orchestrator/modules.py | 1031 | camel-case=211; comment-plain=25; comment-space=79; comprehension=158; docstring=45; eol-comment=47; file-length=1; lambda=12; long-line=37; type-hint=416 |
| 2 | backend/learnanything/orchestrator/refine.py | 527 | camel-case=102; comment-plain=17; comment-space=50; comprehension=85; dataclass=2; docstring=28; eol-comment=30; file-length=1; lambda=1; long-line=12; type-hint=199 |
| 3 | backend/learnanything/orchestrator/videos.py | 478 | camel-case=72; comment-plain=17; comment-space=41; comprehension=64; dataclass=3; docstring=28; eol-comment=18; file-length=1; long-line=23; type-hint=211 |
| 4 | backend/learnanything/ai/module_schema.py | 468 | camel-case=86; comment-plain=10; comment-space=29; docstring=2; eol-comment=17; file-length=1; type-hint=323 |
| 5 | backend/learnanything/ai/module_roles.py | 446 | camel-case=85; comment-plain=10; comment-space=16; comprehension=50; docstring=12; eol-comment=3; file-length=1; lambda=1; long-line=5; type-hint=263 |
| 6 | backend/learnanything/orchestrator/recipes.py | 347 | camel-case=63; comment-plain=10; comment-space=18; comprehension=46; docstring=32; eol-comment=7; file-length=1; lambda=5; long-line=2; type-hint=163 |
| 7 | backend/learnanything/api/routes.py | 256 | camel-case=60; comment-plain=9; comment-space=18; comprehension=15; docstring=2; eol-comment=5; file-length=1; lambda=3; long-line=14; type-hint=129 |
| 8 | backend/learnanything/ai/refine_roles.py | 232 | camel-case=49; comment-plain=6; comment-space=12; comprehension=24; docstring=8; eol-comment=3; long-line=9; type-hint=121 |
| 9 | backend/learnanything/voices/install.py | 192 | camel-case=34; comment-plain=9; comment-space=32; comprehension=11; dataclass=3; docstring=7; eol-comment=19; lambda=1; type-hint=76 |
| 10 | backend/learnanything/ai/router.py | 185 | camel-case=36; comment-plain=5; comment-space=24; comprehension=7; docstring=12; eol-comment=16; type-hint=85 |
| 11 | backend/learnanything/orchestrator/resources.py | 181 | camel-case=36; comment-plain=7; comment-space=20; comprehension=12; dataclass=4; docstring=12; eol-comment=14; type-hint=76 |
| 12 | backend/learnanything/ingest/extract.py | 174 | camel-case=35; comment-plain=4; comment-space=14; comprehension=19; dataclass=3; docstring=2; eol-comment=9; lambda=1; long-line=2; type-hint=85 |
| 13 | backend/learnanything/orchestrator/video_facts.py | 172 | camel-case=30; comment-plain=7; comment-space=7; comprehension=34; docstring=10; eol-comment=1; long-line=5; type-hint=78 |
| 14 | backend/learnanything/orchestrator/module_verify.py | 170 | camel-case=37; comment-plain=3; comment-space=8; comprehension=29; docstring=14; eol-comment=3; file-length=1; lambda=1; long-line=3; type-hint=71 |
| 15 | backend/learnanything/orchestrator/curriculum.py | 168 | camel-case=43; comment-plain=5; comment-space=16; comprehension=30; docstring=5; eol-comment=3; lambda=4; long-line=9; type-hint=53 |
| 16 | backend/learnanything/ai/roles.py | 149 | camel-case=21; comment-plain=6; comment-space=7; comprehension=11; docstring=3; long-line=10; type-hint=91 |
| 17 | backend/learnanything/orchestrator/learner.py | 141 | camel-case=37; comment-plain=3; comment-space=8; comprehension=8; dataclass=2; docstring=3; eol-comment=1; lambda=1; long-line=7; type-hint=71 |
| 18 | backend/learnanything/orchestrator/explain_check.py | 136 | camel-case=27; comment-plain=5; comment-space=10; comprehension=18; docstring=8; eol-comment=2; lambda=1; long-line=2; type-hint=63 |
| 19 | backend/learnanything/ai/providers.py | 132 | camel-case=17; comment-space=4; comprehension=5; dataclass=4; docstring=3; eol-comment=4; lambda=1; one-statement=5; type-hint=89 |
| 20 | backend/learnanything/voice_install.py | 123 | camel-case=28; comment-plain=1; comment-space=11; comprehension=1; docstring=11; eol-comment=9; lambda=2; long-line=3; type-hint=57 |

## Notes

- The checker reads comments with the tokenize module, so a hash inside a string is not treated as a comment. Names come from ast, and attribute stores (`self.x = ...`) are checked too.
- The rule 0 exception (a comment line with `#rule 0:` directly above) covers one line, and a decorated def or class is covered by a marker above its decorator. No rule 0 exceptions exist in the baseline.
- The checker exits with code 1 whenever violations exist, as specified, so the baseline run exits 1.
- Type hints dominate the count (3,773). Removing them is mechanical; the refactor in PLAN_V3 P3 removes the pydantic-era hints as it goes.
- The baseline checks Python only. TypeScript (web/) follows D4 in PLAN_V3 and is not covered by this checker.
