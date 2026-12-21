import unittest
from loglens_mcp.core import *
class Summary(unittest.TestCase):
    def test_families_and_lines(self):
        lines=["src/app.ts(4,8): error TS2322: Type mismatch","src/app.ts(4,8): error TS2322: Type mismatch","FAILED tests/test_a.py::test_a - AssertionError: no","FAIL src/test.js (2 s)","> Task :app:compileDebugKotlin FAILED","error • Wrong value • lib/app.dart:4:8 • invalid_assignment","unknown continuation", "", "BUILD FAILED in 3s"]
        result=summarize("\n".join(lines))
        self.assertEqual(result["coverage"]["input_lines"],9)
        self.assertEqual(result["coverage"]["diagnostic_lines"],6)
        self.assertEqual(result["diagnostics"][0]["lines"],[1,2])
        self.assertEqual(result["diagnostics"][0]["count"],2)
        self.assertEqual(result["unknown"][0]["line"],7)
        self.assertEqual(result["status"],"diagnostics_detected")
    def test_go_and_rust_diagnostics(self):
        result=summarize("\n".join([
            "error[E0382]: borrow of moved value",
            "  --> src/main.rs:4:5",
            "warning: unused variable",
            "--- FAIL: TestRenew/subcase (0.00s)",
            "--- PASS: TestOther (0.00s)",
        ]),True)
        self.assertEqual(result["status"],"diagnostics_detected")
        self.assertEqual(result["coverage"]["error_lines"],2)
        self.assertEqual(result["coverage"]["warning_lines"],1)
        self.assertEqual([(d["family"],d["lines"]) for d in result["diagnostics"]],
                         [("rust",[1]),("go",[4]),("rust",[3])])
        self.assertEqual(result["diagnostics"][0]["code"],"E0382")
        self.assertEqual(result["diagnostics"][1]["location"],"TestRenew/subcase")
        self.assertEqual([x["line"] for x in result["unknown"]],[2,5])

    def test_never_clean_incomplete(self):
        for text in ("unknown","", "BUILD SUCCESSFUL in 3s\nunknown"):
            self.assertEqual(summarize(text,True)["status"],"incomplete")
        self.assertEqual(summarize("BUILD SUCCESSFUL in 3s",False)["status"],"incomplete")
        self.assertEqual(summarize("BUILD SUCCESSFUL in 3s",True)["status"],"no_recognized_diagnostics")
    def test_budget_metrics(self):
        text="\n".join(["FAILED tests/test_one.py::test_one - AssertionError"]*500+["unrecognized "+str(i) for i in range(200)])
        result=summarize(text,max_chars=1600)
        raw=serialize(result)
        self.assertLessEqual(len(raw),1600)
        self.assertEqual(result["size"]["output_chars"],len(raw))
        self.assertEqual(result["size"]["output_utf8_bytes"],len(raw.encode()))
        self.assertEqual(result["size"]["char_reduction"],len(text)-len(raw))
        self.assertEqual(result["diagnostics"][0]["count"],500)
        self.assertEqual(result["omitted"]["line_numbers"],488)
        self.assertGreater(result["omitted"]["unknown_lines"],0)
        self.assertTrue(result["coverage"]["incomplete"])
    def test_exact_and_escaped(self):
        s=summarize("FAIL abc.js\nFAIL abc.js\nFAIL abc.js different\n\x1b[31mFAIL x.js\x1b[0m\nother\x07")
        self.assertEqual(len(s["diagnostics"]),3)
        self.assertIn("\\x07",s["unknown"][0]["excerpt"])
    def test_failure_summary_and_bounds(self):
        self.assertEqual(summarize("===== 2 failed, 1 passed in 1s =====",True)["status"],"diagnostics_detected")
        for value in ("a"*262145,"\n"*10001):
            with self.assertRaises(ValueError): summarize(value)
        with self.assertRaises(ValueError): summarize("x",max_chars=999)
        self.assertTrue(summarize("x"*1000,True)["coverage"]["incomplete"])
    def test_coverage_totals(self):
        r=summarize("FAIL a.js\nFAIL b.js\nnoise\nnoise\nBUILD SUCCESSFUL in 1s",True,1000)
        c=r["coverage"]
        self.assertEqual(sum(c[k] for k in ("blank_lines","summary_lines","unknown_lines","diagnostic_lines")),c["input_lines"])
        self.assertEqual(sum(d["count"] for d in r["diagnostics"])+r["omitted"]["diagnostic_lines"],c["diagnostic_lines"])
        self.assertEqual(len(r["unknown"])+r["omitted"]["unknown_lines"],c["unknown_lines"])

    def test_summary_must_show_pass_evidence(self):
        self.assertEqual(summarize("Tests: 3 total",True)["status"],"incomplete")
        self.assertEqual(summarize("===== 1 passed, 2 warnings in 0s =====",True)["status"],"diagnostics_detected")
