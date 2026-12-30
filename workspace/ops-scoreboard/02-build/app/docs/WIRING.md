# Wiring the focus output into what Jeff already has

Documentation only. Nothing here has been done. The existing 5 AM daily ops brief skill and
the "Jots (Claude)" Confluence page were not opened, read or edited, so the notes on their
side are assumptions to check, not facts.

## What the focus engine leaves behind each day

| File | For | Notes |
|---|---|---|
| `data/focus/latest.json` | Machines: the brief, the scoreboard | Always the newest date. Stable keys, below. |
| `data/focus/<date>.json` | History | Same shape, one per day. |
| `data/focus/<date>.md` | People | Short note, sized to one phone screen (844 px at 390 px wide, 16 px type). Every Today item in full (Why, Owner, Do, Change); This week and This month items are a title line, with a Do line when it fits. The same text is in the JSON under `markdown.text`. |

The engine sends nothing and edits nothing outside `data/focus/`.

## Keys the brief should read from `latest.json`

| Key | Use |
|---|---|
| `focus_date`, `snapshot_date` | Check the note is for today before using it. If not, say so; do not reuse an old note silently. |
| `failed` | `true` means the engine's self-check failed: there are no items, and `failure.reasons` says why. Say the scoreboard note could not be produced. Do not treat it as quiet. |
| `quiet` | `true` means no rule fired. Say "nothing from the scoreboard today". Check `counts.metrics_no_value` too: quiet with missing data is not healthy. |
| `all_items_are_absence_of_data` | `true` means every item is about missing data, not a measured problem. Carry that wording through. |
| `constraint_of_the_day` | Top-ranked item: `rule_id`, `level`, `tier`, `title`, `action`. A proposed input for the brief's "Constraint of the Day". The brief decides; `null` on a quiet day. |
| `sections.today.items[]`, `.week`, `.month` | The items, in rank order. Caps 2 / 3 / 3. |
| item `.tier` | `P1 Drum`, `P2 Buffer` or `P3 Release`, for the Jots page. |
| item `.rule_id`, `.level`, `.basis` | Which rule fired, its level 1 to 5, and `measured` or `absence_of_data`. |
| item `.title`, `.why[]`, `.owner`, `.action`, `.change[]` | Each sentence is `{tag, text}` with tag `FACT` or `JUDGMENT`. Keep the tags when quoting. |
| item `.owner.jeff_role` | `personal` (with `jeff_reason`: `crosses_teams`, `his_decision`, `constraint`) or `check_in`. |
| item `.action.type` | `message` (to draft), `decision`, or `block_30`. |
| `not_shown[]`, `suppressed[]`, `not_recommended[]` | What fired but did not fit, what was folded into another item, and what was looked at and left out on purpose. |
| `rules_without_signal[]` | What the engine cannot raise yet (three entries). Worth one line in the brief so silence on these is not read as "fine". |
| `last_checked` | The labelled "Last checked Dec 21-28, 2026, not re-verified" block. Quote it only with its label. Never as a current number. |

## Tier mapping (a proposal)

The engine has not seen how the Jots page uses its tiers. The mapping in `focus_rules.yaml` is:

| Tier | Levels | Reasoning |
|---|---|---|
| P1 Drum | 1 and 2 | Contracted dates and the Sales constraint set the pace. |
| P2 Buffer | 3 and 4 | Red headlines and cross-team dependencies protect the pace. |
| P3 Release | 5 and open decisions | Do when capacity allows. |

If Jeff's tiers mean something else, change `tier:` per rule in `focus_rules.yaml`. No code change.

## Option A: the brief skill reads the file (suggested)

Add one step to the brief skill's instructions, before it writes "Constraint of the Day":

> Read `workspace/ops-scoreboard/02-build/app/data/focus/latest.json`. If `focus_date` is not
> today, say the scoreboard note is stale and skip it. Otherwise use `constraint_of_the_day`
> as a candidate, list `sections.today.items` under their tiers, and keep each sentence's
> FACT or JUDGMENT tag. If `all_items_are_absence_of_data` is true, say the items are about
> missing data. Do not restate any number that is not in that file.

Needs: the brief skill to run after the scoreboard job (see `scheduler/OPTIONS.md`), and
read access to this folder. Jeff edits the skill; this build did not.

## Option B: the Jots page gets a dated section

The brief (not this engine) writes a section such as "Scoreboard focus, 2026-12-30" on the
Jots page, with one line per item: tier, title, owner, next action. That is a write to
Confluence, so it belongs to the brief skill Jeff already approved, not to `focus.py`.

## What to check before switching either on

1. The 5 AM schedule: the scoreboard job must finish first, or the brief reads yesterday.
2. What the Jots tiers mean, against the table above.
3. That the brief copes with `quiet: true` and with a missing file.
