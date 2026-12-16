# Fargate deployment review (not deployed)

## Customer scenario
A team wants to run a small stateless API without managing hosts. Use native ECS health replacement rather than exposing the local demo reset endpoint.

## Preconditions
Existing private ECR repository and digest-pinned linux/amd64 image; two private subnets in distinct AZs in one VPC; security groups in that VPC; outbound access to ECR API/DKR, S3 and CloudWatch Logs via existing NAT or endpoints. Verify these manually; the module does not create or validate the network. Use the same AWS region for image and service, and a dedicated sandbox account. The module assumes the commercial AWS partition. Fixed resource names permit one lab per account/region.

## Offline configuration check
From infra:
```sh
terraform init -backend=false -input=false
terraform validate
```
CI performs these checks without cloud credentials. Provider download requires internet. This is schema validation, not an AWS plan or deployment.

## Deployment gate
Do not apply until the owner approves a budget and reviews the plan. Even with desired_count=0, resources are created and existing network services may cost money. The module creates no NAT, load balancer, public IP or ECR repository. Fargate runtime, log ingestion/storage, image storage and network costs depend on region and existing infrastructure. Use a dedicated state location, never commit state or credentials.

After approval, provide region, image, subnet_ids and security_group_ids in a local tfvars file outside the repository. Run terraform init, then terraform plan -var-file=/path/to/lab.tfvars -out=lab.tfplan. Inspect every resource, IAM scope and desired count before applying. Start with zero tasks, then explicitly plan one task only when approved. Use ECS service events, task health status and CloudWatch logs to verify startup; this private service has no public HTTP endpoint. For HTTP verification use an authorized existing private network client. Demo endpoints must return 404. Do not enable demo failure injection in AWS.

## Rollback and teardown
ECS deployment circuit breaker rolls back failed deployments when a previous completed deployment exists. For a first deployment, inspect failures and scale to zero. To remove the lab, review terraform plan -destroy with the same variables, then apply the reviewed destroy plan only with owner approval. Confirm tasks are stopped and lab log group, IAM role, service and cluster are removed. Existing ECR/network resources are outside this module's ownership.

## Tradeoff
Fargate reduces host management but private networking prerequisites and per-task cost matter. A single task is a low-cost demonstration, not high availability. Two tasks in distinct AZs improve availability but do not replace a load balancer or client routing design. No uptime or recovery savings are claimed.
