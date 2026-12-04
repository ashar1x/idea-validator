# 0007 — GitHub Actions gates, Jenkins promotes

Date: 2026-12-01
Status: accepted
Owner: Ashar (M14)
Related: M14 delivery, protected `main`, screenshots 04–10

## Context

M14 needs both a pull-request gate and a delivery pipeline, one image per module,
and a Kubernetes rollout with a working rollback. The guide names GitHub Actions
for every pull request and Jenkins for delivery after merge, plus a nightly
evaluation.

The temptation is to put every check in both systems. That doubles the runtime,
gives two places to update when a test changes, and makes "green" ambiguous when
one system is down.

## Decision

1. **GitHub Actions owns the pull request.** `.github/workflows/pr-checks.yml`
   runs lint, types, tests, the thin slice, niche analysis, a Docker build, an
   image scan and the manifest contract. Branch protection requires that check,
   one approving review and a pull request, admins included.
2. **Jenkins owns delivery.** `Jenkinsfile` runs Verify → Build → Push → Deploy →
   Smoke, tags every image with the short commit SHA, and waits for each
   rollout. A nightly timer adds the evaluation Job.
3. **One image per module.** The image list is derived from
   `services/*/Dockerfile`, not typed twice, so a new module is built or the
   pipeline fails loudly.
4. **Rollback is a first-class path.** `ROLLBACK=true` reruns delivery as
   `kubectl rollout undo` and prints the history and status, so the rollback
   screenshot is a real pipeline run rather than an ad-hoc command.
5. **A contract checker replaces the cluster in CI.** `jobs/validate_manifests.py`
   proves the static delivery contract (workload, Service, image tag, probes,
   non-root, compose, Dockerfile) without Docker or a cluster.
6. **The registry prefix is a parameter, defaulting to `registry`.** The
   checked-in manifests keep that placeholder, so the contract checker is
   unchanged. A local run can pass `localhost:5000` (or set Jenkins'
   `IMAGE_PREFIX`) to push and deploy the exact same tag through a local
   registry.

## Consequences

- A red pull request cannot reach the cluster; a Jenkins outage cannot block
  review.
- The tag is the single version identifier across build, deploy and rollback.
- The contract checker catches drift that otherwise only appears at
  `kubectl apply` time. It already found ten Deployments with an empty
  `image: registry/` value, which would have failed to pull.
- The checker cannot prove that an image starts or that a pod becomes ready.
  That still needs Docker and a cluster, and is listed as unverified in
  `docs/PLATFORM.md` until the rollout and rollback screenshots exist.
- Nightly evaluation depends on a Jenkins timer and a cluster, so it is not
  claimed as green before those exist.
