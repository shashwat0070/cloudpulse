# Local recovery watchdog

## Business problem
A transient application failure should not trigger an uncontrolled restart loop. This lab demonstrates a guarded detect-decide-remediate-verify cycle using the existing FastAPI demo endpoints.

```mermaid
flowchart LR
  A[Local health endpoint] --> B[Watchdog policy]
  B -->|Consecutive 503s and cooldown satisfied| C{Apply enabled?}
  C -->|No| D[Log proposed reset]
  C -->|Yes| E[Demo reset endpoint]
  E --> F[Verify health]
  B -->|Other status or transport error| G[Investigate or wait]
```

## Demo (Python 3.10+)
In the repository root, after installing the app dependencies:
```sh
CLOUDPULSE_DEMO_MODE=true python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
In a second terminal:
```sh
curl -X POST http://127.0.0.1:8000/demo/fail
python watchdog.py --interval 1 --checks 4
python watchdog.py --interval 1 --checks 4 --apply
curl http://127.0.0.1:8000/health
python -m unittest -v test_watchdog
```
Expected behavior: dry run logs a reset decision without modifying state. Apply mode issues the local demo reset after three consecutive 503 responses and checks whether health returns to 200. Other response codes or network failures are not automatically reset.

## Tradeoffs and limitations
- In-memory failure and cooldown state is deliberately simple; it does not coordinate multiple watchdog processes.
- Loopback-only targeting, disabled environment proxies and disabled redirects constrain the demo scope. Run only against your own local CloudPulse instance.
- A single HTTP health signal is not enough to identify root causes. An upstream dependency failure can look like an application failure.
- This is a simulation, not a production AWS deployment. No measured uptime or cost savings are claimed.
- Production candidate: CloudWatch alarms -> EventBridge -> Lambda or Systems Manager Automation, with IAM least privilege, DynamoDB conditional writes for distributed deduplication and cooldown, audit records, and manual escalation. Compare against native ECS health checks and replacement before adding custom automation.

## Acceptance criteria
Three consecutive 503 checks trigger a proposed reset; a healthy response clears the streak; cooldown limits repeated attempts; dry-run never posts a reset; failed recovery remains visible in logs. Unit tests cover policy decisions with mocked HTTP responses; integration tests exercise the actual FastAPI app over loopback TCP. Cloud deployment is a separate validation task.

## Repeatable verification
Run `python -m unittest -v test_watchdog test_watchdog_integration` after installing dependencies. The integration suite starts and stops its own server on an ephemeral port; no external network or AWS credentials are needed. GitHub Actions runs this suite on pull requests to main and pushes to main.

Local verification on 2026-12-13: all six unit and three integration tests passed under Python 3.13.5, FastAPI 0.128.2 and Uvicorn 0.48.0 (the available sandbox versions, not the repository's exact dependency pins). CI must separately verify installation of the pinned requirements. No live AWS deployment has been performed.

## AWS deployment readiness gate
Before a real deployment, review a Terraform plan for an ECS service with health checks, private service networking as appropriate, ECR image publishing, minimal execution-role permissions and bounded log retention. Keep demo endpoints disabled in any shared environment. Prefer native ECS task replacement for unhealthy tasks; only introduce custom remediation when evidence shows that it solves a distinct operational need. Require an approved budget, a configured AWS account and region, a rollback and teardown plan, and a deployment smoke test. Do not apply infrastructure solely to demonstrate this lab without cost approval.
