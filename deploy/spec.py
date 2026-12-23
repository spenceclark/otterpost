"""Render the App Platform spec offline. Secrets come from the invoking environment."""

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

SERVICE = "40000000-0000-4000-8000-000000000001"
HOSTED = {"APP_ENV": "hosted"}
PRIVATE = {
    **HOSTED,
    "OTTO_ENABLED": "true",
    "DEMO_CONTROLS": "false",
    "LIVE_SMS_ENABLED": "false",
    "MODEL_PROVIDER": "scripted",
    "LANGSMITH_TRACING": "false",
}
# App Platform probes the two internal-only services by dynamic IP.
# Business calls authenticate independently of the Host header.
VENDOR = {**HOSTED, "FIXTURES": "false", "SMS_PROVIDER": "simulated", "LIVE_SMS_ENABLED": "false"}
SETTINGS = {
    "partner": {**VENDOR, "ROLE": "partner", "AllowedHosts": "*"},
    "backend": {
        **VENDOR,
        "COURIER_URL": "http://partner:8080",
        "AllowedHosts": "*",
    },
    "bff": {
        **PRIVATE,
        "VENDOR_URL": "http://backend:8080",
        "WORKER_URL": "http://otto:8000",
        "SERVICE_ID": SERVICE,
    },
    "otto": PRIVATE,
    "migrate": {
        **HOSTED,
        "PGPORT": "5432",
        "PGDATABASE": "postgres",
        "OTTO_ENABLED": "true",
        "SERVICE_ID": SERVICE,
        "SERVICE_NAME": "Otto",
        "EXCLUDED_EVENTS": "{}",
        "SUBSCRIBER_URL": "http://bff:8000/internal/notifications",
    },
}
# Component variable -> deployment secret. Each runtime receives only its own DSN.
SECRETS = {
    "partner": {"OPERATIONS_DSN": "PARTNER_DSN", "PARTNER_TOKEN": "PARTNER_TOKEN"},
    "backend": {
        "OPERATIONS_DSN": "VENDOR_DSN",
        "PARTNER_TOKEN": "PARTNER_TOKEN",
        "COURIER_WEBHOOK_SECRET": "COURIER_WEBHOOK_SECRET",
    },
    "bff": {
        k: k
        for k in (
            "APPLICATION_DSN",
            "VENDOR_TOKEN",
            "SUBSCRIPTION_SECRET",
            "WORKER_TOKEN",
            "EVENT_TOKEN",
        )
    },
    "otto": {k: k for k in ("OTTO_DSN", "WORKER_TOKEN", "EVENT_TOKEN", "REFUND_TOKEN")},
    "migrate": {
        **{
            k: k
            for k in (
                "PGHOST",
                "PGUSER",
                "PGPASSWORD",
                "VENDOR_TOKEN",
                "SUBSCRIPTION_SECRET",
                "ALEX_HASH",
                "SAM_HASH",
                "DISPATCH_HASH",
            )
        },
        "OTTO_DSN": "CHECKPOINT_DSN",
    },
}
IMAGES = {
    "backend": "vendor",
    "partner": "vendor",
    "bff": "portal",
    "otto": "runtime",
    "migrate": "migrations",
}
PORTS = {"backend": 8080, "partner": 8080, "bff": 8000, "otto": 8000}


def component_env(name: str, secrets: dict[str, str]) -> dict[str, str]:
    private = {**SECRETS[name], "DB_CA_PEM": "DB_CA_PEM"}
    return {**SETTINGS[name], **{key: secrets[source] for key, source in private.items()}}


def render(digests: dict[str, str], secrets: dict[str, str]) -> dict[str, Any]:
    services, jobs = [], []
    for name, target in IMAGES.items():
        digest = digests[target]
        if not re.fullmatch("sha256:[0-9a-f]{64}", digest):
            raise ValueError("Every component needs a SHA-256 image digest")
        component: dict[str, Any] = {
            "name": name,
            "image": {
                "registry_type": "DOCR",
                "registry": secrets["REGISTRY"],
                "repository": "otterpost-" + target,
                "digest": digest,
            },
            "instance_count": 1,
            "instance_size_slug": "apps-s-1vcpu-1gb",
            "envs": [
                {
                    "key": key,
                    "value": value,
                    "scope": "RUN_TIME",
                    "type": "GENERAL" if key in SETTINGS[name] else "SECRET",
                }
                for key, value in component_env(name, secrets).items()
            ],
        }
        if name == "migrate":
            jobs.append({**component, "kind": "PRE_DEPLOY"})
            continue
        port = PORTS[name]
        if name == "bff":
            component["http_port"] = port
        else:
            component["internal_ports"] = [port]
        component["health_check"] = {
            "port": port,
            "http_path": "/health/live" if name == "partner" else "/health/ready",
            "initial_delay_seconds": 15,
            "period_seconds": 10,
            "timeout_seconds": 5,
            "failure_threshold": 12,
        }
        services.append(component)
    return {
        "name": "otterpost-staging",
        "region": "lon",
        "services": services,
        "jobs": jobs,
        "ingress": {
            "rules": [
                {
                    "component": {"name": "bff", "preserve_path_prefix": True},
                    "match": {"path": {"prefix": "/"}},
                }
            ]
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--example", action="store_true", help="Use inert placeholders for offline schema checks"
    )
    parser.add_argument("--output", help="Create a new private spec file outside source control")
    args = parser.parse_args()
    if args.example:
        values = {s: "placeholder-" + s for mapping in SECRETS.values() for s in mapping.values()}
        values["REGISTRY"] = "example-registry"
        values["DB_CA_PEM"] = "placeholder-ca"
        print(json.dumps(render(dict.fromkeys(IMAGES.values(), "sha256:" + "0" * 64), values)))
        return
    if not args.output:
        parser.error("Choose --example or a new private --output path")
    if Path(args.output).resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Store the private spec outside the checkout")
    data = render(
        {target: os.environ[target.upper() + "_DIGEST"] for target in IMAGES.values()},
        dict(os.environ),
    )
    with open(
        args.output, "x", encoding="utf8", opener=lambda p, f: os.open(p, f, 0o600)
    ) as output:
        json.dump(data, output)


if __name__ == "__main__":
    main()
