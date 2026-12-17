variable "compartment_id" {
  description = "Compartment that owns the log bucket, the application and the run."
  type        = string

  validation {
    condition     = can(regex("^ocid1\\.compartment\\.", var.compartment_id))
    error_message = "compartment_id must be a compartment OCID."
  }
}

variable "object_storage_namespace" {
  description = "Object Storage namespace of the tenancy (the short string shown in bucket URIs)."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9]{1,64}$", var.object_storage_namespace))
    error_message = "object_storage_namespace must be 1-64 alphanumeric characters."
  }
}

variable "display_name" {
  description = "Data Flow application name."
  type        = string

  validation {
    condition     = length(trimspace(var.display_name)) > 0
    error_message = "display_name must not be empty."
  }
}

variable "language" {
  description = "Spark language of the application."
  type        = string
  default     = "PYTHON"

  validation {
    condition     = contains(["PYTHON", "SCALA", "SQL"], var.language)
    error_message = "language must be PYTHON, SCALA or SQL."
  }
}

variable "spark_version" {
  description = "Spark version Data Flow runs the application with."
  type        = string
  default     = "3.5.0"

  validation {
    condition     = contains(["3.2.1", "3.3.0", "3.4.0", "3.5.0"], var.spark_version)
    error_message = "spark_version must be one of 3.2.1, 3.3.0, 3.4.0, 3.5.0."
  }
}

variable "file_uri" {
  description = "oci:// URI of the application file in Object Storage."
  type        = string

  validation {
    condition     = startswith(var.file_uri, "oci://")
    error_message = "file_uri must be an oci:// Object Storage URI."
  }
}

variable "class_name" {
  description = "Entry class for SCALA applications. Leave empty for PYTHON and SQL."
  type        = string
  default     = ""
}

variable "driver_shape" {
  description = "VM shape for the Spark driver."
  type        = string
  default     = "VM.Standard.E4.Flex"
}

variable "executor_shape" {
  description = "VM shape for the Spark executors."
  type        = string
  default     = "VM.Standard.E4.Flex"
}

variable "driver_shape_config" {
  description = "OCPUs and memory for a flexible driver shape."
  type = object({
    ocpus         = number
    memory_in_gbs = number
  })
  default = {
    ocpus         = 1
    memory_in_gbs = 16
  }

  validation {
    condition     = var.driver_shape_config.ocpus > 0 && var.driver_shape_config.memory_in_gbs > 0
    error_message = "driver_shape_config needs a positive ocpus and memory_in_gbs."
  }
}

variable "executor_shape_config" {
  description = "OCPUs and memory for a flexible executor shape."
  type = object({
    ocpus         = number
    memory_in_gbs = number
  })
  default = {
    ocpus         = 2
    memory_in_gbs = 32
  }

  validation {
    condition     = var.executor_shape_config.ocpus > 0 && var.executor_shape_config.memory_in_gbs > 0
    error_message = "executor_shape_config needs a positive ocpus and memory_in_gbs."
  }
}

variable "num_executors" {
  description = "Number of executor VMs."
  type        = number
  default     = 4

  validation {
    condition     = var.num_executors >= 1 && var.num_executors <= 256 && floor(var.num_executors) == var.num_executors
    error_message = "num_executors must be a whole number between 1 and 256."
  }
}

variable "logs_bucket_name" {
  description = "Bucket that receives Spark driver and executor logs."
  type        = string
  default     = "dataflow-logs"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{2,62}$", var.logs_bucket_name))
    error_message = "logs_bucket_name must be lowercase alphanumeric with hyphens, 3-63 characters."
  }
}

variable "private_endpoint_id" {
  description = "Data Flow private endpoint the run uses to reach Object Storage without public egress."
  type        = string
  default     = ""

  validation {
    condition     = var.private_endpoint_id == "" || can(regex("^ocid1\\.dataflowprivateendpoint\\.", var.private_endpoint_id))
    error_message = "private_endpoint_id must be empty or a Data Flow private endpoint OCID."
  }
}

variable "max_duration_in_minutes" {
  description = "Hard stop for every run of this application."
  type        = number
  default     = 90

  validation {
    condition     = var.max_duration_in_minutes >= 1 && var.max_duration_in_minutes <= 1440
    error_message = "max_duration_in_minutes must be between 1 and 1440."
  }
}

variable "arguments" {
  description = "Command line arguments passed to the application. Placeholders use the dollar-brace name form."
  type        = list(string)
  default     = []
}

variable "parameters" {
  description = "Name/value pairs that fill the placeholders in arguments."
  type = list(object({
    name  = string
    value = string
  }))
  default = []

  validation {
    condition     = alltrue([for parameter in var.parameters : can(regex("^[A-Za-z0-9_]+$", parameter.name))])
    error_message = "parameter names must be word characters only."
  }
}

variable "create_run" {
  description = "Invoke one run of the application as part of this configuration."
  type        = bool
  default     = false
}

variable "run_display_name" {
  description = "Display name for the invoked run."
  type        = string
  default     = ""
}

variable "freeform_tags" {
  description = "Free-form tags applied to every resource in the module."
  type        = map(string)
  default     = {}
}
