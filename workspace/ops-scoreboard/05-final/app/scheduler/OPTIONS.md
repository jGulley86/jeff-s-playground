# Scheduling the daily run: two options, both switched off

A SlipOS Custom App has no server or cron, so the snapshot and focus note have to be produced
by a job outside it. Nothing is scheduled today. `run_daily.sh` works by hand:

```
./scheduler/run_daily.sh 2026-12-30
```

Either option does the same three things each morning: get query results into
`data/raw/<date>/`, run `snapshot.py`, run `focus.py`.

| | A. Scheduled Claude task | B. GitHub Action |
|---|---|---|
| File | `claude_scheduled_task.md` (prompt text) | `github-action.yml.disabled` |
| How it reaches the warehouse | Slip Lens connector, as the signed-in user, read-only | A Snowflake service user whose key is a repository secret |
| New credentials to create | None | Yes: a read-only Snowflake user and five repository secrets |
| Fleet availability from the governed catalog metric | Yes, through `find_metric` | No: the catalog is reached through Slip Lens, not SQL. Needs a separate answer |
| Code still to write | None | `scheduler/run_queries.py` (query runner). Not written |
| Same result every run | Less so: an agent runs the steps | Yes: fixed code |
| Where the day's files land | The workspace the task runs in | Committed to the branch |
| Fits next to the 5 AM brief | Yes, same kind of task | Needs the brief to pull the branch first |
| Cost when it fails | A missing file, which shows as "no data" | Same |

## Recommendation: A, the scheduled Claude task

It needs no new credential and no new code, it is the only one of the two that can read the
governed fleet availability metric, and it runs in the same place as the brief that will read
its output. The weaker repeatability is contained: the task only fetches rows; every number
on the board is still computed by `snapshot.py`, which rejects any file that is not in the
documented shape.

Move to B later if the daily run needs to be auditable in git or independent of a person's
connector session.

## What each needs from Jeff

**A (recommended)**
1. Resolve the `TODO_UNVERIFIED_` column placeholders in `queries/*.sql`. Until then the task
   skips every query and the board stays "no data". This is the real blocker, for both options.
2. Confirm Slip Lens is callable from a scheduled task (it was not callable from the build
   session on 2026-12-30).
3. Create the scheduled task from `claude_scheduled_task.md` and pick the time.
4. Decide who keeps each manual table (the task does not fill those in).

**B**
1. Item 1 above.
2. Ask for a read-only Snowflake service user; add the five secrets named in the workflow file.
3. Approve writing `run_queries.py` and decide how fleet availability gets in.
4. Copy the workflow into `.github/workflows/` and un-comment the schedule.

## Not decided here

- Whether the day's JSON should also be pushed into a SlipOS app table for the Custom App to
  read (see `site/README.md`).
- The run time relative to the 5 AM brief.
