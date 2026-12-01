# GitHub setup — exact steps Ashar must run

Verified on 2026-11-30: `https://api.github.com/repos/ashar1x/idea-validator` returns
**200, `private: false`, `size: 0`, default branch `main`** — the public repo exists and is
empty. This machine has **no `gh`, no SSH key, no token and no stored Git credential**, so
the push and the repository settings below cannot be done by the assistant. They take
about 5 minutes.

## 1. Add the remote and push `main`

Run in `D:\University Assignments\SCD Project`:

```powershell
git remote add origin https://github.com/ashar1x/idea-validator.git
git remote -v
git push -u origin main
```

The first push opens a browser window (Git Credential Manager) asking you to sign in to
GitHub. Sign in as `ashar1x`. The password is never typed into this chat or stored in the
repo.

## 2. Push the slice branch and open PR #1

```powershell
git push -u origin ashar/thin-slice
```

Then open:

```
https://github.com/ashar1x/idea-validator/compare/main...ashar/thin-slice
```

Click **Create pull request**. Title:

```
feat(slice): thin end-to-end Validate path with fixtures
```

Leave it open — the CI jobs must finish first.

## 3. Add Aun, then ask him to approve PR #1

Repo → **Settings → Collaborators → Add people** → Aun's GitHub username → role
**Write** → Add. He accepts by email.

Send him this one-liner:

> Please approve https://github.com/ashar1x/idea-validator/pull/1 — it is the scaffold you
> will build M6 on. Checks are green; no local setup needed to approve.

An approval from a second account cannot be faked, and GitHub does not let you approve your
own PR. If Aun is unavailable, screenshot 02 will show "Review required" instead of an
approval — that is the honest state, and it is still evidence that protection works.

## 4. Protect `main`

Repo → **Settings → Branches → Add branch protection rule** (or *Add classic branch
protection rule*).

- Branch name pattern: `main`
- ☑ **Require a pull request before merging**
  - ☑ Require approvals: **1**
  - ☑ Dismiss stale pull request approvals when new commits are pushed
- ☑ **Require status checks to pass before merging**
  - ☑ Require branches to be up to date before merging
  - Add the check **`checks`** (the job id in `.github/workflows/pr-checks.yml`)
- ☑ **Require conversation resolution before merging**
- ☑ **Do not allow bypassing the above settings** (includes administrators)
- ☑ **Restrict who can push to matching branches** (leave the list empty unless you want
  to allow a release bot)
- ☐ Allow force pushes — leave **off**
- ☐ Allow deletions — leave **off**
- **Create**

## 5. Screenshots 01 and 02

**SCREENSHOT CHECKPOINT — do this only after steps 1–4.**

| Capture | Page | Save as |
|:--|:--|:--|
| Branch protection active | Settings → Branches → the `main` rule, all toggles visible | `screenshots/ashar/01-protected-main.png` |
| PR with green checks + approval | PR #1, checks list green, review box shows 1 approval | `screenshots/ashar/02-pr-checks.png` |

Use Win+Shift+S, crop to the panel, save PNG with exactly those names. Captions are in
`screenshots/CAPTIONS.md`; keep them unchanged.

## 6. Merge and sync

On PR #1 choose **Create a merge commit** (not squash — the 11 commits are the point of the
history). Then:

```powershell
git checkout main
git pull
git branch -d ashar/thin-slice
git push origin --delete ashar/thin-slice
```

## Optional: protection via API instead of the UI

Only if you prefer the API. Create a token with **Administration: write** on this repo, put
it in an environment variable in your own terminal, and never paste it here:

```powershell
$env:GITHUB_TOKEN = Read-Host -MaskInput "token"
$body = @{
  required_status_checks = @{ strict = $true; contexts = @("checks") }
  enforce_admins = $true
  required_pull_request_reviews = @{ required_approving_review_count = 1; dismiss_stale_reviews = $true }
  restrictions = $null
  allow_force_pushes = $false
  allow_deletions = $false
  required_conversation_resolution = $true
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Put `
  -Uri "https://api.github.com/repos/ashar1x/idea-validator/branches/main/protection" `
  -Headers @{ Authorization = "Bearer $env:GITHUB_TOKEN"; Accept = "application/vnd.github+json" } `
  -Body $body
```

## What the assistant can and cannot do here

| Task | Who |
|:--|:--|
| Audit/rewrite history, write code, tests, docs, fix lint/types | Assistant (done) |
| Push commits | **Ashar** — no credential exists on this machine |
| Add collaborator, set protection, approve PR | **Ashar** (UI) / Aun (approve) |
| Capture screenshots 01–02 | **Ashar** |
