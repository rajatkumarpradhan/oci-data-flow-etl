output "logs_bucket_name" {
  description = "Bucket that receives run logs."
  value       = oci_objectstorage_bucket.logs.name
}

output "application_id" {
  description = "OCID of the Data Flow application."
  value       = oci_dataflow_application.this.id
}

output "application_display_name" {
  description = "Name of the Data Flow application."
  value       = oci_dataflow_application.this.display_name
}

output "language" {
  description = "Spark language of the application."
  value       = oci_dataflow_application.this.language
}

output "spark_version" {
  description = "Spark version of the application."
  value       = oci_dataflow_application.this.spark_version
}

output "num_executors" {
  description = "Executor count of the application."
  value       = oci_dataflow_application.this.num_executors
}

output "logs_bucket_uri" {
  description = "oci:// URI the application writes logs to."
  value       = oci_dataflow_application.this.logs_bucket_uri
}

output "run_created" {
  description = "Whether a run was invoked by this configuration."
  value       = var.create_run
}

output "run_id" {
  description = "OCID of the invoked run, when one was created."
  value       = var.create_run ? oci_dataflow_invoke_run.this[0].id : null
}
