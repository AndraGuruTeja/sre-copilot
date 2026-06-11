# =============================================================================
# Terraform Variables for SRE Copilot GKE Infrastructure
# =============================================================================

# =============================================================================
# Required Variables (no defaults - must be provided)
# =============================================================================

variable "project_id" {
  type        = string
  description = "The Google Cloud Project ID where resources will be created"

  validation {
    condition     = length(var.project_id) > 0 && length(var.project_id) <= 30
    error_message = "project_id must be between 1 and 30 characters."
  }
}

# =============================================================================
# Location Variables
# =============================================================================

variable "region" {
  type        = string
  description = "The GCP region where the GKE cluster will be created (regional cluster spans 3 zones)"
  default     = "us-central1"

  validation {
    condition = contains([
      "us-central1", "us-east1", "us-east4", "us-west1", "us-west2",
      "europe-west1", "europe-west2", "europe-west3", "europe-west4",
      "asia-east1", "asia-northeast1", "asia-southeast1",
    ], var.region)
    error_message = "Region must be a valid GCP region."
  }
}

variable "zone" {
  type        = string
  description = "The primary GCP zone (used for zonal resources)"
  default     = "us-central1-a"

  validation {
    condition     = can(regex("^[a-z]+-[a-z]+[0-9]-[a-z]$", var.zone))
    error_message = "Zone must be in format: region-zone (e.g., us-central1-a)."
  }
}

# =============================================================================
# Cluster Variables
# =============================================================================

variable "cluster_name" {
  type        = string
  description = "The name of the GKE cluster"
  default     = "sre-copilot-cluster"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{0,38}[a-z0-9]$", var.cluster_name))
    error_message = "Cluster name must start with a lowercase letter, contain only lowercase letters, numbers, and hyphens, and be 2-40 characters."
  }
}

variable "node_count" {
  type        = number
  description = "Number of nodes per zone in the node pool (total nodes = node_count * 3 for regional cluster)"
  default     = 3

  validation {
    condition     = var.node_count >= 1 && var.node_count <= 100
    error_message = "node_count must be between 1 and 100."
  }
}

variable "machine_type" {
  type        = string
  description = "The machine type for GKE nodes. e2-standard-4 provides 4 vCPU, 16GB RAM"
  default     = "e2-standard-4"

  validation {
    condition = contains([
      "e2-standard-2", "e2-standard-4", "e2-standard-8", "e2-standard-16",
      "n2-standard-2", "n2-standard-4", "n2-standard-8", "n2-standard-16",
      "e2-highmem-4", "e2-highmem-8", "n2-highmem-4", "n2-highmem-8",
      "c2-standard-4", "c2-standard-8", "c2-standard-16",
    ], var.machine_type)
    error_message = "machine_type must be a valid GCP machine type."
  }
}

# =============================================================================
# Environment Variables
# =============================================================================

variable "environment" {
  type        = string
  description = "Deployment environment (production, staging, development)"
  default     = "production"

  validation {
    condition     = contains(["production", "staging", "development", "test"], var.environment)
    error_message = "Environment must be one of: production, staging, development, test."
  }
}

# =============================================================================
# Feature Flags
# =============================================================================

variable "enable_monitoring" {
  type        = bool
  description = "Enable GKE Managed Prometheus (Google Cloud Managed Prometheus integration)"
  default     = true
}

variable "enable_network_policy" {
  type        = bool
  description = "Enable Calico network policy for pod-to-pod traffic control"
  default     = true
}

variable "enable_workload_identity" {
  type        = bool
  description = "Enable Workload Identity for secure GCP API access from pods"
  default     = true
}

variable "enable_private_cluster" {
  type        = bool
  description = "Enable private GKE cluster (nodes not accessible from internet)"
  default     = false
}

# =============================================================================
# Artifact Registry Variables
# =============================================================================

variable "artifact_registry_location" {
  type        = string
  description = "Location for the Artifact Registry repository"
  default     = ""   # Empty means use var.region

  validation {
    condition     = var.artifact_registry_location == "" || can(regex("^[a-z][a-z0-9-]+[a-z0-9]$", var.artifact_registry_location))
    error_message = "artifact_registry_location must be empty or a valid GCP location."
  }
}
