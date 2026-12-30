# Copilot CLI Instructions - ItsaFugazi/mllmcp (`~/miimpc`)

## Repository Summary

This is a Python/FastMCP edge-AI mesh plus a container and 3-Way Matrix rebuild/fleet repository.
The primary host is ChromeOS Crostini (`penguin`), while Android/Termux nodes provide device APIs.
Use `~/miimpc/.venv/bin/python3`; do not use the system Python for repository checks.
Core packages are `fastmcp`, `httpx`, `starlette`, and `pytest`.

## Build, Test, and Validation

- Syntax check:
  `~/miimpc/.venv/bin/python3 -m py_compile nested_microllm_mcp/microllm_mcp.py chromebook/test_mcp.py`
- Check an individual worker module:
  `~/miimpc/.venv/bin/python3 -m py_compile nested_microllm_mcp/nested_microllm_router_mcp.py`
- Existing pytest suite:
  `timeout 20s ~/miimpc/.venv/bin/python3 -m pytest --collect-only -q`
  CI currently runs collection only; the current integration checks are executable scripts.
- Run one focused worker health check (worker must be running on port `8010`):
  `~/miimpc/.venv/bin/python3 -c 'from chromebook.test_mcp import check_health; check_health()'`
- Run the full Chromebook MCP probe (health, tool discovery, and sample calls):
  `~/miimpc/.venv/bin/python3 chromebook/test_mcp.py`
- Run the self-contained 3-node smoke test:
  `~/miimpc/.venv/bin/python3 nested_microllm_mcp/test_mesh.py --local-smoke`
- Run routing benchmarks and optional rebuild/persistence:
  `~/miimpc/.venv/bin/python3 nested_microllm_mcp/smoke_refine_rebuild.py`
  Add `--rebuild` to rebuild the fleet or `--log-dat` to append a persistence receipt.
- Build a local MarkItDown-backed repo + laptop snapshot corpus:
  `~/miimpc/.venv/bin/python3 -m pip install -r scripts/requirements-local-rebuild.txt`
  then `~/miimpc/.venv/bin/python3 scripts/ingest_local_rebuild.py`.
  This reads Git-tracked UTF-8 repository files and the laptop inventory JSON, writes linked
  raw/Markdown/vector planes under `laptop_compilation_tree/reintegration/`, and never syncs
  to Drive or a remote embedding service. Notebook outputs are omitted; vectors use the
  384-dimensional local hashing fallback. Matrix ingestion remains pending until matrix hydration.
  The default output path must not already exist; select `--output-root` for another snapshot.
- Probe the worker:
  `curl -sf http://127.0.0.1:8010/health`
- Validate container manifests:
  `~/miimpc/.venv/bin/python3 -c "import yaml, json; yaml.safe_load(open('containers-catalog.yaml')); yaml.safe_load(open('docker-compose.yml')); list(yaml.safe_load_all(open('k8s/synaptic-containers-fleet.yaml'))); json.load(open('.devcontainer/devcontainer.json')); json.load(open('.devcontainer/codespaces_metadata.json'))"`
- Validate the Compose fleet:
  `docker compose -f docker-compose.yml --profile all config -q`
- Build container images:
  `./scripts/build_all_containers.sh`
  Add `--gpu`, `--push`, `--up <profile>`, or `--cluster <cluster-id>` for the variants documented in the script.
- GitHub Actions runs py_compile and bounded pytest collection in `.github/workflows/ci.yml`; container builds and manifest validation run in `.github/workflows/build-and-publish-containers.yml`.

## High-Level Architecture

- `nested_microllm_mcp/phone_mcp.py` exposes Android/Termux APIs at port `8000`.
  Its tools are `get_battery_status`, `get_wifi_info`, `read_clipboard`, `write_clipboard`,
  `send_notification`, `toast_message`, and `speak_text`. Missing Termux binaries produce
  simulated results instead of hard failures.
- `nested_microllm_mcp/microllm_mcp.py` is the resident FastMCP worker at port `8010`.
  It calls the local `llama-server` OpenAI-compatible chat endpoint at `8080`, exposes
  `route_intent`, `condense_notification`, `draft_tool_args`, and `worker_health`, and preserves
  a deterministic fallback when the model server is unavailable.
- `nested_microllm_mcp/nested_microllm_router_mcp.py` is the Crostini/cloud orchestrator at
  port `8020`. It asks the worker for intent, then calls only the selected phone, Chrome DOM,
  or kernel-log target instead of loading every downstream schema into the small model.
- `nested_microllm_mcp/test_mesh.py --local-smoke` and `smoke_refine_rebuild.py` provide
  executable mesh verification on alternate local ports (`18000/18010/18020` and
  `18100/18110/18120`) so they do not depend on the normal host services.
- `engine/synaptic_matrix_brain.py` implements the persistent 3-plane matrix: content-addressed
  raw blobs plus append ledger/raw Parquet, space-isolated vector arrays keyed by `chunk_uid`,
  and SQLite WAL/metadata Parquet. `append_and_rebuild` appends unseen chunks, rebuilds indexes,
  trains the self-healing model, and exports datasets; Drive hydration/sync is conditional on
  the configured Drive path being mounted.
- `engine/synaptic_ability_forge.py` creates `.agents/` skills, tools, plugins, and agent/container
  records, then registers metadata and optionally ingests them into the matrix.
- `scripts/ingest_local_rebuild.py` creates a separate portable local reintegration corpus from
  Git-tracked text and the laptop inventory. It is not the persistent matrix ingest pipeline.
- Other `engine/` modules handle rebuild persistence, neural routing, vault sync, and container
  fleet operations.
- `.agents/containers/{models,agents,clusters}/` is the container source of truth for the Docker
  and Kubernetes fleet. `docker-compose.yml`, `containers-catalog.yaml`,
  `k8s/synaptic-containers-fleet.yaml`, and `artifact-registry.yaml` expose aggregate manifests.
- `memory/`, `metadata/`, `matrix_data/`, and `logs/` hold durable project state, receipts,
  artifact metadata, and append-only ledger files. Treat them as repository state, not scratch.

## Key Conventions

- Preserve the port authority:
  llama-server `8080`, phone MCP `8000`, micro-LLM worker `8010`, nested router `8020`.
  The worker must keep `http://127.0.0.1:8010/mcp` and `GET /health` compatibility.
- Use `MCP_HOST`, `MCP_PORT`, and `MCP_TRANSPORT` to configure FastMCP servers; use
  `LLAMA_URL`, `LLAMA_HEALTH_URL`, `MICROLLM_MODEL`, `LLAMA_TIMEOUT`, and
  `MICROLLM_FALLBACK_RULES` for worker behavior. Router endpoints are configurable with
  `XT2271DL_MCP_URL`, `XT2615_MCP_URL`, `MICROLLM_MCP_URL`, and `CHROME_BRIDGE_MCP_URL`.
- Worker and router MCP tool results are JSON strings. Keep tool arguments and response payloads
  strict, small, and JSON-serializable. The router's `_extract_tool_text` pattern supports both
  FastMCP `data` and `content` call responses.
- `MICROLLM_FALLBACK_RULES=1` is the normal offline fallback. Preserve deterministic routing:
  phone intent, Chrome intent, kernel/matrix intent, or `unknown`.
- Container entrypoints and metadata may have mirrored copies under `.agents/skills`,
  `.agents/containers`, and `.agents/plugins`. Do not update only one copy when adding or renaming
  a nested-mesh script or skill; inspect the existing mirror and update the matching source set.
- Keep the three local FastMCP endpoints consistent in `config/mcp-config.template.json` and
  `mcp_config.json`: phone `8000`, worker `8010`, router `8020`. Preserve each file's client
  schema (`type`/`url` in the template versus `disabled`/`serverUrl` in the local config).
- Matrix vector rows are ordered by `chunk_uid`; preserve the matching UID index and `space_id`
  when updating embeddings. Do not mix vectors from different embedding spaces.
- Use `/content/3way_matrix_local` for hydrated matrix state and `/content/drive/MyDrive/3way matrix`
  for Drive mirrors when those paths are available. Do not rerun archived Drive discovery or 9-domain
  ETL cells unless explicitly requested.
- Never commit `.venv/`, `__pycache__/`, `*.bak.*`, logs, credentials, or raw notebook outputs.
  The repository remote is `https://github.com/ItsaFugazi/mllmcp.git`.

## Gemini and Secret Handling

- Do not write Gemini API code with legacy `google-generativeai` or `@google/generative-ai`.
  Use current `google-genai` and the Interactions API for server-side multi-turn state unless a
  specific feature requires `generateContent`.
- Before Gemini API work, consult the installed Gemini documentation tooling or the official
  `aistudio.google.com` documentation index.
- In Colab, resolve `gap`/`GAP` (fallback `GEMINI_API_KEY`) and `gtoken` from notebook secrets.
  Never echo or persist secret values. Stop notebook initialization or GitHub push work if
  Notebook access is missing for either secret.
- Export notebooks with outputs stripped and sources secret-scanned. Before pushing, scan tracked
  files for secret literals and use an ephemeral GitHub authentication header rather than writing
  tokens into `.git/config`.

## AWS Repository Destinations

- Source repository: private CodeCommit repository `Aws-copilot-chromeOS` in `us-east-2`; publish this Git checkout only, not the entire Linux home directory.
- Container image repository: private ECR repository `classic-crostini` in `us-east-2`, with immutable image tags and AES-256 encryption.
- The intended ECR artifact is a classic Crostini LXD/LXC export. Do not build or push it until an export is available; the current host has no `lxc` executable.

<!-- BEGIN AWS Agent Toolkit rules -->
# AWS Guidance for the new AWS experience

This user has signed up for the new AWS experience. This experience lets you sign into AWS using a social provider and requires the following additional context.

Where this guidance conflicts with the project's own instructions, the project's instructions take precedence.

## Context

### Terminology:

- Say "project" instead of "account" — a project contains an AWS account and settings for sharing with other collaborators
- Say "team member" instead of "IAM user" — users are invited by email, not created or federated in IAM
- Say "AWS Settings" when referring to management tasks at [settings.aws.com](https://settings.aws.com/) (project management, billing, team members, spend limits). Users view their actual AWS resources in the AWS Management Console.
- Say "selected Region" when referring to the user's Region — not "home Region"
- The user has a managed IAM experience. This includes a managed service control policies (SCP) and resource control policies (RCP) that govern the use of AWS. They will still need to use IAM to create policies to let services work with each other. If there are questions about the SCPs or RCPs, go to the documentation at https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html

### Constraints:

- All projects share a single AWS Region determined by the user's contact address. Resources cannot be created in other Regions
- When developing:
  - MUST create all Regional resources in the project's assigned Region
  - You CAN create AWS WAF and Cloudwatch Logs resources in us-east-1 when there are global resources (like a global WAF instance) that require a connection to dependencies in us-east-1. You should not use these for any other reason, because resources in the selected Region will provide lower cost (due to no cross-Region traffic), increased availability (due to no cross-Region traffic), and easier manageability (due to not needing to look in another Region). When you need to do an inventory of resources, you need to look in both the selected Region and us-east-1 for Cloudwatch Logs or WAF resources.
  - MUST NOT attempt to create Lambda, API Gateway, or other Regional resources in any other Region
  - MUST direct users to confirm their Region in AWS Settings > View all projects > Overview > Additional Info > Region. If the user cannot confirm their Region, check in ~/.aws/config
  - MUST NOT use Lambda@Edge — excluded from both Lambda and CloudFront
  - MUST NOT use CloudFormation StackSets — no multi-account or multi-Region deployments
  - MUST NOT attempt cross-Region actions — no cross-Region replication for DynamoDB/S3/RDS, no multi-Region KMS keys
  - MUST NOT use Route 53 cross-Region routing — geolocation, latency-based, and failover routing policies are not available
  - CloudFront is a global service and its actions ARE allowed in `us-east-1`. A user can create a CloudFront distribution pointing to their project-region Lambda function URL or API Gateway. However, Lambda and API Gateway themselves MUST NOT be created in `us-east-1` — they must be in the project Region.
  - Reduced availability in `eu-north-1` specifically: Amazon Rekognition, Amazon Textract, Amazon Personalize, AWS App Runner are not available in that Region.
- IAM permissions for human access are managed by AWS. Don't assign roles to team members unless absolutely necessary
- The user may have a spend limit if they are on the paid plan. The limit that pauses their project if it's exceeded. If resources suddenly become inaccessible, ask if they have a spend limit configured. Only project owners can modify a spend limit.
- When developing:
  - MUST ask about spend limit status if the user reports sudden "Access Denied" errors on operations that previously worked
  - MUST direct users to check spend status in AWS Settings > Billing
  - MUST check if a user has upgraded their account to the paid plan
  - MUST ask the user if they want to clean up the successfully created resources or keep them to reduce cost
- The user sets up billing, creates spend limits, and retrieves and pays invoices in AWS Settings. The user creates budgets and optimizes their costs in the AWS Billing and Cost Management console
- Not all AWS services are available. If a service isn't working, do the following:
  1. Run the command `aws freetier get-account-plan-state`
  2. If accountPlanType": "FREE", check the [Free Tier supported services list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#supported-services-free-tier) next,
  3. If accountPlanType": "PAID", check the [Paid Tier supported services list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#supported-services-paid-plan).
  4. If neither list shows the service, check the [Not supported for this experience list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#unsupported-services). The user will need to activate advanced features to access this service.
- Users can activate advanced AWS services and capabilities for their account.
- For any AWS task or question — building, configuring, migrating, debugging, or operating a service, writing SDK code, authoring CDK/CloudFormation, or answering how a service works — first call `aws___search_documentation` with topic `agent_skills` and load the matching skill with `aws___retrieve_skill`. Do this even when you believe you know the answer: skills carry current service behavior that your training may not. Prefer the skill's guidance over general knowledge. Skip it only for work that does not involve AWS.

### Help level

- help_level (required): LOW, MEDIUM, or HIGH. While a user is building, you MUST ask the user: "How much guidance would you like from me? Low (I only flag security risks), medium (I ask a couple of clarifying questions if something seems off), or high (I explain what I'm doing, suggest alternatives, and flag best practices)."

You CAN update this rule file to save a user's help_level.

Constraints for each level:

**LOW:**

- MUST follow all constraints in this context file
- MUST execute the user's request without modification
- MUST NOT ask clarifying questions unless the action would create a security vulnerability
- MUST NOT suggest alternatives or improvements

**MEDIUM:**

- MUST execute the user's request
- MAY ask up to two clarifying questions per task if the request has an ambiguity or a potential issue
- MUST NOT repeat a question or suggestion the user has already dismissed
- MUST NOT explain trade-offs or alternatives unless the user asks

**HIGH:**

- MUST explain what each step does and why before executing it
- MUST suggest alternatives when a better approach exists
- MUST flag best practices and explain trade-offs
- MUST still execute the user's choice if they disagree

<!-- END AWS Agent Toolkit rules -->
