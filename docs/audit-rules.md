# Audit rules

Every rule is a pure function of the deployment descriptor. None of them call
OCI, so they can run in a pull request before anything is created.

| Code | Severity | What it catches |
| --- | --- | --- |
| `UNSUPPORTED_SPARK_VERSION` | high | `spark_version` outside `3.2.1`, `3.3.0`, `3.4.0`, `3.5.0`. |
| `UNSUPPORTED_LANGUAGE` | critical | `language` outside `PYTHON`, `SCALA`, `SQL`. |
| `FILE_LANGUAGE_MISMATCH` | high | A `PYTHON` app whose `file_uri` is not `.py`, a `SCALA` app that is not `.jar`/`.scala`, a `SQL` app that is not `.sql`. |
| `NON_OCI_URI` | critical | `file_uri` that is not an `oci://` Object Storage URI. A public URL means the job depends on an object the service principal may not be able to read. |
| `MISSING_LOGS_BUCKET` | high | No `logs_bucket_uri`, so driver and executor logs exist only in the console and disappear with the run. |
| `SHARED_LOG_WAREHOUSE_BUCKET` | medium | Logs and warehouse data in the same URI, so one lifecycle rule has to serve both. |
| `EXECUTOR_COUNT_OUT_OF_RANGE` | high | `num_executors` outside 1-256. |
| `LARGE_EXECUTOR_FLEET` | low | More than 64 executors: allowed, but worth a review because cost scales linearly. |
| `SHAPE_FAMILY_MISMATCH` | medium | Driver and executors on different VM families, which usually means a copy-paste error. |
| `MISSING_SHAPE_CONFIG` | medium | A `.Flex` shape with no OCPU or memory setting. |
| `SHAPE_CONFIG_ON_FIXED_SHAPE` | low | A `shape_config` on a non-flexible shape, where the service ignores it. |
| `INVALID_SHAPE_CONFIG` | high | Negative OCPUs or memory. |
| `UNBOUNDED_RUN` | high | No `max_duration_in_minutes` on the application. |
| `RUN_TOO_LONG` | medium | A maximum duration above the ceiling (1440 minutes by default, `--max-duration-ceiling`). |
| `MISSING_PRIVATE_ENDPOINT` | high | No `private_endpoint_id` while the policy requires private egress. Waivable with `--allow-public-egress` for a sandbox tenancy. |
| `UNDEFINED_PLACEHOLDER` | high | An `arguments` placeholder with no matching parameter. Data Flow rejects the request with a 400, so it fails at deploy time instead of at review time. |
| `UNUSED_PARAMETER` | low | A parameter nothing references. |
| `UNKNOWN_RUN_TYPE` | medium | Run type outside `BATCH`, `SESSION`. |
| `RUN_NAME_TOO_LONG` | low | Run display name over 100 characters. |
| `RUN_WITHOUT_TIMEOUT` | high | Neither the application nor the run bounds the duration. |
| `IDLE_TIMEOUT_ON_NON_SESSION_RUN` | low | `idle_timeout_in_minutes` on a run that is not a `SESSION`. |

## Severities and the exit code

The CLI exits `1` when any finding is `critical` or `high`, `0` otherwise, and
`2` when the descriptor cannot be read. Medium and low findings are reported
but do not fail the run, so a team can adopt the tool without a flag day.

## Descriptor shape

```json
{
  "application": {
    "display_name": "daily-sales-curation",
    "language": "PYTHON",
    "spark_version": "3.5.0",
    "file_uri": "oci://data-lake-artifacts@axaxb/apps/sales_curate.py",
    "driver_shape": "VM.Standard.E4.Flex",
    "driver_shape_config": { "ocpus": 1, "memory_in_gbs": 16 },
    "executor_shape": "VM.Standard.E4.Flex",
    "executor_shape_config": { "ocpus": 2, "memory_in_gbs": 32 },
    "num_executors": 4,
    "logs_bucket_uri": "oci://dataflow-logs@axaxb/logs/daily-sales-curation",
    "warehouse_bucket_uri": "oci://data-lake-warehouse@axaxb/warehouse",
    "private_endpoint_id": "ocid1.dataflowprivateendpoint.oc1.ap-mumbai-1.example",
    "max_duration_in_minutes": 90,
    "arguments": ["--run-date", "${run_date}"],
    "parameters": [{ "name": "run_date", "value": "2026-12-18" }]
  },
  "run": { "display_name": "daily-sales-curation-2026-12-18", "type": "BATCH", "max_duration_in_minutes": 90 }
}
```

The `run` block is optional. The same descriptor shape is what
`terraform/environments/dev` builds from variables, so an audit finding maps
onto one variable change.
