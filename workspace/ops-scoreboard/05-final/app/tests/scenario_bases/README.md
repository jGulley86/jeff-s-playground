# Scenario bases: SYNTHETIC, NOT REAL DATA

Shared starting states for `tests/scenarios/`. A scenario with `base: healthy` starts from
`healthy.yaml` and replaces whole tables or whole query results. A scenario with no base
(or `base: empty`) starts from header-only manual tables, no query results and the real
`metrics.yaml`.

Nothing here was read from a Slip system. Targets set by `dictionary_patch` exist only so a
scenario can reach a state (for example "every headline green"); they are not Slip decisions
and are never written into the real `metrics.yaml`.
