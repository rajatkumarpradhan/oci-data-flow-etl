output "logs_bucket_name" {
  description = "Bucket that receives run logs."
  value       = module.dataflow_job.logs_bucket_name
}

output "application_display_name" {
  description = "Name of the Data Flow application."
  value       = module.dataflow_job.application_display_name
}

output "language" {
  description = "Spark language of the application."
  value       = module.dataflow_job.language
}

output "spark_version" {
  description = "Spark version of the application."
  value       = module.dataflow_job.spark_version
}

output "num_executors" {
  description = "Executor count of the application."
  value       = module.dataflow_job.num_executors
}

output "logs_bucket_uri" {
  description = "oci:// URI the application writes logs to."
  value       = module.dataflow_job.logs_bucket_uri
}

output "run_created" {
  description = "Whether a run was invoked."
  value       = module.dataflow_job.run_created
}
