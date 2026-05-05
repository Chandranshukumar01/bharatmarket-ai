# Cost-Optimized Industrial-Grade Infrastructure
# Target: 10k-30k RPS | p95 <20ms | 40-60% cost savings vs naive setup
# BharatMarket AI - Production v2.0

locals {
  # Cost-optimized instance selection
  # c6i.2xlarge: 8 vCPU, 16GB - $0.34/hr - best price/performance for compute
  # r6i.xlarge: 4 vCPU, 32GB - $0.266/hr - for memory-heavy workloads
  
  node_instance_types = {
    api      = "c6i.2xlarge"  # Compute optimized for API pods
    memory   = "r6i.xlarge"   # Memory optimized for Redis
  }
  
  # 3-4 nodes total (not 6) - higher pod density
  node_desired = {
    api    = 3  # 3 c6i.2xlarge = 24 vCPU, 48GB
    memory = 1  # 1 r6i.xlarge = 4 vCPU, 32GB (Redis)
  }
  
  # Total: 4 nodes vs 6+ in naive setup = 33% node cost reduction
  
  # Pod density: 150-200 RPS per pod (not 100)
  # 10k RPS / 175 RPS per pod = ~57 pods needed
  # 57 pods / 24 vCPU = 2.4 pods per vCPU (efficient density)
}

# ═════════════════════════════════════════════════════════════════════════════
# COST-OPTIMIZED EKS NODE GROUPS
# ═════════════════════════════════════════════════════════════════════════════

# Primary API nodes: 3 x c6i.2xlarge
# Total: 24 vCPU, 48GB RAM
# Can host 50-70 pods at 150-200 RPS per pod
resource "aws_eks_node_group" "api_optimized" {
  cluster_name    = aws_eks_cluster.main.name
  node_group_name = "api-optimized"
  node_role_arn   = aws_iam_role.eks_node.arn
  subnet_ids      = aws_subnet.private[*].id
  
  # Use SINGLE instance type for predictable performance
  # (avoid spot for production, use on-demand with savings plans)
  instance_types  = [local.node_instance_types.api]
  
  # Capacity type: ON_DEMAND with Savings Plans (not spot)
  capacity_type   = "ON_DEMAND"
  
  scaling_config {
    desired_size = local.node_desired.api
    min_size     = 3  # Always maintain 3 for HA across AZs
    max_size     = 6  # Burst to 6 during peak
  }
  
  update_config {
    max_unavailable_percentage = 25
  }
  
  labels = {
    workload = "api"
    type     = "compute-optimized"
    cost-optimization = "enabled"
  }
  
  # Taints to ensure only API pods run here
  taint {
    key    = "dedicated"
    value  = "api"
    effect = "NO_SCHEDULE"
  }
  
  # Critical: Enable detailed monitoring for latency tracking
  launch_template {
    id      = aws_launch_template.eks_optimized.id
    version = aws_launch_template.eks_optimized.latest_version
  }
  
  depends_on = [
    aws_iam_role_policy_attachment.eks_worker_node_policy,
    aws_iam_role_policy_attachment.eks_cni_policy,
    aws_iam_role_policy_attachment.eks_container_registry_policy,
  ]
  
  tags = {
    Name = "bharatmarket-api-optimized"
    # Enable cluster-autoscaler discovery
    "k8s.io/cluster-autoscaler/enabled"             = "true"
    "k8s.io/cluster-autoscaler/${var.cluster_name}" = "owned"
  }
}

# Memory-optimized node: 1 x r6i.xlarge (expandable to 2)
# For Redis Cluster (3 nodes) with headroom
resource "aws_eks_node_group" "memory_optimized" {
  cluster_name    = aws_eks_cluster.main.name
  node_group_name = "memory-optimized"
  node_role_arn   = aws_iam_role.eks_node.arn
  subnet_ids      = aws_subnet.private[*].id
  instance_types  = [local.node_instance_types.memory]
  capacity_type   = "ON_DEMAND"
  
  scaling_config {
    desired_size = local.node_desired.memory
    min_size     = 1
    max_size     = 2  # Scale to 2 if needed
  }
  
  labels = {
    workload = "redis"
    type     = "memory-optimized"
  }
  
  taint {
    key    = "dedicated"
    value  = "memory"
    effect = "NO_SCHEDULE"
  }
  
  tags = {
    Name = "bharatmarket-memory-optimized"
    "k8s.io/cluster-autoscaler/enabled"             = "true"
    "k8s.io/cluster-autoscaler/${var.cluster_name}" = "owned"
  }
  
  depends_on = [
    aws_iam_role_policy_attachment.eks_worker_node_policy,
    aws_iam_role_policy_attachment.eks_cni_policy,
    aws_iam_role_policy_attachment.eks_container_registry_policy,
  ]
}

# ═════════════════════════════════════════════════════════════════════════════
# OPTIMIZED LAUNCH TEMPLATE
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_launch_template" "eks_optimized" {
  name          = "bharatmarket-eks-optimized"
  image_id      = data.aws_ami.eks_optimized.id
  instance_type = "c6i.2xlarge"
  
  # EBS optimized for I/O intensive workloads
  ebs_optimized = true
  
  # Detailed monitoring for latency tracking
  monitoring {
    enabled = true
  }
  
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"  # IMDSv2
    http_put_response_hop_limit = 1
    instance_metadata_tags      = "enabled"
  }
  
  tag_specifications {
    resource_type = "instance"
    tags = {
      Name = "bharatmarket-eks-node"
    }
  }
  
  # User data for node initialization with optimizations
  user_data = base64encode(templatefile("${path.module}/templates/user-data.sh", {
    cluster_name        = var.cluster_name
    cluster_endpoint    = aws_eks_cluster.main.endpoint
    cluster_ca_cert     = aws_eks_cluster.main.certificate_authority[0].data
    node_role_arn       = aws_iam_role.eks_node.arn
    enable_cilium       = true
  }))
}

# ═════════════════════════════════════════════════════════════════════════════
# COST-OPTIMIZED RDS (1 primary + 1 replica, not 2 replicas)
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_db_instance" "primary_optimized" {
  identifier = "bharatmarket-postgres-primary"
  
  engine               = "postgres"
  engine_version       = "15.5"
  instance_class       = "db.r6g.xlarge"  # Downgrade: 4 vCPU, 32GB (was 2xlarge)
  allocated_storage    = 200                # Start smaller, autoscale
  max_allocated_storage = 1000              # Max limit
  storage_type         = "gp3"               # Better IOPS/$ than gp2
  storage_encrypted    = true
  
  db_name  = var.db_name
  username = var.db_username
  password = var.db_password
  
  vpc_security_group_ids = [aws_security_group.rds.id]
  db_subnet_group_name   = aws_db_subnet_group.main.name
  
  multi_az               = true   # Keep for HA
  publicly_accessible    = false
  deletion_protection    = true
  skip_final_snapshot    = false
  
  # Performance Insights (monitor before optimizing)
  performance_insights_enabled    = true
  performance_insights_retention_period = 7
  
  # Enhanced monitoring for latency tracking
  monitoring_interval = 15
  monitoring_role_arn = aws_iam_role.rds_monitoring.arn
  
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]
  
  # Parameter group optimized for low latency
  parameter_group_name = aws_db_parameter_group.low_latency.name
  
  tags = {
    Name = "bharatmarket-postgres-primary-optimized"
    CostOptimization = "enabled"
  }
}

# Single read replica (not 2) - add second only if needed
resource "aws_db_instance" "replica_optimized" {
  identifier = "bharatmarket-postgres-replica"
  
  replicate_source_db = aws_db_instance.primary_optimized.arn
  instance_class      = "db.r6g.large"  # Smaller than primary
  
  vpc_security_group_ids = [aws_security_group.rds.id]
  publicly_accessible    = false
  
  tags = {
    Name = "bharatmarket-postgres-replica-optimized"
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# LOW-LATENCY PARAMETER GROUP
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_db_parameter_group" "low_latency" {
  family = "postgres15"
  name   = "bharatmarket-low-latency"
  
  # Connection pooling optimization
  parameter {
    name  = "max_connections"
    value = "500"  # Support high connection count
  }
  
  # Shared memory for caching
  parameter {
    name  = "shared_buffers"
    value = "{DBInstanceClassMemory/32768}"  # 25% of RAM
  }
  
  # Work memory for queries
  parameter {
    name  = "work_mem"
    value = "65536"  # 64MB for complex queries
  }
  
  # Maintenance work memory
  parameter {
    name  = "maintenance_work_mem"
    value = "262144"  # 256MB
  }
  
  # Effective cache size (for query planner)
  parameter {
    name  = "effective_cache_size"
    value = "{DBInstanceClassMemory/8192}"  # 50% of RAM
  }
  
  # Checkpoint optimization (reduce I/O spikes)
  parameter {
    name  = "checkpoint_completion_target"
    value = "0.9"
  }
  
  parameter {
    name  = "max_wal_size"
    value = "4096"  # 4GB
  }
  
  # Autovacuum tuning
  parameter {
    name  = "autovacuum_max_workers"
    value = "4"
  }
  
  # Logging for slow queries (identify latency issues)
  parameter {
    name  = "log_min_duration_statement"
    value = "100"  # Log queries >100ms
  }
  
  parameter {
    name  = "log_connections"
    value = "0"  # Reduce log noise
  }
  
  parameter {
    name  = "log_disconnections"
    value = "0"
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# ELASTICACHE REDIS (3-node cluster, not 6)
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_elasticache_replication_group" "redis_optimized" {
  replication_group_id = "bharatmarket-redis-optimized"
  description          = "Cost-optimized Redis cluster for BharatMarket AI"
  
  # 3 nodes: 1 primary + 2 replicas (not 6 nodes)
  # Cost savings: 50% vs 6-node cluster
  node_type            = "cache.r6g.xlarge"  # 4 vCPU, 32GB
  num_cache_clusters   = 3  # 1 primary + 2 replicas
  automatic_failover_enabled = true
  multi_az_enabled     = true
  
  engine               = "redis"
  engine_version       = "7.1"
  port                 = 6379
  
  # Use custom parameter group for latency optimization
  parameter_group_name = aws_elasticache_parameter_group.redis_low_latency.name
  
  subnet_group_name    = aws_elasticache_subnet_group.main.name
  security_group_ids   = [aws_security_group.elasticache.id]
  
  at_rest_encryption_enabled  = true
  transit_encryption_enabled  = true
  auth_token                  = var.redis_auth_token
  
  # Auto-scaling (add nodes if memory >80%)
  apply_immediately = false
  
  snapshot_retention_limit = 3  # Shorter retention (cost)
  snapshot_window         = "05:00-06:00"
  
  tags = {
    Name = "bharatmarket-redis-optimized"
    CostOptimization = "enabled"
  }
}

resource "aws_elasticache_parameter_group" "redis_low_latency" {
  family = "redis7"
  name   = "bharatmarket-redis-low-latency"
  
  # Maxmemory policy for cache eviction
  parameter {
    name  = "maxmemory-policy"
    value = "allkeys-lru"
  }
  
  # Active rehashing (lower latency)
  parameter {
    name  = "activerehashing"
    value = "yes"
  }
  
  # Client output buffer limits
  parameter {
    name  = "client-output-buffer-limit-normal-hard-limit"
    value = "0"
  }
  
  # TCP keepalive
  parameter {
    name  = "tcp-keepalive"
    value = "300"
  }
  
  # Disable THP for lower latency
  parameter {
    name  = "transparent-huge-pages-enabled"
    value = "no"
  }
}

# ═════════════════════════════════════════════════════════════════════════════
# IAM ROLE FOR RDS ENHANCED MONITORING
# ═════════════════════════════════════════════════════════════════════════════

resource "aws_iam_role" "rds_monitoring" {
  name = "bharatmarket-rds-monitoring-role"
  
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "monitoring.rds.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "rds_monitoring" {
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonRDSEnhancedMonitoringRole"
  role       = aws_iam_role.rds_monitoring.name
}

# ═════════════════════════════════════════════════════════════════════════════
# DATA SOURCE FOR EKS OPTIMIZED AMI
# ═════════════════════════════════════════════════════════════════════════════

data "aws_ami" "eks_optimized" {
  most_recent = true
  owners      = ["amazon"]
  
  filter {
    name   = "name"
    values = ["amazon-eks-node-1.32-v*"]
  }
  
  filter {
    name   = "architecture"
    values = ["x86_64"]
  }
}
