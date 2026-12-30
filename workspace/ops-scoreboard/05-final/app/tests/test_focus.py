"""Focus engine tests. All data is SYNTHETIC and lives in temp folders."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

import yaml

from helpers import APP, make_root, read_json, run

import focus  # noqa: E402  (helpers puts APP on sys.path)

ALL_MANUAL = ("deployments", "month_end_close", "robots_ready_early", "headcount",
              "site_no_log", "off_plan_items", "carr_plan", "expedite_spend")


def rules():
    with open(os.path.join(APP, "focus_rules.yaml"), encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class Case(unittest.TestCase):
    def root(self, context=False, **kw):
        root = make_root(**kw)
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        if context:
            shutil.copytree(os.path.join(APP, "data", "context"), os.path.join(root, "data", "context"))
        return root

    def focus(self, root, date):
        run(root, date)
        result, markdown = focus.build_focus(root, date)
        focus.write_focus(root, result, markdown)
        return result, markdown

    def mixed(self):
        return self.focus(self.root(context=True, manual=ALL_MANUAL, raw_dates=("2027-03-14", "2027-03-15")), "2027-03-15")


class RulesFileTests(unittest.TestCase):
    def test_rules_file_is_valid(self):
        self.assertEqual(focus.validate_rules(rules()), [])

    def test_levels_one_to_five_all_have_rules_in_order(self):
        levels = [r["level"] for r in rules()["rules"]]
        self.assertEqual(levels, sorted(levels))
        self.assertEqual(set(levels), {1, 2, 3, 4, 5})

    def test_measured_rules_come_before_missing_data_rules_inside_a_level(self):
        for level in (1, 2, 3, 5):
            bases = [r["basis"] for r in rules()["rules"] if r["level"] == level]
            first_gap = bases.index("absence_of_data")
            self.assertNotIn("measured", bases[first_gap:], "level %d" % level)

    def test_only_personal_rules_can_land_in_today(self):
        for r in rules()["rules"]:
            if r["horizon"] == "today":
                self.assertEqual(r["jeff"], "personal", r["id"])
                self.assertIn(r["jeff_reason"], focus.JEFF_REASONS, r["id"])

    def test_every_rule_metric_exists_in_the_dictionary(self):
        with open(os.path.join(APP, "metrics.yaml"), encoding="utf-8") as fh:
            ids = {m["id"] for m in yaml.safe_load(fh)["metrics"]}
        for r in rules()["rules"]:
            w = r["when"]
            for mid in ([w["metric"]] if "metric" in w else []) + list(w.get("metrics") or []) + list(r.get("per_metric") or {}):
                self.assertIn(mid, ids, r["id"])
        for mid in rules()["short_names"]:
            self.assertIn(mid, ids)

    def test_validator_rejects_a_check_in_rule_in_today_and_levels_out_of_order(self):
        cfg = rules()
        cfg["rules"][1]["horizon"] = "today"   # L1-PARTS is a check-in rule
        self.assertTrue(any("only a personal rule" in e for e in focus.validate_rules(cfg)))
        cfg = rules()
        cfg["rules"].reverse()
        self.assertTrue(any("level order" in e for e in focus.validate_rules(cfg)))

    def test_action_wording_never_claims_to_send(self):
        for r in rules()["rules"]:
            texts = [r["action"]["text"]] + [v["action"]["text"] for v in (r.get("per_metric") or {}).values() if "action" in v]
            if r.get("action_owner_unset"):
                texts.append(r["action_owner_unset"]["text"])
            for text in texts:
                self.assertRegex(text, r"^(Draft|Decide|30-minute block)", r["id"])
                self.assertNotRegex(text.lower(), r"\b(send|email|post|slack)\b", r["id"])


class EmptyStateTests(Case):
    def setUp(self):
        self.result, self.md = self.focus(self.root(context=True), "2026-12-30")

    def test_recommends_closing_gaps_and_says_it_is_absence_of_data(self):
        got = {s: [i["rule_id"] for i in self.result["sections"][s]["items"]] for s in focus.SECTIONS}
        self.assertEqual(got, {"today": ["L1-BLIND", "L2-BLIND-EXP"], "week": ["L3-BLIND"], "month": ["L3-TARGETS", "L5-BLIND"]})
        self.assertTrue(self.result["all_items_are_absence_of_data"])
        # v3 (G2): the note says it in fewer words so that both Today items fit in full; the
        # full wording stays in the JSON, which is what the scoreboard shows.
        self.assertIn("JUDGMENT Every item below is about missing data, not a measured problem.", self.md)
        self.assertIn("FACT 27 of 27 metrics have no data.", self.md)
        stored = " ".join(x["text"] for x in self.result["headline"])
        self.assertIn("recommended because data is missing, not because a problem was measured", stored)
        self.assertIn("No metric has a value in this snapshot (27 of 27 have no data).", stored)
        for s in focus.SECTIONS:
            for item in self.result["sections"][s]["items"]:
                self.assertEqual(item["basis"], "absence_of_data")
                self.assertIn(focus.ABSENCE_SENTENCE, [x["text"] for x in item["why"]])
                self.assertIsNone((item["metric"] or {}).get("value"))

    def test_no_section_3_number_outside_the_labelled_block(self):
        # v2 (F5): to fit one phone screen the labelled line is only in the note beside an item
        # whose detail is shown, and only when it fits. v3 (G2): the CRM item is now in full, and
        # two full Today items leave no room for the line, so it is still not in the note; the
        # labelled block is still in the JSON for the scoreboard.
        label = "Last checked Dec 21-28, 2026, not re-verified"
        self.assertNotIn(label, self.md)
        for forbidden in ("65 expansion", "169", "55.8", "22.1", "3,394", "2,149", "797"):
            self.assertNotIn(forbidden, self.md)
        block = self.result["last_checked"]
        self.assertEqual(block["label"], label)
        self.assertIsNone(block["line_in_markdown"])
        self.assertFalse(block["reverified"])
        self.assertIn("source_prompt.md", block["source"])
        # verifier note: the expedite baseline is a section 1 statement, not a section 3 fact
        sources = {f["id"]: f.get("source") for f in block["facts"]}
        self.assertIn("section 1", sources["expedite_baseline"])
        self.assertIsNone(sources["crm_open"])

    def test_headline_blind_count_is_the_true_count_and_matches_its_list(self):
        # critic B-1: this said "10 of 11" while all eleven had no data
        item = self.result["sections"]["week"]["items"][0]
        self.assertEqual(item["rule_id"], "L3-BLIND")
        facts = [x["text"] for x in item["why"] if x["tag"] == "FACT"]
        self.assertEqual(facts[0], "11 of 11 headline components have no data.")
        listed = facts[1][len("They are: "):].rstrip(".").split("; ")
        self.assertEqual(len(listed), 11)
        self.assertIn("On-time deployments", listed)
        self.assertEqual(facts[2], "Already covered by an item above: On-time deployments.")
        self.assertEqual(len(item["subject"]["metric_ids"]), 11)
        self.assertNotIn("10 of 11", json.dumps(self.result))

    def test_open_parameters_are_named_in_plain_words(self):
        item = [i for i in self.result["sections"]["month"]["items"] if i["rule_id"] == "L3-TARGETS"][0]
        text = " ".join(x["text"] for x in item["why"])
        self.assertIn("Robots ready early (the ready window", text)
        self.assertNotIn("ready_lead_days", text)
        self.assertNotIn("commitment_threshold_usd", text)

    def test_json_carries_tiers_rule_ids_and_constraint_of_the_day(self):
        tiers = {i["rule_id"]: i["tier"] for s in focus.SECTIONS for i in self.result["sections"][s]["items"]}
        self.assertEqual(tiers["L1-BLIND"], "P1 Drum")
        self.assertEqual(tiers["L3-BLIND"], "P2 Buffer")
        self.assertEqual(tiers["L5-BLIND"], "P3 Release")
        self.assertEqual(self.result["constraint_of_the_day"]["rule_id"], "L1-BLIND")
        self.assertIs(self.result["sends_anything"], False)
        self.assertEqual(self.result["rules_without_signal"][0]["id"], "L4-HANDOFF")
        # critic O-10: the two signal gaps are disclosed, not fixed
        self.assertEqual([x["id"] for x in self.result["rules_without_signal"]], ["L4-HANDOFF", "L1-EARLY", "L2-BLIND-CARR"])
        for gap in self.result["rules_without_signal"]:
            self.assertTrue(gap["what"] and gap["needs"])
        self.assertNotIn("L1-EARLY", [r["id"] for r in rules()["rules"]])


class NoteShapeTests(Case):
    def test_hard_cap_and_section_caps_hold_under_load(self):
        result, md = self.mixed()
        self.assertLessEqual(len(md), 1600)
        self.assertEqual(result["markdown"]["chars"], len(md))
        self.assertLessEqual(len(result["sections"]["today"]["items"]), 2)
        self.assertLessEqual(len(result["sections"]["week"]["items"]), 3)
        self.assertLessEqual(len(result["sections"]["month"]["items"]), 3)
        self.assertTrue(result["not_shown"])
        ranked = [x["level"] for x in result["ranked"]]
        self.assertEqual(ranked, sorted(ranked))

    def test_cap_is_enforced_by_cutting_detail_not_by_failing(self):
        # v2: cap raised from 700 to 820 in this test (item 1 always in full).
        # v3 (G2): raised again, to 1300. Both Today items are now always in full, so the
        # shortest possible note is longer; and the height limit is lifted here so that it is
        # the character cap, not the screen, that does the cutting.
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-15",))
        cfg = rules()
        cfg["markdown"]["hard_cap_chars"] = 1300
        cfg["markdown"]["fit"]["max_height_px"] = 5000
        with open(os.path.join(root, "focus_rules.yaml"), "w", encoding="utf-8") as fh:
            yaml.safe_dump(cfg, fh)
        result, md = self.focus(root, "2027-03-15")
        self.assertLessEqual(len(md), 1300)
        self.assertGreater(result["markdown"]["items_counted_only"], 0)   # the cap cut what the screen would not have
        for item in result["sections"]["today"]["items"]:
            self.assertEqual(item["markdown_form"], "full")
        # the JSON still holds every item in full
        for s in focus.SECTIONS:
            for item in result["sections"][s]["items"]:
                self.assertTrue(item["why"] and item["change"] and item["action"]["sentences"])

    def test_note_fits_one_phone_screen_and_item_one_stays_in_full(self):
        # critic B-4: "under one phone screen" was neither measured nor enforced
        fit = rules()["markdown"]["fit"]
        self.assertEqual((fit["viewport_width"], fit["max_height_px"]), (390, 844))
        # v3 (G2): every Today item is in full, not only item 1. The empty board (the real
        # state) still fits. The mixed fixture has two long Today items and no longer fits:
        # it must say so rather than drop a field (see the next test but one).
        for (result, md), fits in ((self.mixed(), False), (self.focus(self.root(context=True), "2026-12-30"), True)):
            info = result["markdown"]
            self.assertIs(info["fits_one_screen"], fits)
            if fits:
                self.assertLessEqual(info["est_height_px"] + fit["safety_px"], 844)
                self.assertLessEqual(info["est_panel_height_px"] + fit["safety_px"], 844)
            else:
                self.assertGreater(max(info["est_height_px"], info["est_panel_height_px"]) + fit["safety_px"], 844)
            self.assertAlmostEqual(info["est_height_px"], focus.estimate_height(md, fit), places=1)
            self.assertEqual(info["text"], md)
            today = result["sections"]["today"]["items"]
            self.assertEqual(len(today), 2)
            for item in today:
                self.assertEqual(item["markdown_form"], "full")
                block = md.split("**%d. " % item["number"], 1)[1].split("\n\n", 1)[0]
                for label in ("Why", "Owner", "Do", "Change"):
                    self.assertEqual(len(re.findall(r"(?m)^\*\*%s:\*\* (FACT|JUDGMENT) " % label, block)), 1, (item["rule_id"], label))
            # every item is still whole in the JSON, whatever the note shows
            for s in focus.SECTIONS:
                for item in result["sections"][s]["items"]:
                    self.assertIn(item["markdown_form"], ("full", "do", "title", "cut"))
                    self.assertTrue(item["why"] and item["owner"]["sentences"] and item["action"]["sentences"] and item["change"])

    def test_height_estimate_follows_the_measured_text_metrics(self):
        fit = rules()["markdown"]["fit"]
        base = "**Focus 2027-01-01.**\n\n## Today\nJUDGMENT Nothing.\n"
        one = focus.estimate_height(base, fit)
        # p margin 16 (larger than the body's 8) + line 20 + (h2 margin 19.92 + h2 line 29 + 19.92)
        # + line 20 + p margin 16. Adjacent margins collapse to the larger one.
        self.assertAlmostEqual(one, 16 + 20 + 19.92 + 29 + 19.92 + 20 + 16, places=2)
        # one more short ordered-list line adds its margin above (16, as it follows a paragraph) and one line
        self.assertAlmostEqual(focus.estimate_height(base + "\n1. Short title\n", fit) - one, 16 + 20, places=2)
        # a long line wraps, so it is taller than a short one
        long_line = "\n" + "wordy " * 40 + "\n"
        self.assertGreater(focus.estimate_height(base + long_line, fit), one + 16 + 4 * fit["line_px"])
        self.assertEqual(len(fit["char_widths"]["regular"]), 95)
        self.assertEqual(len(fit["char_widths"]["bold"]), 95)

    def test_item_one_in_full_is_never_dropped_to_force_a_fit(self):
        # With a screen too short for item 1, the note is still written with item 1 in full and
        # says, in the JSON, that it does not fit. Required content is not cut to pass.
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-15",))
        cfg = rules()
        cfg["markdown"]["fit"]["max_height_px"] = 300
        with open(os.path.join(root, "focus_rules.yaml"), "w", encoding="utf-8") as fh:
            yaml.safe_dump(cfg, fh)
        result, md = self.focus(root, "2027-03-15")
        self.assertIs(result["markdown"]["fits_one_screen"], False)
        self.assertGreater(result["markdown"]["est_height_px"], 300)
        # v3 (G2): both Today items, not only item 1; and the later items are listed by title
        # rather than counted, since the note is over one screen either way.
        self.assertEqual(md.count("**Change:** JUDGMENT "), 2)
        self.assertEqual(md.count("**Why:** FACT "), 2)
        self.assertEqual(result["markdown"]["items_in_full"], 2)
        self.assertEqual(result["markdown"]["items_counted_only"], 0)
        self.assertEqual(result["markdown"]["items_with_do_line_only"], 0)
        self.assertEqual(result["markdown"]["items_as_title_only"],
                         len(result["sections"]["week"]["items"]) + len(result["sections"]["month"]["items"]))
        self.assertIn(focus.POINTER_LINE, md)

    def one_today(self):
        """The empty board's items with a single Today item, for testing the renderer alone."""
        result, _ = self.focus(self.root(), "2027-03-15")
        sections = {s: list(result["sections"][s]["items"]) for s in focus.SECTIONS}
        sections["week"].insert(0, sections["today"].pop())
        return result, sections

    def test_week_and_month_items_get_a_do_line_when_it_fits_and_the_note_says_where_the_rest_is(self):
        # G2: one Today item leaves room. Later items show title + one Do line, or more if it fits.
        result, sections = self.one_today()
        cfg = rules()
        text, forms, _, layout = focus.render_markdown("2027-03-15", result["headline"], sections, 0, None,
                                                       cfg["markdown"]["hard_cap_chars"], cfg["markdown"]["target_words"],
                                                       cfg["markdown"]["fit"])
        self.assertIs(layout["fits_one_screen"], True)
        self.assertEqual(forms[1], "full")
        later = [forms[n] for n in sorted(forms) if n > 1]
        self.assertEqual(len(later), 4)
        self.assertIn("do", later)
        self.assertNotIn("cut", later)
        for n in sorted(forms):
            block = re.split(r"(?m)^(?:\*\*)?%d\. " % n, text, maxsplit=1)[1].split("\n\n", 1)[0]
            got = re.findall(r"(?m)^\*\*(Why|Owner|Do|Change):\*\* (?:FACT|JUDGMENT) ", block)
            want = {"full": ["Why", "Owner", "Do", "Change"], "do": ["Do"], "title": []}[forms[n]]
            if forms[n] == "title":
                block = block.split("\n", 1)[0]
                got = re.findall(r"(Why|Owner|Do|Change):", block)
            self.assertEqual(got, want, (n, forms[n]))
        self.assertIn(focus.POINTER_LINE, text)
        self.assertIn("on the scoreboard and in the JSON", focus.POINTER_LINE)

    def test_layout_order_today_in_full_then_titles_then_do_lines_then_the_rest(self):
        result, sections = self.one_today()
        cfg = rules()

        def render(limit):
            return focus.render_markdown("2027-03-15", result["headline"], sections, 0, None, 5000, 10000,
                                         dict(cfg["markdown"]["fit"], max_height_px=limit))

        text, forms, _, layout = render(5000)
        self.assertTrue(all(f == "full" for f in forms.values()))      # unlimited room: everything in full
        self.assertNotIn(focus.POINTER_LINE, text)                     # nothing is elsewhere, so nothing to point to
        seen = set()
        for limit in (300, 500, 600, 660, 700, 760, 800, 844, 900, 1000, 1200):
            text, forms, _, layout = render(limit)
            self.assertEqual(forms[1], "full", limit)                  # never dropped, whatever the limit
            later = [forms[n] for n in sorted(forms) if n > 1]
            if not layout["fits_one_screen"]:                          # over either way: list every title, count none
                self.assertTrue(all(f == "title" for f in later), (limit, later))
            if "cut" in later:                                         # counting is only used when it makes the note fit,
                self.assertIs(layout["fits_one_screen"], True)         # only from the tail, and never beside extra detail
                self.assertEqual(later, sorted(later, key=lambda f: f == "cut"), (limit, later))
                self.assertFalse({"do", "full"} & set(later), (limit, later))
            if "full" in later:                                        # every Do line comes before any further detail
                self.assertNotIn("title", later, (limit, later))
            self.assertEqual(any(f != "full" for f in later), focus.POINTER_LINE in text, limit)
            seen.update(later)
        self.assertEqual(seen, {"title", "do", "full", "cut"})

    def test_every_sentence_is_tagged_and_every_item_has_four_parts(self):
        result, md = self.mixed()
        for s in focus.SECTIONS:
            for item in result["sections"][s]["items"]:
                parts = [item["why"], item["owner"]["sentences"], item["action"]["sentences"], item["change"]]
                for sentences in parts:
                    self.assertTrue(sentences, item["rule_id"])
                    for x in sentences:
                        self.assertIn(x["tag"], ("FACT", "JUDGMENT"))
                self.assertIn("FACT", [x["tag"] for x in item["why"]])
                self.assertIn(item["action"]["type"], focus.ACTION_TYPES)
                self.assertTrue(item["rule_id"])
        seen = 0
        for line in md.splitlines():
            m = re.match(r"^\*\*(Why|Owner|Do|Change):\*\* (.*)$", line)
            if m:
                seen += 1
                self.assertRegex(m.group(2), r"^(FACT|JUDGMENT) ")
        self.assertGreaterEqual(seen, 8)        # v3: two Today items, four labelled lines each
        self.assertNotRegex(md, r"(?m)^- (Why|Owner|Do|Change): ")

    def test_today_holds_only_items_jeff_acts_on_personally(self):
        result, _ = self.mixed()
        for item in result["sections"]["today"]["items"]:
            self.assertEqual(item["owner"]["jeff_role"], "personal")
            self.assertIn(item["owner"]["jeff_reason"], focus.JEFF_REASONS)

    def test_same_snapshot_gives_same_bytes_and_latest_is_newest(self):
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-14", "2027-03-15"))
        self.focus(root, "2027-03-15")
        path = os.path.join(root, "data", "focus", "2027-03-15.json")
        with open(path, "rb") as fh:
            first = fh.read()
        self.focus(root, "2027-03-15")
        with open(path, "rb") as fh:
            self.assertEqual(first, fh.read())
        self.focus(root, "2027-03-14")
        self.assertEqual(read_json(os.path.join(root, "data", "focus", "latest.json"))["focus_date"], "2027-03-15")


class NumberAuditTests(Case):
    def test_audit_passes_the_real_note_and_catches_an_invented_number(self):
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-15",))
        result, md = self.focus(root, "2027-03-15")
        snap = read_json(os.path.join(root, "data", "snapshots", "2027-03-15.json"))
        shown = self.shown(result)
        self.assertEqual(self.audit(md, snap, None, result), [])
        doctored = md.replace("## Today", "## Today\nFACT Fleet availability: 91.7% vs 98.5% floor.")
        problems = self.audit(doctored, snap, None, result)
        self.assertTrue(any("91.7" in p for p in problems), problems)
        doctored = md.replace("## Today", "## Today\nFACT As of 2031-01-01.")
        self.assertTrue(any("2031-01-01" in p for p in self.audit(doctored, snap, None, result)))
        self.assertTrue(shown)

    def shown(self, result):
        return [i for s in focus.SECTIONS for i in result["sections"][s]["items"]]

    def audit(self, md, snap, ctx, result):
        """Detail text of each problem found."""
        return [p["detail"] for p in focus.audit_numbers(md, snap, rules(), ctx, self.shown(result), result["headline"])]

    def test_a_number_from_another_metric_is_not_accepted_in_an_items_fact(self):
        # critic O-13: the audit used to accept any number found anywhere in the snapshot
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-15",))
        result, md = self.focus(root, "2027-03-15")
        snap = read_json(os.path.join(root, "data", "snapshots", "2027-03-15.json"))
        first = self.shown(result)[0]
        self.assertEqual(first["subject"]["metric_ids"], ["ops_on_time_deployments"])
        self.assertIn("37400000", json.dumps(snap))                     # the CARR target: in the snapshot...
        self.assertNotIn("37400000", json.dumps([m for m in snap["metrics"] if m["id"] == "ops_on_time_deployments"]))
        line = [l for l in md.splitlines() if l.startswith("**Why:** ")][0]
        doctored = md.replace(line, line.replace("**Why:** FACT ", "**Why:** FACT Target $37,400,000. FACT "))
        problems = self.audit(doctored, snap, None, result)
        self.assertTrue(any("37,400,000" in p and "note line for item 1" in p for p in problems), problems)
        # the same in the stored sentence that the scoreboard shows
        first["why"][0]["text"] += " Fleet is at 97.0%."
        self.assertIn("97", json.dumps(snap))
        problems = self.audit(md, snap, None, result)
        self.assertTrue(any("97.0" in p and "item 1 (" in p for p in problems), problems)

    def test_a_judgment_may_only_quote_numbers_from_the_rules(self):
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-15",))
        result, md = self.focus(root, "2027-03-15")
        snap = read_json(os.path.join(root, "data", "snapshots", "2027-03-15.json"))
        first = self.shown(result)[0]
        first["change"][0]["text"] += " Expect 33.3% by then."        # the item's own value, but in a JUDGMENT
        problems = self.audit(md, snap, None, result)
        self.assertTrue(any("33.3" in p and "JUDGMENT" in p for p in problems), problems)
        # the public wording of a problem never repeats the number that failed
        public = [p["public"] for p in focus.audit_numbers(md, snap, rules(), None, self.shown(result), result["headline"])]
        self.assertTrue(public)
        self.assertFalse(any(re.search(r"\d\d", p.split(")", 1)[-1]) for p in public), public)

    def test_headline_counts_are_checked_against_the_snapshot(self):
        root = self.root(context=True)
        result, md = self.focus(root, "2026-12-30")
        snap = read_json(os.path.join(root, "data", "snapshots", "2026-12-30.json"))
        self.assertEqual(self.audit(md, snap, focus.load_context(root), result), [])
        doctored = md.replace("27 of 27", "26 of 27")
        self.assertTrue(any("26" in p for p in self.audit(doctored, snap, focus.load_context(root), result)))

    def test_audit_checks_the_labelled_block_against_the_context_file(self):
        # v2: uses a state where the labelled line is in the note (the CRM item is item 1, in full)
        root = self.root(context=True, raw_dates=("2027-03-15",))
        with open(os.path.join(root, "manual", "deployments.csv"), "a", encoding="utf-8") as fh:
            fh.write("SYN-D1,SYNTHETIC Customer A,SYN Site 1,2027-02-01,2027-01-30,,,,,SYN Owner,2027-03-12\n")
        result, md = self.focus(root, "2027-03-15")
        self.assertEqual(self.shown(result)[0]["rule_id"], "L2-CRM-EXP")
        snap = read_json(os.path.join(root, "data", "snapshots", "2027-03-15.json"))
        ctx = focus.load_context(root)
        label = "Last checked Dec 21-28, 2026, not re-verified"
        # On this state the line does not fit the screen, so the engine left it out (S62 covers a
        # state where it fits). Put the engine's own labelled line on the note to test the audit.
        self.assertNotIn(label, md)
        line = focus.context_line(ctx, [self.shown(result)[0]])
        self.assertTrue(line.startswith(label + ": 65 expansion deals"))
        md += "\n" + line + "\n"
        rest = "\n".join(l for l in md.splitlines() if not l.startswith(label))
        for forbidden in ("65 expansion", "169", "55.8", "22.1", "3,394", "2,149", "797"):
            self.assertNotIn(forbidden, rest)
        self.assertEqual(self.audit(md, snap, ctx, result), [])
        doctored = md.replace("9 had units", "41 had units")
        self.assertTrue(any("41" in p for p in self.audit(doctored, snap, ctx, result)))

    def test_every_value_in_a_fact_is_the_snapshot_value(self):
        root = self.root(manual=ALL_MANUAL, raw_dates=("2027-03-15",))
        result, _ = self.focus(root, "2027-03-15")
        snap = {m["id"]: m for m in read_json(os.path.join(root, "data", "snapshots", "2027-03-15.json"))["metrics"]}
        checked = 0
        for s in focus.SECTIONS:
            for item in result["sections"][s]["items"]:
                if item["metric"] and item["metric"]["value"] is not None and item["basis"] == "measured":
                    m = snap[item["metric"]["id"]]
                    self.assertEqual(item["metric"]["value"], m["value"])
                    self.assertEqual(item["metric"]["source"], m["source"])
                    checked += 1
        self.assertGreater(checked, 2)


class CliTests(Case):
    def test_cli_writes_three_files_and_needs_a_snapshot(self):
        root = self.root()
        cmd = [sys.executable, os.path.join(APP, "focus.py"), "--date", "2026-12-30", "--root", root]
        missing = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)
        self.assertIn("Run snapshot.py", missing.stderr)
        self.assertFalse(os.path.exists(os.path.join(root, "data", "focus")))
        run(root, "2026-12-30")
        ok = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        for name in ("2026-12-30.md", "2026-12-30.json", "latest.json"):
            self.assertTrue(os.path.isfile(os.path.join(root, "data", "focus", name)), name)
        bad = subprocess.run(cmd[:3] + ["30/12/2026", "--root", root], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)

    def test_engine_code_has_no_way_to_send_anything(self):
        with open(os.path.join(APP, "focus.py"), encoding="utf-8") as fh:
            source = fh.read()
        for module in ("socket", "urllib", "http", "smtplib", "requests", "subprocess", "ftplib"):
            self.assertNotRegex(source, r"(?m)^\s*(import|from)\s+%s\b" % module)

    def test_self_check_failure_writes_a_note_that_says_so(self):
        # v2 (critic O-11): this test used to assert that nothing was written. A failed day then
        # looked like no run at all. Now a failure note is written and exit code stays 3.
        root = self.root(context=True)
        run(root, "2026-12-30")
        cfg = rules()
        cfg["markdown"]["hard_cap_chars"] = 40   # too small for any note
        with open(os.path.join(root, "focus_rules.yaml"), "w", encoding="utf-8") as fh:
            yaml.safe_dump(cfg, fh)
        out = subprocess.run([sys.executable, os.path.join(APP, "focus.py"), "--date", "2026-12-30", "--root", root],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 3)
        self.assertIn("SELF-CHECK FAILED", out.stderr)
        folder = os.path.join(root, "data", "focus")
        with open(os.path.join(folder, "2026-12-30.md"), encoding="utf-8") as fh:
            md = fh.read()
        self.assertIn("could not be produced", md)
        self.assertIn("Why it failed:", md)
        self.assertIn("not as a quiet day", md)
        self.assertNotIn("## Today", md)
        self.assertNotRegex(md, r"(?m)^(\*\*)?\d+\. ")
        for name in ("2026-12-30.json", "latest.json"):
            failed = read_json(os.path.join(folder, name))
            self.assertIs(failed["failed"], True)
            self.assertIs(failed["quiet"], False)
            self.assertIsNone(failed["constraint_of_the_day"])
            self.assertTrue(failed["failure"]["reasons"])
            self.assertEqual([len(failed["sections"][s]["items"]) for s in focus.SECTIONS], [0, 0, 0])
            self.assertIs(failed["sends_anything"], False)
            self.assertEqual(failed["markdown"]["text"], md)

    def test_failure_note_does_not_repeat_the_number_that_failed(self):
        root = self.root()
        run(root, "2026-12-30")
        problems = [focus.problem("item 1 (L1-LATE): a number in a FACT sentence has no traceable origin",
                                  "item 1 (L1-LATE): number 91.7 in a FACT sentence is not in the metric(s) this item cites")]
        failed, md = focus.build_failure(root, "2026-12-30", problems)
        self.assertNotIn("91.7", md)
        self.assertIn("a number in a FACT sentence has no traceable origin", md)
        self.assertIn("91.7", failed["failure"]["problems_detail"][0])
        self.assertEqual(failed["failure"]["reasons"], ["item 1 (L1-LATE): a number in a FACT sentence has no traceable origin"])


class ClipTests(unittest.TestCase):
    """critic O-11: free text was cut at a fixed character, which could cut a number in half."""

    def test_short_text_is_untouched(self):
        self.assertEqual(focus.clip("synthetic slip"), "synthetic slip")
        self.assertEqual(focus.clip("  two   spaces "), "two spaces")
        self.assertEqual(focus.clip("x" * 60), "x" * 60)

    def test_cut_falls_between_words(self):
        text = "Casting supplier slipped again; landed cost is now 1250000 dollars for the lot"
        self.assertEqual(focus.clip(text), "Casting supplier slipped again; landed cost is now...")
        self.assertNotIn("125000.", focus.clip(text))

    def test_spaced_number_is_kept_whole_or_dropped_whole(self):
        text = "Three builds wait and the exposure this quarter is 1 250 000 dollars"
        self.assertEqual(focus.clip(text), "Three builds wait and the exposure this quarter is...")
        self.assertEqual(focus.clip("Exposure 1 250 000 dollars across the three builds waiting on castings"),
                         "Exposure 1 250 000 dollars across the three builds...")

    def test_no_clipped_text_ever_ends_inside_a_number(self):
        words = ["cost", "1250000", "by", "2027-04-18", "of", "3.75", "units", "12,500", "x", "45%", "late"]
        for start in range(len(words)):
            for limit in range(8, 70):
                text = " ".join(words[start:] + words[:start]) * 2
                out = focus.clip(text, limit)
                self.assertLessEqual(len(out), max(limit, 3), (text, limit))
                if out.endswith("..."):
                    kept = out[:-3].split(" ") if out[:-3] else []
                    self.assertEqual(kept, text.split(" ")[:len(kept)], (text, limit, out))

    def test_one_long_word(self):
        self.assertEqual(focus.clip("1234567890" * 8, 20), "...")
        self.assertEqual(focus.clip("a" * 80, 20), "a" * 17 + "...")


class UntestedQueryTests(Case):
    def test_fact_says_untested_query_when_the_value_comes_from_one(self):
        result, md = self.mixed()
        seen = 0
        for s in focus.SECTIONS:
            for item in result["sections"][s]["items"]:
                m = item["metric"]
                if not m or m["value"] is None:
                    continue
                first = [x for x in item["why"] if x["tag"] == "FACT"][0]
                from_query = m["source"].startswith("SYNTHETIC TEST FIXTURE") and m["id"] != "sd_fleet_availability"
                self.assertEqual("untested query" in first["text"], from_query, item["rule_id"])
                self.assertEqual("untested query" in (first.get("md") or first["text"]), from_query, item["rule_id"])
                seen += from_query
        self.assertGreater(seen, 0)


if __name__ == "__main__":
    unittest.main()
