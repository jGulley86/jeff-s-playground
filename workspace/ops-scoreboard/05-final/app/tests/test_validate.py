"""The validation harness must be able to fail. These tests doctor results and expectations."""
import copy
import os
import shutil
import tempfile
import unittest

import yaml

from helpers import APP

import validate  # noqa: E402


def rules():
    with open(os.path.join(APP, "focus_rules.yaml"), encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class ScenarioFileTests(unittest.TestCase):
    def setUp(self):
        self.scenarios = validate.list_scenarios()

    def test_fifty_core_scenarios_plus_the_added_ones_all_marked_synthetic(self):
        # v2: this used to assert exactly 50 files. S01 to S50 are still the 50 iterations;
        # scenarios added after review are numbered from S51.
        ids = [s["id"] for s in self.scenarios]
        self.assertEqual(ids[:50], ["S%02d" % i for i in range(1, 51)])
        self.assertEqual(validate.CORE_IDS, ids[:50])
        self.assertEqual(ids[50:], ["S%02d" % i for i in range(51, 51 + len(ids) - 50)])
        self.assertGreaterEqual(len(ids), 66)
        for s in self.scenarios:
            with open(os.path.join(validate.SCENARIOS, s["file"]), encoding="utf-8") as fh:
                self.assertIn("SYNTHETIC", fh.readline(), s["file"])
            self.assertIs(s["synthetic"], True)

    def test_the_readme_states_the_number_of_scenarios_that_validate_runs(self):
        # second verification, minor defect: the README said 50 while validate.py ran 62
        n = len(self.scenarios)
        with open(os.path.join(APP, "README.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("python3 validate.py                              # all %d scenarios (S01-S50 + S51-S%d)" % (n, n), text)
        self.assertIn("| %d synthetic end-to-end scenarios" % n, text)
        self.assertIn("a validation harness of %d synthetic scenarios" % n, text)
        self.assertNotRegex(text, r"\b50 scenarios\b|50-scenario")

    def test_every_scenario_states_all_three_focus_sections_and_some_snapshot_fact(self):
        for s in self.scenarios:
            ex = s["expect"]
            self.assertIn("focus", ex, s["id"])
            for section in validate.SECTIONS:
                self.assertIn(section, ex["focus"], s["id"])
            self.assertTrue(ex.get("metrics") or ex.get("status_counts") or ex.get("coverage"), s["id"])

    def test_coverage_list_from_the_brief_is_met(self):
        tags = " | ".join(t for s in self.scenarios for t in s["tests"])
        for needed in ("status green", "status yellow", "status red", "status no_data", "status target_not_set",
                       "status not_graded", "higher_better", "lower_better", "boundary exactly", "stale source",
                       "trend up", "trend down", "trend flat", "trend none", "partial data", "malformed raw",
                       "focus level 1 wins", "focus level 2 wins", "focus level 3 wins", "focus level 4 wins",
                       "focus level 5 wins", "ties", "quiet day", "known-answer coverage arithmetic"):
            self.assertIn(needed, tags, needed)

    def test_synthetic_names_only(self):
        for s in self.scenarios:
            for table, rows in (s.get("manual") or {}).items():
                for row in rows:
                    if isinstance(row, dict):
                        for col in ("customer", "owner", "team"):
                            if col in row and table != "off_plan_items":
                                self.assertTrue(str(row[col]).startswith(("SYN", "SYNTHETIC")), "%s %s" % (s["id"], row))


class HarnessCanFailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenarios = {s["id"]: s for s in validate.list_scenarios()}
        cls.roots = []
        cls.results = {}
        for sid in ("S03", "S40"):
            root = tempfile.mkdtemp(prefix="scoreboard-harness-test-")
            cls.roots.append(root)
            cls.results[sid] = validate.run_scenario(cls.scenarios[sid], root)

    @classmethod
    def tearDownClass(cls):
        for root in cls.roots:
            shutil.rmtree(root, ignore_errors=True)

    def test_untouched_results_pass(self):
        for sid, result in self.results.items():
            bad, _ = validate.compare(self.scenarios[sid]["expect"], result)
            self.assertEqual(bad, [], sid)
            self.assertEqual(validate.check_invariants(result, rules(), self.scenarios[sid]), [], sid)

    def test_a_wrong_value_or_status_is_reported(self):
        result = copy.deepcopy(self.results["S03"])
        m = [x for x in result["snapshot"]["metrics"] if x["id"] == "ops_on_time_deployments"][0]
        m["value"], m["status"] = 94.9, "red"
        bad, _ = validate.compare(self.scenarios["S03"]["expect"], result)
        self.assertTrue(any("value" in b for b in bad))
        self.assertTrue(any("status" in b for b in bad))

    def test_a_wrong_focus_order_is_reported(self):
        result = copy.deepcopy(self.results["S40"])
        result["focus"]["sections"]["today"]["items"].reverse()
        bad, _ = validate.compare(self.scenarios["S40"]["expect"], result)
        self.assertTrue(any(b.startswith("focus today") for b in bad), bad)

    def test_a_wrong_expectation_fails_rather_than_passing_quietly(self):
        expect = copy.deepcopy(self.scenarios["S40"]["expect"])
        expect["focus"]["week"] = []
        expect["status_counts"]["red"] = 5
        bad, _ = validate.compare(expect, self.results["S40"])
        self.assertEqual(len([b for b in bad if b.startswith(("focus week", "status_counts"))]), 2)

    def test_invariants_catch_an_invented_number_an_untagged_line_and_a_check_in_in_today(self):
        result = copy.deepcopy(self.results["S40"])
        result["markdown"] = result["markdown"].replace("## Today", "## Today\n**Why:** Fleet is at 91.37% today.")
        problems = validate.check_invariants(result, rules(), self.scenarios["S40"])
        self.assertTrue(any(p.startswith("I4") and "91.37" in p for p in problems), problems)
        self.assertTrue(any(p.startswith("I3") for p in problems), problems)
        result = copy.deepcopy(self.results["S40"])
        result["focus"]["sections"]["today"]["items"][0]["owner"]["jeff_role"] = "check_in"
        self.assertTrue(any(p.startswith("I5") for p in validate.check_invariants(result, rules(), self.scenarios["S40"])))

    def test_invariants_catch_a_value_shown_without_data_and_an_over_long_note(self):
        result = copy.deepcopy(self.results["S03"])
        blind = [x for x in result["snapshot"]["metrics"] if x["value"] is None][0]
        blind["display"] = "97.0%"
        self.assertTrue(any(p.startswith("I8") for p in validate.check_invariants(result, rules(), self.scenarios["S03"])))
        result = copy.deepcopy(self.results["S03"])
        result["markdown"] += "x" * 1600
        self.assertTrue(any(p.startswith("I1") for p in validate.check_invariants(result, rules(), self.scenarios["S03"])))

    def problems(self, sid, result):
        return validate.check_invariants(result, rules(), self.scenarios[sid])

    def test_a_number_from_another_metric_in_a_fact_is_caught(self):
        # critic O-13 / verifier: I4 used to accept any number that was anywhere in the snapshot,
        # and any whole number up to the count of metrics.
        result = copy.deepcopy(self.results["S40"])
        item = result["focus"]["sections"]["today"]["items"][0]
        self.assertEqual(item["subject"]["metric_ids"], ["ops_on_time_deployments"])
        item["why"][0]["text"] += " CARR target $37,400,000."          # in the snapshot, but another metric's
        got = self.problems("S40", result)
        self.assertTrue(any(p.startswith("I4") and "37,400,000" in p for p in got), got)
        result = copy.deepcopy(self.results["S40"])
        line = [l for l in result["markdown"].splitlines() if l.startswith("**Why:** ")][0]
        result["markdown"] = result["markdown"].replace(line, line + " FACT 19 others are fine.")
        result["focus"]["markdown"]["text"] = result["markdown"]
        got = self.problems("S40", result)
        self.assertTrue(any(p.startswith("I4") and "number 19 " in p for p in got), got)

    def test_note_too_tall_or_item_one_not_in_full_is_caught(self):
        result = copy.deepcopy(self.results["S40"])
        result["focus"]["markdown"]["est_height_px"] = 900
        self.assertTrue(any(p.startswith("I1") and "900" in p for p in self.problems("S40", result)))
        result = copy.deepcopy(self.results["S40"])
        result["focus"]["markdown"]["fits_one_screen"] = False
        self.assertTrue(any(p.startswith("I1") for p in self.problems("S40", result)))
        result = copy.deepcopy(self.results["S40"])
        result["focus"]["sections"]["today"]["items"][0]["markdown_form"] = "title"
        self.assertTrue(any(p.startswith("I3 item 1") for p in self.problems("S40", result)))

    def test_missing_parameter_note_and_missing_untested_flag_are_caught(self):
        result = copy.deepcopy(self.results["S03"])       # real dictionary: both parameters unset
        robots = [m for m in result["snapshot"]["metrics"] if m["id"] == "prod_robots_ready_early"][0]
        robots["target_parameters_not_set"], robots["target_not_set_reason"] = [], None
        self.assertTrue(any(p.startswith("I11 prod_robots_ready_early") for p in self.problems("S03", result)))
        result = copy.deepcopy(self.results["S40"])       # healthy base: CRM completeness has a value
        crm = [m for m in result["snapshot"]["metrics"] if m["id"] == "dq_crm_expansion_completeness"][0]
        self.assertIs(crm["query_untested"], True)
        crm["query_untested"] = False
        self.assertTrue(any(p.startswith("I13 dq_crm_expansion_completeness") for p in self.problems("S40", result)))
        result = copy.deepcopy(self.results["S40"])
        item = [i for i in result["focus"]["sections"]["week"]["items"] if i["rule_id"] == "L2-CRM-EXP"][0]
        item["why"][0]["text"] = item["why"][0]["text"].replace("; untested query", "")
        self.assertTrue(any(p.startswith("I13 L2-CRM-EXP") for p in self.problems("S40", result)))
        result = copy.deepcopy(self.results["S40"])
        fleet = [m for m in result["snapshot"]["metrics"] if m["id"] == "sd_fleet_availability"][0]
        fleet["value"] = 990
        self.assertTrue(any(p.startswith("I13 sd_fleet_availability") and "outside 0 to 100" in p for p in self.problems("S40", result)))

    def test_a_wrong_blind_headline_count_is_caught(self):
        # critic B-1, as an invariant: the count is recomputed from the snapshot, not read from the engine
        result = copy.deepcopy(self.results["S03"])
        item = [i for i in result["focus"]["sections"]["week"]["items"] if i["rule_id"] == "L3-BLIND"][0]
        true_text = item["why"][0]["text"]
        self.assertRegex(true_text, r"^\d+ of 11 headline components have no data\.$")
        n = int(true_text.split(" ")[0])
        item["why"][0]["text"] = "%d of 11 headline components have no data." % (n - 1)
        self.assertTrue(any(p.startswith("I12") for p in self.problems("S03", result)))
        result = copy.deepcopy(self.results["S03"])
        item = [i for i in result["focus"]["sections"]["week"]["items"] if i["rule_id"] == "L3-BLIND"][0]
        item["why"][1]["text"] = item["why"][1]["text"].split("; ", 1)[0] + "."
        self.assertTrue(any(p.startswith("I12") and "lists" in p for p in self.problems("S03", result)))


class SecondVerificationTests(unittest.TestCase):
    """v3: the harness must be able to fail on the two defects of the second verification."""

    @classmethod
    def setUpClass(cls):
        cls.scenarios = {s["id"]: s for s in validate.list_scenarios()}
        cls.roots, cls.results = [], {}
        for sid in ("S63", "S64", "S65", "S66"):
            root = tempfile.mkdtemp(prefix="scoreboard-harness-test-")
            cls.roots.append(root)
            cls.results[sid] = validate.run_scenario(cls.scenarios[sid], root)

    @classmethod
    def tearDownClass(cls):
        for root in cls.roots:
            shutil.rmtree(root, ignore_errors=True)

    def problems(self, sid, result):
        return validate.check_invariants(result, rules(), self.scenarios[sid])

    def test_untouched_results_pass(self):
        for sid, result in self.results.items():
            bad, _ = validate.compare(self.scenarios[sid]["expect"], result)
            self.assertEqual(bad, [], sid)
            self.assertEqual(self.problems(sid, result), [], sid)

    def test_a_negative_value_shown_is_caught_and_headcount_over_baseline_is_the_only_exception(self):
        result = copy.deepcopy(self.results["S63"])
        m = {x["id"]: x for x in result["snapshot"]["metrics"]}
        m["fin_close_days"].update({"value": -4, "display": "-4 days", "status": "target_not_set", "gap_reason": None,
                                    "derivation": "doctored", "as_of": "2027-03-12"})
        got = self.problems("S63", result)
        self.assertTrue(any(p.startswith("I15 fin_close_days") for p in got), got)
        bad, _ = validate.compare(self.scenarios["S63"]["expect"], result)
        self.assertTrue(any(b.startswith("fin_close_days.value") for b in bad), bad)
        result = copy.deepcopy(self.results["S63"])
        m = {x["id"]: x for x in result["snapshot"]["metrics"]}
        m["hc_headcount_over_baseline"].update({"value": -2, "display": "-2", "status": "target_not_set", "gap_reason": None,
                                                "derivation": "doctored", "as_of": "2027-03-12"})
        self.assertFalse(any(p.startswith("I15") for p in self.problems("S63", result)))

    def test_a_today_item_missing_one_of_its_four_fields_is_caught(self):
        for label in ("Why", "Owner", "Do", "Change"):
            result = copy.deepcopy(self.results["S64"])
            md = result["markdown"]
            block = validate.note_block(md, 2)
            line = [l for l in block.splitlines() if l.startswith("**%s:** " % label)][0]
            result["markdown"] = md.replace(block, block.replace(line + "\n", "").replace("\n" + line, ""))
            result["focus"]["markdown"]["text"] = result["markdown"]
            got = self.problems("S64", result)
            self.assertTrue(any(p.startswith("I3 item 2 is missing") and label in p for p in got), (label, got))
            bad, _ = validate.compare(self.scenarios["S64"]["expect"], result)
            self.assertTrue(any(b.startswith("note fields for L2-BLIND-EXP") for b in bad), bad)
        # the second Today item written as a title line (the v2 note) is caught too
        result = copy.deepcopy(self.results["S64"])
        result["focus"]["sections"]["today"]["items"][1]["markdown_form"] = "title"
        self.assertTrue(any(p.startswith("I3 item 2 is not written in full") for p in self.problems("S64", result)))
        # and a field with no tag
        result = copy.deepcopy(self.results["S64"])
        result["markdown"] = result["markdown"].replace("**Owner:** FACT No owner named.", "**Owner:** No owner named.")
        result["focus"]["markdown"]["text"] = result["markdown"]
        self.assertTrue(any(p.startswith("I3") for p in self.problems("S64", result)))

    def test_over_one_screen_is_only_accepted_when_said_and_nothing_optional_was_added(self):
        base = self.results["S65"]
        self.assertIs(base["focus"]["markdown"]["fits_one_screen"], False)
        self.assertEqual(self.problems("S65", base), [])
        # says it fits, but the estimate is over
        result = copy.deepcopy(base)
        result["focus"]["markdown"]["fits_one_screen"] = True
        self.assertTrue(any(p.startswith("I1") for p in self.problems("S65", result)))
        # over, with a later item given more than a title line
        result = copy.deepcopy(base)
        result["focus"]["sections"]["week"]["items"][0]["markdown_form"] = "do"
        self.assertTrue(any(p.startswith("I1") for p in self.problems("S65", result)))
        # over, with only one Today item: the exception is for two full Today items only
        result = copy.deepcopy(base)
        moved = result["focus"]["sections"]["today"]["items"].pop()
        result["focus"]["sections"]["week"]["items"].insert(0, moved)
        self.assertTrue(any(p.startswith("I1") for p in self.problems("S65", result)))
        # "over" declared on a note whose estimate is in fact within the screen
        result = copy.deepcopy(base)
        result["focus"]["markdown"]["est_height_px"] = 700
        result["focus"]["markdown"]["est_panel_height_px"] = 700
        self.assertTrue(any(p.startswith("I1") for p in self.problems("S65", result)))
        bad, _ = validate.compare(dict(self.scenarios["S65"]["expect"], focus=dict(self.scenarios["S65"]["expect"]["focus"], fits_one_screen=True)), base)
        self.assertTrue(any(b.startswith("focus fits_one_screen") for b in bad), bad)

    def test_later_items_form_and_the_closing_line_are_checked(self):
        result = copy.deepcopy(self.results["S66"])
        result["markdown"] = result["markdown"].replace(validate.POINTER, "See elsewhere.")
        result["focus"]["markdown"]["text"] = result["markdown"]
        self.assertTrue(any(p.startswith("I16") and "where the full detail is" in p for p in self.problems("S66", result)))
        result = copy.deepcopy(self.results["S66"])
        result["focus"]["sections"]["week"]["items"][0]["markdown_form"] = "full"      # says full, note has only Do
        self.assertTrue(any(p.startswith("I16") for p in self.problems("S66", result)))
        result = copy.deepcopy(self.results["S66"])
        line = [l for l in result["markdown"].splitlines() if l.startswith("**Do:** ")][1]
        result["markdown"] = result["markdown"].replace("\n" + line, "")
        result["focus"]["markdown"]["text"] = result["markdown"]
        self.assertTrue(any(p.startswith("I16") for p in self.problems("S66", result)))
        self.assertIn("on the scoreboard and in the JSON", validate.POINTER)

    def test_the_full_first_line_is_still_required_in_the_json(self):
        scenario = self.scenarios["S01"]
        root = tempfile.mkdtemp(prefix="scoreboard-harness-test-")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        result = validate.run_scenario(scenario, root)
        self.assertEqual(validate.compare(scenario["expect"], result)[0], [])
        result["focus"]["headline"][0]["text"] = "Shortened."
        bad, _ = validate.compare(scenario["expect"], result)
        self.assertTrue(any(b.startswith("focus headline (JSON)") for b in bad), bad)


class FailureNoteTests(unittest.TestCase):
    def test_a_failed_self_check_must_leave_a_note_and_the_harness_reads_it(self):
        scenario = [s for s in validate.list_scenarios() if s["id"] == "S60"][0]
        root = tempfile.mkdtemp(prefix="scoreboard-harness-test-")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        result = validate.run_scenario(scenario, root)
        self.assertEqual(result["focus_exit"], 3)
        bad, _ = validate.compare(scenario["expect"], result)
        self.assertEqual(bad, [])
        self.assertEqual(validate.check_invariants(result, validate.load_rules_for(root, rules()), scenario), [])
        silent = dict(result, focus=None, markdown=None)             # what v1 did: nothing written
        bad, _ = validate.compare(scenario["expect"], silent)
        self.assertTrue(any("left no note" in b for b in bad), bad)
        doctored = copy.deepcopy(result)
        doctored["markdown"] = doctored["markdown"].replace("could not be produced", "is empty")
        self.assertTrue(any(p.startswith("I14") for p in validate.check_invariants(doctored, rules(), scenario)))


class SafetyTests(unittest.TestCase):
    def test_refuses_to_build_inside_the_app(self):
        scenario = validate.list_scenarios()[0]
        with self.assertRaises(validate.ScenarioError):
            validate.build_root(scenario, os.path.join(APP, "data", "should-not-exist"))
        self.assertFalse(os.path.exists(os.path.join(APP, "data", "should-not-exist")))

    def test_tree_hash_sees_a_changed_byte(self):
        folder = tempfile.mkdtemp(prefix="scoreboard-hash-test-")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        path = os.path.join(folder, "a.csv")
        with open(path, "w") as fh:
            fh.write("a,b\n")
        before = validate.tree_hash(folder)
        with open(path, "a") as fh:
            fh.write("1,2\n")
        self.assertNotEqual(before, validate.tree_hash(folder))


if __name__ == "__main__":
    unittest.main()
