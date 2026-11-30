**National University of Computer and Emerging** 

**Sciences** 

Department of Software Engineering 

CS4032 Software Construction and Development 

SEMESTER PROJECT: SETUP AND REFERENCE GUIDE 

**Idea Generator with Go / No-Go** 

Data formats, interfaces, setup instructions, templates and tips 

**Contents** 

**1\. About this guide 01** 

**2\. Data formats 01** 2.1 Idea card and student profile 02 2.2 Evidence item and dimension score 02 2.3 Verdict and trace record 02 

**3\. Interfaces (API) 02** 

**4\. Repository, git and local setup 03** 4.1 Repository layout 03 4.2 Git workflow 03 4.3 Local setup 03 4.4 Dockerfile pattern 03 

**5\. Data collection and ethics 04** 

**6\. Fine-tuning 04** 6.1 Build the dataset 04 6.2 Train and serve 04 

**1\. About this guide**   
6.3 Evaluate 04 **7\. AgenticOps 04** 

**8\. CI/CD with GitHub Actions and Jenkins 05** 8.1 GitHub Actions (every pull request) 05 8.2 Jenkins (after merge, and nightly) 05 

**9\. Kubernetes 06** 9.1 Objects to deploy 06 9.2 Example objects and commands 06 9.3 NetworkPolicy 07 

**10\. Tuning the verdict 07** 

**11\. Templates 08** 11.1 Design decision record 08 11.2 AI-usage log and contribution table 08 

**12\. Common mistakes 08** 

This guide supports *Semester\_Project\_Description.pdf*. The description says what to build. This guide gives the data formats, interfaces, setup steps, templates and tips to build it. Field lists and numbers here are minimums: you may add to them. Module names (M1 to M14) are the same as in the description. 

**2\. Data formats** 

All modules exchange JSON. Define each schema once (for example with Pydantic or JSON Schema), validate every input and output against it, and keep the schema files in the repository. 

**Postgres: application data (M2)**   
**Knowledge base (M6, M7)** 

**users**   
id, email, hash created\_at 

**idea\_versions** idea\_id, version, text, created\_at 

**approvals**   
**profiles**   
user\_id, skills,   
hours, team, goal 

**verdicts**   
version\_id, verdict, score, confidence 

**traces\_index**   
**ideas**   
id, user\_id, title,   
source (own/generated) 

**dimension\_scores** verdict\_id, dimension, score, conf, evidence 

**conversations**   
**cards (Postgres)** id, name, one\_liner, problem, customer, niche 

**vector store**   
chunk\_id, card\_id,   
embedding, date   
**card\_sources** card\_id, platform, url, fetched\_at 

**niche\_stats**   
niche\_id, month,   
launches, mentions **Files on volumes**   
**niches**   
id, name, size,   
trend\_slope 

**ingestion\_runs** run\_id, source,   
added, dropped 

run\_id, action, decision   
run\_id, cost, latency, status 

idea\_id, turns 

traces/\*.jsonl \| prompts/ and rubrics/ (versioned in git) \| eval/results/\*.json 

*Redis: cache keys for verdicts and retrieval (with TTL)*   
*cards link to niches; chunks link to cards; every claim links to card ids* 

*Figure 1\. How the main records relate. Redis only holds cache entries.* 

CS4032 Semester Project: Guide Page 1 of 8  
**2.1 Idea card and student profile** 

// idea card (stored in M6)   
{ "id": "card\_8f21", "name": "ExampleApp", "summary": "One line on what it does",   
"problem": "...", "customer": "...", "niche\_tags": \["devtools"\],   
"stage": "launched \| seed \| ... \| unknown", "funding\_usd": 1500000,   
"source": "hackernews", "url": "https\://...", "published\_at": "2026-03-02",   
"fetched\_at": "2026-11-10", "text": "Cleaned text used for embeddings" } 

// student profile (stored in M2)   
{ "user\_id": "u\_12", "skills": \["python", "react"\], "hours\_per\_week": 10,   
"weeks\_available": 12, "team\_size": 2, "compute": "laptop \| free\_gpu \| paid",   
"goal": "startup \| portfolio \| course\_project", "interests": \["education"\] } 

**2.2 Evidence item and dimension score** 

// evidence item (retrieved from M6)   
{ "evidence\_id": "card\_8f21\#c2", "card\_id": "card\_8f21", "quote": "Export is slow",   
"source": "hackernews", "url": "https\://...", "retrieved\_at": "..." } 

// dimension score (from a scorer in M9 using M10)   
{ "dimension": "demand\_pain", "score": 3.5, "confidence": 0.7,   
"evidence\_ids": \["card\_8f21\#c2", "card\_77a1\#c0"\],   
"features": { "n\_sources": 4, "trend\_growth": 0.31 },   
"reason": "Short explanation that cites the ids above",   
"rubric\_version": "demand\_pain@v3", "model": "scorer-lora@v2" } 

**2.3 Verdict and trace record** 

// verdict (from M11)   
{ "idea\_id": "idea\_5", "version": 2, "run\_id": "run\_90",   
"verdict": "GO \| PIVOT \| NO-GO \| INSUFFICIENT\_EVIDENCE",   
"stability": "STABLE \| BORDERLINE", "score": 70.5, "confidence": 0.74,   
"gates": { "evidence": "pass", "feasibility": "pass", "risk": "pass", "duplicate": "pass" }, "weights": { "demand\_pain": 15, "competition": 15, "differentiation": 15,   
"feasibility": 25, "risk": 10, "learning": 20 },   
"thresholds": { "T\_go": 70, "T\_no": 50, "floor": 1.5 },   
"scores": \[ /\* six dimension scores \*/ \], "weakest\_dimension": "competition",   
"what\_would\_make\_go": \[ { "change": "Narrow to X segment", "new\_score": 73.5, "new\_verdict": "GO" } \], "sensitivity": { "runs": 14, "flipped": 3 }, 

"versions": { "engine": "m11@v1", "rubrics": "r5", "profile\_weights": "w2" } } 

// trace record (written to M13 for every step)   
{ "run\_id": "run\_90", "step\_id": 12, "parent\_step": 9, "agent": "competition\_scorer",   
"kind": "tool\_call \| llm\_call \| decision", "tool": "search\_kb", "input": "...", "output": "...", "tokens\_in": 812, "tokens\_out": 140, "cost\_usd": 0.0004, "latency\_ms": 930,   
"retries": 0, "model": "scorer-lora@v2", "cache\_hit": false, "error": null, "ts": "..." } 

**3\. Interfaces (API)** 

Names may differ if you document them, but every capability must exist. Every service also exposes /health (process alive) and /ready (can serve now, for example the database is reachable). 

| Public endpoint (M1)  | Purpose |
| :---- | :---- |
| POST /auth/register, /auth/login  | Create an account and log in |
| GET, PUT /profile  | Read and update the profile |
| POST /discover, /validate  | Start a run. Returns a run id |
| GET /runs/{id} , /runs/{id}/events  | Status and result. Live progress stream (SSE or WebSocket) |
| POST /runs/{id}/answer, /approve  | Answer a clarifying question. Approve or decline an expensive step |
| POST /ideas/{id}/challenge, /whatif  | Challenge a claim. Apply a change and get a new version |
| GET /ideas, /ideas/{id}/versions, /compare | History, versions, comparison |
| GET /metrics  | Prometheus-style metrics (or JSON) |

| Internal endpoint  | Purpose |
| :---- | :---- |
| M5 POST /fetch  | Fetch for a scout. Applies allow-list, rate limit, robots.txt, cache, sanitiser |

CS4032 Semester Project: Guide Page 2 of 8

| M6 POST /search  | Query with filters. Returns ranked evidence items with ids |
| :---- | :---- |
| M10 POST /score  | In: rubric, idea, evidence. Out: dimension score JSON |
| M11 POST /verdict, /whatif  | In: six scores, profile, config. Out: verdict JSON |
| M12 POST /check  | In: claims with evidence ids. Out: supported or not, per claim |
| M13 POST /trace , GET  /runs/{id}/trace | Write and read trace records |

**4\. Repository, git and local setup** 

**4.1 Repository layout** 

README.md how to run everything, step by step   
docs/ report, decision records, AI-usage log   
services/ gateway, ui, orchestrator, scouts, tools, kb, analyst,   
ideation, validators, scorer, verdict, critic, agentops   
jobs/ ingestion, finetune, evaluation   
rubrics/ config/ eval/ rubrics (versioned), weights and thresholds, labelled sets   
k8s/ manifests (or Helm / Kustomize)   
.github/workflows/ pull request checks Jenkinsfile delivery pipeline   
docker-compose.yml local development 

You may group services differently, but each module is its own deployable unit with its own Dockerfile. 

**4.2 Git workflow** 

Create the repository on day 1\. Protect main : no direct pushes, pull requests only, required status checks, one review from the other member. 

One issue per task, linked to its pull request. Small branches with one purpose. 

Conventional commits: feat(verdict): add duplicate gate , fix(kb): dedupe by url , test(scouts): add source failure case . 

Create one merge conflict on purpose (two branches edit the same lines), resolve it in a pull request, and keep the screenshot. 

**4.3 Local setup** 

1\. Install Docker, kubectl and a local Kubernetes (kind, minikube or k3d). Choose one whose network plugin enforces NetworkPolicy (Section 9.3). 

2\. Develop with docker-compose.yml (Postgres, Redis, vector store, your services). Compose is for development only. The deployment target is Kubernetes. 

3\. Keep settings in environment variables or ConfigMaps. Commit a .env.example with names and no secrets. 

4\. Write the README so a new person can start the system with a short list of commands. **4.4 Dockerfile pattern**   
FROM python:3.12-slim AS build   
WORKDIR /app   
COPY requirements.txt .   
RUN pip install \--no-cache-dir \--prefix=/install \-r requirements.txt 

FROM python:3.12-slim   
RUN useradd \-m app   
WORKDIR /app   
COPY \--from=build /install /usr/local   
COPY src/ ./src/   
USER app   
EXPOSE 8000   
CMD \["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"\] 

One image per module (at least 6 distinct images), multi-stage, non-root, pinned versions, a .dockerignore , tagged by commit SHA (never only latest ), and scanned in CI. 

CS4032 Semester Project: Guide Page 3 of 8  
**5\. Data collection and ethics** 

**Official APIs first.** Hacker News (Firebase API), GitHub (REST API), Reddit and Product Hunt (official APIs with keys). Avoid scraping HTML where an API exists. For any site read its terms and robots.txt . **Respect limits.** Per-domain rate limits, a clear User-Agent, caching, back-off on errors. **No logins, no private data.** Keep only what an idea card needs (name, public text, public URL). **Credit sources.** Every card keeps its source and URL, and the verdict card links to them. **Fetched text is data.** It may contain instructions aimed at models. Never obey it (M12). **Keep a snapshot** of your card data so your system does not depend on a website being up. 

**6\. Fine-tuning** 

The goal is not a smarter model than a hosted one. It is a cheaper, faster and more consistent model that follows your rubric format and evidence rule. 

**6.1 Build the dataset** 

1\. Collect at least 300 (idea, evidence, dimension) examples from your knowledge base, covering all six dimensions and all score levels. 

2\. Draft labels with a hosted model using your rubric, then **check at least 60 by hand** and fix them. Mark which ones were checked. Use those for evaluation. 

3\. Split **by idea**, not by row, so one idea never appears in both train and test (for example 80 / 20). Never use ideas from your labelled set (Section 10\) for training. 

4\. One JSON object per line: 

{"messages": \[   
{"role": "system", "content": "Score the idea on demand\_pain using rubric demand\_pain@v3. Reply with JSON only."},   
{"role": "user", "content": "IDEA: ... EVIDENCE: \[card\_8f21\#c2\] ... \[card\_77a1\#c0\] ..."}, {"role": "assistant", "content": "{\\"score\\": 3.5, \\"confidence\\": 0.7, \\"evidence\_ids\\": \[\\"card\_8f21\#c2\\"\], \\"reason\\": \\"...\\"}"}\]} 

**6.2 Train and serve** 

Train on a free GPU (Colab or Kaggle) with LoRA or QLoRA on a 1B to 3B open model, using Hugging Face PEFT and TRL or Unsloth. Start with a few epochs, watch validation loss, and record the settings (rank, learning rate, epochs, batch size) in the repository. 

Merge the adapter into the base model. Optionally quantise it (for example GGUF) so it runs on CPU. Serve it in its own container (llama.cpp, Ollama or a small FastAPI app) behind POST /score , /health , /ready . Do not commit large weights to Git: use a release asset or a registry. Set Kubernetes requests and limits from measurements. 

Validate every output against the schema. If invalid, retry once, then fall back to the hosted model and log the fallback. 

**6.3 Evaluate** 

Run the base model, your fine-tuned model and a hosted model on the hand-checked test examples. Report in one table: agreement with human scores (mean absolute error and share within 1 point), valid-JSON rate and share of real evidence ids, latency and cost per score. Add one example where fine-tuning did **not** help and explain why. 

**7\. AgenticOps** 

Run agents the way operations teams run services: see what they did, limit what they spend, test their behaviour and notice when they get worse (M13). 

| Capability  | What to build |
| :---- | :---- |
| Tracing  | Every agent step, tool call and model call writes a trace record under one run id (Section 2.3). A replay command re-runs a stored run using recorded tool results. |
| Budgets  | Caps on tokens, pages, steps and cost per run, enforced in the orchestrator and tool layer. Over budget means stop or ask the user. |

CS4032 Semester Project: Guide Page 4 of 8

| Prompt and rubric  registry | Versioned files. Each verdict records the versions used. A change means a new version and a new evaluation. |
| :---- | :---- |
| Evaluation harness  | Runs the system on labelled ideas and scores the verdicts (agreement, confusion matrix). Also checks behaviour: tools used, evidence cited, budget kept, injection resisted. Runs as a Kubernetes Job and nightly from Jenkins. |
| Drift reports  | After each ingestion: data freshness, niche coverage and a shift in the verdict distribution. |
| Dashboard  | Cost per verdict, latency per agent, cache hit rate, fallbacks, approvals, blocked injections (Prometheus and Grafana, or a page reading /metrics ). |

**Behaviour tests.** Record model responses once and replay them in tests so agent logic is tested quickly, for free and without a model. Cover at least: invalid JSON from a scorer, a tool timeout, an empty source and a poisoned page. 

**8\. CI/CD with GitHub Actions and Jenkins** 

**Pull request** feature branch   
**GitHub Actions (every PR)** 

lint \+ type checks unit tests (verdict engine) component tests (UI) retrieval quality gate docker build image scan 

manifest validation 

**Merge to main** needs all green   
**Jenkins (after merge, and nightly)** build \+ tag (commit SHA) push to registry 

deploy to test cluster smoke test 

nightly full evaluation compare with baseline 

*fail \= pipeline stops, nothing is deployed*   
*rollback: kubectl rollout undo* 

*Figure 2\. GitHub Actions protects main. Jenkins delivers merged code and runs the nightly evaluation.* 

**8.1 GitHub Actions (every pull request)** 

Lint and type checks, unit tests (including the Verdict Engine), component tests for the UI, a retrieval quality gate (fails if the score drops below the baseline), Docker build and image scan, and Kubernetes manifest validation. Make all of them **required checks** on main . 

name: pr-checks   
on: pull\_request   
jobs:   
test:   
runs-on: ubuntu-latest   
steps:   
\- uses: actions/checkout@v4   
\- uses: actions/setup-python@v5   
with: { python-version: "3.12" }   
\- run: pip install \-r requirements-dev.txt   
\- run: ruff check . && mypy services   
\- run: pytest services/verdict \-q   
\- run: pytest eval/retrieval \-q \# retrieval gate   
docker:   
runs-on: ubuntu-latest   
steps:   
\- uses: actions/checkout@v4   
\- run: docker build \-t gateway:\${{ github.sha }} services/gateway   
\- uses: aquasecurity/trivy-action@0.24.0   
with: { image-ref: "gateway:\${{ github.sha }}", exit-code: "1", severity: "CRITICAL" } 

**8.2 Jenkins (after merge, and nightly)** 

A Jenkinsfile with stages: checkout, build and tag by commit SHA, push, deploy to the test cluster, smoke test, and (nightly) full evaluation compared with the stored baseline. A failure stops the pipeline and nothing is deployed. 

Run Jenkins in a container with access to Docker and your cluster's kubeconfig (a Jenkins credential, never in the repository). 

CS4032 Semester Project: Guide Page 5 of 8  
A GitHub webhook cannot reach Jenkins on your laptop. Use SCM polling (for example every 2 minutes) or a tunnel such as ngrok. 

pipeline {   
agent any   
environment { TAG \= "\${env.GIT\_COMMIT.take(7)}" }   
stages {   
stage('Build') { steps { sh 'docker build \-t gateway:\$TAG services/gateway' } }   
stage('Push') { steps { sh './scripts/push\_images.sh \$TAG' } }   
stage('Deploy') { steps { sh 'kubectl set image deploy/gateway gateway=registry/gateway:\$TAG' } } stage('Smoke') { steps { sh './scripts/smoke\_test.sh' } }   
stage('Eval') { when { triggeredBy 'TimerTrigger' }   
steps { sh 'kubectl apply \-f k8s/eval-job.yaml && ./scripts/check\_eval.sh' } } 

}post { failure { echo 'Pipeline failed, nothing promoted' } }   
} 

**9\. Kubernetes** 

**Namespace: idea-validator** 

**Ingress**   
single entry point 

**Deployments (stateless)** ui   
api (autoscaled)   
orchestrator   
agents (scorers, generator) verdict-engine   
tool-layer   
model-server 

**StatefulSets / PVCs**   
postgres (PVC)   
vector-store (PVC)   
redis 

**CronJobs**   
scouts (hourly or daily)   
ingestion \+ freshness check 

**Observability** 

**Jobs**   
evaluation job   
fine-tuned model import 

**ConfigMaps**   
weights, thresholds, floors rubric versions, budgets 

**Secrets**   
API keys, DB password 

**NetworkPolicy**   
default deny   
only tool-layer may reach the internet   
ui reaches api only 

**Every workload has** liveness \+ readiness probes requests and limits   
(from your measurements) non-root, pinned image 

traces to stdout (JSON lines) and a trace volume   
metrics endpoint, dashboard, cost per verdict**Rollout**   
RollingUpdate, maxUnavailable 0, kubectl rollout undo demonstrated 

*Figure 3\. Deployment on the cluster. Only M5 has a route to the internet.* 

**9.1 Objects to deploy** 

| Object  | Used for |
| :---- | :---- |
| Deployments and Services  | M1, M3, M5, M6, M7, M8 and M9, M10, M11, M12, M13 |
| StatefulSet or PVC  | Postgres, Redis (if persistent), vector store |
| CronJobs and Job  | Scouts and ingestion (CronJobs). Evaluation runs (Job) |
| ConfigMaps and Secrets  | Weights, thresholds, budgets (ConfigMaps). API keys, passwords (Secrets) |
| Probes, requests, limits  | Liveness and readiness on every service. Requests and limits from measurements ( kubectl top ) |
| Autoscaler  | On the API gateway |
| NetworkPolicy  | Only M5 can reach the internet |
| Rolling update and rollback  | Update an image, then roll back a bad release |

**9.2 Example objects and commands** 

apiVersion: apps/v1   
kind: Deployment   
metadata: { name: verdict }   
spec:   
replicas: 2   
selector: { matchLabels: { app: verdict } }   
template:   
metadata: { labels: { app: verdict } } 

CS4032 Semester Project: Guide Page 6 of 8  
spec:   
containers:   
\- name: verdict   
image: registry/verdict:abc1234   
ports: \[{ containerPort: 8000 }\]   
envFrom: \[{ configMapRef: { name: verdict-config } }\]   
readinessProbe: { httpGet: { path: /ready, port: 8000 } }   
livenessProbe: { httpGet: { path: /health, port: 8000 } }   
resources:   
requests: { cpu: 100m, memory: 128Mi }   
limits: { cpu: 500m, memory: 256Mi }   
\---   
apiVersion: batch/v1   
kind: CronJob   
metadata: { name: scout-hn }   
spec:   
schedule: "0 \*/6 \* \* \*"   
jobTemplate:   
spec:   
template:   
spec:   
restartPolicy: OnFailure   
containers:   
\- { name: scout, image: registry/scouts:abc1234, args: \["--source", "hn"\] } 

kubectl get pods \-n idea-validator kubectl logs deploy/verdict \-n idea-validator kubectl describe pod \<name\> \-n idea-validator kubectl top pods \-n idea-validator   
kubectl rollout status deploy/gateway \-n idea-validator   
kubectl rollout undo deploy/gateway \-n idea-validator 

**9.3 NetworkPolicy** 

Create a default-deny egress policy for the namespace, then allow DNS, traffic between your services, and internet egress only for the M5 pods (selected by label). 

Check that your cluster's network plugin enforces NetworkPolicy. Some default local setups do not. If yours does not, use one that does (for example Calico or Cilium). 

Test it: from a non-M5 pod try to reach an external address and show it failing, then do the same from M5 and show it working. 

**10\. Tuning the verdict** 

1\. Build your own labelled set: ideas with profiles and a human verdict for each, including clear GOs, clear NO-GOs, borderline cases and thin-evidence cases. Label carefully (ideally both members label independently, then resolve differences) and note who labelled what. Use it only for tuning and measuring, never for training the scoring model. 

2\. Run the system on every labelled idea and build a confusion matrix of your verdicts against the human ones. 

3\. Change T\_go, T\_no, floors and weights to improve agreement. Calling GO on an idea experts marked NO-GO is worse than missing a good idea, so report that error separately. 

4\. Keep the final values in the ConfigMap, and show the before and after matrices in your report. Do not fit the values so tightly to your labelled set that they fail on new ideas. 

**Rubric file.** Write one versioned file per dimension, with an anchor for every score from 0 to 5 and at least one worked example per level: 

dimension: demand\_pain   
version: 3   
scale: 0-5 \# higher is better for the student   
anchors:   
5: "Five or more independent sources on 2+ platforms show the same recurring   
problem, with growth in the last 6 months."   
3: "Two or three sources show the problem, no clear growth."   
1: "A single weak or old mention."   
0: "No evidence of the problem."   
features: \[n\_sources, n\_platforms, complaint\_count, trend\_growth\]   
output\_schema: score, confidence, evidence\_ids, reason   
examples:   
\- { input: "...", expected: { score: 5, evidence\_ids: \["..."\] } } 

CS4032 Semester Project: Guide Page 7 of 8  
**11\. Templates** 

**11.1 Design decision record** 

Write at least 3, one page or less each, in docs/decisions/ . 

Title: Use hybrid search for the knowledge base   
Status: Accepted   
Context: Vector search alone missed exact product names in our test queries.   
Options: (1) vector only, (2) keyword only, (3) hybrid with reranking   
Decision: Hybrid with reranking.   
Why: Recall at 5 improved from 0.62 to 0.81 on our 20 queries.   
Cost: One more service to run, about 80 ms more per query.   
AI use: Drafted by AI, options and numbers checked and changed by us. 

**11.2 AI-usage log and contribution table** 

| Date  | Tool  | What you asked for  | What you changed  | Why |
| :---- | :---- | :---- | :---- | :---- |
| \[ \]  | \[ \]  | \[ \]  | \[ \]  | \[ \] |

| Area  | Member 1 (name, roll no.)  | Member 2 (name, roll no.) |
| :---- | :---- | :---- |
| Modules owned  | \[ \]  | \[ \] |
| Pull requests authored / reviewed  | \[ \]  | \[ \] |
| Approximate hours  | \[ \]  | \[ \] |
| Signature |  |  |

**12\. Common mistakes** 

One long prompt that "does everything", with no limit on retries, debate rounds or spending. Caching a verdict without the profile and rubric version in the key, so old answers survive a rule change. 

Letting a model, instead of M11, decide or adjust the verdict. 

Scores or claims with no evidence id, or a competitor that is not in the knowledge base. Calling the model or scouts directly from the browser, or hard-coding localhost in an image. Testing retrieval only by eye, or splitting text without keeping the card id. 

Ideas that are renamed copies of existing products, or that ignore the student's hours. Leaving Docker, Jenkins and Kubernetes to the last days. Get a thin version of everything running end to end on Kubernetes early, then improve each part. 

CS4032 Semester Project: Guide Page 8 of 8