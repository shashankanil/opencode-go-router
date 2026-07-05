Build a standalone local router/proxy for OpenCode Go.

Goal:
Create a local OpenAI-compatible proxy that OpenCode can use as one model, `go-router/auto`. The proxy should inspect each OpenCode request, classify the task type/complexity/risk, then forward the request to the best OpenCode Go upstream model.

Do NOT use oh-my-openagent, Sisyphus, or any external agent orchestration framework. This should be our own simple, debuggable router.

Background:
OpenCode supports provider/model configuration through `provider`, `model`, and `small_model` options. It also supports custom provider base URLs via provider options. OpenCode Go exposes tested OpenCode models and Go usage is limit-based, so the router should preserve expensive models for tasks where they are actually useful.

Key docs to respect:
- OpenCode config supports `provider`, `model`, and `small_model`.
- OpenCode provider config supports custom `baseURL`.
- OpenCode Go models are accessed through OpenCode Go/Zen API endpoints, including chat completions and models endpoints.
- Usage limits can change, so keep model names and routing preferences in config, not hardcoded permanently.

High-level architecture:

OpenCode
  ↓
go-router/auto
  ↓
Local router proxy: http://127.0.0.1:8787/v1
  ↓
Router brain:
  - manual override detector
  - task classifier
  - complexity classifier
  - risk classifier
  - quota mode policy
  - fallback policy
  - logging
  ↓
OpenCode Go upstream model:
  - deepseek-v4-flash
  - mimo-v2.5
  - minimax-m3
  - qwen3.7-plus
  - deepseek-v4-pro
  - kimi-k2.7-code
  - glm-5.2
  - qwen3.7-max
  etc.

Core behavior:
Expose these endpoints:
- GET /v1/models
- POST /v1/chat/completions

The `/v1/models` endpoint should return a single model:
- auto

The `/v1/chat/completions` endpoint should:
1. Read incoming OpenAI-compatible request.
2. Extract messages, latest user text, and available context.
3. Estimate token count roughly.
4. Detect file names/extensions from the prompt/context where possible.
5. Detect manual override.
6. Detect task type.
7. Detect complexity.
8. Detect risk.
9. Apply quota mode.
10. Choose actual upstream model.
11. Forward request to OpenCode Go.
12. Preserve streaming if `stream: true`.
13. Log routing decision as JSONL.
14. Add response headers:
   - x-router-model
   - x-router-task
   - x-router-complexity
   - x-router-risk

Use Python + FastAPI unless there is a strong reason not to.

Suggested repo structure:

opencode-go-router/
  router/
    __init__.py
    main.py
    config.py
    classifier.py
    routing.py
    upstream.py
    logging_utils.py
    quota.py
    types.py
  config/
    router.yaml
  logs/
    router-decisions.jsonl
  tests/
    test_classifier.py
    test_routing.py
    test_overrides.py
    test_risk.py
  opencode.example.jsonc
  .env.example
  README.md
  pyproject.toml

Environment variables:
- OPENCODE_GO_API_KEY
- OPENCODE_GO_BASE_URL, default: https://opencode.ai/zen/go/v1
- ROUTER_API_KEY, optional local key accepted by the proxy
- ROUTER_CONFIG_PATH, default: config/router.yaml
- ROUTER_LOG_PATH, default: logs/router-decisions.jsonl
- ROUTER_QUOTA_MODE, default: normal

OpenCode config example to generate:

{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "go-router": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "OpenCode Go Router",
      "options": {
        "baseURL": "http://127.0.0.1:8787/v1",
        "apiKey": "local-router-key"
      },
      "models": {
        "auto": {
          "name": "Auto Router",
          "limit": {
            "context": 1000000,
            "output": 65536
          }
        }
      }
    }
  },
  "model": "go-router/auto",
  "small_model": "go-router/auto"
}

router.yaml v1:

models:
  cheap:
    - deepseek-v4-flash
    - mimo-v2.5

  balanced:
    - minimax-m3
    - qwen3.7-plus

  coding:
    - kimi-k2.7-code
    - deepseek-v4-pro

  reasoning:
    - glm-5.2
    - qwen3.7-max

routes:
  ui_frontend:
    default: glm-5.2
    fallback: kimi-k2.7-code
    protected: true

  react_component:
    default: glm-5.2
    fallback: kimi-k2.7-code
    protected: true

  css_tailwind:
    default: glm-5.2
    fallback: kimi-k2.7-code
    protected: true

  documentation:
    default: deepseek-v4-flash
    fallback: mimo-v2.5
    protected: false

  explanation:
    default: deepseek-v4-flash
    fallback: mimo-v2.5
    protected: false

  writing:
    default: mimo-v2.5
    fallback: minimax-m3
    protected: false

  backend_api:
    default: minimax-m3
    fallback: kimi-k2.7-code
    protected: false

  database:
    default: kimi-k2.7-code
    fallback: glm-5.2
    protected: true

  debugging:
    default: kimi-k2.7-code
    fallback: glm-5.2
    protected: true

  test_generation:
    default: kimi-k2.7-code
    fallback: minimax-m3
    protected: false

  refactor:
    default: kimi-k2.7-code
    fallback: glm-5.2
    protected: true

  repo_wide:
    default: kimi-k2.7-code
    fallback: glm-5.2
    protected: true

  architecture:
    default: glm-5.2
    fallback: kimi-k2.7-code
    protected: true

  security_auth:
    default: glm-5.2
    fallback: kimi-k2.7-code
    protected: true

  devops_infra:
    default: deepseek-v4-pro
    fallback: kimi-k2.7-code
    protected: true

  unknown:
    default: deepseek-v4-flash
    fallback: minimax-m3
    protected: false

fallback_chains:
  cheap:
    - deepseek-v4-flash
    - mimo-v2.5
    - minimax-m3

  backend:
    - minimax-m3
    - qwen3.7-plus
    - kimi-k2.7-code

  debug:
    - kimi-k2.7-code
    - glm-5.2

  ui:
    - glm-5.2
    - kimi-k2.7-code

  security:
    - glm-5.2
    - kimi-k2.7-code

quota_modes:
  normal:
    downgrade_unprotected: false
  conserve:
    downgrade_unprotected: true
  emergency:
    cheap_only_unprotected: true

Manual overrides:
Support these prefixes in the latest user text:
- @glm      → force glm-5.2
- @kimi     → force kimi-k2.7-code
- @cheap    → force deepseek-v4-flash
- @strong   → force glm-5.2
- @ui       → force task_type ui_frontend, model glm-5.2
- @debug    → force task_type debugging, model kimi-k2.7-code
- @auto     → remove/ignore override and use normal routing

Important:
Manual override should be ignored only for impossible/unavailable model config cases. Otherwise respect it.

Task type detector:
Implement deterministic rules first. No ML.

Task types:
- ui_frontend
- react_component
- css_tailwind
- backend_api
- database
- debugging
- test_generation
- refactor
- repo_wide
- architecture
- security_auth
- devops_infra
- documentation
- explanation
- writing
- unknown

Suggested detection rules:

ui_frontend:
Trigger on prompt keywords:
- ui
- frontend
- landing page
- dashboard
- screen
- responsive
- make it look
- polish
- layout
- premium
- clean design
- visual
- UX
- UI
or files:
- .tsx
- .jsx
- .vue
- .svelte
when prompt includes design/style/layout/responsive/tailwind.

react_component:
Trigger when files include .tsx/.jsx/.vue/.svelte but prompt is not strongly visual.

css_tailwind:
Trigger on:
- css
- tailwind
- html
- animation
- shadcn
- framer
- responsive styling

debugging:
Trigger on:
- traceback
- stack trace
- exception
- failing test
- test failed
- error:
- bug
- debug
- crash

test_generation:
Trigger on:
- write tests
- unit test
- integration test
- e2e
- pytest
- jest
- vitest
- playwright

refactor:
Trigger on:
- refactor
- clean up
- rewrite this module
- split into
- simplify this code

repo_wide:
Trigger on:
- entire repo
- across the repo
- all files
- migrate
- large refactor
- end-to-end feature

architecture:
Trigger on:
- architecture
- design the system
- scalable
- approach
- plan
- tradeoff
- technical design

security_auth:
Trigger on:
- auth
- jwt
- oauth
- payment
- stripe
- encryption
- xss
- csrf
- sql injection
- permission
- admin
- secrets

devops_infra:
Trigger on:
- docker
- nginx
- kubernetes
- k8s
- terraform
- github actions
- ci/cd
- deployment
- helm

documentation:
Trigger on:
- readme
- docs
- document
- comment
- changelog
- commit message

explanation:
Trigger on:
- explain
- what does this do
- why is this happening
- how does this work

writing:
Trigger on:
- rewrite
- rephrase
- summarize
- write a message
- write an email
- make this professional

database:
Trigger on:
- migration
- schema
- SQL
- prisma
- alembic
- sequelize
- drizzle
- database
- table
- index

Complexity detector:
Labels:
- tiny
- small
- medium
- hard
- repo_wide
- failure_recovery

Rules:
- if previous_failures >= 2 → failure_recovery
- if prompt says entire repo/across repo/all files/migrate/large refactor/end-to-end → repo_wide
- if token_count > 180000 or files_count >= 8 → repo_wide
- if token_count > 60000 or files_count >= 4 → hard
- if token_count > 15000 or prompt says multiple files/integration/end-to-end → medium
- if token_count < 4000 → tiny
- else small

Risk detector:
Labels:
- low
- medium
- high
- dangerous

Dangerous triggers:
- delete database
- drop table
- production
- prod
- secrets
- .env
- terraform apply
- irreversible
- delete all

High-risk triggers:
- auth
- jwt
- oauth
- payment
- stripe
- encryption
- permission
- admin
- sql injection
- xss
- csrf
- database migration

Routing policy:
1. Manual override first.
2. Else route based on task type config.
3. Complexity modifies route:
   - repo_wide or failure_recovery should use kimi-k2.7-code unless task is UI/security/architecture, where glm-5.2 remains valid.
4. Risk modifies route:
   - high/dangerous should prefer glm-5.2 or kimi-k2.7-code.
   - do not downgrade high/dangerous tasks due to quota.
5. Quota mode modifies route:
   - normal: use default
   - conserve: downgrade only unprotected routes
   - emergency: cheap-only for unprotected routes
6. Fallback on provider/runtime errors:
   - 429, 400 model unavailable, 503, 529, timeout, stream interruption
   - fallback to configured fallback model or fallback chain.

Very important model preferences:
- UI/frontend/Tailwind/default visual polish should prefer glm-5.2 even if small.
- Debugging/failing tests/repo-wide implementation should prefer kimi-k2.7-code.
- Documentation/explanation/writing should use cheap models.
- Backend/API should use balanced models first.
- Security/auth/payments/architecture should use glm-5.2.
- DevOps should use deepseek-v4-pro first, fallback kimi-k2.7-code.

Decision object:
Create a typed object like:

{
  "mode": "single_model",
  "task_type": "ui_frontend",
  "complexity": "medium",
  "risk": "low",
  "chosen_model": "glm-5.2",
  "fallback_model": "kimi-k2.7-code",
  "quota_mode": "normal",
  "confidence": 0.86,
  "reason_tags": [
    "tsx_file",
    "tailwind",
    "responsive_ui",
    "visual_quality_priority"
  ],
  "override": null
}

Logging:
Append every decision to JSONL:
logs/router-decisions.jsonl

Each log entry:
{
  "timestamp": "...",
  "request_id": "...",
  "task_type": "...",
  "complexity": "...",
  "risk": "...",
  "chosen_model": "...",
  "fallback_model": "...",
  "quota_mode": "...",
  "reason_tags": [],
  "estimated_tokens": 12345,
  "files_count": 3,
  "stream": true,
  "upstream_status": 200,
  "fallback_used": false,
  "fallback_reason": null,
  "latency_ms": 1234
}

Upstream:
Use httpx async.
Default upstream endpoint:
https://opencode.ai/zen/go/v1/chat/completions

For MVP:
- Support only `/chat/completions` format.
- Do not implement `/messages` adapter yet.
- If a chosen model later requires a different endpoint, add adapter in future version.

Forwarding:
- Copy request body.
- Replace body["model"] with chosen_model.
- Preserve messages, temperature, max_tokens, tools, tool_choice, stream, etc.
- Preserve streaming behavior.
- Add Authorization: Bearer ${OPENCODE_GO_API_KEY}.
- If local ROUTER_API_KEY is set, validate incoming Authorization header but keep this simple.

Tests:
Add unit tests for:

1. UI detection:
Prompt: "Make this dashboard responsive and premium"
Files: ["src/App.tsx", "tailwind.config.js"]
Expected task_type: ui_frontend
Expected model: glm-5.2

2. Debugging:
Prompt contains "failing test" and stack trace
Expected task_type: debugging
Expected model: kimi-k2.7-code

3. Docs:
Prompt: "Write README for this repo"
Expected task_type: documentation
Expected model: deepseek-v4-flash

4. Architecture:
Prompt: "Design scalable architecture for this service"
Expected task_type: architecture
Expected model: glm-5.2

5. Security:
Prompt: "Fix JWT auth bug"
Expected task_type: security_auth
Expected risk: high
Expected model: glm-5.2

6. Repo-wide:
Prompt: "Refactor this across the repo"
Expected complexity: repo_wide
Expected model: kimi-k2.7-code unless security/UI override applies.

7. Manual overrides:
Prompt: "@kimi make this UI"
Expected model: kimi-k2.7-code
Prompt: "@ui refactor component"
Expected task_type: ui_frontend
Expected model: glm-5.2
Prompt: "@cheap explain this"
Expected model: deepseek-v4-flash

8. Quota conserve:
For documentation/explanation, conserve should keep cheap model.
For backend_api default minimax/qwen, conserve may downgrade to cheap if unprotected.
For security_auth, conserve should not downgrade.

README:
Include:
- What this router does
- Why no oh-my-openagent/Sisyphus
- How to install
- How to set OPENCODE_GO_API_KEY
- How to run uvicorn
- How to configure OpenCode
- How to edit router.yaml
- Manual override examples
- Known limitations:
  - no `/messages` adapter yet
  - token count is approximate
  - quota is manual/env-based initially
  - no learned classifier yet

Acceptance criteria:
1. `uvicorn router.main:app --host 127.0.0.1 --port 8787` starts successfully.
2. `GET /v1/models` returns model `auto`.
3. OpenCode can be configured to use `go-router/auto`.
4. A UI prompt routes to `glm-5.2`.
5. A debugging prompt routes to `kimi-k2.7-code`.
6. A docs/explanation prompt routes to `deepseek-v4-flash`.
7. Streaming responses are proxied.
8. Routing decisions are logged to JSONL.
9. Provider 429/503/timeout triggers fallback to configured fallback model.
10. All unit tests pass.

Implementation note:
Keep the first version simple and deterministic. Do not add ML yet. The next version can train a small classifier from the JSONL logs to predict task_type, complexity, risk, and strong_model_needed.
