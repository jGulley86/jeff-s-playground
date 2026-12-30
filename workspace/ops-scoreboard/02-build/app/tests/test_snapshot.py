import json
import os
import shutil
import subprocess
import sys
import unittest

from helpers import APP, by_id, make_root, read_json, run, snapshot

ALL_MANUAL = ("deployments", "month_end_close", "robots_ready_early", "headcount",
              "site_no_log", "off_plan_items", "carr_plan", "expedite_spend")


class TempRootCase(unittest.TestCase):
    def root(self, **kw):
        root = make_root(**kw)
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        return root


class EmptyDataTests(TempRootCase):
    def test_missing_raw_and_empty_manual_give_no_data(self):
        snap = run(self.root(), "2026-12-30")
        self.assertTrue(snap["metrics"])
        for m in snap["metrics"]:
            self.assertIsNone(m["value"], m["id"])
            self.assertIn(m["status"], ("no_data", "target_not_set"), m["id"])
            self.assertIn(m["gap_code"], ("table_empty", "raw_missing"), m["id"])
            self.assertIn(m["display"], ("no data", "target not set"), m["id"])
            self.assertTrue(m["source"], m["id"])
            self.assertTrue(m["gap_reason"], m["id"])
            self.assertIsNone(m["last_known"], m["id"])
            self.assertEqual(m["trend"], "none", m["id"])
        gap_ids = {g["metric_id"] for g in snap["gaps"]}
        self.assertEqual(gap_ids, {m["id"] for m in snap["metrics"]})
        self.assertEqual(snap["off_plan"], [])
        self.assertEqual(len(snap["data_quality"]["no_data_metrics"]), len(snap["metrics"]))

    def test_missing_raw_names_the_expected_file_and_source(self):
        m = by_id(run(self.root(), "2026-12-30"))["sc_lead_time_coverage"]
        self.assertEqual(m["status"], "no_data")
        self.assertIn("data/raw/2026-12-30/sc_lead_time_coverage.json", m["gap_reason"])
        self.assertEqual(m["source"], "RAW.SUPABASE_PURCHASING.AVL")

    def test_idempotent_for_same_date(self):
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-15",))
        run(root, "2027-03-15")
        path = os.path.join(root, "data", "snapshots", "2027-03-15.json")
        with open(path, "rb") as fh:
            first = fh.read()
        run(root, "2027-03-15")
        with open(path, "rb") as fh:
            self.assertEqual(first, fh.read())
        with open(os.path.join(root, "data", "latest.json"), "rb") as fh:
            self.assertEqual(first, fh.read())

    def test_latest_is_newest_date_even_when_an_old_date_is_rerun(self):
        root = self.root()
        run(root, "2027-01-02")
        run(root, "2027-01-01")
        self.assertEqual(read_json(os.path.join(root, "data", "latest.json"))["snapshot_date"], "2027-01-02")

    def test_cli_runs(self):
        root = self.root()
        out = subprocess.run([sys.executable, os.path.join(APP, "snapshot.py"), "--date", "2026-12-30", "--root", root],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(os.path.isfile(os.path.join(root, "data", "snapshots", "2026-12-30.json")))
        bad = subprocess.run([sys.executable, os.path.join(APP, "snapshot.py"), "--date", "30/12/2026", "--root", root],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)


class TargetNotSetTests(TempRootCase):
    def test_value_without_target_is_target_not_set_and_no_target_is_fabricated(self):
        m = by_id(run(self.root(manual=("month_end_close",)), "2027-03-15"))["fin_close_days"]
        self.assertEqual(m["value"], 8)
        self.assertEqual(m["display"], "8 days")
        self.assertEqual(m["status"], "target_not_set")
        self.assertIsNone(m["target"])
        self.assertEqual(m["target_display"], "target not set")
        self.assertIsNone(m["thresholds"])
        self.assertEqual(m["proposed_note"], "[10] business days")  # kept as text only

    def test_no_bracketed_value_is_ever_emitted_as_a_target(self):
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-15",))
        snap = run(root, "2027-03-15")
        dictionary = snapshot.load_dictionary(root)
        not_set = {m["id"] for m in dictionary["metrics"] if m["target_status"] == "not_set"}
        self.assertTrue(not_set)
        for m in snap["metrics"]:
            if m["id"] in not_set:
                self.assertIsNone(m["target"], m["id"])
                self.assertEqual(m["target_display"], "target not set", m["id"])
                self.assertNotIn(m["status"], ("green", "yellow", "red"), m["id"])

    def test_unset_parameter_blocks_the_value(self):
        m = by_id(run(self.root(manual=("robots_ready_early",)), "2027-03-15"))["prod_robots_ready_early"]
        self.assertIsNone(m["value"])
        self.assertEqual(m["status"], "target_not_set")
        self.assertEqual(m["display"], "target not set")
        # v2 (F8): the reason is in plain words; the parameter's own name is in gap_parameter
        self.assertIn("cannot be computed: the ready window", m["gap_reason"])
        self.assertIn("is not set (source prompt shows [2 weeks], which is not a decision)", m["gap_reason"])
        self.assertNotIn("ready_lead_days", m["gap_reason"])
        self.assertEqual(m["gap_parameter"], "ready_lead_days")
        self.assertIsNone(m["parameters"]["ready_lead_days"]["value"])

    def test_baseline_is_not_a_target(self):
        m = by_id(run(self.root(manual=("expedite_spend",)), "2027-03-15"))["sc_expedite_spend"]
        self.assertEqual(m["value"], 175)
        self.assertEqual(m["breakdown"], {"late demand": 150, "supplier miss": 25})
        self.assertEqual(m["status"], "target_not_set")
        self.assertIsNone(m["target"])
        self.assertEqual(m["baseline"]["label"], "estimate")
        # critic O-7: the source says "about $360K"; the snapshot carries that wording and its basis
        self.assertEqual(m["baseline"]["display"], "about $360K")
        self.assertIn("section 1", m["baseline"]["basis"])


class TargetParameterTests(TempRootCase):
    """Verifier: a target that needs an unset parameter must say so in every state (F1)."""

    def test_empty_board_names_the_unset_parameter_on_both_tiles(self):
        m = by_id(run(self.root(), "2026-12-30"))
        robots, cash = m["prod_robots_ready_early"], m["fin_commitment_cash_check"]
        for entry, name, note in ((robots, "ready_lead_days", "[2 weeks]"), (cash, "commitment_threshold_usd", "over $[X]")):
            self.assertEqual((entry["status"], entry["display"]), ("no_data", "no data"))
            self.assertEqual([p["name"] for p in entry["target_parameters_not_set"]], [name])
            self.assertIn(note, entry["target_not_set_reason"])
            self.assertIn("which is not a decision", entry["target_not_set_reason"])
            self.assertNotIn(name, entry["target_not_set_reason"])      # plain words, not the internal name
        self.assertIn("the ready window", robots["target_not_set_reason"])
        self.assertIn("the dollar threshold", cash["target_not_set_reason"])

    def test_only_the_two_parameter_metrics_are_flagged_and_set_parameters_clear_it(self):
        snap = run(self.root(), "2026-12-30")
        flagged = sorted(m["id"] for m in snap["metrics"] if m["target_parameters_not_set"])
        self.assertEqual(flagged, ["fin_commitment_cash_check", "prod_robots_ready_early"])
        for m in snap["metrics"]:
            self.assertEqual(bool(m["target_parameters_not_set"]), m["target_not_set_reason"] is not None, m["id"])
        labels = {t["metric_id"]: t["label"] for t in snap["targets_not_set"] if t["what"] != "target"}
        self.assertEqual(sorted(labels), ["fin_commitment_cash_check", "prod_robots_ready_early"])
        self.assertTrue(all(" " in label for label in labels.values()))
        root = self.root()
        path = os.path.join(root, "metrics.yaml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(text.count('value: null\n        status: not_set\n        proposed_note: "[2 weeks]"'), 1)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace('value: null\n        status: not_set\n        proposed_note: "[2 weeks]"',
                                  'value: 14\n        status: set\n        proposed_note: "SYNTHETIC test value"'))
        robots = by_id(run(root, "2026-12-30"))["prod_robots_ready_early"]
        self.assertEqual((robots["target_parameters_not_set"], robots["target_not_set_reason"]), ([], None))

    def test_carr_says_when_its_grading_basis_is_missing_even_with_no_value(self):
        m = by_id(run(self.root(), "2026-12-30"))["co_carr_total"]
        self.assertIsNone(m["value"])
        self.assertIn("no plan row for 2026-12 in manual/carr_plan.csv", m["grading_basis_missing"])
        m = by_id(run(self.root(manual=("carr_plan",)), "2027-03-15"))["co_carr_total"]
        self.assertIsNone(m["grading_basis_missing"])


class ThresholdTests(unittest.TestCase):
    def test_higher_better(self):
        th = {"green": 100, "yellow": 95}
        self.assertEqual(snapshot.evaluate_thresholds(100, "higher_better", th), "green")
        self.assertEqual(snapshot.evaluate_thresholds(95, "higher_better", th), "yellow")
        self.assertEqual(snapshot.evaluate_thresholds(94.9, "higher_better", th), "red")

    def test_lower_better(self):
        th = {"green": 10, "yellow": 12}
        self.assertEqual(snapshot.evaluate_thresholds(10, "lower_better", th), "green")
        self.assertEqual(snapshot.evaluate_thresholds(12, "lower_better", th), "yellow")
        self.assertEqual(snapshot.evaluate_thresholds(12.1, "lower_better", th), "red")

    def test_no_yellow_band(self):
        self.assertEqual(snapshot.evaluate_thresholds(98.5, "higher_better", {"green": 98.5, "yellow": None}), "green")
        self.assertEqual(snapshot.evaluate_thresholds(98.4, "higher_better", {"green": 98.5, "yellow": None}), "red")
        self.assertEqual(snapshot.evaluate_thresholds(0, "lower_better", {"green": 0, "yellow": None}), "green")
        self.assertEqual(snapshot.evaluate_thresholds(1, "lower_better", {"green": 0, "yellow": None}), "red")


class RawDataTests(TempRootCase):
    def setUp(self):
        self.snap = run(self.root(manual=("carr_plan",), raw_dates=("2027-03-15",)), "2027-03-15")
        self.m = by_id(self.snap)

    def test_ratio_metric_with_target(self):
        m = self.m["co_expansion_share"]
        self.assertEqual(m["value"], 65)
        self.assertEqual(m["status"], "yellow")
        self.assertEqual(m["target"], 70)
        self.assertEqual(m["threshold_status"], "proposed")
        self.assertIn("650", m["derivation"])
        self.assertEqual(m["source"], "SYNTHETIC TEST FIXTURE (not a real source)")
        self.assertEqual(m["as_of"], "2027-03-15")
        self.assertTrue(any("tested: false" in w for w in m["warnings"]))

    def test_floor_metric_below_floor_is_red(self):
        m = self.m["sd_fleet_availability"]
        self.assertEqual((m["value"], m["status"], m["target_display"]), (97, "red", "98.5% floor"))

    def test_catalog_governed_file_without_catalog_reference_is_rejected(self):
        root = self.root(raw_dates=("2027-03-15",))
        path = os.path.join(root, "data", "raw", "2027-03-15", "sd_fleet_availability.json")
        with open(path, encoding="utf-8") as fh:
            text = fh.read().replace(', "catalog_metric": "SYNTHETIC-catalog-metric"', "")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        m = by_id(run(root, "2027-03-15"))["sd_fleet_availability"]
        self.assertIsNone(m["value"])
        self.assertEqual(m["status"], "no_data")
        self.assertIn("catalog_metric", m["gap_reason"])

    def test_null_query_result_is_no_data_not_zero(self):
        m = self.m["co_carr_new_2027"]
        self.assertIsNone(m["value"])
        self.assertEqual(m["status"], "no_data")

    def test_malformed_raw_file_is_no_data(self):
        m = self.m["co_carr_new_logo_2027"]
        self.assertIsNone(m["value"])
        self.assertIn("raw file rejected", m["gap_reason"])

    def test_plan_to_date_grading(self):
        m = self.m["co_carr_total"]
        self.assertEqual(m["value"], 950)
        self.assertEqual(m["target"], 37400000)
        self.assertEqual(m["pct_of_plan"], 95)
        self.assertEqual(m["status"], "yellow")

    def test_no_plan_row_means_not_graded(self):
        snap = run(self.root(raw_dates=("2027-03-15",)), "2027-03-15")
        m = by_id(snap)["co_carr_total"]
        self.assertEqual(m["value"], 950)
        self.assertEqual(m["status"], "not_graded")
        self.assertEqual(m["display"], "$950")
        self.assertEqual(m["target_display"], "$37,400,000 by 2027-12-31")
        self.assertIn("plan-to-date not supplied", m["status_reason"])
        self.assertNotIn("co_carr_total", [o.get("metric_id") for o in snap["off_plan"]])

    def test_not_graded_is_counted_and_is_not_target_not_set(self):
        snap = run(self.root(raw_dates=("2027-03-15",)), "2027-03-15")
        self.assertEqual(snap["status_counts"]["not_graded"], 1)
        self.assertEqual(set(snap["status_counts"]), set(snapshot.STATUSES))
        for m in snap["metrics"]:
            if m["status"] == "target_not_set":
                # target_not_set means only that: the target, or a parameter it needs, is not set
                self.assertTrue(m["target_status"] == "not_set" or m.get("gap_code") == "parameter_not_set", m["id"])
        company = [t for t in snap["teams"] if t["id"] == "company"][0]
        self.assertEqual(company["worst_status"], "yellow")

    def test_gap_code_says_why_there_is_no_value(self):
        m = by_id(run(self.root(raw_dates=("2027-03-15",)), "2027-03-15"))
        self.assertEqual(m["co_carr_new_2027"]["gap_code"], "raw_unusable")
        self.assertEqual(m["co_carr_new_logo_2027"]["gap_code"], "raw_rejected")
        self.assertEqual(m["co_carr_expansion_2027"]["gap_code"], "raw_missing")
        self.assertEqual(m["dq_crm_late_stage_completeness"]["gap_code"], "stale")
        self.assertEqual(m["ops_on_time_deployments"]["gap_code"], "table_empty")
        self.assertIsNone(m["co_carr_total"]["gap_code"])
        for e in m.values():
            self.assertIn(e["gap_code"], snapshot.GAP_CODES + (None,))
            self.assertEqual(e["gap_code"] is None, e["value"] is not None)

    def test_stale_source_is_flagged_and_value_withheld(self):
        m = self.m["dq_crm_late_stage_completeness"]
        self.assertTrue(m["stale"])
        self.assertIsNone(m["value"])
        self.assertEqual(m["display"], "no data")
        self.assertEqual(m["status"], "no_data")
        self.assertIn("stale", m["gap_reason"])
        self.assertIn("source_freshness is 2027-02-01", m["gap_reason"])
        self.assertEqual(m["last_known"]["value"], 10)
        self.assertEqual(m["last_known"]["as_of"], "2027-02-01")
        gap = [g for g in self.snap["gaps"] if g["metric_id"] == m["id"] and g["kind"] == "stale"]
        self.assertEqual(len(gap), 1)
        # reference tables have no source_stale_after_days: old last-edit date alone is not stale
        ref = self.m["sc_reorder_point_coverage"]
        self.assertEqual((ref["value"], ref["stale"], ref["source_freshness"]), (10, False, "2027-02-01"))

    def test_old_query_run_is_stale(self):
        root = self.root(raw_dates=("2027-03-15",))
        path = os.path.join(root, "data", "raw", "2027-03-15", "sc_lead_time_coverage.json")
        with open(path, encoding="utf-8") as fh:
            text = fh.read().replace('"ran_at": "2027-03-15T06:00:00Z"', '"ran_at": "2027-03-01T06:00:00Z"')
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        m = by_id(run(root, "2027-03-15"))["sc_lead_time_coverage"]
        self.assertTrue(m["stale"])
        self.assertIsNone(m["value"])
        self.assertIn("as_of is 2027-03-01", m["gap_reason"])

    def _with_raw(self, metric_id, old, new, date="2027-03-15"):
        root = self.root(manual=("carr_plan",), raw_dates=("2027-03-15",))
        path = os.path.join(root, "data", "raw", "2027-03-15", metric_id + ".json")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(text.count(old), 1, old)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace(old, new))
        return by_id(run(root, date))[metric_id]

    def test_out_of_range_results_are_rejected_not_shown(self):
        # critic O-2
        over = self._with_raw("sd_fleet_availability", '"availability_pct": 97', '"availability_pct": 970')
        self.assertEqual((over["value"], over["status"], over["gap_code"]), (None, "no_data", "raw_unusable"))
        self.assertIn("outside 0 to 100", over["gap_reason"])
        share = self._with_raw("co_expansion_share", '"expansion_carr_usd": 650', '"expansion_carr_usd": 1650')
        self.assertEqual((share["value"], share["gap_code"]), (None, "raw_unusable"))
        self.assertIn("greater than", share["gap_reason"])
        neg = self._with_raw("co_carr_total", '"carr_signed_usd": 950', '"carr_signed_usd": -950')
        self.assertEqual((neg["value"], neg["status"], neg["gap_code"]), (None, "no_data", "raw_unusable"))
        self.assertIn("negative", neg["gap_reason"])
        neg = self._with_raw("co_expansion_share", '"new_carr_usd": 1000', '"new_carr_usd": -1000')
        self.assertIsNone(neg["value"])
        cov = self._with_raw("dq_crm_expansion_completeness", '"with_units": 4', '"with_units": 14')
        self.assertEqual(cov["value"], 10)
        units = [c for c in cov["coverage"] if c["field"] == "units_by_product"][0]
        self.assertIsNone(units["pct"])
        self.assertIn("outside 0 to 10", units["gap_reason"])

    def test_boundary_values_are_still_accepted(self):
        full = self._with_raw("co_expansion_share", '"expansion_carr_usd": 650', '"expansion_carr_usd": 1000')
        self.assertEqual((full["value"], full["status"]), (100, "green"))
        zero = self._with_raw("co_carr_total", '"carr_signed_usd": 950', '"carr_signed_usd": 0')
        self.assertEqual((zero["value"], zero["status"]), (0, "red"))
        top = self._with_raw("sd_fleet_availability", '"availability_pct": 97', '"availability_pct": 100')
        self.assertEqual((top["value"], top["status"]), (100, "green"))

    def test_future_dated_query_result_is_rejected(self):
        m = self._with_raw("sc_lead_time_coverage", '"ran_at": "2027-03-15T06:00:00Z"', '"ran_at": "2027-03-16T06:00:00Z"')
        self.assertEqual((m["value"], m["status"], m["gap_code"], m["as_of"]), (None, "no_data", "raw_unusable", None))
        self.assertIn("ran_at is 2027-03-16, after the snapshot date 2027-03-15", m["gap_reason"])
        self.assertFalse(m["stale"])

    def test_manual_percent_outside_range_is_rejected(self):
        root = self.root()
        with open(os.path.join(root, "manual", "inventory_health.csv"), "a", encoding="utf-8") as fh:
            fh.write("inventory_accuracy_pct,140,SYN count,,SYN Owner,2027-03-12\n")
        m = by_id(run(root, "2027-03-15"))["sc_inventory_accuracy"]
        self.assertEqual((m["value"], m["status"], m["gap_code"]), (None, "no_data", "not_computable"))
        self.assertIn("outside 0 to 100", m["gap_reason"])

    def test_untested_query_values_are_flagged_and_others_are_not(self):
        for mid in ("co_carr_total", "co_expansion_share", "sc_lead_time_coverage", "dq_crm_expansion_completeness"):
            self.assertIs(self.m[mid]["query_untested"], True, mid)
        self.assertIs(self.m["sd_fleet_availability"]["query_untested"], False)       # catalog, not our SQL
        self.assertIs(self.m["co_carr_new_2027"]["query_untested"], False)            # no value to flag
        self.assertIs(self.m["dq_crm_late_stage_completeness"]["query_untested"], False)
        self.assertIs(self.m["dq_crm_late_stage_completeness"]["last_known"]["query_untested"], True)
        manual = by_id(run(self.root(manual=ALL_MANUAL), "2027-03-15"))
        self.assertTrue(all(m["query_untested"] is False for m in manual.values()))

    def test_grading_text_uses_plain_words_not_internal_codes(self):
        # verifier note: derived_from_stated_target was shown to the reader
        for m in self.snap["metrics"]:
            for field in ("status_reason", "gap_reason", "target_not_set_reason", "grading_basis_missing"):
                self.assertNotIn("derived_from_stated_target", m.get(field) or "", m["id"])
        self.assertEqual(self.m["sd_fleet_availability"]["status_reason"],
                         "97.0% vs target 98.5% floor (band taken from the stated target, not yet signed off)")
        self.assertIn("(bands proposed, not agreed)", self.m["co_expansion_share"]["status_reason"])

    def test_data_quality_panel(self):
        dq = self.snap["data_quality"]
        exp = dq["crm_field_coverage"]["expansion"]
        self.assertEqual(exp["value"], 10)
        cov = {c["field"]: c["pct"] for c in exp["coverage"]}
        self.assertEqual(cov, {"units_by_product": 40, "target_ship_date": 20, "forecast_category": 0,
                               "payment_terms": 10, "close_date": 80})
        self.assertTrue(dq["crm_field_coverage"]["late_stage"]["stale"])
        self.assertEqual(dq["lead_time_coverage"]["value"], 75)
        self.assertEqual(dq["reorder_point_coverage"]["value"], 10)
        no_data = {x["metric_id"] for x in dq["no_data_metrics"]}
        self.assertIn("dq_crm_late_stage_completeness", no_data)
        self.assertNotIn("sc_lead_time_coverage", no_data)
        src = {s["source"]: s for s in dq["sources"]}
        self.assertEqual(src["SYNTHETIC TEST FIXTURE (not a real source)"]["state"], "stale")
        self.assertEqual(src["manual entry (manual/deployments.csv)"]["state"], "no_data")
        self.assertIn("sc_lead_time_coverage", dq["untested_queries"])


class TrendTests(TempRootCase):
    def test_none_with_a_single_point(self):
        m = by_id(run(self.root(raw_dates=("2027-03-15",)), "2027-03-15"))["sc_lead_time_coverage"]
        self.assertEqual(m["value"], 75)
        self.assertEqual(m["trend"], "none")

    def test_up_down_flat_from_two_snapshots(self):
        root = self.root(raw_dates=("2027-03-14", "2027-03-15"))
        first = by_id(run(root, "2027-03-14"))["sc_lead_time_coverage"]
        self.assertEqual((first["value"], first["trend"]), (70, "none"))
        second = by_id(run(root, "2027-03-15"))["sc_lead_time_coverage"]
        self.assertEqual(second["trend"], "up")
        self.assertTrue(second["trend_good"])
        self.assertEqual(second["trend_vs"], {"date": "2027-03-14", "value": 70})
        # a later snapshot must not leak into an earlier date's trend
        again = by_id(run(root, "2027-03-14"))["sc_lead_time_coverage"]
        self.assertEqual(again["trend"], "none")

    def test_direction_helpers(self):
        metric = {"id": "x", "direction": "lower_better"}
        prior = [("2027-01-01", {"x": 5})]
        self.assertEqual(snapshot.compute_trend(metric, 3, prior)["trend"], "down")
        self.assertTrue(snapshot.compute_trend(metric, 3, prior)["trend_good"])
        self.assertEqual(snapshot.compute_trend(metric, 5, prior)["trend"], "flat")
        self.assertEqual(snapshot.compute_trend(metric, None, prior)["trend"], "none")
        self.assertEqual(snapshot.compute_trend(metric, 3, [("2027-01-01", {})])["trend"], "none")


class ManualTableTests(TempRootCase):
    def setUp(self):
        self.snap = run(self.root(manual=ALL_MANUAL), "2027-03-15")
        self.m = by_id(self.snap)

    def test_on_time_deployments(self):
        m = self.m["ops_on_time_deployments"]
        self.assertAlmostEqual(m["value"], 33.3333, places=3)
        self.assertEqual(m["status"], "red")
        self.assertEqual(m["as_of"], "2027-03-12")
        self.assertIn("1 on time / 3 due", m["derivation"])
        self.assertEqual(m["source"], "manual entry (manual/deployments.csv)")
        self.assertTrue(any("row 6 rejected" in w for w in m["warnings"]))
        self.assertTrue(any("ignored: as_of is after" in w for w in m["warnings"]))

    def test_late_for_parts_counts_only_reasoned_parts(self):
        # v2: the fixture's SYN-D3 now has late_reason production (it used to be blank).
        m = self.m["sc_deployments_late_parts"]
        self.assertEqual((m["value"], m["status"]), (1, "red"))
        self.assertEqual([d["deployment_id"] for d in m["details"]], ["SYN-D2"])

    def test_late_deployment_with_no_reason_gives_no_parts_count(self):
        # critic B-2: a blank late_reason used to leave the count at 0 = green.
        root = self.root()
        with open(os.path.join(root, "manual", "deployments.csv"), "a", encoding="utf-8") as fh:
            fh.write("SYN-D1,SYNTHETIC Customer A,SYN Site 1,2027-02-01,2027-01-30,,,,,SYN Owner,2027-03-12\n")
            fh.write("SYN-D2,SYNTHETIC Customer A,SYN Site 2,2027-03-01,,,,,,SYN Owner,2027-03-12\n")
            fh.write("SYN-D3,SYNTHETIC Customer A,SYN Site 3,2027-03-02,2027-03-04,,,,,SYN Owner,2027-03-12\n")
        snap = run(root, "2027-03-15")
        m = by_id(snap)["sc_deployments_late_parts"]
        self.assertIsNone(m["value"])
        self.assertEqual((m["status"], m["display"], m["gap_code"]), ("no_data", "no data", "not_computable"))
        self.assertIn("2 late deployment(s) have no late_reason", m["gap_reason"])
        self.assertIn("SYN-D2, SYN-D3", m["gap_reason"])
        self.assertNotIn("SYN-D1", m["gap_reason"])
        self.assertNotIn("sc_deployments_late_parts", [o.get("metric_id") for o in snap["off_plan"]])
        supply = [t for t in snap["teams"] if t["id"] == "supply_chain"][0]
        self.assertEqual(supply["worst_status"], "no_data")
        # the on-time metric is unaffected: 1 of 3 on time
        self.assertAlmostEqual(by_id(snap)["ops_on_time_deployments"]["value"], 33.3333, places=3)

    def test_no_late_deployment_is_a_true_zero(self):
        root = self.root()
        with open(os.path.join(root, "manual", "deployments.csv"), "a", encoding="utf-8") as fh:
            fh.write("SYN-D1,SYNTHETIC Customer A,SYN Site 1,2027-02-01,2027-01-30,,,,,SYN Owner,2027-03-12\n")
        m = by_id(run(root, "2027-03-15"))["sc_deployments_late_parts"]
        self.assertEqual((m["value"], m["status"]), (0, "green"))

    def test_headcount_team_without_a_baseline_row_gives_no_value(self):
        # critic O-3: such a team used to count fully as over baseline.
        root = self.root(manual=("headcount",))
        with open(os.path.join(root, "manual", "headcount.csv"), "a", encoding="utf-8") as fh:
            fh.write("SYN Team C,other,6,no,SYN Owner,2027-03-01\n")
        m = by_id(run(root, "2027-03-15"))
        over = m["hc_headcount_over_baseline"]
        self.assertIsNone(over["value"])
        self.assertEqual((over["status"], over["gap_code"]), ("no_data", "not_computable"))
        self.assertIn("no baseline row: SYN Team C", over["gap_reason"])
        self.assertEqual(m["hc_field_technicians"]["value"], 4)

    def test_off_plan_item_with_unknown_metric_id_is_listed_with_a_warning(self):
        root = self.root(manual=("off_plan_items",))
        with open(os.path.join(root, "manual", "off_plan_items.csv"), "a", encoding="utf-8") as fh:
            fh.write("SYN-O9,production,no_such_metric,synthetic slip,synthetic impact,synthetic fix,,open,2027-03-05,,SYN Owner,2027-03-12\n")
        snap = run(root, "2027-03-15")
        item = [o for o in snap["off_plan"] if o.get("item_id") == "SYN-O9"][0]
        self.assertIs(item["metric_id_known"], False)
        self.assertIn("'no_such_metric' is not a metric in metrics.yaml", item["metric_id_warning"])
        warning = [g for g in snap["gaps"] if g["kind"] == "warning" and "no_such_metric" in g["reason"]]
        self.assertEqual(len(warning), 1)
        self.assertEqual(warning[0]["name"], "Off-plan item SYN-O9")
        known = [o for o in snap["off_plan"] if o.get("item_id") == "SYN-O1"][0]
        self.assertIs(known["metric_id_known"], True)
        self.assertNotIn("metric_id_warning", known)
        self.assertEqual(by_id(snap)["ops_off_plan_items_open"]["value"], 2)

    def test_delivered_and_paid(self):
        m = self.m["ops_delivered_paid_revenue"]
        self.assertEqual((m["value"], m["display"], m["status"]), (1000, "$1,000", "target_not_set"))

    def test_headcount(self):
        self.assertEqual((self.m["hc_headcount_over_baseline"]["value"], self.m["hc_headcount_over_baseline"]["status"]), (1, "red"))
        self.assertEqual((self.m["hc_field_technicians"]["value"], self.m["hc_field_technicians"]["status"]), (4, "target_not_set"))

    def test_site_no_log(self):
        q = self.m["qual_expansion_lost_to_quality"]
        self.assertEqual((q["value"], q["status"]), (1, "red"))
        self.assertEqual([d["no_id"] for d in q["details"]], ["SYN-N1"])
        s = self.m["sd_site_no_open"]
        self.assertEqual(s["value"], 3)
        self.assertEqual(s["breakdown"], {"product": 2, "service": 1})
        self.assertEqual({d["no_id"]: d["days_open"] for d in s["details"]}, {"SYN-N1": 64, "SYN-N3": 14, "SYN-N4": 23})

    def test_off_plan_list_only_holds_off_target_metrics_and_open_items(self):
        off = self.snap["off_plan"]
        metric_ids = [o["metric_id"] for o in off if o["kind"] == "metric"]
        statuses = by_id(self.snap)
        self.assertEqual(sorted(metric_ids), sorted(i for i, m in statuses.items() if m["status"] in ("red", "yellow")))
        self.assertTrue(metric_ids)
        items = [o for o in off if o["kind"] == "manual_item"]
        self.assertEqual([o["item_id"] for o in items], ["SYN-O1"])
        linked = [o for o in off if o["kind"] == "metric" and o["metric_id"] == "sc_deployments_late_parts"][0]
        self.assertEqual((linked["impact"], linked["fix"]), ("synthetic impact", "synthetic fix"))
        self.assertEqual(self.m["ops_off_plan_items_open"]["value"], 1)

    def test_manual_source_goes_stale(self):
        root = self.root(manual=("deployments",))
        m = by_id(run(root, "2027-06-01"))["ops_on_time_deployments"]
        self.assertTrue(m["stale"])
        self.assertIsNone(m["value"])
        self.assertEqual(m["status"], "no_data")

    def test_header_mismatch_is_a_gap_not_a_guess(self):
        root = self.root()
        with open(os.path.join(root, "manual", "headcount.csv"), "w", encoding="utf-8") as fh:
            fh.write("team,headcount\nSYN Team,3\n")
        snap = run(root, "2027-03-15")
        m = by_id(snap)["hc_headcount_over_baseline"]
        self.assertIsNone(m["value"])
        self.assertIn("header does not match", m["gap_reason"])
        self.assertTrue(any(g["kind"] == "table_error" for g in snap["gaps"]))


class ImpossibleManualValueTests(TempRootCase):
    """Second verification, failure 1 (fix G1): a negative manual entry was shown as a value."""

    def with_rows(self, table, *rows, date="2027-03-15"):
        root = self.root()
        with open(os.path.join(root, "manual", table + ".csv"), "a", encoding="utf-8") as fh:
            for row in rows:
                fh.write(row + "\n")
        return by_id(run(root, date))

    def assert_rejected(self, m, file, row, column, shown):
        self.assertEqual((m["value"], m["display"], m["status"], m["gap_code"]), (None, "no data", "no_data", "not_computable"), m["id"])
        self.assertIn("manual value rejected: manual/%s row %d, column %s is %s" % (file, row, column, shown), m["gap_reason"])
        self.assertIsNone(m["derivation"])
        self.assertIsNone(m["last_known"])
        self.assertNotIn("breakdown", m)

    def test_the_four_cases_the_verifier_entered(self):
        m = self.with_rows("month_end_close", "2027-02,2027-03-12,-4,SYN Owner,2027-03-12")
        self.assert_rejected(m["fin_close_days"], "month_end_close.csv", 2, "close_business_days", "-4")
        self.assertIn("a number of days cannot be negative", m["fin_close_days"]["gap_reason"])
        m = self.with_rows("inventory_health", "days_on_hand,-3,SYN count,,SYN Owner,2027-03-12")
        self.assert_rejected(m["sc_inventory_days_on_hand"], "inventory_health.csv", 2, "value", "-3")
        m = self.with_rows("expedite_spend", "SYN-E1,,,2027-03-01,SYN reason,-500,,SYN Owner,2027-03-12")
        self.assert_rejected(m["sc_expedite_spend"], "expedite_spend.csv", 2, "amount_usd", "-500")
        m = self.with_rows("headcount", "SYN Field,field_technician,-7,no,SYN Owner,2027-03-12")
        self.assert_rejected(m["hc_field_technicians"], "headcount.csv", 2, "headcount", "-7")

    def test_one_negative_entry_blocks_the_sum_it_would_have_been_part_of(self):
        # Not 200 (bad row left out) and not -300 (bad row added in).
        m = self.with_rows("expedite_spend", "SYN-E1,,,2027-03-01,SYN reason,200,,SYN Owner,2027-03-12",
                           "SYN-E2,,,2027-03-02,SYN reason,-500,,SYN Owner,2027-03-12")["sc_expedite_spend"]
        self.assert_rejected(m, "expedite_spend.csv", 3, "amount_usd", "-500")
        for text in (m["gap_reason"], json.dumps(m.get("warnings"))):
            self.assertNotIn("200", text)

    def test_every_other_number_column_that_feeds_a_metric(self):
        m = self.with_rows("deployments", "SYN-D1,SYN Customer,SYN Site,2027-02-01,2027-01-30,,,2027-02-10,-1000,SYN Owner,2027-03-12")
        self.assert_rejected(m["ops_delivered_paid_revenue"], "deployments.csv", 2, "paid_amount_usd", "-1000")
        self.assertEqual(m["ops_on_time_deployments"]["value"], 100)       # does not read the amount; unaffected
        m = self.with_rows("commitment_cash_checks", "SYN-C1,SYN thing,,-50000,2027-02-01,yes,2027-01-30,,SYN Owner,2027-03-12")
        self.assert_rejected(m["fin_commitment_cash_check"], "commitment_cash_checks.csv", 2, "amount_usd", "-50000")
        m = self.with_rows("headcount", "SYN Team A,other,10,yes,SYN Owner,2027-01-01", "SYN Team A,other,-2,no,SYN Owner,2027-03-01")
        self.assert_rejected(m["hc_headcount_over_baseline"], "headcount.csv", 3, "headcount", "-2")
        m = self.with_rows("headcount", "SYN Team A,other,-10,yes,SYN Owner,2027-01-01", "SYN Team A,other,2,no,SYN Owner,2027-03-01")
        self.assert_rejected(m["hc_headcount_over_baseline"], "headcount.csv", 2, "headcount", "-10")
        m = self.with_rows("inventory_health", "inventory_accuracy_pct,-5,SYN count,,SYN Owner,2027-03-12")
        self.assert_rejected(m["sc_inventory_accuracy"], "inventory_health.csv", 2, "value", "-5")

    def test_manual_percent_over_100_names_the_row_and_column(self):
        m = self.with_rows("inventory_health", "inventory_accuracy_pct,140,SYN count,,SYN Owner,2027-03-12")["sc_inventory_accuracy"]
        self.assert_rejected(m, "inventory_health.csv", 2, "value", "140, outside 0 to 100 for a percent")
        # days on hand is not a percent: 140 days is a possible value and is shown
        m = self.with_rows("inventory_health", "days_on_hand,140,SYN count,,SYN Owner,2027-03-12")["sc_inventory_days_on_hand"]
        self.assertEqual(m["value"], 140)

    def test_carr_plan_at_or_below_zero_is_not_used_and_names_the_row(self):
        root = self.root(raw_dates=("2027-03-15",))
        with open(os.path.join(root, "manual", "carr_plan.csv"), "a", encoding="utf-8") as fh:
            fh.write("2027-03,-1000,SYN Owner,2027-01-05\n")
        m = by_id(run(root, "2027-03-15"))["co_carr_total"]
        self.assertEqual(m["status"], "not_graded")
        self.assertIn("manual/carr_plan.csv row 2, column plan_total_carr_usd is -1000", m["status_reason"])
        self.assertNotIn("pct_of_plan", m)

    def test_zero_is_a_possible_value_and_a_corrected_entry_clears_the_rejection(self):
        m = self.with_rows("month_end_close", "2027-02,2027-03-12,0,SYN Owner,2027-03-12")["fin_close_days"]
        self.assertEqual(m["value"], 0)
        # the same period entered again later with a possible value: the latest row wins, as documented
        m = self.with_rows("month_end_close", "2027-02,2027-03-12,-4,SYN Owner,2027-03-12",
                           "2027-02,2027-03-12,9,SYN Owner,2027-03-13")["fin_close_days"]
        self.assertEqual((m["value"], m["gap_reason"]), (9, None))

    def test_headcount_under_baseline_is_still_a_true_negative_difference(self):
        # decisions_v3 item 19: headcount OVER BASELINE can rightly be below zero. Only the rows cannot.
        m = self.with_rows("headcount", "SYN Team A,other,10,yes,SYN Owner,2027-01-01",
                           "SYN Team A,other,8,no,SYN Owner,2027-03-01")["hc_headcount_over_baseline"]
        self.assertEqual((m["value"], m["status"]), (-2, "green"))

    def test_every_number_column_of_every_manual_table_is_covered(self):
        # If a number column is added to a manual table, this fails until it is given a rule.
        dictionary = snapshot.load_dictionary(APP)
        columns = {c["name"] for spec in dictionary["manual_tables"].values() for c in spec["columns"]
                   if c["type"] in ("number", "integer")}
        self.assertEqual(columns, set(snapshot.NON_NEGATIVE_COLUMNS))


if __name__ == "__main__":
    unittest.main()
