# =============================================================================
# Terraform Main Configuration for SRE Copilot on GKE
# Provisions: GKE cluster, node pool, Artifact Registry
# =============================================================================

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 5.0"
    }
  }

  # Remote state backend - update bucket name for your project
  backend "gcs" {
    bucket = "sre-copilot-terraform-state"
    prefix = "terraform/state"
  }
}

# =============================================================================
# Provider Configuration
# =============================================================================
provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

# =============================================================================
# Data Sources
# =============================================================================

# Current Google project details
data "google_project" "project" {
  project_id = var.project_id
}

# Available GKE versions for the region
data "google_container_engine_versions" "gke_versions" {
  location       = var.region
  version_prefix = "1.29."
}

# =============================================================================
# Local Values
# =============================================================================
locals {
  # Cluster labels
  common_labels = {
    project     = var.project_id
    environment = var.environment
    managed-by  = "terraform"
    component   = "sre-copilot"
  }

  # GKE cluster name
  cluster_name = var.cluster_name

  # Full Artifact Registry hostname
  artifact_registry_host = "${var.region}-docker.pkg.dev"

  # Full repository path
  artifact_registry_repo = "${local.artifact_registry_host}/${var.project_id}/sre-copilot"
}

# =============================================================================
# Enable Required APIs
# =============================================================================
resource "google_project_service" "required_apis" {
  for_each = toset([
    "container.googleapis.com",           # GKE
    "artifactregistry.googleapis.com",    # Artifact Registry
    "monitoring.googleapis.com",          # Cloud Monitoring
    "logging.googleapis.com",             # Cloud Logging
    "cloudresourcemanager.googleapis.com", # Resource Manager
    "iam.googleapis.com",                 # IAM
    "secretmanager.googleapis.com",       # Secret Manager
  ])

  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# =============================================================================
# GKE Cluster
# =============================================================================
resource "google_container_cluster" "sre_copilot_cluster" {
  provider = google-beta

  name     = local.cluster_name
  location = var.region  # Regional cluster for high availability

  # Use separately managed node pool
  remove_default_node_pool = true
  initial_node_count       = 1

  # Minimum Kubernetes version
  min_master_version = data.google_container_engine_versions.gke_versions.latest_master_version

  # ---------------------------------------------------------------------------
  # Networking
  # ---------------------------------------------------------------------------
  networking_mode = "VPC_NATIVE"
  network         = "default"
  subnetwork      = "default"

  ip_allocation_policy {
    # Auto-allocate secondary IP ranges for pods and services
  }

  # ---------------------------------------------------------------------------
  # Network Policy - Enable Calico for pod-to-pod network policies
  # ---------------------------------------------------------------------------
  network_policy {
    enabled  = true
    provider = "CALICO"
  }

  # ---------------------------------------------------------------------------
  # Workload Identity - Allows pods to authenticate as GCP Service Accounts
  # This is the recommended way to access GCP APIs from GKE pods
  # ---------------------------------------------------------------------------
  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  # ---------------------------------------------------------------------------
  # Cluster Addons
  # ---------------------------------------------------------------------------
  addons_config {
    http_load_balancing {
      disabled = false
    }
    horizontal_pod_autoscaling {
      disabled = false
    }
    network_policy_config {
      disabled = false
    }
    # GKE Managed Prometheus (optional - uses Prometheus already in stack)
    gce_persistent_disk_csi_driver_config {
      enabled = true
    }
  }

  # ---------------------------------------------------------------------------
  # Monitoring and Logging (integrate with Cloud Operations)
  # ---------------------------------------------------------------------------
  monitoring_config {
    enable_components = [
      "SYSTEM_COMPONENTS",
      "APISERVER",
      "CONTROLLER_MANAGER",
      "SCHEDULER",
    ]

    managed_prometheus {
      enabled = var.enable_monitoring
    }
  }

  logging_config {
    enable_components = [
      "SYSTEM_COMPONENTS",
      "WORKLOADS",
    ]
  }

  # ---------------------------------------------------------------------------
  # Security
  # ---------------------------------------------------------------------------
  # Enable Binary Authorization (optional, enterprise feature)
  binary_authorization {
    evaluation_mode = "DISABLED"
  }

  # Shielded nodes
  enable_shielded_nodes = true

  # Private cluster configuration (optional - enable for production)
  # private_cluster_config {
  #   enable_private_nodes    = true
  #   enable_private_endpoint = false
  #   master_ipv4_cidr_block  = "172.16.0.0/28"
  # }

  # ---------------------------------------------------------------------------
  # Release Channel - Regular for stable updates
  # ---------------------------------------------------------------------------
  release_channel {
    channel = "REGULAR"
  }

  # ---------------------------------------------------------------------------
  # Maintenance Window - Schedule maintenance during off-peak hours
  # ---------------------------------------------------------------------------
  maintenance_policy {
    recurring_window {
      start_time = "2024-01-01T02:00:00Z"
      end_time   = "2024-01-01T06:00:00Z"
      recurrence = "FREQ=WEEKLY;BYDAY=SA,SU"
    }
  }

  resource_labels = local.common_labels

  depends_on = [
    google_project_service.required_apis,
  ]

  lifecycle {
    ignore_changes = [
      initial_node_count,
      min_master_version,
    ]
  }
}

# =============================================================================
# Node Pool - Separate from cluster for independent lifecycle management
# =============================================================================
resource "google_container_node_pool" "sre_copilot_nodes" {
  name     = "${local.cluster_name}-nodes"
  location = var.region
  cluster  = google_container_cluster.sre_copilot_cluster.name

  # Number of nodes per zone (regional cluster has 3 zones by default)
  node_count = var.node_count

  # ---------------------------------------------------------------------------
  # Autoscaling for the node pool itself
  # ---------------------------------------------------------------------------
  autoscaling {
    min_node_count = var.node_count
    max_node_count = var.node_count * 3
  }

  # ---------------------------------------------------------------------------
  # Node Management - Auto-repair and auto-upgrade
  # ---------------------------------------------------------------------------
  management {
    auto_repair  = true
    auto_upgrade = true
  }

  # ---------------------------------------------------------------------------
  # Upgrade Settings
  # ---------------------------------------------------------------------------
  upgrade_settings {
    max_surge       = 1
    max_unavailable = 0
    strategy        = "SURGE"
  }

  # ---------------------------------------------------------------------------
  # Node Configuration
  # ---------------------------------------------------------------------------
  node_config {
    machine_type = var.machine_type
    disk_size_gb = 100
    disk_type    = "pd-standard"

    # OAuth scopes - cloud-platform grants access to all GCP APIs
    # (further restricted via IAM Service Account permissions)
    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform",
    ]

    # Service account for nodes (use least-privilege in production)
    # service_account = google_service_account.gke_nodes.email

    # Shielded instance configuration
    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }

    # Workload metadata config for Workload Identity
    workload_metadata_config {
      mode = "GKE_METADATA"
    }

    # Labels for node selection
    labels = merge(local.common_labels, {
      node-pool = "${local.cluster_name}-nodes"
    })

    # Tags for network firewall rules
    tags = ["sre-copilot", var.environment]

    metadata = {
      disable-legacy-endpoints = "true"
    }
  }

  depends_on = [
    google_container_cluster.sre_copilot_cluster,
  ]
}

# =============================================================================
# Artifact Registry - Docker image repository
# =============================================================================
resource "google_artifact_registry_repository" "sre_copilot_repo" {
  location      = var.region
  repository_id = "sre-copilot"
  description   = "Docker images for AI-Powered SRE Copilot services"
  format        = "DOCKER"

  labels = local.common_labels

  # Cleanup policy - keep only last 10 versions of each image tag
  cleanup_policies {
    id     = "keep-minimum-versions"
    action = "KEEP"
    condition {
      tag_state             = "ANY"
      package_name_prefixes = ["sre-copilot-backend", "sre-copilot-frontend"]
    }
    most_recent_versions {
      keep_count = 10
    }
  }

  depends_on = [
    google_project_service.required_apis,
  ]
}

# =============================================================================
# IAM - Grant GKE nodes pull access to Artifact Registry
# =============================================================================
resource "google_artifact_registry_repository_iam_member" "gke_pull" {
  location   = google_artifact_registry_repository.sre_copilot_repo.location
  repository = google_artifact_registry_repository.sre_copilot_repo.name
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:${data.google_project.project.number}-compute@developer.gserviceaccount.com"
}
