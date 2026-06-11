# Kubernetes Operations Runbook

This document contains standard operating procedures (SOPs) and troubleshooting steps for common Kubernetes issues.

## 1. Pod Troubleshooting

### 1.1 CrashLoopBackOff

A pod in `CrashLoopBackOff` means the container is starting, crashing, and Kubernetes is repeatedly trying to restart it.

**Common Causes:**
- Application misconfiguration (missing env vars, bad config file)
- Application crashing on startup (e.g., database connection failure)
- Missing dependencies or unhandled exceptions

**Investigation Steps:**
1. Check the previous container logs:
   ```bash
   kubectl logs <pod-name> -n <namespace> --previous
   ```
2. Check pod events for hints:
   ```bash
   kubectl describe pod <pod-name> -n <namespace>
   ```

### 1.2 OOMKilled (Out of Memory)

The container exceeded its memory limit and was killed by the kernel's OOM killer.

**Common Causes:**
- Memory leaks in the application
- Memory limits set too low for normal operation
- Sudden spike in traffic or data processing

**Investigation Steps:**
1. Verify it was OOMKilled in events:
   ```bash
   kubectl describe pod <pod-name> -n <namespace> | grep -i oom
   ```
2. Check current resource usage of the node and other pods:
   ```bash
   kubectl top pods -n <namespace>
   kubectl top nodes
   ```

**Resolution:**
- Increase the memory limit in the deployment if the application legitimately needs more memory.
- Investigate the application code for memory leaks using profiling tools (e.g., pprof for Go, VisualVM for Java).

### 1.3 ImagePullBackOff or ErrImagePull

Kubernetes cannot pull the container image from the registry.

**Common Causes:**
- Typo in the image name or tag.
- Image does not exist in the registry.
- Kubernetes nodes do not have credentials to access the private registry (missing `imagePullSecrets`).

**Investigation Steps:**
1. Check events for the exact pull error:
   ```bash
   kubectl describe pod <pod-name> -n <namespace>
   ```
2. Verify the image pull secret exists and is valid:
   ```bash
   kubectl get secret <secret-name> -n <namespace> -o yaml
   ```

## 2. Deployment Issues

### 2.1 Rollout Stuck

A deployment rollout is paused or not progressing.

**Common Causes:**
- The new pods are failing readiness probes.
- Insufficient resources in the cluster to schedule the new pods.
- Image pull errors on the new pods.

**Investigation Steps:**
1. Check rollout status:
   ```bash
   kubectl rollout status deployment/<deployment-name> -n <namespace>
   ```
2. List the pods and look for the new ReplicaSet pods:
   ```bash
   kubectl get pods -l app=<app-name> -n <namespace>
   ```
3. Describe the failing pods to find the issue.

### 2.2 Rollback Procedures

If a bad deployment went out, you need to rollback immediately.

**Actions:**
1. View rollout history:
   ```bash
   kubectl rollout history deployment/<deployment-name> -n <namespace>
   ```
2. Undo the rollout (revert to previous revision):
   ```bash
   kubectl rollout undo deployment/<deployment-name> -n <namespace>
   ```

## 3. Service and Connectivity

### 3.1 Service Unreachable

You cannot connect to an application via its Service.

**Common Causes:**
- Service selectors don't match any pod labels.
- The pods are not in the `Ready` state (failing readiness probes).
- Network policies are blocking traffic.

**Investigation Steps:**
1. Check if the service has endpoints (matching pods):
   ```bash
   kubectl get endpoints <service-name> -n <namespace>
   ```
2. Verify the selector labels on the service:
   ```bash
   kubectl get service <service-name> -n <namespace> -o yaml
   ```
3. Check if the pods are actually ready:
   ```bash
   kubectl get pods -n <namespace> -l <selector>
   ```

## 4. Autoscaling (HPA)

### 4.1 HPA Not Scaling

The Horizontal Pod Autoscaler is not scaling up despite high load.

**Common Causes:**
- Metrics server is not running or failing.
- Pods do not have resource requests defined (HPA needs requests to calculate percentage).
- HPA has reached its `maxReplicas` limit.

**Investigation Steps:**
1. Describe the HPA to see metrics and events:
   ```bash
   kubectl describe hpa <hpa-name> -n <namespace>
   ```
2. Check if metrics are available:
   ```bash
   kubectl top pods -n <namespace>
   ```
