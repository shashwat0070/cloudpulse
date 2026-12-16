terraform {
  required_version = ">= 1.7, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "image" {
  description = "Existing ECR image URI pinned by SHA256 digest."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}\\.dkr\\.ecr\\.[a-z0-9-]+\\.amazonaws\\.com/[a-z0-9_./-]+@sha256:[a-f0-9]{64}$", var.image))
    error_message = "Supply a digest-pinned private ECR image URI."
  }
}

variable "subnet_ids" {
  description = "Existing private subnets with ECR, S3 and CloudWatch Logs connectivity."
  type        = set(string)
  validation {
    condition     = length(var.subnet_ids) >= 2
    error_message = "Provide at least two private subnets in distinct availability zones."
  }
}

variable "security_group_ids" {
  description = "Existing security groups allowing required outbound HTTPS; no public ingress."
  type        = set(string)
  validation {
    condition     = length(var.security_group_ids) > 0
    error_message = "Provide at least one security group."
  }
}

variable "desired_count" {
  description = "Defaults to zero; setting a positive value starts billable tasks."
  type        = number
  default     = 0
  validation {
    condition     = contains([0, 1, 2], var.desired_count)
    error_message = "This lab supports zero, one or two tasks."
  }
}

provider "aws" {
  region = var.region
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/ecs/cloudpulse-lab"
  retention_in_days = 7
}

resource "aws_ecs_cluster" "app" {
  name = "cloudpulse-lab"
}

resource "aws_iam_role" "execution" {
  name = "cloudpulse-lab-execution"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "execution" {
  name = "pull-image-and-write-logs"
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["ecr:BatchCheckLayerAvailability", "ecr:GetDownloadUrlForLayer", "ecr:BatchGetImage"]
        Resource = "arn:aws:ecr:${split(".", var.image)[3]}:${split(".", var.image)[0]}:repository/${split("@", join("/", slice(split("/", var.image), 1, length(split("/", var.image)))))[0]}"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.app.arn}:*"
      }
    ]
  })
}

resource "aws_ecs_task_definition" "app" {
  family                   = "cloudpulse-lab"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  container_definitions = jsonencode([{
    name                   = "cloudpulse"
    image                  = var.image
    essential              = true
    user                   = "10001:10001"
    readonlyRootFilesystem = true
    environment            = [{ name = "CLOUDPULSE_DEMO_MODE", value = "false" }]
    portMappings           = [{ containerPort = 8000, protocol = "tcp" }]
    healthCheck = {
      command     = ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
      interval    = 15
      timeout     = 3
      retries     = 3
      startPeriod = 10
    }
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.app.name
        awslogs-region        = var.region
        awslogs-stream-prefix = "app"
      }
    }
  }])
}

resource "aws_ecs_service" "app" {
  name            = "cloudpulse-lab"
  cluster         = aws_ecs_cluster.app.id
  task_definition = aws_ecs_task_definition.app.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"
  network_configuration {
    subnets          = var.subnet_ids
    security_groups  = var.security_group_ids
    assign_public_ip = false
  }
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  depends_on = [aws_iam_role_policy.execution]
}

output "cluster_name" {
  value = aws_ecs_cluster.app.name
}

output "service_name" {
  value = aws_ecs_service.app.name
}
