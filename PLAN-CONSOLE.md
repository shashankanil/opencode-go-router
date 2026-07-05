# Router Console — Awwwards-grade control surface

Follow-up to `PLAN.md` (v1 proxy). Goal: a **local-first, single-page console** where anyone can tune **every routing knob**—models, routes, quota, overrides, classifier rules, complexity/risk thresholds, and routing bias—without editing YAML by hand (YAML remains the source of truth on disk).

---

## 1. What exists today (baseline)

| Area | Status |
|------|--------|
| `POST /v1/chat/completions`, `GET /v1/models` | Done |
| `config/router.yaml` — models, routes, fallbacks, quota_modes, overrides | Done |
| Classifier keywords & complexity/risk thresholds | **Hardcoded** in `router/classifier.py` |
| Complexity/risk routing modifiers | **Hardcoded** in `router/routing.py` (`STRONG_MODELS`, task-type exceptions) |
| Quota mode | **Env only** (`ROUTER_QUOTA_MODE`) |
| Decision logs | JSONL append-only |
| Web UI | **None** |

**Gap vs your ask:** “customize anything / config / bias” requires (a) moving bias into config, (b) admin API + live reload, (c) a premium UI with sliders and visual editors—not more OpenCode-facing proxy changes alone.

---

## 2. Product vision

**One surface:** `http://127.0.0.1:8787/console` (same origin as router; no CORS pain).

**Three modes in one layout:**

1. **Playground** — paste a prompt (+ optional file list); see live `task_type`, `complexity`, `risk`, chosen model, reason chain, and which rules fired.
2. **Customize** — every editable field from config + new `bias` / `classifier` sections; sliders for numeric thresholds; toggles for protected routes; drag-reorder fallback chains.
3. **Observe** — tail `router-decisions.jsonl` as a scannable timeline; click a row → replay in Playground.

**Design direction (Awwwards-worthy, not “admin template”):**

- **Concept:** *Signal Routing* — dark instrument panel, monospace telemetry, one warm accent (amber or copper), grain + subtle scanline, large typographic hero on first load.
- **Typography:** Display: **Syne** or **Clash Display**; data: **IBM Plex Mono** (not Inter/Space Grotesk).
- **Motion:** Staggered panel reveal on load; slider values “tick” with micro-haptic CSS; route changes pulse the model chip; Playground classification runs with a 120ms debounced “analyzing” shimmer.
- **Signature control:** **Bias mixer** — horizontal “faders” per axis (Visual quality, Debug depth, Cost save, Safety) that map to weighted nudges on model choice (see §5), not fake ML.

---

## 3. Config schema v2 (everything customizable)

Extend `router.yaml` (backward compatible defaults if keys missing):

```yaml
classifier:
  task_rules:
    ui_frontend:
      keywords: [ui, frontend, dashboard, ...]
      file_extensions: [.tsx, .jsx, .vue, .svelte]
      require_visual_keyword: true   # when frontend file present
    debugging:
      keywords: [traceback, failing test, ...]
    # ... one block per TaskType from types.py
  complexity:
    failure_recovery_min_signals: 2
    repo_wide_keywords: [entire repo, migrate, ...]
    token_tiny_max: 4000
    token_medium_min: 15000
    token_hard_min: 60000
    token_repo_wide_min: 180000
    files_hard_min: 4
    files_repo_wide_min: 8
  risk:
    dangerous_keywords: [...]
    high_keywords: [...]

routing_bias:
  # User-facing “sliders” in UI (0.0–1.0), persisted here
  visual_quality: 0.85      # nudge UI-ish tasks toward reasoning bucket
  debug_depth: 0.75         # nudge debug/repo_wide toward coding bucket
  cost_saving: 0.35         # strengthens quota downgrade appetite
  safety_strictness: 0.90   # high/dangerous → strong models; block cheap quota

routing_policy:
  strong_models: [glm-5.2, kimi-k2.7-code]
  complexity_repo_wide_model: kimi-k2.7-code
  complexity_exceptions: [ui_frontend, react_component, css_tailwind, security_auth, architecture]
  risk_high_model_preference: glm-5.2

runtime:
  quota_mode: normal   # mirrors env; UI can set and optionally write .env hint
```

**Implementation rule:** `classifier.py` and `routing.py` read these blocks from `RouterConfig`; Python keeps only parsing helpers, not product copy of keywords.

---

## 4. Backend: admin API (local only)

Mount under `/api/admin/*` (same `ROUTER_API_KEY` bearer as `/v1/*`).

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/admin/config` | Full config + schema metadata for UI code-gen |
| `PUT` | `/api/admin/config` | Validate (Pydantic), atomic write YAML, `reload_config()` |
| `POST` | `/api/admin/config/validate` | Dry-run validate body without save |
| `POST` | `/api/admin/classify` | `{ "messages": [...] }` or `{ "text": "...", "files": [] }` → classification + decision + `rules_fired[]` |
| `GET` | `/api/admin/logs` | `?limit=100&offset=0` reverse-chron JSONL |
| `GET` | `/api/admin/meta` | Paths, quota_mode, config_mtime, version |
| `POST` | `/api/admin/reload` | Clear cache, reload YAML |

**Safety:**

- Bind console to `127.0.0.1` only (already).
- Optional `ROUTER_ADMIN_WRITE=false` → UI read-only (sliders disabled, export only).
- Atomic save: write `router.yaml.tmp` → rename.

**Static console:**

- `GET /console` → `console/index.html` (built assets in `console/dist/` or embedded for MVP).

---

## 5. Bias mixer (what “bias” means)

Not training data bias—**routing preference bias**:

| Slider | Config key | Effect |
|--------|------------|--------|
| Visual quality | `routing_bias.visual_quality` | For `ui_*` / visual keyword hits: increase score for `models.reasoning` default; at 1.0, never quota-downgrade protected UI routes |
| Debug depth | `routing_bias.debug_depth` | For `debugging`, `failure_recovery`, `repo_wide`: weight toward `models.coding` |
| Cost saving | `routing_bias.cost_saving` | Scales effective quota aggression (interpolate between normal ↔ emergency for unprotected routes only) |
| Safety strictness | `routing_bias.safety_strictness` | At high values, `high`/`dangerous` risk forces `strong_models`; at low, only `dangerous` forces (document clearly in UI) |

**Scoring (deterministic):** For candidate models from route default + policy overrides, compute a simple weighted score using bucket membership + bias sliders; pick max. Log `reason` includes `bias:visual=0.85,...`.

Keeps v1 determinism; no ML.

---

## 6. UI component map (customizer “slider thingy”)

### Global chrome

- Left rail: Playground | Routes | Classifier | Bias | Quota & Overrides | Models | Logs
- Top: Quota mode segmented control (`normal` / `conserve` / `emergency`); Save / Revert / Export YAML
- Unsaved changes: amber edge glow + “Apply” primary CTA

### Routes matrix (hero screen)

- 16 task rows × columns: **Default model** (searchable select), **Fallback**, **Protected** (toggle), **Mini sparkline** of last 20 log picks for that task
- Row expand: edit per-route notes (stored in yaml `routes.*.note` optional field)

### Classifier

- Per task type: tag input for keywords; file extension chips
- **Threshold sliders** (the main “slider” UX):
  - Token boundaries: tiny / medium / hard / repo_wide (dual-handle range or four locked sliders)
  - Files count: hard / repo_wide
  - Failure recovery: integer stepper 1–5

### Bias mixer

- Four vertical faders with VU-meter aesthetic; double-click resets to defaults
- Live link: moving **Visual quality** while Playground has a UI prompt updates predicted model chip in real time (debounced classify API)

### Models & chains

- Bucket cards (cheap / balanced / coding / reasoning): drag models between buckets; add custom model string
- Fallback chains: ordered list with drag reorder per chain key

### Overrides

- Table: prefix (`@ui`), model, optional task_type; add row; test strip in Playground (`@cheap explain this`)

### Logs

- Virtualized list; filters by task_type, model, risk; expand JSON reason

---

## 7. Tech stack (frontend)

**Recommendation:** Vite + React (or Preact) + TypeScript, built to `console/dist`, served by FastAPI `StaticFiles`.

- **Styling:** CSS modules or vanilla CSS with design tokens (`--accent`, `--panel`, `--grid`); avoid Tailwind-default look in the console itself (ironic but on-brand: the *tool* should feel designed, not “yet another shadcn dashboard”).
- **Sliders:** native `input[type=range]` styled + accessible; optional `@radix-ui/react-slider` for dual thresholds only.
- **State:** Single `config` object from API; dirty tracking via deep compare or patch JSON.
- **No external analytics;** offline-capable after load.

**MVP cut:** Skip drag-reorder chains first; use up/down buttons. Keep Awwwards motion on Playground + Bias + Save success.

---

## 8. Repo layout (additions)

```
opencode-go-router/
  router/
    admin_api.py          # new routes
    config_schema.py      # extended Pydantic + UI field metadata
    classify_explain.py   # rules_fired for playground
  config/
    router.yaml
    router.schema.json    # optional JSON Schema export for docs
  console/
    index.html
    src/
      App.tsx
      panels/...
    package.json
  tests/
    test_admin_api.py
    test_config_v2_classifier.py
```

Update `PLAN.md` acceptance criteria with console items when implementing.

---

## 9. Phased delivery

### Phase A — Config truth in YAML (backend only)

- Extend `RouterConfig`; migrate classifier/routing constants to yaml defaults
- `POST /api/admin/classify` + `rules_fired`
- Tests: parity with current `test_classifier.py` / `test_routing.py`

### Phase B — Admin read/write + static stub

- GET/PUT config, validate, reload, logs
- Serve minimal `/console` “hello config” to prove mount

### Phase C — Awwwards UI core

- Playground + Bias mixer + Routes matrix + threshold sliders
- Save/revert/export

### Phase D — Polish

- Log replay, sparklines, keyboard shortcuts (`/` focus prompt, `⌘S` save)
- `router.schema.json` + in-app tooltips from schema descriptions

---

## 10. Acceptance criteria (console)

1. Changing **Visual quality** slider and saving YAML changes UI prompt routing predictably (test with fixed prompt).
2. All PLAN.md v1 unit tests still pass after config extraction.
3. Console works at `127.0.0.1:8787/console` with bearer key when `ROUTER_API_KEY` set.
4. PUT config invalidates cache; next chat completion uses new routes without restart.
5. Playground shows **which keywords/thresholds** fired (`rules_fired`).
6. Export downloads current yaml; Revert reloads from disk.
7. UI passes basic a11y: focus rings, slider labels, contrast on dark theme.

---

## 11. Open decisions (defaults chosen)

| Question | Default |
|----------|---------|
| Separate port for UI? | **No** — same FastAPI app |
| Write quota to env or yaml? | **`runtime.quota_mode` in yaml**; env overrides on startup if set |
| Allow deleting task types? | **No** — fixed enum; disable route instead |
| Multi-user? | **No** — single local operator |

---

## 12. Next implementation step

Start **Phase A**: extend `router/config.py` + refactor `classifier.py` / `routing.py` / `quota.py` to consume `classifier` and `routing_bias` blocks, then add `admin_api.py` with classify endpoint so the UI can be built against a stable API.