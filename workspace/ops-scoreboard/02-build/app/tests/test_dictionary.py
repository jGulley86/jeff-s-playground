import csv
import os
import re
import unittest

from helpers import APP, snapshot

D = snapshot.load_dictionary(APP)
METRICS = {m["id"]: m for m in D["metrics"]}

# Every metric named in source prompt section 1, mapped to its dictionary id(s).
SECTION_1 = {
    "Ops: deployments on or before contracted date": ["ops_on_time_deployments"],
    "Ops: delivered-and-paid revenue": ["ops_delivered_paid_revenue"],
    "Service Delivery: would recommend": ["sd_would_recommend_share"],
    "Service Delivery: fleet availability floor": ["sd_fleet_availability"],
    "Production: robots ready before ship date": ["prod_robots_ready_early"],
    "Quality: zero expansion lost to product quality": ["qual_expansion_lost_to_quality"],
    "Quality: carrier modification gates": ["qual_carrier_mod_gates_off_schedule"],
    "Supply Chain: zero deployments late for parts": ["sc_deployments_late_parts"],
    "Supply Chain: inventory days on hand": ["sc_inventory_days_on_hand"],
    "Finance: month-end close": ["fin_close_days"],
    "Finance: commitments cash-checked": ["fin_commitment_cash_check"],
    "Supporting: CARR signed vs plan, split, expansion share": [
        "co_carr_total", "co_carr_new_2027", "co_carr_new_logo_2027", "co_carr_expansion_2027", "co_expansion_share"],
    "Supporting: expansion-deal data completeness": ["dq_crm_expansion_completeness"],
    "Supporting: every 'no' from a site": ["sd_site_no_open"],
    "Supporting: expedite spend by reason": ["sc_expedite_spend"],
    "Supporting: lead-time, reorder-point coverage, inventory accuracy": [
        "sc_lead_time_coverage", "sc_reorder_point_coverage", "sc_inventory_accuracy"],
    "Supporting: headcount vs baseline, field technicians separate": [
        "hc_headcount_over_baseline", "hc_field_technicians"],
    "Supporting: off-plan items": ["ops_off_plan_items_open"],
}

# Targets the source prompt states outright. Nothing else may be a set target.
STATED_TARGETS = {
    "ops_on_time_deployments": 100,
    "sd_fleet_availability": 98.5,
    "prod_robots_ready_early": 100,
    "qual_expansion_lost_to_quality": 0,
    "qual_carrier_mod_gates_off_schedule": 0,
    "sc_deployments_late_parts": 0,
    "fin_commitment_cash_check": 100,
    "co_carr_total": 37400000,
    "co_expansion_share": 70,
    "hc_headcount_over_baseline": 0,
}


class SchemaTests(unittest.TestCase):
    def test_dictionary_validates(self):
        self.assertEqual(snapshot.validate_dictionary(D, APP), [])

    def test_version_present(self):
        self.assertRegex(str(D["version"]), r"^\d+\.\d+\.\d+$")

    def test_every_required_field_on_every_entry(self):
        for m in D["metrics"]:
            for field in snapshot.REQUIRED_METRIC_FIELDS:
                self.assertIn(field, m, "%s lacks %s" % (m.get("id"), field))

    def test_validator_catches_a_missing_field(self):
        import copy
        broken = copy.deepcopy(D)
        del broken["metrics"][0]["formula"]
        self.assertTrue(any("missing field 'formula'" in e for e in snapshot.validate_dictionary(broken, APP)))

    def test_every_section_1_metric_has_an_entry(self):
        for label, ids in SECTION_1.items():
            for mid in ids:
                self.assertIn(mid, METRICS, label)

    def test_six_team_tiles_with_the_right_components(self):
        teams = {t["id"]: t for t in D["teams"]}
        for tid in ("ops", "service_delivery", "production", "quality", "supply_chain", "finance"):
            self.assertIn(tid, teams)
            for mid in teams[tid]["headline"]:
                self.assertEqual(METRICS[mid]["tier"], "headline")
                self.assertEqual(METRICS[mid]["team"], tid)
        self.assertEqual([len(teams[t]["headline"]) for t in
                          ("ops", "service_delivery", "production", "quality", "supply_chain", "finance")],
                         [2, 2, 1, 2, 2, 2])
        self.assertEqual({m["id"] for m in D["metrics"] if m["tier"] == "headline"},
                         {i for t in D["teams"] if t["id"] != "company" for i in t["headline"]})


class TargetTests(unittest.TestCase):
    def test_only_stated_targets_are_set(self):
        actual = {m["id"]: m["target"] for m in D["metrics"] if m["target_status"] == "set"}
        self.assertEqual(actual, STATED_TARGETS,
                         "A target changed. If Jeff set or changed it, update STATED_TARGETS here and bump "
                         "version in metrics.yaml; otherwise a target was invented.")

    def test_unset_targets_are_null(self):
        for m in D["metrics"]:
            if m["target_status"] == "not_set":
                self.assertIsNone(m["target"], m["id"])
                self.assertIsNone(m["thresholds"], m["id"])

    def test_bracketed_values_are_notes_only(self):
        self.assertIsNone(METRICS["fin_close_days"]["target"])
        self.assertIsNone(METRICS["sc_inventory_days_on_hand"]["target"])
        self.assertIsNone(METRICS["ops_delivered_paid_revenue"]["target"])
        self.assertIsNone(METRICS["prod_robots_ready_early"]["parameters"]["ready_lead_days"]["value"])
        self.assertIsNone(METRICS["fin_commitment_cash_check"]["parameters"]["commitment_threshold_usd"]["value"])
        self.assertIsNone(METRICS["sc_deployments_late_parts"]["owner"])

    def test_expedite_baseline_is_an_estimate_not_a_target(self):
        m = METRICS["sc_expedite_spend"]
        self.assertEqual((m["baseline"]["value"], m["baseline"]["label"]), (360000, "estimate"))
        self.assertIsNone(m["target"])

    def test_no_threshold_is_presented_as_agreed(self):
        for m in D["metrics"]:
            self.assertIn(m["threshold_status"], ("proposed", "derived_from_stated_target", "not_set"), m["id"])
            if m["threshold_status"] == "derived_from_stated_target":
                self.assertEqual(m["thresholds"]["green"], m["target"], m["id"])
                self.assertIsNone(m["thresholds"]["yellow"], m["id"])


class HonestyTests(unittest.TestCase):
    def test_live_needs_a_tested_verified_query_and_nothing_is_catalog_confirmed(self):
        for m in D["metrics"]:
            self.assertFalse(m.get("catalog_confirmed", False), m["id"])
            if m["status"] == "live":
                self.assertTrue(m["tested"] and m.get("query_verified"), m["id"])
            if m["catalog_draft"]:
                self.assertEqual(m["status"], "live", m["id"])

    def test_fleet_availability_is_left_to_the_catalog(self):
        m = METRICS["sd_fleet_availability"]
        self.assertTrue(m["catalog_governed"])
        self.assertIsNone(m["query"])
        self.assertFalse(os.path.exists(os.path.join(APP, "queries", "sd_fleet_availability.sql")))

    def test_banned_sources_are_not_used_as_sources(self):
        banned = ("ODOO", "POWER BI", "POWERBI", "SUPERSET.CHURN", "SUPERSET.DEPLOYMENTS", "IN_ROTATION")
        for m in D["metrics"]:
            text = " ".join([m["source"]["label"]] + list(m["source"].get("tables") or [])
                            + list(m["source"].get("columns") or [])).upper()
            for b in banned:
                self.assertNotIn(b, text, m["id"])


class ManualTableTests(unittest.TestCase):
    def test_csv_headers_match_dictionary(self):
        for name, spec in D["manual_tables"].items():
            path = os.path.join(APP, spec["file"])
            self.assertTrue(os.path.isfile(path), path)
            with open(path, encoding="utf-8", newline="") as fh:
                rows = list(csv.reader(fh))
            self.assertEqual(rows[0], [c["name"] for c in spec["columns"]], name)
            self.assertEqual(rows[0][-2:], ["owner", "as_of"], name)

    def test_every_manual_metric_has_a_table_and_every_table_is_used(self):
        used = set()
        for m in D["metrics"]:
            if m["status"] == "manual":
                self.assertEqual(m["compute"]["kind"], "manual", m["id"])
                self.assertIn(m["compute"]["table"], D["manual_tables"], m["id"])
            if m["compute"].get("table"):
                used.add(m["compute"]["table"])
            if m.get("grade"):
                used.add(m["grade"]["table"])
        self.assertEqual(used, set(D["manual_tables"]))

    def test_readme_documents_every_column(self):
        with open(os.path.join(APP, "manual", "README.md"), encoding="utf-8") as fh:
            text = fh.read()
        for name, spec in D["manual_tables"].items():
            section = text.split("## `%s.csv`" % name)
            self.assertEqual(len(section), 2, name)
            body = section[1].split("\n## ")[0]
            for c in spec["columns"]:
                self.assertRegex(body, r"\| `%s` \| %s" % (re.escape(c["name"]), c["type"]), "%s.%s" % (name, c["name"]))


if __name__ == "__main__":
    unittest.main()
