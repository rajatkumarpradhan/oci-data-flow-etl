module "dataflow_job" {
  source = "../../modules/dataflow_job"

  compartment_id           = var.compartment_id
  object_storage_namespace = var.object_storage_namespace
  display_name             = var.display_name
  language                 = var.language
  spark_version            = var.spark_version
  file_uri                 = var.file_uri
  num_executors            = var.num_executors
  private_endpoint_id      = var.private_endpoint_id
  max_duration_in_minutes  = var.max_duration_in_minutes
  create_run               = var.create_run

  arguments = ["--run-date", "$${run_date}"]
  parameters = [
    {
      name  = "run_date"
      value = "2026-12-18"
    },
  ]
}
