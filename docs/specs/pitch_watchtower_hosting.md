# Pitch: Watchtower hosting

**Status:** Shaped
**Builder:** Cloud agent (Cloud-Build Mode)
**Bettor:** Human PM
**Appetite:** Small Batch (2 weeks)

---

## Problem

Sapphire today runs only as local Docker Compose: Postgres 15 plus the Vault API on port 8000, dashboard at `/dashboard`. There is no login. The default `DATABASE_URL` uses a known compose password. Real Chase and Schwab statements cannot live on that setup.

The operator needs a private Vault on the Watchtower k3s node so the HTMX dashboard is reachable on the home LAN and Tailscale, while raw PDFs and ledger rows stay inside that node. This shaping PR does not deploy, apply, or change the cluster. Manifests land in a later homelab-k3s bet after this pitch is accepted.

## Appetite

**Small Batch (2 weeks).** Fixed time, variable scope.

**Good enough when time runs out:** one namespace, dedicated Postgres 16 PVC, Vault Deployment, HTTPS on `sapphire.watchtower.home.arpa`, Traefik basicAuth, NetworkPolicy, sealed secrets, `/api/v1/health` probes, a compose-to-cluster data migrate path, and a documented backup plus rollback path. Pocket ID SSO, HA Postgres, JARVIS on day one, and public internet exposure stay out.

## Decisions (Brian)

1. **Auth:** Traefik basicAuth for v1. Pocket ID waits.
2. **Postgres:** 16, digest-pinned like caster / interview-tutor / nextcloud (`docker.io/library/postgres@sha256:e17e86066e5ef83e0952a9347f5c792b7ece00972e2aa787a6986f471b3dd3d5`). The same bet bumps Sapphire `compose.yaml`, PR CI (`ci.yml` plus tests that assert `postgres:15`), and Watchtower mutation host Postgres (`sapphire-mutation-pg`) from 15 to 16 so local, CI, and the cluster match.
3. **Data:** migrate existing local compose ledger onto Watchtower. An empty hosted Vault is not the only path.
4. **Hostname:** `sapphire.watchtower.home.arpa`.
5. **Inference:** leave `VAULT_INFERENCE_URL` unset on the first deploy. Sealing the JARVIS model key into namespace `sapphire` is a later step. Ingest stays fail-soft without a model.

## Solution (breadboard)

```mermaid
flowchart LR
  client[LAN_or_Tailscale] -->|HTTPS| traefik[Traefik]
  traefik -->|basicAuth| vault[Vault_API]
  vault --> pg[(Postgres16_PVC)]
  compose[(Local_compose_dump)] -->|pg_restore| pg
  pg --> dump[pg_dumpall_backup]
```

Follow homelab-k3s `manifests/watchtower/<app>/` (see caster: dedicated Postgres, ClusterIP, HTTPS IngressRoute, cert-manager `watchtower-ca-issuer`). New hostnames use fleet URL standard `*.watchtower.home.arpa`, not `*.watchtower.local`.

1. **Namespace `sapphire`.** Vault Deployment (existing `Dockerfile`, pin image digest on `registry.watchtower.local/sapphire`) plus Postgres 16 StatefulSet. ClusterIP only. No NodePort, no hostPort, no Tailscale Funnel, no WAN forward. Tailscale Kubernetes Operator expose stays out of this appetite.
2. **Private exposure.** IngressRoute Host `sapphire.watchtower.home.arpa`, HTTP to HTTPS redirect, TLS from the homelab CA. AdGuard already rewrites `*.watchtower.home.arpa`. Off-LAN clients use Tailscale split DNS. Uptime Kuma either uses the same basicAuth or a second IngressRoute that exposes only `/api/v1/health`.
3. **Auth.** Sapphire has no app login. Traefik `allowCrossNamespace: false`, so Pocket ID in `identity` cannot be a ForwardAuth target without an in-namespace proxy. v1 uses namespace-local Traefik basicAuth, same pattern as the Traefik dashboard (`users` htpasswd in a SealedSecret). Missing credentials return 401. `/api/v1/health` stays reachable for kube probes (probes hit the pod, not Ingress).
4. **Postgres and disk.** Single-tenant Postgres 16, same digest pin as the other Watchtower apps. PVC `storageClassName: appdata`, reclaim Retain, hostPath `/mnt/appdata/sapphire/postgres`. Ingest writes PDFs to container temp files, then persists rows in Postgres. EmptyDir for `/tmp`. Do not bind host port 54329: Watchtower mutation CI already uses host Postgres there for `sapphire_test`. After the 15-to-16 bump, recreate `sapphire-mutation-pg` on 16; a Postgres 15 data dir cannot start under 16.
5. **Migrate compose data.** After local compose is on Postgres 16: `pg_dump` the dogfood DB `sapphire` (never `sapphire_test`), copy the dump to the node over Tailscale or LAN, `pg_restore` into the sapphire Postgres pod, then confirm dashboard row counts. Dump files hold real statements: keep them off git and delete them after restore. Do not treat a fresh empty schema as the shipped path when compose already has ledger rows.
6. **Backups.** `backup-appdata.sh` rsync **excludes** `*/postgres`. Add `pg_dumpall` for the sapphire Postgres pod (caster/immich pattern) and keep that dump in the off-host mirror. PVC Retain is not a backup.
7. **Secrets.** Public homelab repo: SealedSecrets only. First-deploy keys: `postgres-password`, assembled `DATABASE_URL`, basicAuth `users`, namespace `registry-secret` pull auth. No `jarvis-api` replica until the later inference step. Agents never seal or `kubectl apply` SealedSecrets.
8. **Vault trust boundary.** Raw PDFs, extracted geometry, and ledger rows stay on Watchtower (pod plus Postgres volume). No cloud model sees raw statements. First deploy leaves inference unset. Later: `VAULT_INFERENCE_URL=http://ai.watchtower.local/v1` or in-cluster `jarvis.jarvis.svc.cluster.local:8080` after the key is sealed. Do not point at LAN `:8080` (loopback hostPort only).
9. **Health.** Compose already curls `/api/v1/health`. Today the handler returns HTTP 200 with `status: degraded` when the DB ping fails, so `curl -f` still passes. Bet must fail closed for readiness (HTTP 503 or a probe that reads the body). Postgres uses `pg_isready`. Liveness should not flap solely because Postgres restarted.
10. **Deploy and rollback.** Image build and push, then operator `./deploy.sh sapphire` after `--dry-run`. Recreate strategy if a migrate-on-start change cannot overlap replicas. Rollback: previous digest in the Deployment, `./deploy.sh sapphire` or `kubectl rollout undo`. Schema migrations are fail-loud and checksummed; a bad migration is restore-from-dump, not a silent down migration. Agents PR GitOps and stop at merge unless a bet includes apply.

Harden the image to non-root if the bet can do it inside appetite; otherwise document a baseline PSA exception like immich.

## Visuals (shaping)

Manual UI QA at ship: open `https://sapphire.watchtower.home.arpa/dashboard` after auth. No new product screen. Baseline dashboard: [`visuals/dashboard_baseline_wireframe.html`](visuals/dashboard_baseline_wireframe.html).

## Rabbit holes

- Pocket ID / oauth2-proxy in-namespace SSO
- Shared cluster Postgres or reusing mutation `sapphire_test` on `:54329`
- Moving all PR CI onto this Vault deploy
- Perfect NetworkPolicy plus Traefik plus kubelet probe CIDR on the first day
- Live restore drills that need the archive workstation online
- Wiring JARVIS into the first deploy

## No-gos

- Public internet, Funnel, or WAN port-forward
- Plaintext Secrets, `.env`, dumps of real statements, or unsealed `DATABASE_URL` in either public repo
- Cloud inference or SaaS APM on raw PDFs
- Sealing the JARVIS key as a first-deploy requirement
- This shaping PR: no cluster apply, no homelab-k3s commit, no host directory create, no Postgres image bump yet
- Logging PII or unmasked amounts

## Needs Brian on the Watchtower node (he is away)

These cannot be done from a cloud agent. Remote SSH over Tailscale counts as node access. Physical presence is required only if the node or Tailscale is down.

- Seal first-deploy credentials with `./scripts/secrets.sh` against the live sealed-secrets controller; store `--show` values in the password manager. Do not seal JARVIS for this deploy.
- Create or confirm `/mnt/appdata/sapphire/postgres` (`deploy.sh` uses sudo on the node)
- Copy or create `registry-secret` in namespace `sapphire`; push the Vault image to the private registry
- Recreate host `sapphire-mutation-pg` on Postgres 16 (new volume; 15 data dir will not start)
- Merge homelab-k3s (namespace in `manifests/common/`, NetworkPolicy, Ingress, SealedSecret: Brian review even if APPROVED)
- `./deploy.sh sapphire` apply (agents stop at GitOps merge)
- Dump local compose `sapphire`, copy the dump to the node, restore into the cluster Postgres, then delete the dump
- Extend `backup-appdata.sh` dump list and confirm the off-host timer
- Trust homelab CA on client devices; confirm Tailscale split DNS if off-LAN
- Optional: Homer tile, Uptime Kuma monitor

## Done-when

- [ ] Executable QA: `uv run python scripts/qa_watchtower_hosting.py` prints `[PASS]` / `[FAIL]` for happy and negative cases (docs/policy now; live URL after apply)
- [ ] Manual UI QA: after operator apply, auth then `/dashboard`; unauthenticated request is 401; migrated compose rows visible when a dump was restored; or during shaping-only PRs: `Manual UI QA: not applicable (no user-visible UI).`
- [ ] Core invariants held: integer cents, fail-loud contracts, no PII/amount logging
- [ ] CI gates: `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest --cov=app --cov-fail-under=90 -v`
- [ ] GitHub Project board updated (Lane=Shaped); `ARCH_PLAN.md` pointer stays accurate

## Circuit breaker

At appetite end: ship private HTTPS plus basicAuth plus Postgres 16 PVC plus compose-data migrate docs plus backup dump docs, or drop. Unfinished Pocket ID, JARVIS sealing, HA, and Grafana return to [`raw_backlog.md`](raw_backlog.md).
