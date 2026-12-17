"""Tests for the Data Flow audit rules."""

import copy
import json
import os
import unittest

from dataflow_audit.checks import (
    AuditPolicy,
    audit_application,
    audit_deployment,
    audit_run,
)
from dataflow_audit.model import Application, Deployment, Run, SpecError, load_deployment

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "..", "samples")

BASE = {
    "display_name": "daily-sales-curation",
    "language": "PYTHON",
    "spark_version": "3.5.0",
    "file_uri": "oci://artifacts@ns/apps/curate.py",
    "driver_shape": "VM.Standard.E4.Flex",
    "driver_shape_config": {"ocpus": 1, "memory_in_gbs": 16},
    "executor_shape": "VM.Standard.E4.Flex",
    "executor_shape_config": {"ocpus": 2, "memory_in_gbs": 32},
    "num_executors": 4,
    "logs_bucket_uri": "oci://logs@ns/logs/app",
    "warehouse_bucket_uri": "oci://warehouse@ns/wh",
    "private_endpoint_id": "ocid1.dataflowprivateendpoint.oc1..example",
    "max_duration_in_minutes": 90,
    "arguments": ["--run-date", "${run_date}"],
    "parameters": [{"name": "run_date", "value": "2026-12-18"}],
}


def application(**overrides):
    raw = copy.deepcopy(BASE)
    raw.update(overrides)
    return Application.from_dict(raw)


def codes(findings):
    return sorted(finding.code for finding in findings)


class CleanApplicationTest(unittest.TestCase):
    def test_a_complete_definition_has_no_findings(self):
        self.assertEqual(audit_application(application(), AuditPolicy()), [])

    def test_the_sample_descriptor_is_clean(self):
        deployment = load_deployment(os.path.join(SAMPLES, "application.json"))
        report = audit_deployment(deployment)
        self.assertEqual(report.findings, ())
        self.assertFalse(report.blocking)

    def test_the_broken_sample_descriptor_reports_every_problem(self):
        deployment = load_deployment(os.path.join(SAMPLES, "application-broken.json"))
        report = audit_deployment(deployment)
        self.assertTrue(report.blocking)
        self.assertEqual(
            report.codes().count("MISSING_SHAPE_CONFIG"),
            2,
        )
        for expected in (
            "UNSUPPORTED_SPARK_VERSION",
            "UNSUPPORTED_LANGUAGE",
            "NON_OCI_URI",
            "MISSING_LOGS_BUCKET",
            "EXECUTOR_COUNT_OUT_OF_RANGE",
            "SHAPE_FAMILY_MISMATCH",
            "RUN_TOO_LONG",
            "MISSING_PRIVATE_ENDPOINT",
            "UNDEFINED_PLACEHOLDER",
            "UNKNOWN_RUN_TYPE",
            "IDLE_TIMEOUT_ON_NON_SESSION_RUN",
        ):
            self.assertIn(expected, report.codes())


class ApplicationRuleTest(unittest.TestCase):
    def test_unsupported_spark_version(self):
        self.assertEqual(codes(audit_application(application(spark_version="2.4.4"), AuditPolicy())), ["UNSUPPORTED_SPARK_VERSION"])

    def test_unsupported_language(self):
        self.assertEqual(codes(audit_application(application(language="JAVA"), AuditPolicy())), ["UNSUPPORTED_LANGUAGE"])

    def test_language_and_file_extension_must_agree(self):
        findings = audit_application(application(file_uri="oci://artifacts@ns/apps/curate.jar"), AuditPolicy())
        self.assertEqual(codes(findings), ["FILE_LANGUAGE_MISMATCH"])
        self.assertEqual(findings[0].severity, "high")

    def test_scala_accepts_a_jar(self):
        findings = audit_application(application(language="SCALA", file_uri="oci://artifacts@ns/apps/curate.jar"), AuditPolicy())
        self.assertEqual(findings, [])

    def test_public_uri_is_critical(self):
        findings = audit_application(application(file_uri="https://objectstorage.example.com/o/curate.py"), AuditPolicy())
        self.assertEqual(codes(findings), ["NON_OCI_URI"])
        self.assertEqual(findings[0].severity, "critical")

    def test_missing_logs_bucket(self):
        self.assertEqual(codes(audit_application(application(logs_bucket_uri=""), AuditPolicy())), ["MISSING_LOGS_BUCKET"])

    def test_shared_log_and_warehouse_bucket(self):
        findings = audit_application(application(warehouse_bucket_uri=BASE["logs_bucket_uri"]), AuditPolicy())
        self.assertEqual(codes(findings), ["SHARED_LOG_WAREHOUSE_BUCKET"])

    def test_executor_count_out_of_range(self):
        self.assertEqual(codes(audit_application(application(num_executors=0), AuditPolicy())), ["EXECUTOR_COUNT_OUT_OF_RANGE"])
        self.assertEqual(codes(audit_application(application(num_executors=257), AuditPolicy())), ["EXECUTOR_COUNT_OUT_OF_RANGE"])

    def test_large_fleet_is_only_a_review_flag(self):
        findings = audit_application(application(num_executors=128), AuditPolicy())
        self.assertEqual(codes(findings), ["LARGE_EXECUTOR_FLEET"])
        self.assertEqual(findings[0].severity, "low")

    def test_shape_family_mismatch(self):
        findings = audit_application(application(executor_shape="VM.Standard3.Flex"), AuditPolicy())
        self.assertEqual(codes(findings), ["SHAPE_FAMILY_MISMATCH"])

    def test_flexible_shape_needs_a_config(self):
        findings = audit_application(application(driver_shape_config=None), AuditPolicy())
        self.assertEqual(codes(findings), ["MISSING_SHAPE_CONFIG"])

    def test_fixed_shape_ignores_its_config(self):
        findings = audit_application(
            application(driver_shape="VM.Standard2.1", executor_shape="VM.Standard2.1"),
            AuditPolicy(),
        )
        self.assertEqual(codes(findings), ["SHAPE_CONFIG_ON_FIXED_SHAPE", "SHAPE_CONFIG_ON_FIXED_SHAPE"])

    def test_unbounded_run(self):
        self.assertEqual(codes(audit_application(application(max_duration_in_minutes=None), AuditPolicy())), ["UNBOUNDED_RUN"])

    def test_duration_ceiling(self):
        findings = audit_application(application(max_duration_in_minutes=2880), AuditPolicy())
        self.assertEqual(codes(findings), ["RUN_TOO_LONG"])

    def test_private_endpoint_can_be_waived(self):
        findings = audit_application(
            application(private_endpoint_id=""),
            AuditPolicy(require_private_endpoint=False),
        )
        self.assertEqual(findings, [])

    def test_private_endpoint_is_required_by_default(self):
        findings = audit_application(application(private_endpoint_id=""), AuditPolicy())
        self.assertEqual(codes(findings), ["MISSING_PRIVATE_ENDPOINT"])

    def test_undefined_placeholder(self):
        findings = audit_application(application(arguments=["--window", "${window_days}"]), AuditPolicy())
        self.assertEqual(codes(findings), ["UNDEFINED_PLACEHOLDER", "UNUSED_PARAMETER"])
        self.assertIn("window_days", findings[0].detail)

    def test_unused_parameter(self):
        findings = audit_application(
            application(parameters=[{"name": "run_date", "value": "x"}, {"name": "region", "value": "y"}]),
            AuditPolicy(),
        )
        self.assertEqual(codes(findings), ["UNUSED_PARAMETER"])
        self.assertIn("region", findings[0].detail)


class RunRuleTest(unittest.TestCase):
    def test_unknown_run_type(self):
        findings = audit_run(Run(display_name="r", run_type="STREAMING", max_duration_in_minutes=60), application())
        self.assertEqual(codes(findings), ["UNKNOWN_RUN_TYPE"])

    def test_run_name_limit(self):
        findings = audit_run(Run(display_name="x" * 120, max_duration_in_minutes=60), application())
        self.assertEqual(codes(findings), ["RUN_NAME_TOO_LONG"])

    def test_run_without_any_timeout(self):
        findings = audit_run(Run(display_name="r"), application(max_duration_in_minutes=None))
        self.assertEqual(codes(findings), ["RUN_WITHOUT_TIMEOUT"])

    def test_idle_timeout_only_on_session_runs(self):
        findings = audit_run(Run(display_name="r", idle_timeout_in_minutes=30, run_type="BATCH"), application())
        self.assertEqual(codes(findings), ["IDLE_TIMEOUT_ON_NON_SESSION_RUN"])

    def test_session_run_accepts_an_idle_timeout(self):
        findings = audit_run(Run(display_name="r", idle_timeout_in_minutes=30, run_type="SESSION"), application())
        self.assertEqual(findings, [])


class DescriptorTest(unittest.TestCase):
    def test_missing_required_field_is_a_spec_error(self):
        raw = copy.deepcopy(BASE)
        del raw["spark_version"]
        with self.assertRaises(SpecError):
            Application.from_dict(raw)

    def test_descriptor_without_application_block_is_rejected(self):
        with self.assertRaises(SpecError):
            Deployment.from_dict({"run": {}})

    def test_missing_file_is_a_spec_error(self):
        with self.assertRaises(SpecError):
            load_deployment("/nonexistent/descriptor.json")

    def test_parameter_without_a_name_is_rejected(self):
        with self.assertRaises(SpecError):
            Application.from_dict({**BASE, "parameters": [{"value": "x"}]})

    def test_language_is_normalised_to_upper_case(self):
        self.assertEqual(application(language="python").language, "PYTHON")

    def test_run_block_is_optional(self):
        self.assertIsNone(Deployment.from_dict({"application": BASE}).run)

    def test_round_trip_through_json(self):
        deployment = Deployment.from_dict(json.loads(json.dumps({"application": BASE})))
        self.assertEqual(deployment.application.num_executors, 4)


if __name__ == "__main__":
    unittest.main()
