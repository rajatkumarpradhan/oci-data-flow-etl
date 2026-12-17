# Unit tests for the Data Flow job module. The provider is mocked, so the
# tests plan the resources and assert on planned values without credentials.
mock_provider "oci" {}

variables {
  tenancy_ocid             = "ocid1.tenancy.oc1..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  region                   = "ap-mumbai-1"
  compartment_id           = "ocid1.compartment.oc1..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  object_storage_namespace = "exampledata"
}

run "plans_the_job" {
  command = plan

  assert {
    condition     = module.dataflow_job.language == "PYTHON"
    error_message = "the application should default to PYTHON."
  }

  assert {
    condition     = module.dataflow_job.spark_version == "3.5.0"
    error_message = "the application should default to Spark 3.5.0."
  }

  assert {
    condition     = module.dataflow_job.num_executors == 4
    error_message = "the application should default to four executors."
  }

  assert {
    condition     = module.dataflow_job.logs_bucket_name == "dataflow-logs" && can(regex("^oci://dataflow-logs@exampledata/", module.dataflow_job.logs_bucket_uri))
    error_message = "logs should land in the module's own bucket under an oci:// URI."
  }

  assert {
    condition     = module.dataflow_job.run_created == false
    error_message = "no run should be invoked unless create_run is set."
  }
}

run "invokes_a_run_when_asked" {
  command = plan

  variables {
    create_run = true
  }

  assert {
    condition     = module.dataflow_job.run_created == true
    error_message = "create_run should invoke one run."
  }
}

run "rejects_an_unsupported_language" {
  command = plan

  variables {
    language = "JAVA"
  }

  expect_failures = [var.language]
}

run "rejects_a_public_file_uri" {
  command = plan

  variables {
    file_uri = "https://objectstorage.example.com/n/exampledata/b/artifacts/o/app.py"
  }

  expect_failures = [var.file_uri]
}

run "rejects_an_executor_count_over_the_ceiling" {
  command = plan

  variables {
    num_executors = 300
  }

  expect_failures = [var.num_executors]
}
