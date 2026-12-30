# Scoreboard site

Three code files, no build step, no dependencies, no external requests:

| File | What it does |
|---|---|
| `index.html` | Page skeleton: teams, company goal, off plan, today's focus, data quality. |
| `app.css` | Phone-first layout (390px wide and up), light and dark. |
| `app.js` | Fetches two JSON files and renders them. It computes no metric. |

It reads `../data/latest.json` (from `snapshot.py`) and `../data/focus/latest.json` (from
`focus.py`). Both paths are in one constant, `CONFIG`, at the top of `app.js`.

## View it locally

```
cd workspace/ops-scoreboard/02-build/app
python3 serve.py                       # real data; open http://127.0.0.1:8765/site/
```

To see a state with values (SYNTHETIC, never written into the real `data/`):

```
python3 validate.py --materialize S48 --out /tmp/scoreboard-demo     # folder must not exist yet
python3 serve.py --root /tmp/scoreboard-demo
```

`S48` is a mixed state (red, yellow, green, stale, no data). `S18` shows "not graded".
`S39` is a quiet day. `S47` shows up and down trends.

Opening `index.html` straight from disk will not work: browsers block `fetch` on `file://`.

## How old is what you are looking at

The page compares the snapshot date with the viewer's own calendar date. When the snapshot is
more than 1 day older, a red banner at the top says "Snapshot is N days old. Values are not
current.", every status chip loses its colour and is struck through, and the focus panel
carries the same banner. One day is allowed so a run late the night before still reads as
current the next morning. The limit is `CONFIG.staleAfterDays` in `app.js`.

While the scheduler is off this banner is what stops an old green from looking current.
It does not replace the scheduler: it only says the page is old.

For testing only, the viewer's date can be set in the address:
`http://127.0.0.1:8765/site/?today=2027-01-05`. The banner then says the date was set in the
address. Do not link to the page with this parameter.

Limits: the comparison uses calendar dates, the snapshot's as written by the job and the
viewer's in their own time zone, so "N days" can be off by one near midnight. A snapshot dated
after the viewer's date shows no banner.

## Target not set

A tile whose target leans on a parameter nobody has set (robots ready: the ready window;
commitments cash-checked: the dollar threshold) says "Target not set:" and names the
parameter, in every state including "No data". It never shows the stated part ("100%") as if
it were a usable target. A metric whose target itself is not set shows "Target not set".
CARR signed says "Cannot be graded yet" when there is no plan row for the month.

A value that came from SQL nobody has run against the warehouse carries an "Untested query" mark.

## Today's focus

The panel opens with the short note, exactly as written to `data/focus/<date>.md`, at 16 px
type. It is sized to fit one phone screen; when two full Today items make it taller than that,
the JSON says so (`markdown.fits_one_screen: false`) and nothing is cut. Under it, "Every item in full" shows each item
with all of its sentences. If the engine's self-check failed, the panel says the note could
not be produced and why, and shows no item.

## What each status looks like

Every status is a shape and a word as well as a colour.

| Status | Word | Shape | Meaning |
|---|---|---|---|
| `red` | Off target | square | Value graded against a set target, and missing it. |
| `yellow` | At risk | triangle | Inside the yellow band. |
| `green` | On target | filled circle | Meets the target. |
| `not_graded` | Not graded | half circle | Value and target both present, no agreed basis to grade (CARR with no plan row). |
| `target_not_set` | Target not set | diamond outline | The target, or a parameter it needs, is not set. |
| `no_data` | No data | ring, dashed outline | No value: missing, rejected or stale input. Never shown as zero. |

## Porting to a SlipOS Custom App draft

Not done tonight. The Custom Apps Builder was not callable from the build session, and
creating an app is Jeff's call. What the port involves:

1. **Files.** A Custom App is one HTML, one CSS, one JS file plus `app.md`. These three files
   are that shape already. `app.md` should say what the app is for, where its data comes from
   (below) and that it holds no secrets.
2. **Styling.** SlipOS supplies its own palette and base stylesheet, and its guide says to
   default to writing no CSS. Read `guide({topic: "design"})` first, then either drop most of
   `app.css` and keep only the status shapes, or keep it and accept a non-native look.
   Jeff's choice.
3. **Data.** A Custom App has no server, cron or background job. It runs only while someone
   has it open, so it cannot produce the nightly snapshot. The snapshot and focus JSON must
   come from outside (see `../scheduler/OPTIONS.md`), and the app only displays them. Change
   `CONFIG` or `loadJson` in `app.js` to read from wherever the scheduled job puts the two
   JSON files. Where that should be (an app table holding the latest JSON, or a file the app
   can reach) needs the builder's `guide({topic: "data"})` and `guide({topic: "api"})`; it was
   not checked tonight.
4. **Manual tables.** Each `manual/*.csv` maps to one app table with the same columns, so
   leaders enter rows in the app instead of editing CSV. Column names, types and required
   flags are in `metrics.yaml` under `manual_tables`. Suggested field types: `date` and
   `month` as date, `number` and `integer` as number, `bool` as checkbox, `enum` as a select
   with the listed values, `owner` as a user reference rather than text. The scheduled job
   would then export those tables to `manual/*.csv` before running `snapshot.py`.
5. **Permissions.** The app runs as whoever opens it, with their permissions. A viewer who
   cannot read a table should see that as a state, not an error.
6. **Draft only.** Writes land on the draft. Hand Jeff `/custom-apps/<slug>?draft=1` and
   publish only when he says so.
7. **CSP.** The page uses no external scripts, fonts or images and no inline script or style
   attributes (`serve.py` sends a strict Content-Security-Policy to prove it).
