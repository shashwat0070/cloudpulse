# Offline infrastructure contract tests. No AWS credentials or resources required.
mock_provider "aws" {}

variables {
  image              = "123456789012.dkr.ecr.us-east-1.amazonaws.com/cloudpulse@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  subnet_ids         = ["subnet-11111111", "subnet-22222222"]
  security_group_ids = ["sg-11111111"]
}

run "safe_defaults" {
  command = plan

  assert {
    condition     = aws_ecs_service.app.desired_count == 0
    error_message = "Default configuration must not start tasks."
  }
  assert {
    condition     = !aws_ecs_service.app.network_configuration[0].assign_public_ip
    error_message = "Tasks must not receive public IP addresses."
  }
  assert {
    condition     = jsondecode(aws_ecs_task_definition.app.container_definitions)[0].readonlyRootFilesystem
    error_message = "Container root filesystem must be read-only."
  }
  assert {
    condition     = jsondecode(aws_ecs_task_definition.app.container_definitions)[0].environment[0].value == "false"
    error_message = "Demo mode must remain disabled."
  }
  assert {
    condition     = aws_ecs_service.app.deployment_circuit_breaker[0].rollback
    error_message = "Deployment rollback must remain enabled."
  }
}

run "reject_mutable_image" {
  command = plan
  variables {
    image = "123456789012.dkr.ecr.us-east-1.amazonaws.com/cloudpulse:latest"
  }
  expect_failures = [var.image]
}

run "reject_excess_tasks" {
  command = plan
  variables {
    desired_count = 3
  }
  expect_failures = [var.desired_count]
}

run "reject_single_subnet" {
  command = plan
  variables {
    subnet_ids = ["subnet-11111111"]
  }
  expect_failures = [var.subnet_ids]
}
