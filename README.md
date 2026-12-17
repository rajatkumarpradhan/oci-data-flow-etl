# OCI Data Flow ETL audit

Checks an OCI Data Flow application and run definition before it is deployed,
and provides the Terraform that creates the job: a private log bucket, the
application itself, and an optional invoked run.

Data Flow failures are usually cheap to catch on paper and expensive to catch
in the service: a public `file_uri` the service principal cannot read, an
argument placeholder with no parameter (a 400 at deploy time), a job with no
maximum duration that holds executors for hours.

## What it does

- Parses the same descriptor shape the Terraform builds, so the audit and the
  infrastructure cannot drift apart.
- Runs 21 rules over the application and run blocks: spark version, language
  and file extension agreement, `oci://` URIs, log bucket presence, executor
  bounds, shape family and flexible-shape config, duration bounds, private
  egress, placeholder/parameter consistency, run type and naming.
- Fails the run on critical or high findings only, so medium and low findings
  are visible without blocking a merge.

## Quick start

```bash
python3 -m dataflow_audit.cli samples/application.json
python3 -m dataflow_audit.cli samples/application-broken.json --format json
```

The clean sample reports `findings 0` and exits `0`. The deliberately broken
sample reports 13 findings (critical 2, high 5, medium 5, low 1) and exits `1`.

## Terraform

`terraform/modules/dataflow_job` creates:

- `oci_objectstorage_bucket` for Spark logs: `NoPublicAccess`, versioned,
  Standard tier.
- `oci_dataflow_application` with the driver and executor shape config,
  parameters, arguments, log URI and optional private endpoint.
- `oci_dataflow_invoke_run` when `create_run = true`, bounded by the same
  maximum duration as the application.

The module validates what the audit checks: language in `PYTHON`/`SCALA`/`SQL`,
`spark_version` from the supported list, `file_uri` starting `oci://`,
`num_executors` between 1 and 256, a positive flexible shape config, a
`max_duration_in_minutes` between 1 and 1440, and parameter names that are word
characters only.

## Tests

```bash
python3 -m unittest discover -s tests -v     # 39 tests
cd terraform/environments/dev
terraform init -backend=false
terraform test                                # 5 runs, 6 assertions, 3 expected failures
```

The Python suite covers every rule, the descriptor parser's error paths, the
clean and broken sample descriptors and the CLI exit codes. The Terraform tests
plan against `mock_provider "oci"` and assert on planned values, including that
the log URI is built from the module's own bucket.

## Deployment status

**Not deployed.** Nothing here has been applied to a live OCI tenancy and no
Data Flow run has been executed. The Terraform has been through `terraform
fmt -check`, `terraform validate` and `terraform test` with a mocked provider
only. The descriptors in `samples/` are hand-written fixtures; the bucket URIs
and private endpoint OCIDs in them are placeholders, not real resources. A real
deployment needs a tenancy OCID, an Object Storage namespace, an application
file uploaded to a bucket, a Data Flow private endpoint in the target VCN, and
permissions to create Data Flow applications, none of which are configured
here.

## Layout

```
dataflow_audit/    descriptor model, audit rules, CLI
samples/           one clean and one deliberately broken descriptor
docs/              rule reference
terraform/modules/ log bucket, application, optional run
terraform/environments/dev  environment plus mocked tests
tests/             unittest suite
```
