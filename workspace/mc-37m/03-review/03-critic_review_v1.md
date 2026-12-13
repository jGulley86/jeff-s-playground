# Critic review v1 — 3 BLOCKING, 8 OPTIONAL

Checked full HTML (1286 lines), decisions log, brief. Zero external resource references (CSP-safe). All brief items MET except focus-area enforcement (PARTIAL).

## BLOCKING
1. **esc() doesn't escape single quotes** [html:663–665 vs 734, 877, 920, 927] — generated attributes are single-quoted, so an apostrophe in a stream/event/custom-strategy name ("Jeff's accounts") truncates attributes on re-render: silent data loss + attribute injection. Fix: escape `'` (&#39;) or use double-quoted attributes.
2. **Focus points not zero-sum** [html:372–378, 820–832, 853] — engine applies (pts−25) per area independently; UI allows each 0–100 and still runs when total ≠ 100. All-areas-100 gives ~+30% free uplift on every stream. Decisions log claim "zero-sum by construction" (decisions:62) is false. Fix: normalize to 100 in engine or invalidate results when total ≠ 100; correct decisions log.
3. **Mis-ordered min/likely/max silently inflates results** [html:311–312, 732–738, 743–750, 874–882] — samplePert returns constant min when max ≤ min (typo-swapped bounds → constant at larger value, raising P). Invalid styling only computed at render, not on live edits; events table has no validation. Fix: validate/restyle on every input for streams AND events; engine must error/swap on max ≤ min.

## OPTIONAL (ranked)
1. Tornado caption overstates Pearson correlation as "explains variation"; market-factor co-movement caveat missing in UI [html:240].
2. Green/amber/red headline bands (≥70/40–70/<40) are unlabeled judgment thresholds — label as placeholder [html:1159–1161; decisions:105].
3. Spread changes not mean-neutral on skewed streams — add one-line note [html:387–390].
4. A/B snapshots store no settings description; "Current" column mixes stale stats with live modCount [html:1194, 1217–1225].
5. "Churn / contraction (net retention)" lever direction ambiguous — rename to "Net retention (higher = better)" [html:325].
6. Seed "3.7"→3 and "abc"→random silently — validate seed field [html:437–441].
7. Histogram lacks y-axis scale [html:1051–1080].
8. Tornado fixed 190px gutter breaks narrow layouts [html:1131].

**Verdict:** solid, transparent build meeting nearly every brief item; the three blocking issues must be fixed before a board-facing publish.
