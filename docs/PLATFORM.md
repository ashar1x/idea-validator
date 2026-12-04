# M14 — Platform

Status: **implemented and verified end to end on 2026-12-04**. The contract
checker and `pytest jobs` pass, and delivery was proven on a local kind cluster
(Kubernetes v1.37.0) with a real Jenkins controller: 13 images were built and
pushed, all 17 pods reached `1/1 Running`, the smoke test passed in-cluster, and
a gateway rollout and rollback both completed. Screenshots 06–10 come from those
runs. The only local limitation is the registry route, described below.

## What is real vs unverified

| Piece | State | Honest description |
|:--|:--|:--|
| Protected `main` | Real | Classic branch protection: pull request, one approval, required checks, admins included. |
| Pull-request checks | Real | GitHub Actions runs lint, types, tests, the thin slice, niche analysis, a Docker build, an image scan and the manifest contract. |
| One image per module | Real, checked | 13 module directories each have a Dockerfile and a matching Deployment and Service. |
| Manifest contract | Real, checked | `jobs/validate_manifests.py` fails if a module loses its workload, probes, non-root user or image tag. |
| Jenkins delivery | Real, run | A local `jenkins/jenkins:lts-jdk17` controller with Docker socket, kubectl and Python ran build #5 at tag `18534b0`: 13 images built and pushed, all workloads deployed, smoke test passed. Build #4 is the deliberate Verify failure with nothing promoted. |
| Kubernetes rollout | Real, run | `deploy_k8s.sh` completed every rollout on `kind-rahbar`; a gateway rollout to a second (retagged) image also completed with `maxUnavailable: 0`. |
| Rollback | Real, run | `scripts/rollback_k8s.sh gateway` / `kubectl rollout undo` restored the gateway to `18534b0` and the rollout status completed. |

## One image per module

| Module | Image | Workload |
|:--|:--|:--|
| gateway | `registry/gateway:<tag>` | `deploy/gateway` |
| orchestrator | `registry/orchestrator:<tag>` | `deploy/orchestrator` |
| profile | `registry/profile:<tag>` | `deploy/profile` |
| scouts | `registry/scouts:<tag>` | `deploy/scouts` |
| tools | `registry/tools:<tag>` | `deploy/tool-layer` |
| kb | `registry/kb:<tag>` | `deploy/kb` |
| analyst | `registry/analyst:<tag>` | `deploy/analyst` |
| ideation | `registry/ideation:<tag>` | `deploy/ideation` |
| validators | `registry/validators:<tag>` | `deploy/validators` |
| scorer | `registry/scorer:<tag>` | `deploy/scorer` |
| verdict | `registry/verdict:<tag>` | `deploy/verdict` |
| critic | `registry/critic:<tag>` | `deploy/critic` |
| agentops | `registry/agentops:<tag>` | `deploy/agentops` |

Postgres and Redis are infrastructure, not modules. The tool-layer deployment is
called `tool-layer` while its module directory is `tools`; the validator knows
that single mapping.

## The contract checker

`python jobs/validate_manifests.py` is the cheap proof that runs without Docker
or a cluster. It reads `services/*/Dockerfile`, `k8s/*.yaml` and
`docker-compose.yml` and fails when:

- a module has no Deployment or no Service, or a workload has no module;
- a Deployment image is not `registry/<module>:<tag>` (an empty
  `image: registry/` is exactly the bug this caught);
- a Deployment lacks a readiness or liveness probe;
- a container does not set `runAsNonRoot: true`;
- a Service selector does not match its pods;
- an object is outside `idea-validator`;
- the `verdict-config` ConfigMap loses `T_go` or `T_no`;
- the HPA targets a missing Deployment;
- a Dockerfile does not copy its own module, use `USER app`, or start
  `services.<module>.src.main:app`;
- compose does not build every module.

Current output:

```text
validated 13 modules against 14 Deployments, 13 Services and 10 manifest files
```

The 14th Deployment is Redis. `pytest jobs` covers the checker itself, including
mutations that remove a probe, root the container, untag the image and break a
selector.

## Commands

```bash
# No cluster needed
python jobs/validate_manifests.py
python -m pytest jobs -q

# Need Docker
./scripts/build_images.sh <tag> [prefix]   # builds all 13 images
./scripts/push_images.sh <tag> [prefix]    # pushes them; no rebuild

# Need a cluster
./scripts/deploy_k8s.sh <tag> [prefix]     # apply manifests, set every image, wait for rollout
./scripts/smoke_test.sh              # exec into the gateway and call service DNS
./scripts/rollback_k8s.sh all        # kubectl rollout undo for every workload
./scripts/rollback_k8s.sh gateway    # or one workload
```

`deploy_k8s.sh` applies the namespace, ConfigMap, Postgres, Redis, every
Deployment and Service, the HPA, the NetworkPolicies and the CronJobs, then sets
all 13 images to the same tag and waits on each rollout. Re-running it is safe.

The optional `prefix` defaults to `registry`, which is the placeholder used in
the checked-in manifests and the contract checker. A local demo can pass
`localhost:5000` to build, push and deploy the same tag through a local registry;
Jenkins exposes this as the `IMAGE_PREFIX` parameter.

`smoke_test.sh` executes inside the gateway pod instead of curling from the
Jenkins host. That proves in-cluster DNS and the NetworkPolicy allow rule, not
just a port-forward on the build machine.

## Jenkins stages

`Jenkinsfile` parameters:

- `TAG` — image tag; empty means the short git commit.
- `IMAGE_PREFIX` — registry prefix, default `registry`; use `localhost:5000`
  for the local registry demo. It is passed to build, push and deploy.
- `ROLLBACK` — when true, skip build/push/deploy and run the rollback stage.

Stages: **Prepare → Verify → Build → Push → Deploy → Smoke**, with an **Eval**
stage on the nightly timer and a **Rollback** branch. A failed stage stops the
pipeline and `post { failure }` prints "nothing promoted".

GitHub Actions gates the pull request; Jenkins promotes the merged commit. They
are deliberately separate so a Jenkins outage cannot block review, and a red
pull request cannot reach the cluster.

## Rollout and rollback

The gateway and verdict deployments use `RollingUpdate` with
`maxUnavailable: 0, maxSurge: 1`, and gateway runs two replicas, so a rollout
keeps one pod ready. `deploy_k8s.sh` calls `kubectl rollout status` for every
workload and fails on timeout.

Rollback is `kubectl rollout undo`, wrapped so the history and the resulting
status are both visible:

```bash
kubectl rollout history deploy/gateway -n idea-validator
kubectl rollout undo deploy/gateway -n idea-validator
kubectl rollout status deploy/gateway -n idea-validator
```

## NetworkPolicy

`k8s/networkpolicy.yaml` denies all egress by default, allows DNS, allows
in-namespace traffic in both directions, and allows internet egress only for
pods labelled `app: tool-layer` on ports 80 and 443. The non-M5 container still
has no direct internet path.

## Screenshot checkpoint

| # | Filename | Status |
|:--|:--|:--|
| 04 | `04-actions-green.png` | captured from a green pull-request run |
| 05 | `05-actions-failing.png` | captured from the deliberate failing run |
| 06 | `06-jenkins-green.png` | captured from Jenkins build #5 (Pipeline Overview) |
| 07 | `07-jenkins-failing.png` | captured from Jenkins build #4 (deliberate Verify failure) |
| 08 | `08-pods-running.png` | captured from a real `kubectl get pods` window |
| 09 | `09-rollout.png` | captured from a real `kubectl rollout status` window |
| 10 | `10-rollback.png` | captured from a real `kubectl rollout undo` + status window |
| 11 | `11-dashboard.png` | captured from a local AgentOps dashboard reading real trace JSONL |

`SCREENSHOT CHECKPOINT` was printed in chat before each capture. 06 and 07 are
screenshots of the actual Jenkins web UI; 08–10 are screenshots of real
conhost windows running `kubectl`. None is a mock or a generated image.

## AgentOps dashboard

`GET /dashboard` on AgentOps serves a small page that reads `GET /metrics`.
Those numbers are aggregated from the append-only trace JSONL under `TRACE_DIR`:
cost per verdict, mean latency per agent, cache-hit rate, fallbacks, approvals
and blocked injections. Nothing is estimated; a zero means that path was not
exercised in the recorded runs.

```bash
TRACE_DIR=traces/demo python scripts/thin_slice_check.py
TRACE_DIR=traces/demo python scripts/agentops_demo.py
TRACE_DIR=traces/demo python -m uvicorn services.agentops.src.main:app --port 8013
```

`agentops_demo.py` calls the real critic `/rail`, `/sanitize` and `/approve`
endpoints with hostile inputs and records the decisions the service returned.
The thin slice uses fixture KB and deterministic scorer output and calls no
hosted model, so cost per verdict is a measured `$0.000000`, not a price.

## How to defend it in the viva

**Why does Jenkins not run the pull-request checks?** GitHub Actions is attached
to the pull request and its result is the required status check that protects
`main`. Jenkins receives merged code and delivers it. Duplicating the checks
would give two sources of truth.

**Why tag by commit SHA?** A tag names exactly one build. `kubectl set image`
with that tag makes the running version traceable, and `rollout undo` returns to
a known previous digest.

**How do you know the manifests match the code without a cluster?** The contract
checker compares the module directories to Deployments, Services, images,
probes, security context, compose and Dockerfiles. It caught every workload that
had an empty `image: registry/` field. It runs in GitHub Actions and in Jenkins.

**What is still local-only?** The `registry:2` container runs on the Docker host
and the kind node cannot reach it at `localhost:5000`, so the same 13 tags are
imported into the node's containerd before the Deploy stage. Jenkins really
pushes those tags to the local registry; the import is a documented local
workaround, not a simulated rollout. The `v2` used for screenshot 09 is a retag
of the verified gateway image, not a new build. NetworkPolicy enforcement still
needs a CNI such as Calico or Cilium; kindnet does not enforce policies, so that
proof belongs to Aun's screenshot 12 on a compliant cluster.
