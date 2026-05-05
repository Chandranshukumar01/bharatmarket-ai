# BharatMarket AI - Production Infrastructure (10k-50k RPS)
# Terraform Configuration for Multi-Node Kubernetes Cluster
# Provider: AWS (adaptable for GCP/Azure)

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.23"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.11"
    }
  }

  backend "s3" {
    bucket         = "bharatmarket-terraform-state"
    key            = "production/infrastructure.tfstate"
    region         = "ap-south-1"
    encrypt        = true
    dynamodb_table = "terraform-locks"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "bharatmarket-ai"
      Environment = "production"
      ManagedBy   = "terraform"
    }
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# VPC & NETWORKING (High-Performance for 10k RPS)
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name = "bharatmarket-vpc"
  }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "bharatmarket-igw"
  }
}

# Public subnets for Load Balancer and NAT Gateway
resource "aws_subnet" "public" {
  count                   = 3
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, count.index)
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = {
    Name                        = "bharatmarket-public-${count.index + 1}"
    "kubernetes.io/role/elb"    = "1"
    "kubernetes.io/cluster/${var.cluster_name}" = "shared"
  }
}

# Private subnets for worker nodes (Kubernetes)
resource "aws_subnet" "private" {
  count             = 3
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.vpc_cidr, 8, count.index + 10)
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name                              = "bharatmarket-private-${count.index + 1}"
    "kubernetes.io/role/internal-elb" = "1"
    "kubernetes.io/cluster/${var.cluster_name}" = "shared"
  }
}

# NAT Gateway for private subnet internet access
resource "aws_eip" "nat" {
  count  = 1
  domain = "vpc"

  tags = {
    Name = "bharatmarket-nat-eip"
  }
}

resource "aws_nat_gateway" "main" {
  allocation_id = aws_eip.nat[0].id
  subnet_id     = aws_subnet.public[0].id

  tags = {
    Name = "bharatmarket-nat-gw"
  }

  depends_on = [aws_internet_gateway.main]
}

# Route tables
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = {
    Name = "bharatmarket-public-rt"
  }
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main.id
  }

  tags = {
    Name = "bharatmarket-private-rt"
  }
}

resource "aws_route_table_association" "public" {
  count          = 3
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table_association" "private" {
  count          = 3
  subnet_id      = aws_subnet.private[count.index].id
  route_table_id = aws_route_table.private.id
}

# ═════════════════════════════════════════════════════════════════════════════
# SECURITY GROUPS
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_security_group" "eks_cluster" {
  name_prefix = "bharatmarket-eks-cluster"
  vpc_id      = aws_vpc.main.id

  # Allow all internal VPC traffic
  ingress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    cidr_blocks = [var.vpc_cidr]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "bharatmarket-eks-cluster-sg"
  }
}

resource "aws_security_group" "eks_nodes" {
  name_prefix = "bharatmarket-eks-nodes"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    self      = true
  }

  ingress {
    from_port       = 0
    to_port         = 0
    protocol        = "-1"
    security_groups = [aws_security_group.eks_cluster.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "bharatmarket-eks-nodes-sg"
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# EKS CLUSTER (Kubernetes 1.32)
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_eks_cluster" "main" {
  name     = var.cluster_name
  version  = "1.32"
  role_arn = aws_iam_role.eks_cluster.arn

  vpc_config {
    subnet_ids              = aws_subnet.private[*].id
    endpoint_private_access = true
    endpoint_public_access  = true
    public_access_cidrs     = var.allowed_public_cidrs
    security_group_ids      = [aws_security_group.eks_cluster.id]
  }

  enabled_cluster_log_types = ["api", "audit", "authenticator", "controllerManager", "scheduler"]

  depends_on = [
    aws_iam_role_policy_attachment.eks_cluster_policy,
    aws_iam_role_policy_attachment.eks_vpc_resource_controller,
    aws_cloudwatch_log_group.eks_cluster,
  ]

  tags = {
    Name = var.cluster_name
  }
}

resource "aws_cloudwatch_log_group" "eks_cluster" {
  name              = "/aws/eks/${var.cluster_name}/cluster"
  retention_in_days = 30

  tags = {
    Name = "bharatmarket-eks-logs"
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# EKS MANAGED NODE GROUPS (10k RPS Optimized)
# ═════════════════════════════════════════════════════════════════════════════

# Primary worker nodes: API workloads
resource "aws_eks_node_group" "api" {
  cluster_name    = aws_eks_cluster.main.name
  node_group_name = "api-workers"
  node_role_arn   = aws_iam_role.eks_node.arn
  subnet_ids      = aws_subnet.private[*].id
  instance_types  = ["m6i.2xlarge"]  # 8 vCPU, 32GB RAM

  scaling_config {
    desired_size = 6
    min_size     = 4
    max_size     = 20
  }

  update_config {
    max_unavailable_percentage = 25
  }

  labels = {
    workload = "api"
    type     = "general"
  }

  taint {
    key    = "dedicated"
    value  = "api"
    effect = "NO_SCHEDULE"
  }

  depends_on = [
    aws_iam_role_policy_attachment.eks_worker_node_policy,
    aws_iam_role_policy_attachment.eks_cni_policy,
    aws_iam_role_policy_attachment.eks_container_registry_policy,
  ]

  tags = {
    Name = "bharatmarket-api-workers"
  }
}

# Memory-optimized nodes: Redis, Analytics
resource "aws_eks_node_group" "memory" {
  cluster_name    = aws_eks_cluster.main.name
  node_group_name = "memory-workers"
  node_role_arn   = aws_iam_role.eks_node.arn
  subnet_ids      = aws_subnet.private[*].id
  instance_types  = ["r6i.xlarge"]  # 4 vCPU, 32GB RAM

  scaling_config {
    desired_size = 3
    min_size     = 2
    max_size     = 10
  }

  labels = {
    workload = "memory"
    type     = "cache"
  }

  taint {
    key    = "dedicated"
    value  = "memory"
    effect = "NO_SCHEDULE"
  }

  depends_on = [
    aws_iam_role_policy_attachment.eks_worker_node_policy,
    aws_iam_role_policy_attachment.eks_cni_policy,
    aws_iam_role_policy_attachment.eks_container_registry_policy,
  ]

  tags = {
    Name = "bharatmarket-memory-workers"
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# IAM ROLES & POLICIES
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_iam_role" "eks_cluster" {
  name = "bharatmarket-eks-cluster-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "eks.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "eks_cluster_policy" {
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSClusterPolicy"
  role       = aws_iam_role.eks_cluster.name
}

resource "aws_iam_role_policy_attachment" "eks_vpc_resource_controller" {
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSVPCResourceController"
  role       = aws_iam_role.eks_cluster.name
}

resource "aws_iam_role" "eks_node" {
  name = "bharatmarket-eks-node-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "eks_worker_node_policy" {
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSWorkerNodePolicy"
  role       = aws_iam_role.eks_node.name
}

resource "aws_iam_role_policy_attachment" "eks_cni_policy" {
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKS_CNI_Policy"
  role       = aws_iam_role.eks_node.name
}

resource "aws_iam_role_policy_attachment" "eks_container_registry_policy" {
  policy_arn = "arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryReadOnly"
  role       = aws_iam_role.eks_node.name
}

# ═════════════════════════════════════════════════════════════════════════════
# RDS POSTGRESQL (External Managed Database)
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_db_subnet_group" "main" {
  name       = "bharatmarket-db-subnet"
  subnet_ids = aws_subnet.private[*].id

  tags = {
    Name = "bharatmarket-db-subnet"
  }
}

resource "aws_security_group" "rds" {
  name_prefix = "bharatmarket-rds"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.eks_nodes.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = []
  }

  tags = {
    Name = "bharatmarket-rds-sg"
  }
}

resource "aws_db_instance" "main" {
  identifier = "bharatmarket-postgres"

  engine               = "postgres"
  engine_version       = "15.5"
  instance_class       = "db.r6g.2xlarge"  # 8 vCPU, 64GB RAM
  allocated_storage    = 500
  max_allocated_storage = 1000
  storage_type         = "gp3"
  storage_encrypted    = true

  db_name  = var.db_name
  username = var.db_username
  password = var.db_password
  port     = 5432

  vpc_security_group_ids = [aws_security_group.rds.id]
  db_subnet_group_name   = aws_db_subnet_group.main.name

  multi_az               = true
  publicly_accessible    = false
  deletion_protection    = true
  skip_final_snapshot    = false
  final_snapshot_identifier = "bharatmarket-final-snapshot"

  backup_retention_period = 30
  backup_window          = "03:00-04:00"
  maintenance_window     = "Mon:04:00-Mon:05:00"

  performance_insights_enabled    = true
  performance_insights_retention_period = 7

  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]

  tags = {
    Name = "bharatmarket-postgres-primary"
  }
}

# Read replica for scaling reads
resource "aws_db_instance" "read_replica" {
  count = 2

  identifier = "bharatmarket-postgres-replica-${count.index + 1}"

  replicate_source_db = aws_db_instance.main.arn

  instance_class = "db.r6g.xlarge"  # 4 vCPU, 32GB RAM

  vpc_security_group_ids = [aws_security_group.rds.id]

  publicly_accessible = false

  tags = {
    Name = "bharatmarket-postgres-replica-${count.index + 1}"
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# ELASTICACHE REDIS (Cluster Mode)
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_elasticache_subnet_group" "main" {
  name       = "bharatmarket-cache-subnet"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_security_group" "elasticache" {
  name_prefix = "bharatmarket-elasticache"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.eks_nodes.id]
  }

  tags = {
    Name = "bharatmarket-elasticache-sg"
  }
}

resource "aws_elasticache_replication_group" "main" {
  replication_group_id = "bharatmarket-redis"
  description          = "Redis cluster for BharatMarket AI"

  node_type            = "cache.r6g.xlarge"  # 4 vCPU, 32GB RAM
  num_cache_clusters   = 3
  automatic_failover_enabled = true
  multi_az_enabled     = true

  engine               = "redis"
  engine_version       = "7.1"
  port                 = 6379
  parameter_group_name = "default.redis7.cluster.on"

  subnet_group_name    = aws_elasticache_subnet_group.main.name
  security_group_ids   = [aws_security_group.elasticache.id]

  at_rest_encryption_enabled  = true
  transit_encryption_enabled  = true
  auth_token                  = var.redis_auth_token

  snapshot_retention_limit = 7
  snapshot_window         = "05:00-06:00"

  tags = {
    Name = "bharatmarket-redis-cluster"
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# APPLICATION LOAD BALANCER
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_lb" "main" {
  name               = "bharatmarket-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = aws_subnet.public[*].id

  enable_deletion_protection = true
  enable_http2             = true
  idle_timeout             = 60

  access_logs {
    bucket  = aws_s3_bucket.logs.id
    prefix  = "alb-logs"
    enabled = true
  }

  tags = {
    Name = "bharatmarket-alb"
  }
}

resource "aws_security_group" "alb" {
  name_prefix = "bharatmarket-alb"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "bharatmarket-alb-sg"
  }
}

# S3 bucket for ALB logs
resource "aws_s3_bucket" "logs" {
  bucket = "bharatmarket-alb-logs-${data.aws_caller_identity.current.account_id}"

  tags = {
    Name = "bharatmarket-alb-logs"
  }
}

resource "aws_s3_bucket_policy" "logs" {
  bucket = aws_s3_bucket.logs.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        AWS = "arn:aws:iam::127311923021:root" # ELB account for ap-south-1
      }
      Action   = "s3:PutObject"
      Resource = "${aws_s3_bucket.logs.arn}/alb-logs/*"
    }]
  })
}

# ═════════════════════════════════════════════════════════════════════════════
# DATA SOURCES
# ═════════════════════════════════════════════════════════════════════════════

data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_caller_identity" "current" {}

# ═════════════════════════════════════════════════════════════════════════════
# OUTPUTS
# ═════════════════════════════════════════════════════════════════════════════

output "cluster_endpoint" {
  description = "EKS cluster endpoint"
  value       = aws_eks_cluster.main.endpoint
}

output "cluster_name" {
  description = "EKS cluster name"
  value       = aws_eks_cluster.main.name
}

output "rds_endpoint" {
  description = "RDS PostgreSQL endpoint"
  value       = aws_db_instance.main.endpoint
  sensitive   = true
}

output "redis_endpoint" {
  description = "ElastiCache Redis endpoint"
  value       = aws_elasticache_replication_group.main.primary_endpoint_address
  sensitive   = true
}

output "alb_dns" {
  description = "Application Load Balancer DNS"
  value       = aws_lb.main.dns_name
}

output "kubeconfig_command" {
  description = "Command to update kubeconfig"
  value       = "aws eks update-kubeconfig --region ${var.aws_region} --name ${aws_eks_cluster.main.name}"
}
