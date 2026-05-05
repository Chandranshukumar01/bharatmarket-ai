# BharatMarket AI - Terraform Variables
# Production Infrastructure Configuration (10k-50k RPS)

variable "aws_region" {
  description = "AWS region for deployment"
  type        = string
  default     = "ap-south-1"  # Mumbai for India market
}

variable "cluster_name" {
  description = "EKS cluster name"
  type        = string
  default     = "bharatmarket-production"
}

variable "vpc_cidr" {
  description = "VPC CIDR block"
  type        = string
  default     = "10.0.0.0/16"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "production"
}

# Database Configuration
variable "db_name" {
  description = "PostgreSQL database name"
  type        = string
  default     = "bharatmarket"
}

variable "db_username" {
  description = "PostgreSQL admin username"
  type        = string
  default     = "bharatmaster"
}

variable "db_password" {
  description = "PostgreSQL admin password (CHANGE THIS!)"
  type        = string
  sensitive   = true
  default     = "CHANGE_ME_IN_PRODUCTION"
}

variable "redis_auth_token" {
  description = "Redis AUTH token (CHANGE THIS!)"
  type        = string
  sensitive   = true
  default     = "CHANGE_ME_IN_PRODUCTION"
}

# Network Access
variable "allowed_public_cidrs" {
  description = "Allowed CIDRs for public EKS endpoint access"
  type        = list(string)
  default     = ["0.0.0.0/0"]  # CHANGE THIS FOR PRODUCTION
}

# Scaling Configuration
variable "api_min_nodes" {
  description = "Minimum API worker nodes"
  type        = number
  default     = 4
}

variable "api_max_nodes" {
  description = "Maximum API worker nodes"
  type        = number
  default     = 20
}

variable "api_desired_nodes" {
  description = "Desired API worker nodes"
  type        = number
  default     = 6
}

# Tags
variable "common_tags" {
  description = "Common tags for all resources"
  type        = map(string)
  default = {
    Project   = "bharatmarket-ai"
    ManagedBy = "terraform"
  }
}
