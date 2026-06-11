# AWS Operations Guide

This document outlines standard troubleshooting and operational procedures for AWS environments.

## 1. EC2 (Elastic Compute Cloud)

### 1.1 Instance Connectivity Issues
If you cannot SSH or connect to an EC2 instance:

1. **Check Security Groups**: Ensure the inbound rules allow traffic on the necessary port (e.g., 22 for SSH) from your IP address.
   ```bash
   aws ec2 describe-security-groups --group-ids sg-1234567890abcdef0
   ```
2. **Check Subnet Routing**: Ensure the subnet has a route to an Internet Gateway (if public) or NAT Gateway/Transit Gateway (if private).
3. **Use SSM Session Manager**: Instead of SSH, prefer using Systems Manager (SSM) Session Manager for secure shell access without opening inbound ports.
   ```bash
   aws ssm start-session --target i-1234567890abcdef0
   ```

## 2. EKS (Elastic Kubernetes Service)

### 2.1 Cluster Connectivity
If `kubectl` cannot connect to the EKS cluster:

1. **Update Kubeconfig**:
   ```bash
   aws eks update-kubeconfig --region <region> --name <cluster-name>
   ```
2. **IAM Authentication**: Ensure the AWS IAM user/role you are assuming is mapped in the `aws-auth` ConfigMap in the `kube-system` namespace.

### 2.2 Node Group Issues
If nodes are not joining the cluster:
1. Check the Auto Scaling Group (ASG) activity history in the EC2 console.
2. Verify the nodes have the correct IAM instance profile attached (needs `AmazonEKSWorkerNodePolicy`, `AmazonEC2ContainerRegistryReadOnly`, `AmazonEKS_CNI_Policy`).

## 3. IAM (Identity and Access Management)

### 3.1 Permission Denied Errors
When an AWS API call fails with `AccessDeniedException`:

1. **Decode Authorization Message**: Use STS to decode the error (you need `sts:DecodeAuthorizationMessage` permission).
   ```bash
   aws sts decode-authorization-message --encoded-message <long-encoded-string>
   ```
2. **Check Policies**: Review the attached IAM policies using the IAM Policy Simulator.

### 3.2 Service Accounts in EKS (IRSA)
To give a Kubernetes Pod access to AWS resources, use IAM Roles for Service Accounts (IRSA):
1. Create an IAM role with a trust policy allowing the OIDC provider to assume it.
2. Annotate the Kubernetes ServiceAccount with the IAM role ARN.

## 4. Load Balancers (ALB/NLB)

### 4.1 Target Group Health Checks Failing
If targets are marked unhealthy:
1. Verify the health check path and port in the Target Group settings.
2. Ensure the security group on the EC2 instances/Pods allows inbound traffic from the Load Balancer's security group (or VPC CIDR for NLB).
3. Check application logs to see if it is returning a 200 OK to the health check requests.

## 5. Cost Optimization

### 5.1 Quick Wins
- **Orphaned EBS Volumes**: Find and delete unattached EBS volumes.
  ```bash
  aws ec2 describe-volumes --filters Name=status,Values=available
  ```
- **Idle Load Balancers**: Delete ELBs that have no healthy targets.
- **Right-sizing**: Use AWS Compute Optimizer to find underutilized EC2 instances and downsize them.
- **Spot Instances**: Use Spot instances for stateless, fault-tolerant workloads in EKS.
