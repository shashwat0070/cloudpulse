# CloudPulse

A cloud reliability proof of concept for a stateless API. It demonstrates guarded local recovery and a separate AWS deployment design using native ECS health checks.

## Customer problem and acceptance criteria

An operations team wants to reduce manual intervention for recoverable application failures without creating restart loops or exposing administrative endpoints. The local demo must detect three consecutive HTTP 503 responses, support a non-mutating dry run, limit repeated recovery attempts, and verify health after a reset. The AWS design must disable demo endpoints and avoid starting billable tasks by default.

## Architecture

```mermaid
flowchart LR
  H[Local FastAPI health] --> W[Watchdog policy]
  W --> D[Dry-run audit event]
  W --> R[Explicit local demo reset]
  R --> H
  E[Existing ECR image] --> F[Planned private ECS Fargate service]
  F --> L[CloudWatch logs]
  F --> C[Native health replacement and rollback]
```

The watchdog is a local simulation, not an AWS remediation controller. The proposed cloud deployment uses native ECS task replacement instead of exposing a custom reset endpoint. EventBridge and Lambda are not implemented.

## Reproduce the demo

Use Python 3.13 and install the repository requirements in a virtual environment.

```sh
python -m pip install -r requirements.txt
python -m unittest -v test_watchdog test_watchdog_integration
CLOUDPULSE_DEMO_MODE=true python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```sh
curl -X POST http://127.0.0.1:8000/demo/fail
python watchdog.py --interval 1 --checks 3
python watchdog.py --interval 1 --checks 3 --apply
curl http://127.0.0.1:8000/health
```

Expected: dry run leaves health at 503; explicit apply restores 200. Stop the server after the demo.

## Review evidence

The [December 15 review-branch CI run](https://github.com/shashwat0070/cloudpulse/actions/runs/49572725586) completed successfully for application unit and real loopback HTTP tests, hardened container smoke testing, Terraform validation and mocked Terraform safety tests. This evidence applies to commit d660ff8aa22ae008862228236da4ebff19cfb3ce, not to an actual AWS deployment.

- [Local recovery architecture and demo](docs/local-recovery-demo.md)
- [AWS deployment and teardown runbook](docs/aws-deployment.md)
- Container smoke test: `bash scripts/container-smoke.sh`
- Offline infrastructure checks: from `infra`, run `terraform init -backend=false -input=false`, `terraform validate`, and `terraform test -no-color`.

## Deployment decision and limits

Fargate reduces host management but existing private networking, ECR connectivity and per-task costs must be considered. The Terraform module does not create a VPC, NAT gateway, ECR repository or load balancer. Two subnet IDs alone do not prove distinct availability zones or private routing; verify those prerequisites before planning. The default task count is zero, which is not a guarantee of zero AWS cost. No AWS plan, apply, live deployment, production availability or savings have been verified.

Owner review and explicit cost approval are required before provisioning. See the runbook for rollback and teardown.
