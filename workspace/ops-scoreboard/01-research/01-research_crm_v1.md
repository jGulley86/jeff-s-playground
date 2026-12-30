# CRM re-verification, v1: BLOCKED, nothing verified

- as_of: 2026-12-30 (UTC date; exact time not available to this agent)
- Outcome: no CRM figure was re-verified. No CRM query was run.

## Blocker

- **FACT:** The research agent's callable tools in this session were Read, Grep, Glob, WebSearch, WebFetch and Write. None of `crm_whoami`, `crm_get_queryable_fields`, `crm_query_records`, `crm_search`, `crm_get_record` or `crm_get_opportunity_context` was among them, under those names or any other.
- **FACT:** No Slip Lens (Snowflake) query tool was callable either, although the session carries instructions for a Slip Lens server.
- **UNCERTAIN:** The cause. It could be the agent's tool allowlist or the connector itself. The session's list of failed MCP connections does not name a CRM server.
- Per the handoff, work stopped here. Web search was not used.

## Sources read

- [source_prompt.md](../00-brief/source_prompt.md), section 3 (lines 55-64). The file was read in full; only section 3 is used here.

## 1. Claims

**FACT:** section 3 of the source prompt states the prior values below. **UNCERTAIN:** whether any of them is true today.

| Claim | Prior value (Dec 21-28) | Value found today | Match? | Tool call + filter | Label |
|---|---|---|---|---|---|
| Open opportunities | 169 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Annual value, open | ~$55.8M | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Open with units by product | 37 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Open with target ship date | 3 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Open with forecast category | 2 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Open with payment terms | 1 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Open missing close date | 19 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Expansion deals, open | 65 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Expansion annual value | $22.1M | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Expansion with units | 9 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Expansion with ship dates | 2 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |
| Expansion with forecast category | 0 | could not verify: no CRM tool callable | not tested | none | UNCERTAIN |

## 2. Definitions

- "Open": not determined. **UNCERTAIN:** the field and values.
- "Expansion": not determined. **UNCERTAIN:** the field and values.
- "Annual value": not determined. **UNCERTAIN:** the field.

## 3. Late-stage deals

- **UNCERTAIN:** the stage values that exist. They could not be listed.
- No late-stage definition was chosen, to avoid guessing stage names.
- Coverage of units, target ship date, forecast category, payment terms and close date: could not verify (no CRM tool callable).

## 4. CARR signed (closed-won)

| Close year | Split | Count | Annual value | Label |
|---|---|---|---|---|
| 2027 | new logo | could not verify | could not verify | UNCERTAIN |
| 2027 | expansion | could not verify | could not verify | UNCERTAIN |
| 2026 | new logo | could not verify | could not verify | UNCERTAIN |
| 2026 | expansion | could not verify | could not verify | UNCERTAIN |

The field used: not determined. The handoff's expectation that 2027 is zero or near zero was not checked and must not be shown as a measured zero.

## 5. Field names

- **UNCERTAIN:** which fields Ops could use, and whether any claimed field does not exist. `crm_get_queryable_fields` was not callable.
- **FACT:** the source prompt (line 64) names tables `RAW.SUPABASE_CRM.OPPORTUNITIES` and `RAW.SUPABASE_CRM.OPPORTUNITY_LINES`, with columns `UNITS`, `PRODUCT_ID`, `TARGET_SHIP_ON`, `FACILITY_ID`.
- **UNCERTAIN:** that these tables and columns exist as described. They were not inspected, and they are Snowflake names that may differ from CRM connector field names.

## How to unblock

1. Re-run this handoff in an agent or session where the six `crm_*` tools are callable.
2. Alternative, if the orchestrator approves a change of source: query the two Snowflake tables above through Slip Lens. **ASSUMPTION:** they mirror the CRM and may lag it, so freshness would need checking before comparing with prior values.

## Machine-readable

`null` means not verified. It does not mean zero.

```json
{
  "as_of": "2026-12-30",
  "status": "blocked_no_crm_tool",
  "open_opp_count": null,
  "open_annual_value_usd": null,
  "open_with_units_count": null,
  "open_with_target_ship_date_count": null,
  "open_with_forecast_category_count": null,
  "open_with_payment_terms_count": null,
  "open_missing_close_date_count": null,
  "expansion_open_count": null,
  "expansion_open_annual_value_usd": null,
  "expansion_with_units_count": null,
  "expansion_with_target_ship_date_count": null,
  "expansion_with_forecast_category_count": null,
  "late_stage_count": null,
  "late_stage_with_units_count": null,
  "late_stage_with_target_ship_date_count": null,
  "late_stage_with_forecast_category_count": null,
  "late_stage_with_payment_terms_count": null,
  "late_stage_with_close_date_count": null,
  "won_2027_new_logo_count": null,
  "won_2027_new_logo_annual_value_usd": null,
  "won_2027_expansion_count": null,
  "won_2027_expansion_annual_value_usd": null,
  "won_2026_new_logo_count": null,
  "won_2026_new_logo_annual_value_usd": null,
  "won_2026_expansion_count": null,
  "won_2026_expansion_annual_value_usd": null
}
```
