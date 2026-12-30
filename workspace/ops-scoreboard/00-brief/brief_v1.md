# Brief v1: 2027 Ops Scoreboard and Focus Engine
Date: 2026-12-30 (UTC). Requester: Jeff Gulley, COO. Mode: overnight, unattended.
Source of truth for requirements: `workspace/ops-scoreboard/00-brief/source_prompt.md` (read it in full; this brief only adds the plan and design contract).

## Objective
Build (1) a scoreboard of the 2027 Ops headline metrics vs target with trend and freshness, and (2) a daily focus engine that recommends where Jeff spends attention today / this week / this month. Finish with `MORNING_REPORT.md`.

## Non-negotiable rules (from source prompt section 2)
- Read-only on every business system. No messages, emails or posts.
- Never invent a number. Missing/stale = "no data" + named source + logged gap. Every derived value labelled with its computation.
- Draft only: repo branch `claude/happy-einstein-wr9l9y`, no PR. Any SlipOS app stays an unpublished draft.
- No credentials anywhere.
- Hard-to-undo judgment calls: stop, log under "Decisions for Jeff".

## Design contract (settled so stages can work independently)
Everything lives in `workspace/ops-scoreboard/02-build/app/`:
- `metrics.yaml` : versioned metric dictionary; single source read by loader, UI and focus engine.
- `queries/<metric_id>.sql` : one read-only SELECT per live/partial metric.
- `manual/<table>.csv` : one manual-entry table per manual metric; every row has `owner` and `as_of`. Start empty (header only). No sample numbers.
- `data/raw/<YYYY-MM-DD>/<metric_id>.json` : query results dropped by whichever runner has warehouse access (the app itself holds no credentials). Shape: `{metric_id, ran_at, source, source_freshness, rows:[...], provenance}`.
- `snapshot.py` : reads metrics.yaml + raw + manual, writes `data/snapshots/<YYYY-MM-DD>.json` and `data/latest.json` (value, target, status, as_of, source_freshness, trend vs prior snapshots, derivation text, gaps, data-quality panel).
- `focus.py` : reads latest snapshot, applies the prioritization logic in source prompt Phase 4, writes `data/focus/<YYYY-MM-DD>.md` and `.json`.
- `site/index.html`, `site/app.css`, `site/app.js` : static, no external scripts, phone-first. Exactly three files so it ports unchanged into a SlipOS Custom App (one HTML, one CSS, one JS).
- `tests/` : runnable with `python3 -m unittest`.
Stack: Python 3 standard library + PyYAML only; vanilla JS.

## Plan
| # | Task | Owner | Depends on | Output |
|---|---|---|---|---|
| 1 | Re-verify CRM facts (source prompt section 3) read-only; pull field coverage and CARR-signed inputs | research | none | `01-research/01-research_crm_v1.md` |
| 2 | Warehouse reads via Slip Lens (guide, find_metric, fleet, purchasing), RTM carrier-mod check | orchestrator (only holder of these connectors) | connector tools surfacing | `01-research/01-orchestrator_warehouse_v1.md` + raw JSON |
| 3 | Phase 1 dictionary + Phase 2 data layer | builder | brief | `02-build/app/` |
| 4 | Phase 3 UI + Phase 4 focus engine + scheduler (ready to switch on, not enabled) | builder | 3 | `02-build/app/` |
| 5 | Load tonight's verified data, run snapshot + focus | builder | 1,2,4 | snapshot, focus note |
| 6 | Review vs brief | critic | 5 | `03-review/` |
| 7 | Phase 5 verify: tests, 3+ number spot-checks, UI render of every tile state | verifier | 6 | `04-verify/` |
| 8 | Morning report + merge to `05-final/`, commit | orchestrator | 7 | `05-final/MORNING_REPORT.md` |

## Completion criteria
1. Every headline and supporting metric in the source prompt has a dictionary entry with all listed fields.
2. Every tile renders in each state: value, "no data", "target not set".
3. No number on the board or in the report lacks a traceable source file under `data/raw/`, `manual/` or `01-research/`.
4. Tests pass; at least three numbers spot-checked against a second query or a section 3 value.
5. Focus engine run once on today's snapshot; output under one phone screen.
6. Morning report has all seven sections, two phone screens.
7. Nothing written to any business system; nothing published; no PR.

## Assumptions (labelled)
- A1: Static three-file site in the repo is built tonight; porting to a SlipOS Custom App draft is a Decision for Jeff unless the builder connector is usable read-safely.
- A2: Scheduler is delivered ready-to-switch-on, not enabled (enabling needs warehouse credentials or a scheduled Claude task, both Jeff's call).
- A3: Section 3 numbers are dated Dec 21-28; where tonight's re-verification is not possible they are shown as "last checked Dec 21-28, not re-verified", never as current.
