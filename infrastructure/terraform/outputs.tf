# =============================================================================
# Terraform Outputs for SRE Copilot GKE Infrastructure
# These values are displayed after `terraform apply` and can be used
# by other Terraform configurations via remote state
# =============================================================================

# =============================================================================
# GKE Cluster Outputs
# =============================================================================

output "cluster_name" {
  description = "The name of the GKE cluster"
  value       = google_container_cluster.sre_copilot_cluster.name
}

output "cluster_endpoint" {
  description = "The HTTPS endpoint for the GKE cluster master API"
  value       = "https://${google_container_cluster.sre_copilot_cluster.endpoint}"
  sensitive   = true  # Contains the cluster IP, treat as sensitive
}

output "cluster_location" {
  description = "The region where the GKE cluster is deployed"
  value       = google_container_cluster.sre_copilot_cluster.location
}

output "cluster_ca_certificate" {
  description = "The base64-encoded public certificate for the cluster CA"
  value       = google_container_cluster.sre_copilot_cluster.master_auth[0].cluster_ca_certificate
  sensitive   = true
}

output "cluster_id" {
  description = "The unique identifier of the GKE cluster"
  value       = google_container_cluster.sre_copilot_cluster.id
}

output "node_pool_name" {
  description = "The name of the primary node pool"
  value       = google_container_node_pool.sre_copilot_nodes.name
}

# =============================================================================
# Kubeconfig Helper
# =============================================================================

output "kubeconfig_command" {
  description = "Run this command to configure kubectl to connect to the cluster"
  value       = "gcloud container clusters get-credentials ${google_container_cluster.sre_copilot_cluster.name} --region ${google_container_cluster.sre_copilot_cluster.location} --project ${var.project_id}"
}

# =============================================================================
# Artifact Registry Outputs
# =============================================================================

output "artifact_registry_url" {
  description = "The full URL of the Artifact Registry Docker repository"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.sre_copilot_repo.repository_id}"
}

output "artifact_registry_backend_image" {
  description = "Full image path for the SRE Copilot backend"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.sre_copilot_repo.repository_id}/sre-copilot-backend:latest"
}

output "artifact_registry_frontend_image" {
  description = "Full image path for the SRE Copilot frontend"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.sre_copilot_repo.repository_id}/sre-copilot-frontend:latest"
}

output "docker_login_command" {
  description = "Run this command to authenticate Docker with Artifact Registry"
  value       = "gcloud auth configure-docker ${var.region}-docker.pkg.dev"
}

# =============================================================================
# Project Outputs
# =============================================================================

output "project_id" {
  description = "The GCP project ID where resources are deployed"
  value       = var.project_id
}

output "project_number" {
  description = "The GCP project number"
  value       = data.google_project.project.number
}

# =============================================================================
# Workload Identity Outputs
# =============================================================================

output "workload_identity_pool" {
  description = "The Workload Identity pool for this cluster"
  value       = "${var.project_id}.svc.id.goog"
}

# =============================================================================
# Summary Output - Quick reference for all important values
# =============================================================================

output "deployment_summary" {
  description = "Summary of all deployed resources"
  value = {
    cluster_name           = google_container_cluster.sre_copilot_cluster.name
    cluster_location       = google_container_cluster.sre_copilot_cluster.location
    environment            = var.environment
    node_count             = var.node_count
    machine_type           = var.machine_type
    artifact_registry_url  = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.sre_copilot_repo.repository_id}"
    kubeconfig_command     = "gcloud container clusters get-credentials ${google_container_cluster.sre_copilot_cluster.name} --region ${google_container_cluster.sre_copilot_cluster.location} --project ${var.project_id}"
  }
}
