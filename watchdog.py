"""Local CloudPulse watchdog. Dry-run unless --apply is explicitly set."""
import argparse
import json
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


@dataclass
class Policy:
    threshold: int = 3
    cooldown: float = 30.0
    failures: int = 0
    last_attempt: float | None = None

    def __post_init__(self):
        if self.threshold < 1 or self.cooldown < 0:
            raise ValueError("threshold must be positive and cooldown nonnegative")

    def observe(self, status: int | None, now: float) -> str:
        if status == 200:
            self.failures = 0
            return "healthy"
        # Only a confirmed demo-service 503 is eligible for reset.
        if status != 503:
            self.failures = 0
            return "investigate"
        self.failures += 1
        if self.failures < self.threshold:
            return "wait"
        if self.last_attempt is not None and now - self.last_attempt < self.cooldown:
            return "cooldown"
        self.last_attempt = now
        self.failures = 0
        return "reset"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_status(port: int, path: str, method: str = "GET") -> int | None:
    # Hard-coded loopback, no proxies or redirects: never reset a remote service.
    opener = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(f"http://127.0.0.1:{port}{path}", method=method)
    try:
        with opener.open(request, timeout=2) as response:
            return response.status
    except HTTPError as exc:
        return exc.code
    except (URLError, TimeoutError, OSError):
        return None


def tick(policy: Policy, port: int, apply: bool, now: float) -> dict:
    status = request_status(port, "/health")
    decision = policy.observe(status, now)
    event = {"health_status": status, "decision": decision, "apply": apply}
    if decision == "reset" and apply:
        event["reset_status"] = request_status(port, "/demo/reset", "POST")
        event["verified_healthy"] = request_status(port, "/health") == 200
    return event


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--threshold", type=int, default=3)
    parser.add_argument("--cooldown", type=float, default=30)
    parser.add_argument("--interval", type=float, default=2)
    parser.add_argument("--checks", type=int, default=15)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.interval <= 0 or args.checks < 1:
        parser.error("port, interval or checks out of range")
    try:
        policy = Policy(args.threshold, args.cooldown)
    except ValueError as exc:
        parser.error(str(exc))
    for i in range(args.checks):
        print(json.dumps(tick(policy, args.port, args.apply, time.monotonic())), flush=True)
        if i + 1 < args.checks:
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
