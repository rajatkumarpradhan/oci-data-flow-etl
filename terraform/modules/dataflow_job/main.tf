locals {
  logs_uri = "oci://${var.logs_bucket_name}@${var.object_storage_namespace}/logs/${var.display_name}"
  run_name = var.run_display_name != "" ? var.run_display_name : "${var.display_name}-run"
}

resource "oci_objectstorage_bucket" "logs" {
  compartment_id = var.compartment_id
  namespace      = var.object_storage_namespace
  name           = var.logs_bucket_name
  access_type    = "NoPublicAccess"
  storage_tier   = "Standard"
  versioning     = "Enabled"
  freeform_tags  = var.freeform_tags
}

resource "oci_dataflow_application" "this" {
  compartment_id          = var.compartment_id
  display_name            = var.display_name
  language                = var.language
  spark_version           = var.spark_version
  file_uri                = var.file_uri
  class_name              = var.class_name
  driver_shape            = var.driver_shape
  executor_shape          = var.executor_shape
  num_executors           = var.num_executors
  logs_bucket_uri         = local.logs_uri
  private_endpoint_id     = var.private_endpoint_id != "" ? var.private_endpoint_id : null
  max_duration_in_minutes = var.max_duration_in_minutes
  arguments               = var.arguments
  freeform_tags           = var.freeform_tags

  driver_shape_config {
    ocpus         = var.driver_shape_config.ocpus
    memory_in_gbs = var.driver_shape_config.memory_in_gbs
  }

  executor_shape_config {
    ocpus         = var.executor_shape_config.ocpus
    memory_in_gbs = var.executor_shape_config.memory_in_gbs
  }

  dynamic "parameters" {
    for_each = var.parameters
    content {
      name  = parameters.value.name
      value = parameters.value.value
    }
  }

  depends_on = [oci_objectstorage_bucket.logs]
}

resource "oci_dataflow_invoke_run" "this" {
  count = var.create_run ? 1 : 0

  compartment_id          = var.compartment_id
  application_id          = oci_dataflow_application.this.id
  display_name            = local.run_name
  max_duration_in_minutes = var.max_duration_in_minutes
  freeform_tags           = var.freeform_tags

  depends_on = [oci_dataflow_application.this]
}
