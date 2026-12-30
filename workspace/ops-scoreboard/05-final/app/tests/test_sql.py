import os
import re
import unittest

from helpers import APP, snapshot

D = snapshot.load_dictionary(APP)
QDIR = os.path.join(APP, "queries")

FORBIDDEN = ("INSERT", "UPDATE", "DELETE", "MERGE", "UPSERT", "REPLACE", "CREATE", "ALTER", "DROP", "TRUNCATE",
             "GRANT", "REVOKE", "CALL", "EXECUTE", "EXEC", "COPY", "PUT", "GET", "REMOVE", "USE", "SET", "UNSET",
             "BEGIN", "COMMIT", "ROLLBACK", "UNDROP", "COMMENT", "DECLARE", "INTO")
BANNED_OBJECTS = ("ODOO", "POWERBI", "POWER_BI", "SUPERSET.CHURN", "SUPERSET.DEPLOYMENTS", "IN_ROTATION")
# Names given in source prompt section 3. Anything else must be a TODO_UNVERIFIED_ placeholder.
KNOWN_TABLES = {"RAW.SUPABASE_CRM.OPPORTUNITIES", "RAW.SUPABASE_CRM.OPPORTUNITY_LINES", "RAW.SUPABASE_PURCHASING.AVL",
                "RAW.SUPABASE_PURCHASING.ITEM_PLANNING_PARAMETERS", "RAW.SUPABASE_PURCHASING.PO_LINE_DISTRIBUTIONS"}
KNOWN_COLUMNS = {"UNITS", "PRODUCT_ID", "TARGET_SHIP_ON", "FACILITY_ID"}


def strip_comments(sql):
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def strip_strings(sql):
    return re.sub(r"'[^']*'", "''", sql)


def files():
    return sorted(f for f in os.listdir(QDIR) if f.endswith(".sql"))


class SqlTests(unittest.TestCase):
    def test_one_file_per_query_metric_and_no_strays(self):
        expected = sorted(m["id"] + ".sql" for m in D["metrics"] if m["query"])
        self.assertEqual(files(), expected)
        self.assertTrue(expected)

    def test_each_file_is_one_read_only_select(self):
        for name in files():
            with open(os.path.join(QDIR, name), encoding="utf-8") as fh:
                raw = fh.read()
            body = strip_strings(strip_comments(raw)).strip()
            self.assertTrue(body, name)
            self.assertNotIn(";", body.rstrip(";"), "%s: more than one statement" % name)
            self.assertRegex(body, r"(?is)^select\b", "%s must start with SELECT" % name)
            for word in FORBIDDEN:
                self.assertIsNone(re.search(r"\b%s\b" % word, body, flags=re.I), "%s contains %s" % (name, word))
            self.assertEqual(body.count("("), body.count(")"), name)

    def test_banned_objects_never_appear(self):
        for name in files():
            with open(os.path.join(QDIR, name), encoding="utf-8") as fh:
                text = fh.read().upper()
            for b in BANNED_OBJECTS:
                self.assertNotIn(b, text, name)

    def test_only_given_tables_and_columns_or_marked_placeholders(self):
        for name in files():
            with open(os.path.join(QDIR, name), encoding="utf-8") as fh:
                raw = fh.read()
            body = strip_strings(strip_comments(raw))
            for table in re.findall(r"(?i)\b(?:from|join)\s+([A-Za-z_][\w.]*)", body):
                self.assertIn(table.upper(), KNOWN_TABLES, "%s: table %s" % (name, table))
            # columns are always written alias.COLUMN with a one-letter alias
            for alias, col in re.findall(r"\b([a-z])\.([A-Za-z_]\w*)", body):
                if alias == "x":  # derived-table aliases defined inside the same query
                    continue
                self.assertTrue(col in KNOWN_COLUMNS or col.startswith("TODO_UNVERIFIED_"),
                                "%s: column %s is neither given in section 3 nor a placeholder" % (name, col))

    def test_placeholders_are_declared_and_the_metric_is_marked_unverified(self):
        by_query = {m["query"]: m for m in D["metrics"] if m["query"]}
        for name in files():
            with open(os.path.join(QDIR, name), encoding="utf-8") as fh:
                raw = fh.read()
            m = by_query["queries/" + name]
            if "TODO_UNVERIFIED_" in strip_comments(raw):
                self.assertIn("-- TODO(column unverified):", raw, name)
                self.assertEqual(m["status"], "partial", name)
                self.assertIs(m["query_verified"], False, name)
                self.assertIs(m["tested"], False, name)

    def test_query_returns_the_fields_the_loader_reads(self):
        for m in D["metrics"]:
            if not m["query"]:
                continue
            with open(os.path.join(APP, m["query"]), encoding="utf-8") as fh:
                body = strip_comments(fh.read())
            comp = m["compute"]
            needed = [comp[k] for k in ("field", "numerator", "denominator") if k in comp]
            needed += list((comp.get("coverage_fields") or {}).values()) + ["source_freshness"]
            for field in needed:
                self.assertRegex(body, r"(?i)\bAS\s+%s\b" % re.escape(field), "%s: no column aliased %s" % (m["id"], field))


if __name__ == "__main__":
    unittest.main()
