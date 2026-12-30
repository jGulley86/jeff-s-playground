# Overnight build: 2027 Ops Scoreboard and Focus Engine

You are building, overnight and unattended, a tool for Jeff Gulley, COO of Slip Robotics. It has two parts:

1. **Scoreboard:** one place that shows each 2027 Ops headline metric daily, against target, with trend and data freshness.
2. **Focus engine:** a daily analysis of the business that recommends where Jeff should spend his attention today, this week and this month.

Work through the phases below in order. Do not start the UI before Phase 1 is done. When you finish, or get blocked, write the morning report described at the end.

---

## 1. Context you need

**Company goal.** Slip must sign about $27M of new contracted annual recurring revenue (CARR) in 2027, reaching $37.4M by December 2027. If it misses, there is no next funding round. About 70% of new CARR is expected to come from existing customers expanding to more sites. The plan assumes no new raise, with cash-flow positive in about 20 months.

**The constraint.** Sales is the company's constraint. Ops' job is never to be the constraint. Per the CEO (Dec 29), Ops must do this with the headcount it starts 2027 with; field technicians are the only exception.

**Jeff's goal.** Deliver 100% of contracted deployments on or before the contracted date, and get paid for them.

**Headline metrics.** Values in [brackets] are not set yet. Show them as "target not set"; never invent one.

| Team | Owner | Headline metric |
|---|---|---|
| Ops (Jeff) | Jeff | 100% of contracted deployments delivered on or before the contracted date; delivered-and-paid revenue vs [target, to set with Finance] |
| Service Delivery | Rasheen | Share of deployed sites whose site lead would recommend Slip to another site in their company (target after Q1 baseline). Floor: fleet availability of 98.5% or better |
| Production | Drew | 100% of robots ready to ship [2 weeks] before the committed ship date |
| Quality | Marques | Zero expansion lost to product quality: every product-caused "no" root-caused, with an owned corrective action, within 30 days. Carrier modification passes every gate on schedule |
| Supply Chain | [Kendricks or Lan] | Zero deployments late because of parts, with inventory at or below [X] days on hand |
| Finance | Gaby, Hannah | Month-end close in [10] business days; every commitment over $[X] cash-checked before signing |

**Supporting signals** (show on drill-down, not the main board):
- CARR signed vs plan, split into new logo and expansion, with the expansion share against 70%.
- Expansion-deal data completeness (see section 3).
- Every "no" from a site with its reason (product, service, relationship, customer-side) and owner, plus days open.
- Expedite spend by reason. The baseline is about $360K last year, estimated as POs issued under 14 days against a 20-day average supplier lead time.
- Supplier lead-time coverage, reorder-point coverage and inventory accuracy.
- Headcount against the start-of-year baseline, with field technicians shown separately.
- Off-plan items from each leader's plan. Plans are due Jan 8, so this starts empty.

**How Jeff runs the org.** Each leader owns a plan to hit their metric. At staff, leaders report only what is off plan: what slipped, the impact, and the fix. The scoreboard should make "what's off plan" obvious at a glance and stay quiet about everything on track.

---

## 2. Hard rules for tonight

- **Read-only on every business system.** Never write to the CRM, Snowflake, NetSuite, PLM, RTM, Jira, Confluence, Gmail, Slack or Slip Chat. Never send a message or email or post anything.
- **Never invent a number.** If data is missing, stale or unavailable, show "no data", name the source, and log it as a gap. Label every derived value and show how it was computed.
- **Draft only.** If you build a SlipOS Custom App, leave it as an unpublished draft that only Jeff can see. If you use a repo, work on a new branch and open no pull request to main.
- **No credentials in code, files or app.md.**
- **Stop and log, don't guess,** whenever a decision could reasonably go either way and would be hard to undo. Put it in the morning report under "Decisions for Jeff".
- Use the connectors available in this session: Slip Lens (Snowflake and the Slip-OS metrics catalog), the CRM, the Custom Apps Builder and RTM. Before writing SQL, read Slip Lens's `guide` (relationships, plus the sections you need). Use `find_metric` before defining any metric the catalog may already govern, such as fleet availability or uptime.

---

## 3. Known data facts (checked Dec 21–28, 2026; re-verify)

- **CRM, 169 open opportunities, about $55.8M annual value:**
  - Units by product on 37
  - Target ship date on 3
  - Forecast category on 2
  - Payment terms on 1
  - Close date missing on 19

  The 65 expansion deals ($22.1M) are worse: 9 have units, 2 have ship dates, 0 have a forecast category. Tables: `RAW.SUPABASE_CRM.OPPORTUNITIES` and `RAW.SUPABASE_CRM.OPPORTUNITY_LINES` (`UNITS`, `PRODUCT_ID`, `TARGET_SHIP_ON`, `FACILITY_ID`). Treat this coverage as a metric in itself.
- **Fleet (`ANALYTICS.DIMENSIONS.DEVICES`):**
  - 29 SlipLifts deployed at customers. All 29 show `IN_ROTATION = false`; that flag likely isn't maintained for lifts, so don't use it for lifts.
  - 97 carriers (trays) deployed at customers. The 9 at SpaceX and the 1 at Wayfair are marked not operational.
- **CSAT (`ANALYTICS.CSAT.COMBINED_CSAT_RESPONSES`):** 12 responses in six months, none since Sep 24, no customer names. Too thin for a metric. The "would recommend" measure needs a new manual-entry table.
- **Purchasing:**
  - `RAW.SUPABASE_PURCHASING.AVL` has lead times on about 63% of parts (2,149 of 3,394), median 14 days.
  - `ITEM_PLANNING_PARAMETERS` has reorder points on 2 of 797 items.
  - Also available: `BUY_SUGGESTIONS`, `PO_LINE_DISTRIBUTIONS`, `ANALYTICS.BOM.PARTS_SHORTAGE_VW`.
- **CRM unit tables:** `ANALYTICS.SUPERSET.CRM_DEVICE_UNITS` returned nothing for SlipLift. Check the `DEVICE_TYPE` values before relying on it.
- **Demand planner:** no demand-planner data was found in Snowflake, only a permissions table. Do not assume one exists.
- **Do not use** Odoo or Power BI data, or `ANALYTICS.SUPERSET.CHURN` and `ANALYTICS.SUPERSET.DEPLOYMENTS`, which are broken.
- **Carrier-modification gates** may be trackable in RTM (releases, gate reviews). Check whether a project exists; if not, use a manual milestone table.
- Many metrics have **no system source yet**, among them close days, delivered-and-paid revenue, "would recommend", robots-ready-early and headcount. Build manual-entry tables for these, with an owner and an "as of" date on every entry.

---

## 4. Phases

### Phase 1: Metric dictionary (do first)

For every headline and supporting metric, produce one entry:

- name, owner, plain-English definition, formula
- source (table and columns, or "manual entry")
- refresh cadence
- target (or "not set")
- red, yellow and green thresholds
- current status: **live** (computable now), **partial** (source exists, coverage is poor) or **manual** (no source)
- the query, where applicable

Store it as a versioned file (`metrics.yaml` or similar) that both the scoreboard and the focus engine read.

If the Slip-OS metrics catalog supports it, propose drafts for the live metrics, but do not confirm them. Confirming a catalog entry needs Jeff's approval.

### Phase 2: Data layer

- One query or loader per live or partial metric.
- One manual-entry table per manual metric.
- A daily snapshot that stores each metric's value, target, status, as-of time and source freshness. Without history there's no trend.
- **Data-quality panel:**
  - freshness per source
  - CRM field coverage on expansion and late-stage deals
  - lead-time and reorder-point coverage
  - any metric with no data

  The CEO's point is that AI answers are only as good as the data, so this panel is first-class, not a footnote.

**Scheduling constraint:** a SlipOS Custom App has no server, cron or background jobs; it only runs while someone has it open. The nightly snapshot and the analysis therefore need a scheduled job outside the app, such as a scheduled Claude task or a GitHub Action. Propose the option you recommend in the morning report, build it if it's within the read-only rules, and otherwise leave it ready to switch on.

### Phase 3: Scoreboard UI

- Recommended home: a SlipOS Custom App (same login as SlipOS, with tables for manual entry). The fallback is a static site on Jeff's GitHub and Vercel setup.
- Top row: one tile per team with the headline metric, value against target, a red/yellow/green status, a trend arrow and an "as of" date. Show "target not set" or "no data" honestly.
- A strip for the company goal: CARR signed against $37.4M, and expansion share against 70%.
- An off-plan list: only items off target, with owner, impact and fix.
- Drill-down per team for supporting signals.
- The data-quality panel.
- Readable on a phone. Jeff often reviews from his phone.

### Phase 4: Focus engine

Run daily after the snapshot. Output a short note, under one phone screen, with three sections:

- **Today:** the one or two things that need Jeff personally today.
- **This week:** up to three.
- **This month:** up to three.

Each recommendation must include:
- **Why:** the metric, its value and trend, and the source.
- **Owner:** whose call it is. Jeff only acts personally when it crosses teams, needs a decision only he can make, or is the constraint.
- **The next physical action:** a message, a decision, or a 30-minute block.
- **What would change the recommendation.**

Prioritization logic:
1. Anything that threatens a contracted deployment date, or customer trust at an expansion account.
2. Anything that blocks Sales, the constraint, including missing CRM data that blinds the build and buy schedule.
3. Red headline metrics, then yellow ones trending worse.
4. Cross-team dependencies only Jeff can unblock: expansion timing from Sales, the carrier modification with engineering (Dennis), the Solutions Engineering to Service Delivery handoff, deal terms, and inventory accuracy.
5. Headcount pressure against the start-of-year baseline.

Use Theory of Constraints thinking: don't recommend improving something that isn't limiting the goal. Separate fact from judgment and label each. Write plainly, with no jargon or filler.

Integrate with what already exists rather than building a parallel brief. Jeff already has a daily ops brief skill (5 AM weekday scheduled task) with a "Constraint of the Day" and a Jots page in Confluence ("Jots (Claude)") that uses P1 Drum / P2 Buffer / P3 Release tiers. Write the focus output in a form that brief can read, such as a dated markdown or JSON file or a table, and document how to wire it in. Do not edit the brief or the Jots page tonight.

### Phase 5: Verify

- Test every query. Spot-check at least three numbers against a second query or a known value from section 3.
- Open the UI and check that every tile renders, including the "no data" and "target not set" states.
- Run the focus engine once on today's snapshot and include its output in the morning report.

---

## 5. Morning report (required)

Write `MORNING_REPORT.md`. Jeff reads it on his phone, so keep it to two screens.

1. **What's built and where:** links to the app draft, branch or files.
2. **Today's scoreboard:** a small table of the headline metrics.
3. **Today's focus note:** the output of the first run.
4. **Data gaps found,** ranked by how much each blinds a headline metric.
5. **Decisions for Jeff:** hosting, scheduling, catalog drafts, and anything you stopped on.
6. **Questions:** only the ones you couldn't answer from the data.
7. **What to do next:** at most three steps.
