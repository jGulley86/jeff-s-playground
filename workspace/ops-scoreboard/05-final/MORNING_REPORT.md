# Morning report: Ops Scoreboard and Focus Engine
Dec 30, 2026. Status: **built and verified on synthetic data; no live number yet.** No warehouse or CRM tool was callable overnight, so every metric honestly reads "no data".

## 1. What's built and where
Branch `claude/happy-einstein-wr9l9y`, folder `workspace/ops-scoreboard/05-final/app/`. No PR, nothing published, nothing scheduled, nothing written to any business system.
- `metrics.yaml`: dictionary of 27 metrics (11 headline components on 6 team tiles, 2 company-goal, 14 supporting and data-quality).
- `queries/`: 10 read-only queries. **None can run yet** (placeholder column names).
- `manual/`: 12 empty entry tables with owner and as-of on every row.
- `snapshot.py`, `focus.py`: daily snapshot and focus note.
- `site/`: three-file phone-first scoreboard. View with `python3 serve.py`.
- `scheduler/`: two options, both off. `docs/WIRING.md`: how your 5 AM brief can read the focus file.
- Not built: the SlipOS Custom App draft (port steps in `site/README.md`).

## 2. Today's scoreboard
| Team | Headline | Value | Target |
|---|---|---|---|
| Ops | On-time deployments | no data | 100% |
| Ops | Delivered-and-paid revenue | no data | not set |
| Service Delivery | Would recommend | no data | not set |
| Service Delivery | Fleet availability | no data | 98.5% floor |
| Production | Robots ready early | no data | not set (ready window) |
| Quality | Product "no" past 30 days | no data | 0 |
| Quality | Carrier-mod gates off schedule | no data | 0 |
| Supply Chain | Late because of parts | no data | 0 |
| Supply Chain | Inventory days on hand | no data | not set |
| Finance | Close days | no data | not set |
| Finance | Commitments cash-checked | no data | not set ($ threshold) |
| Company | CARR signed / expansion share | no data | $37.4M / 70% |

## 3. Today's focus note (first run)
All of it is about missing data, not a measured problem.
- **Today 1: List the contracted deployments.** The table is empty, so a threatened date can't be seen. Yours: a 30-minute block, or name who keeps it.
- **Today 2: Get the expansion-deal CRM check run.** Nobody can say whether builds and buys are planned blind. Yours: decide who runs the read-only check, by when.
- **This week:** get the headline tables started.
- **This month:** set the open targets; record the headcount baseline.

Full note: `app/data/focus/2026-12-30.md`.

## 4. Data gaps, ranked by how much each blinds a headline
1. **No list of contracted deployments with dates.** Blinds your own metric and "late because of parts".
2. **CRM not re-verified.** The Dec 21–28 picture (65 expansion deals: 9 with units, 2 with ship dates, 0 with forecast category) is shown only as "last checked, not re-verified".
3. **Query column names unknown** for 4 tables. Blocks CARR, coverage and expedite estimates.
4. **Fleet availability** must come from the governed catalog metric; not looked up.
5. **Six targets or parameters unset**, so those tiles can't be graded even with data.
6. **No source at all** for would-recommend, robots-ready, close days, headcount.

## 5. Decisions for you
1. **Access.** Fix the research agent's CRM tool names (a permission change), or run the reads from a session where Slip Lens and CRM tools work.
2. **Scheduling.** Recommended: a scheduled Claude task via Slip Lens (no new credential). Alternative: GitHub Action (needs a Snowflake service user).
3. **Hosting.** SlipOS Custom App draft, or the static site.
4. **Focus note length.** It fits one screen today by a 13 px margin, with only the two "Today" items in full. With real data it will run over. On busy days later items collapse to "+two more", which can hide a measured problem behind missing-data items. Choose: one screen, or everything listed.
5. **Ranking.** A top-priority metric with no data currently outranks a measured red one.
6. **Definitions and thresholds.** Three definitions and every yellow band are proposals. See `02-build/decisions_v1.md` to `v4.md`.
7. **Catalog drafts.** None proposed: no metric is live.

## 6. Questions
- Who owns Supply Chain: Kendricks or Lan?
- What counts as "late-stage" in the CRM?
- Where does the contracted deployment date live today?

## 7. What to do next
1. Open a session with Slip Lens and CRM working; fill the query columns and run them.
2. Enter the contracted deployments.
3. Set the six open targets with Finance and the leaders.

## What the checking proved
- **Proved:** the engine computes correctly from given inputs. 144 unit tests; your 50 iterations pass 50 of 50, plus 16 added. The verifier reproduced this three times and re-derived 16 answers by hand.
- **Found on the way:** 4 blocking defects (one a wrong count tagged FACT, one a false green) and 2 more on re-check. All fixed.
- **Not proved:** that any real Slip number is right. The scenarios are synthetic and written by the same builder as the engine. Not checked on your actual phone.

Reviews: `03-review/`, `04-verify/`. Validation: `02-build/validation/validation_report_v3.md`.
