"""The audit rules for a Data Flow deployment descriptor."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import Application, Deployment, Finding, Run

SUPPORTED_SPARK_VERSIONS = ("3.2.1", "3.3.0", "3.4.0", "3.5.0")
SUPPORTED_LANGUAGES = ("PYTHON", "SCALA", "SQL")
RUN_TYPES = ("BATCH", "SESSION")
FLEX_SHAPE_MARKER = ".Flex"
EXECUTOR_CEILING = 256
EXECUTOR_REVIEW_THRESHOLD = 64
RUN_NAME_LIMIT = 100
PLACEHOLDER = re.compile(r"\$\{([A-Za-z0-9_]+)\}")
LANGUAGE_SUFFIXES = {"PYTHON": (".py",), "SCALA": (".jar", ".scala"), "SQL": (".sql",)}


@dataclass(frozen=True)
class AuditPolicy:
    """Thresholds a team can tighten without editing the rules."""

    require_private_endpoint: bool = True
    fail_on_severities: tuple[str, ...] = ("critical", "high")
    max_duration_ceiling_minutes: int = 1440


@dataclass(frozen=True)
class AuditReport:
    findings: tuple[Finding, ...] = ()
    policy: AuditPolicy = field(default_factory=AuditPolicy)

    def codes(self) -> list[str]:
        return [finding.code for finding in self.findings]

    def severity_counts(self) -> dict[str, int]:
        counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for finding in self.findings:
            counts[finding.severity] = counts.get(finding.severity, 0) + 1
        return counts

    @property
    def blocking(self) -> bool:
        return any(finding.severity in self.policy.fail_on_severities for finding in self.findings)


def audit_deployment(deployment: Deployment, policy: AuditPolicy | None = None) -> AuditReport:
    active_policy = policy or AuditPolicy()
    findings: list[Finding] = []
    findings.extend(audit_application(deployment.application, active_policy))
    if deployment.run is not None:
        findings.extend(audit_run(deployment.run, deployment.application))
    return AuditReport(findings=tuple(findings), policy=active_policy)


def audit_application(application: Application, policy: AuditPolicy) -> list[Finding]:
    findings: list[Finding] = []

    if application.spark_version not in SUPPORTED_SPARK_VERSIONS:
        findings.append(
            Finding(
                code="UNSUPPORTED_SPARK_VERSION",
                severity="high",
                detail=f"spark_version {application.spark_version!r} is not one of {', '.join(SUPPORTED_SPARK_VERSIONS)}",
            )
        )

    if application.language not in SUPPORTED_LANGUAGES:
        findings.append(
            Finding(
                code="UNSUPPORTED_LANGUAGE",
                severity="critical",
                detail=f"language {application.language!r} is not one of {', '.join(SUPPORTED_LANGUAGES)}",
            )
        )
    else:
        suffixes = LANGUAGE_SUFFIXES[application.language]
        if not application.file_uri.lower().endswith(suffixes):
            findings.append(
                Finding(
                    code="FILE_LANGUAGE_MISMATCH",
                    severity="high",
                    detail=f"{application.language} applications need a file_uri ending in {' or '.join(suffixes)}; got {application.file_uri!r}",
                )
            )

    if not application.file_uri.startswith("oci://"):
        findings.append(
            Finding(
                code="NON_OCI_URI",
                severity="critical",
                detail=f"file_uri must be an oci:// Object Storage URI, got {application.file_uri!r}",
            )
        )

    if not application.logs_bucket_uri:
        findings.append(
            Finding(
                code="MISSING_LOGS_BUCKET",
                severity="high",
                detail="logs_bucket_uri is empty, so run logs would only exist in the service console",
            )
        )
    elif application.warehouse_bucket_uri and application.logs_bucket_uri == application.warehouse_bucket_uri:
        findings.append(
            Finding(
                code="SHARED_LOG_WAREHOUSE_BUCKET",
                severity="medium",
                detail="logs and warehouse data share one bucket prefix, so lifecycle rules cannot differ",
            )
        )

    if not 1 <= application.num_executors <= EXECUTOR_CEILING:
        findings.append(
            Finding(
                code="EXECUTOR_COUNT_OUT_OF_RANGE",
                severity="high",
                detail=f"num_executors {application.num_executors} is outside 1-{EXECUTOR_CEILING}",
            )
        )
    elif application.num_executors > EXECUTOR_REVIEW_THRESHOLD:
        findings.append(
            Finding(
                code="LARGE_EXECUTOR_FLEET",
                severity="low",
                detail=f"num_executors {application.num_executors} is above the {EXECUTOR_REVIEW_THRESHOLD} executor review threshold",
            )
        )

    driver_family = application.driver_shape.split(".")[1] if application.driver_shape.count(".") >= 1 else application.driver_shape
    executor_family = application.executor_shape.split(".")[1] if application.executor_shape.count(".") >= 1 else application.executor_shape
    if driver_family and executor_family and driver_family != executor_family:
        findings.append(
            Finding(
                code="SHAPE_FAMILY_MISMATCH",
                severity="medium",
                detail=f"driver shape {application.driver_shape} and executor shape {application.executor_shape} are different families",
            )
        )

    findings.extend(_shape_findings("driver", application.driver_shape, application.driver_shape_config.ocpus, application.driver_shape_config.memory_in_gbs))
    findings.extend(_shape_findings("executor", application.executor_shape, application.executor_shape_config.ocpus, application.executor_shape_config.memory_in_gbs))

    if application.max_duration_in_minutes is None:
        findings.append(
            Finding(
                code="UNBOUNDED_RUN",
                severity="high",
                detail="max_duration_in_minutes is unset, so a runaway job could run until it is stopped by hand",
            )
        )
    elif application.max_duration_in_minutes > policy.max_duration_ceiling_minutes:
        findings.append(
            Finding(
                code="RUN_TOO_LONG",
                severity="medium",
                detail=f"max_duration_in_minutes {application.max_duration_in_minutes} exceeds the {policy.max_duration_ceiling_minutes} minute ceiling",
            )
        )

    if policy.require_private_endpoint and not application.private_endpoint_id:
        findings.append(
            Finding(
                code="MISSING_PRIVATE_ENDPOINT",
                severity="high",
                detail="no private_endpoint_id, so the run would reach Object Storage over the public network",
            )
        )

    placeholders: set[str] = set()
    for argument in application.arguments:
        placeholders.update(PLACEHOLDER.findall(argument))
    undefined = sorted(placeholders - application.parameter_names)
    if undefined:
        findings.append(
            Finding(
                code="UNDEFINED_PLACEHOLDER",
                severity="high",
                detail=f"arguments reference placeholders with no parameter: {', '.join(undefined)}",
            )
        )
    unused = sorted(application.parameter_names - placeholders)
    if unused:
        findings.append(
            Finding(
                code="UNUSED_PARAMETER",
                severity="low",
                detail=f"parameters are defined but never referenced in arguments: {', '.join(unused)}",
            )
        )

    return findings


def audit_run(run: Run, application: Application) -> list[Finding]:
    findings: list[Finding] = []

    if run.run_type not in RUN_TYPES:
        findings.append(
            Finding(
                code="UNKNOWN_RUN_TYPE",
                severity="medium",
                detail=f"run type {run.run_type!r} is not one of {', '.join(RUN_TYPES)}",
                subject="run",
            )
        )

    if len(run.display_name) > RUN_NAME_LIMIT:
        findings.append(
            Finding(
                code="RUN_NAME_TOO_LONG",
                severity="low",
                detail=f"run display_name is {len(run.display_name)} characters; the console truncates past {RUN_NAME_LIMIT}",
                subject="run",
            )
        )

    if run.max_duration_in_minutes is None and application.max_duration_in_minutes is None:
        findings.append(
            Finding(
                code="RUN_WITHOUT_TIMEOUT",
                severity="high",
                detail="neither the application nor the run sets a maximum duration",
                subject="run",
            )
        )

    if run.idle_timeout_in_minutes is not None and run.run_type != "SESSION":
        findings.append(
            Finding(
                code="IDLE_TIMEOUT_ON_NON_SESSION_RUN",
                severity="low",
                detail="idle_timeout_in_minutes only applies to SESSION runs",
                subject="run",
            )
        )

    return findings


def _shape_findings(role: str, shape: str, ocpus: float, memory_in_gbs: float) -> list[Finding]:
    findings: list[Finding] = []
    flexible = FLEX_SHAPE_MARKER in shape
    if flexible and (ocpus <= 0 or memory_in_gbs <= 0):
        findings.append(
            Finding(
                code="MISSING_SHAPE_CONFIG",
                severity="medium",
                detail=f"{role} shape {shape} is flexible but its ocpus/memory are not both set",
            )
        )
    if not flexible and (ocpus > 0 or memory_in_gbs > 0):
        findings.append(
            Finding(
                code="SHAPE_CONFIG_ON_FIXED_SHAPE",
                severity="low",
                detail=f"{role} shape {shape} is not flexible, so its shape_config is ignored",
            )
        )
    if ocpus < 0 or memory_in_gbs < 0:
        findings.append(
            Finding(
                code="INVALID_SHAPE_CONFIG",
                severity="high",
                detail=f"{role} shape_config cannot be negative (ocpus={ocpus}, memory_in_gbs={memory_in_gbs})",
            )
        )
    return findings
