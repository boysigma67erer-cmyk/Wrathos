# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests for tools/devices.py: the evidence gate behind 'never advertise a device as supported without testing'."""
import copy
import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import devices   # noqa: E402

TODAY = datetime.date(2026, 12, 13)
HW = {c: "pass" for c in devices.HARDWARE}


def report(kind, date="2026-12-01", result="pass", **kw):
    r = {"kind": kind, "date": date, "tester": "someone", "build_id": "wrathos-0.1-abc", "result": result,
         "evidence": "https://example.invalid/log"}
    r.update(kw)
    return r


def base(status="candidate", **kw):
    r = {"id": "acme-x1", "vendor": "Acme", "model": "X1", "codename": None, "soc": None, "launched_android": None,
         "status": status, "facts": {"treble": True}, "sources": [{"title": "t", "url": "https://example.invalid/s"}],
         "tests": [], "maintainer": None, "notes": "n"}
    r.update(kw)
    return r


def supported():
    return base("supported", maintainer="Jane Maintainer", tests=[report("build-boot"), report("hardware", hardware=dict(HW)), report("ota"), report("recovery")])


class Gate(unittest.TestCase):
    def bad(self, rec, needle):
        errs = devices.validate(rec, today=TODAY)
        self.assertTrue(any(needle in e for e in errs), f"expected a problem mentioning {needle!r}, got {errs}")

    def test_candidate_needs_no_evidence(self):
        self.assertEqual(devices.validate(base("candidate", sources=[]), today=TODAY), [])

    def test_researched_needs_a_source(self):
        self.bad(base("researched", sources=[]), "at least one source")
        self.assertEqual(devices.validate(base("researched"), today=TODAY), [])

    def test_boot_statuses_need_a_boot_report(self):
        self.bad(base("gsi-booted"), "'gsi-boot' test report")
        self.bad(base("build-booted"), "'build-boot' test report")
        self.assertEqual(devices.validate(base("gsi-booted", tests=[report("gsi-boot")]), today=TODAY), [])
        self.assertEqual(devices.validate(base("build-booted", tests=[report("build-boot")]), today=TODAY), [])

    def test_a_gsi_boot_does_not_prove_a_build_boots(self):
        self.bad(base("build-booted", tests=[report("gsi-boot")]), "'build-boot' test report")

    def test_report_fields_are_mandatory_and_checked(self):
        for kw, needle in (({"tester": ""}, "tester"), ({"build_id": ""}, "build_id"), ({"evidence": "trust me"}, "evidence"),
                           ({"date": "2026-13-45"}, "date"), ({"date": "2027-01-01"}, "future"), ({"result": "maybe"}, "result")):
            with self.subTest(kw=kw):
                self.bad(base("build-booted", tests=[report("build-boot", **kw)]), needle)

    def test_sha256_evidence_is_accepted(self):
        self.assertEqual(devices.validate(base("build-booted", tests=[report("build-boot", evidence="a" * 64)]), today=TODAY), [])

    def test_hardware_tested_requires_every_component_to_pass(self):
        ok = base("hardware-tested", tests=[report("build-boot"), report("hardware", hardware=dict(HW))])
        self.assertEqual(devices.validate(ok, today=TODAY), [])
        for state in ("untested", "fail"):
            hw = dict(HW); hw["camera"] = state
            self.bad(base("hardware-tested", tests=[report("build-boot"), report("hardware", hardware=hw)]), "camera")
        hw = dict(HW); del hw["wifi"]
        self.bad(base("hardware-tested", tests=[report("build-boot"), report("hardware", hardware=hw)]), "wifi")

    def test_not_applicable_only_where_allowed(self):
        hw = dict(HW); hw["cellular"] = "n/a"; hw["gps"] = "n/a"
        self.assertEqual(devices.validate(base("hardware-tested", tests=[report("build-boot"), report("hardware", hardware=hw)]), today=TODAY), [])
        hw = dict(HW); hw["display"] = "n/a"
        self.bad(base("hardware-tested", tests=[report("build-boot"), report("hardware", hardware=hw)]), "display cannot be n/a")

    def test_supported_needs_everything(self):
        self.assertEqual(devices.validate(supported(), today=TODAY), [])
        for drop, needle in (("ota", "'ota'"), ("recovery", "'recovery'"), ("build-boot", "'build-boot'"), ("hardware", "'hardware'")):
            r = supported(); r["tests"] = [t for t in r["tests"] if t["kind"] != drop]
            with self.subTest(drop=drop):
                self.bad(r, needle)
        r = supported(); r["maintainer"] = None
        self.bad(r, "maintainer")
        r = supported(); r["sources"] = []
        self.bad(r, "source")

    def test_a_newer_failing_report_withdraws_support(self):
        r = supported(); r["tests"].append(report("ota", date="2026-12-10", result="fail"))
        self.bad(r, "latest 'ota' report to pass")

    def test_an_older_failure_does_not_block_a_newer_pass(self):
        r = supported(); r["tests"].append(report("ota", date="2026-11-01", result="fail"))
        self.assertEqual(devices.validate(r, today=TODAY), [])

    def test_unknown_fields_and_bad_values_are_rejected(self):
        r = base(); r["suported"] = True
        self.bad(r, "unknown field")
        self.bad(base(facts={"treble": "yes"}), "true, false or null")
        self.bad(base(facts={"magic": True}), "facts may only contain")
        self.bad(base(status="stable"), "status must be one of")
        self.bad(base(id="Bad ID"), "id must be")

    def test_file_name_must_match_id(self):
        errs = devices.validate(base(), filename="devices/other-name.json", today=TODAY)
        self.assertTrue(any("must equal the id" in e for e in errs))


class Matrix(unittest.TestCase):
    def test_only_supported_devices_get_a_support_claim(self):
        recs = [(Path("a.json"), supported()), (Path("b.json"), base("hardware-tested", id="b"))]
        t = devices.matrix(recs)
        self.assertIn("**yes**", t.splitlines()[2])
        self.assertEqual(t.count("**yes**"), 1)

    def test_empty_registry_says_so(self):
        self.assertIn("no devices registered", devices.matrix([]))

    def test_check_detects_stale_matrix_and_accepts_current(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / "dev").mkdir()
            (d / "dev" / "acme-x1.json").write_text(json.dumps(base()))
            doc = d / "doc.md"; doc.write_text(f"x\n{devices.BEGIN}\nold table\n{devices.END}\n")
            _, problems = devices.check(d / "dev", doc, TODAY)
            self.assertTrue(any("out of date" in p for p in problems))
            doc.write_text(devices.render_doc(doc.read_text(), devices.matrix(devices.load_all(d / "dev"))))
            _, problems = devices.check(d / "dev", doc, TODAY)
            self.assertEqual(problems, [])

    def test_duplicate_ids_are_reported(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for n in ("acme-x1", "acme-x2"):
                r = base(); (d / f"{n}.json").write_text(json.dumps(r))
            _, problems = devices.check(d, d / "none.md", TODAY)
            self.assertTrue(any("duplicate id" in p for p in problems))


class Shipped(unittest.TestCase):
    def test_the_real_registry_and_matrix_are_valid_and_current(self):
        _, problems = devices.check()
        self.assertEqual(problems, [])

    def test_no_shipped_device_claims_more_than_candidate_or_researched_without_evidence(self):
        for _, r in devices.load_all():
            if r["status"] in ("gsi-booted", "build-booted", "hardware-tested", "supported"):
                self.assertTrue(r["tests"], f"{r['id']} claims {r['status']} with no test reports")


if __name__ == "__main__":
    unittest.main(verbosity=1)
