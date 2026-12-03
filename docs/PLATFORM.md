# M14 — Platform

Status: **implemented and locally verified on 2026-12-01** by
`python jobs/validate_manifests.py` and `pytest jobs`. Delivery to a real
cluster is **not yet verified**: Docker Desktop's daemon and a local Kubernetes
cluster were unavailable on the development machine, so no image was built and
no rollout or rollback was run. That gap is listed at the end of this page.

## What is real vs unverified

| Piece | State | Honest description |
|:--|:--|:--|
| Protected `main` | Real | Classic branch protection: pull request, one approval, required checks, admins included. |
| Pull-request checks | Real | GitHub Actions runs lint, types, tests, the thin slice, niche analysis, a Docker build, an image scan and the manifest contract. |
| One image per module | Real, checked | 13 module directories each have a Dockerfile and a matching Deployment and Service. |
| Manifest contract | Real, checked | `jobs/validate_manifests.py` fails if a module loses its workload, probes, non-root user or image tag. |
| Jenkins delivery | Written, not run | `Jenkinsfile` builds, pushes, deploys, waits for rollout, smokes and supports rollback. No Jenkins controller exists yet. |
| Kubernetes rollout | Written, not run | Manifests and scripts are complete; no cluster was available to prove a rollout. |
| Rollback | Written, not run | `scripts/rollback_k8s.sh` calls `kubectl rollout undo`; not yet executed. |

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
| 04 | `04-actions-green.png` | available now from a green pull-request run |
| 05 | `05-actions-failing.png` | deliberate failing run, still to capture |
| 06 | `06-jenkins-green.png` | blocked until a Jenkins controller exists |
| 07 | `07-jenkins-failing.png` | blocked until a Jenkins controller exists |
| 08 | `08-pods-running.png` | blocked until a Kubernetes cluster exists |
| 09 | `09-rollout.png` | blocked until a Kubernetes cluster exists |
| 10 | `10-rollback.png` | blocked until a Kubernetes cluster exists |

`SCREENSHOT CHECKPOINT` is printed in chat when a blocked prerequisite becomes
available. Do not capture a mocked terminal for these.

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

**What is still unproven?** An actual image build, a real rollout and a real
rollback. Those need Docker and a CNI that enforces NetworkPolicy. The commands
and expected output are fixed in advance, and the screenshots will be captured
only when the cluster exists.
