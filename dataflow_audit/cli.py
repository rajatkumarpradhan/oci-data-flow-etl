"""Command line entry point: ``python -m dataflow_audit.cli samples/application.json``."""

from __future__ import annotations

import argparse
import json
import sys

from .checks import AuditPolicy, audit_deployment
from .model import SpecError, load_deployment

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dataflow-audit",
        description="Check an OCI Data Flow application and run definition before it is deployed.",
    )
    parser.add_argument("descriptor", help="deployment descriptor JSON")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument(
        "--allow-public-egress",
        action="store_true",
        help="do not require a private endpoint (development tenancies only)",
    )
    parser.add_argument("--max-duration-ceiling", type=int, default=1440, metavar="MINUTES")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.max_duration_ceiling <= 0:
        parser.error("--max-duration-ceiling must be positive")
    try:
        deployment = load_deployment(args.descriptor)
    except SpecError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    policy = AuditPolicy(
        require_private_endpoint=not args.allow_public_egress,
        max_duration_ceiling_minutes=args.max_duration_ceiling,
    )
    report = audit_deployment(deployment, policy)
    counts = report.severity_counts()

    if args.format == "json":
        print(
            json.dumps(
                {
                    "application": deployment.application.display_name,
                    "findings": [
                        {"code": finding.code, "severity": finding.severity, "subject": finding.subject, "detail": finding.detail}
                        for finding in report.findings
                    ],
                    "severity": counts,
                    "blocking": report.blocking,
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        print(f"application         {deployment.application.display_name}")
        print(f"spark version       {deployment.application.spark_version}")
        print(f"executors           {deployment.application.num_executors} x {deployment.application.executor_shape}")
        print(
            f"findings            {len(report.findings)} "
            f"(critical {counts['critical']}, high {counts['high']}, medium {counts['medium']}, low {counts['low']})"
        )
        print("")
        for finding in report.findings:
            print(f"[{finding.severity:>8}] {finding.code:<32} {finding.subject:<11} {finding.detail}")

    return EXIT_FINDINGS if report.blocking else EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
