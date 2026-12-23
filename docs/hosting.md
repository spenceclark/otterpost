# Phase 4B staging runbook

**Temporary cloud rehearsal on 23 December 2026.** The London deployment used four private images in DigitalOcean Container Registry and an existing Supabase project. The app and registry were removed after the test. See [the build record](build-order.md#temporary-cloud-rehearsal) for results. This profile runs scripted Otto against synthetic parcels. It disables live SMS, Twilio callbacks, simulator controls, paid inference and LangSmith export. The [IE1 filming build](sms.md#filming-setup) has its own workflow.

## Check client identity before enabling public traffic

The recovery work keeps the existing proxy trust settings. The BFF limits requests by the ASGI client address and removes idle buckets on the next periodic sweep. The [local proxy test](../backend/tests/test_recovery.py) supplies an explicit trusted hop, checks two client addresses, rejects a spoof from an untrusted hop and verifies expiry. The local HTTPS rehearsal does not establish the DigitalOcean forwarding chain.

Before another public deployment, verify which private peers can reach the BFF and how the ingress overwrites or appends forwarding headers. Set Uvicorn's `FORWARDED_ALLOW_IPS` only to verified ingress addresses or ranges. Avoid wildcard trust. Through the real ingress use two independent clients, exhaust the synthetic login budget on one, verify the other can sign in, then repeat with a spoofed forwarding header. Do not log credentials or full headers. If the hops cannot be authenticated, retain the restrictive setting and enforce per-client limits at the trusted edge. **Public ingress verification remains pending.** The hosted vendor and IE1 images remain separate from [12.1](recovery-results.md).

## Run the rehearsal

Use Docker with Linux containers, Compose v2 and uv from the checkout root. No cloud account or .env file is needed. Initial builds need access to image and package registries.

```powershell
uv sync --locked
uv run python deploy/rehearse.py --build
```

[The rehearsal](../deploy/rehearse.py) builds the four local images below. Omit `--build` to repeat with those images. It creates a unique Compose project, generates throwaway passwords and certificates, and binds only a random loopback HTTPS port. It removes that project and its volumes on exit. It does not use or reset the normal demo database.

The check runs the pre-deploy job twice on TLS-enabled Postgres 17, then checks that a database with a changed account hash fails bootstrap. It sets the clock ten minutes behind before startup, checks recovery, rejects the public demo login and tests Secure cookies, CSRF, hidden routes, signed delivery and an Otto reply. A separate SDK caller discovers the private skill. It replays a message, polls, reads the completed task after replacing Otto and verifies the original portal session still works.

For the [refund desk alone](../README.md#refund-desk-fixture), use the normal integrated demo. Its control panel and public fixture passwords are local only.

## Review the deployment offline

[The generator](../deploy/spec.py) produces a JSON [App Platform spec](https://docs.digitalocean.com/products/app-platform/reference/app-spec/). With doctl installed, validate an inert example without using an account or a reachable API server. Check for exit code zero.

```powershell
uv run python deploy/spec.py --example | doctl apps spec validate --schema-only --api-url http://127.0.0.1:1 -
$LASTEXITCODE
```

The example uses placeholder secrets and all-zero digests. Never deploy it. The proposed region is London with one fixed instance per service and a pre-deploy job. Validate instance availability, sizing, costs and access restrictions before provisioning. Review [internal routing](https://docs.digitalocean.com/products/app-platform/how-to/manage-internal-routing/) for the selected platform.

| Component | Docker target and repository | Reachability | Credentials |
| --- | --- | --- | --- |
| bff | `portal` / `otterpost-portal` | Only HTTPS ingress target, port 8000 | APPLICATION_DSN, VENDOR_TOKEN, SUBSCRIPTION_SECRET, WORKER_TOKEN, EVENT_TOKEN |
| otto | `runtime` / `otterpost-runtime` | Internal 8000, including A2A | OTTO_DSN, WORKER_TOKEN, EVENT_TOKEN, REFUND_TOKEN |
| backend | `hosted-vendor` / `otterpost-vendor` | Internal 8080 | VENDOR_DSN, PARTNER_TOKEN, COURIER_WEBHOOK_SECRET |
| partner | Same vendor digest | Internal 8080 | PARTNER_DSN, PARTNER_TOKEN |
| migrate | `migrations` / `otterpost-migrations` | PRE_DEPLOY only | PGHOST, PGUSER, PGPASSWORD, CHECKPOINT_DSN, VENDOR_TOKEN, SUBSCRIPTION_SECRET, ALEX_HASH, SAM_HASH, DISPATCH_HASH |

Each component also receives the issuing database CA as `DB_CA_PEM`. The generator maps both vendor DSNs to the respective process's `OPERATIONS_DSN`, and the checkpoint owner's DSN to `OTTO_DSN` only in the job. Keep the service tokens independent, with at least 32 random bytes each encoded as hex. Store them as runtime secrets. The scripted caller is a test fixture outside the app spec. Its sole credential is REFUND_TOKEN.

The [vendor patch](../deploy/vendor.patch) is applied to a separate build and never to the [4A.1 image](vendor-release.json). It uses the database UTC minute clock, partner authentication and verified database connections. There is no accelerated filming clock. The internal HTTP origins assume trusted private networking. The external portal does not route to Otto. Internal application calls still require their own credentials or signature.

## Retained staging database

Keep `.env.supabase.local`, `.env.supabase-ca.crt` and `.env.staging.local` private. All three are excluded from Git and Docker build contexts. The first file holds the database administrator connection and CA path. Never copy the administrator password to App Platform. The staging file holds the generated role passwords, application tokens, synthetic login passwords and their exact hashes. It is restricted to the current Windows user. Preserve these values in a private password manager before changing machines. The original registry name is historical.

For another authorised deployment, use a fresh registry and fresh registry digests. Derive `PGHOST` from the session pooler connection, and use the contents of the CA file as `DB_CA_PEM`. Append `PROJECT_SUFFIX` (including its leading dot) to each database username. For `PGUSER` use `otterpost_migrator` with that suffix and for `PGPASSWORD` use `OTTERPOST_MIGRATOR_PASSWORD`. Assemble the five DSNs below with the corresponding upper-case role name followed by `_PASSWORD`. Use the account hashes and service credentials unchanged. Keep the cleartext customer and Dispatch passwords local. The generator reads environment variables, it does not load these private files automatically.

The database retains synthetic history and service assignments. While the app is absent no worker or vendor clock is running. Check overdue work and ownership when starting again. Never reset this database using a local demo command.

## Prerequisites for a future authorised rollout

1. Use a dedicated, backed-up Supabase database, with automatic pause disabled for unattended deadlines. Keep `otterpost`, `application`, `otto` and `checkpoints` outside the exposed API schemas. Use the [direct endpoint or session pooler](https://supabase.com/docs/guides/database/connecting-to-postgres) on port 5432. Verify the CA and hostname. Avoid transaction pooling. Test the session search path, advisory locks, concurrent index creation and connection budget on the actual endpoint. The session pooler ignored startup options during the 4B check. The checkpoint owner and runtime clients now select their private search paths after opening the connection.
2. Provision five independent LOGIN roles without superuser, BYPASSRLS, CREATEROLE or CREATEDB. Assign `otterpost_app` to VENDOR_DSN, `otterpost_partner` to PARTNER_DSN, `portal_app` to APPLICATION_DSN, `otto_app` to OTTO_DSN and `otto_setup` to CHECKPOINT_DSN. Use separate random passwords. Python DSNs use PostgreSQL connection URIs with `sslmode=verify-full`. Both .NET connection strings use Npgsql syntax with `SSL Mode=VerifyFull`. Use database `postgres` throughout. When required by the session pooler use its project-qualified usernames.
3. Supply a separate migration login. The rehearsal uses a non-superuser with CREATEROLE, admin membership in the five roles and CREATE on the database for the migrator and checkpoint owner. The [bootstrap](../deploy/bootstrap.sql) creates the schemas, applies the histories, assigns schema permissions and registers the private subscriber. [Checkpoint setup](../backend/otterpost/agent/langchain/checkpoints.py) runs separately as `otto_setup`. Confirm managed permissions before deployment. Keep migration credentials out of all serving processes.
4. Generate three unique random login passwords and retain their exact Argon2id hashes across deployments. Use argon2-cffi PasswordHasher defaults or stronger settings. Public demo passwords are refused. The synthetic seed replaces local hashes before commit. A mismatch on replay stops the job. Rotate passwords in a coordinated maintenance window with the stored hashes. Never point this job at a shared or local demo database.
5. After approval, publish the tested images once to the named registry repositories. Set `REGISTRY` to the private DigitalOcean registry name. Supply `VENDOR_DIGEST`, `PORTAL_DIGEST`, `RUNTIME_DIGEST` and `MIGRATIONS_DIGEST` from the registry as immutable `sha256:…` references. Render with `uv run python deploy/spec.py --output <private-file>` using an access-controlled directory outside the checkout. The file contains **plaintext secrets** until accepted by the platform. Never log, upload to CI or commit it. Remove it securely after use.
6. Before opening access, verify edge TLS, private DNS, provider health probes, routing, authentication, database grants, signed relay, cookie handling, denial after takeover and restart recovery. The BFF readiness probe depends on the vendor. The partner uses liveness. App Platform probes the private .NET services using dynamic IPs in the Host header. Keep them off public ingress and authenticate service calls independently. Check the real ingress preserves long-lived event streams. Observe a due check across replacement and compare the operation ledger with the expected single receipt. Recheck provider behaviour on each deployment. The short rehearsal does not establish sustained capacity, availability or monthly cost.

## Rollback

Keep the previous image digests and a verified database backup. If pre-deploy fails, leave the old revision serving and inspect migration versions before retrying. SQL histories commit independently. For an incompatible change, restrict ingress, pause automation in Dispatch, drain workers and preserve new receipts. Restore into a separate database, reconcile changes since backup, and recheck access and outstanding deadlines before switching traffic. For a compatible schema, redeploy the previous digest set and recheck readiness. Never reset a hosted database with the demo scripts. No live rollback has been attempted.
