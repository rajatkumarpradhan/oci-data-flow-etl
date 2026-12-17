variable "tenancy_ocid" {
  description = "Tenancy OCID used to authenticate the provider."
  type        = string

  validation {
    condition     = can(regex("^ocid1\\.tenancy\\.", var.tenancy_ocid))
    error_message = "tenancy_ocid must be an OCI tenancy OCID."
  }
}

variable "region" {
  description = "Region the Data Flow application runs in."
  type        = string
  default     = "ap-mumbai-1"
}

variable "compartment_id" {
  description = "Compartment that owns the job resources."
  type        = string

  validation {
    condition     = can(regex("^ocid1\\.compartment\\.", var.compartment_id))
    error_message = "compartment_id must be a compartment OCID."
  }
}

variable "object_storage_namespace" {
  description = "Object Storage namespace of the tenancy."
  type        = string
}

variable "display_name" {
  description = "Data Flow application name."
  type        = string
  default     = "daily-sales-curation"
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
  description = "Spark version of the application."
  type        = string
  default     = "3.5.0"

  validation {
    condition     = contains(["3.2.1", "3.3.0", "3.4.0", "3.5.0"], var.spark_version)
    error_message = "spark_version must be one of 3.2.1, 3.3.0, 3.4.0, 3.5.0."
  }
}

variable "file_uri" {
  description = "oci:// URI of the application file."
  type        = string
  default     = "oci://data-lake-artifacts@example/apps/sales_curate.py"

  validation {
    condition     = startswith(var.file_uri, "oci://")
    error_message = "file_uri must be an oci:// Object Storage URI."
  }
}

variable "num_executors" {
  description = "Number of executor VMs."
  type        = number
  default     = 4

  validation {
    condition     = var.num_executors >= 1 && var.num_executors <= 256
    error_message = "num_executors must be between 1 and 256."
  }
}

variable "private_endpoint_id" {
  description = "Data Flow private endpoint OCID. Empty means public egress."
  type        = string
  default     = ""
}

variable "max_duration_in_minutes" {
  description = "Hard stop for every run."
  type        = number
  default     = 90

  validation {
    condition     = var.max_duration_in_minutes >= 1 && var.max_duration_in_minutes <= 1440
    error_message = "max_duration_in_minutes must be between 1 and 1440."
  }
}

variable "create_run" {
  description = "Invoke one run as part of this configuration."
  type        = bool
  default     = false
}
