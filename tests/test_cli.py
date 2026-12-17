"""Tests for the Data Flow audit CLI."""

import contextlib
import io
import json
import os
import unittest

from dataflow_audit.cli import EXIT_FINDINGS, EXIT_OK, EXIT_USAGE, main

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "..", "samples")
GOOD = os.path.join(SAMPLES, "application.json")
BROKEN = os.path.join(SAMPLES, "application-broken.json")


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def test_a_clean_descriptor_exits_zero(self):
        code, output, _ = run([GOOD])
        self.assertEqual(code, EXIT_OK)
        self.assertIn("findings            0", output)

    def test_a_broken_descriptor_exits_one(self):
        code, output, _ = run([BROKEN])
        self.assertEqual(code, EXIT_FINDINGS)
        self.assertIn("UNSUPPORTED_LANGUAGE", output)

    def test_json_output_lists_every_finding(self):
        code, output, _ = run([BROKEN, "--format", "json"])
        self.assertEqual(code, EXIT_FINDINGS)
        payload = json.loads(output)
        self.assertEqual(payload["application"], "legacy-orders-rollup")
        self.assertTrue(payload["blocking"])
        self.assertEqual(payload["severity"]["critical"], 2)
        self.assertGreaterEqual(len(payload["findings"]), 10)

    def test_public_egress_can_be_allowed(self):
        # the broken descriptor is missing a private endpoint; the flag removes
        # only that finding, so the run still fails for other reasons
        _, output, _ = run([BROKEN, "--format", "json", "--allow-public-egress"])
        payload = json.loads(output)
        self.assertNotIn("MISSING_PRIVATE_ENDPOINT", [finding["code"] for finding in payload["findings"]])

    def test_a_missing_descriptor_exits_with_usage(self):
        code, output, err = run(["/nonexistent/descriptor.json"])
        self.assertEqual(code, EXIT_USAGE)
        self.assertEqual(output, "")
        self.assertIn("descriptor not found", err)

    def test_a_non_positive_ceiling_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main([GOOD, "--max-duration-ceiling", "0"])
        self.assertEqual(caught.exception.code, EXIT_USAGE)


if __name__ == "__main__":
    unittest.main()
