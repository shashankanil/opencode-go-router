#!/usr/bin/env node
"use strict";

const { spawn, spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const os = require("os");

const PKG_ROOT = path.resolve(__dirname, "..");
const STATE_DIR = path.join(os.homedir(), ".opencode-go-router");
const CACHE_REPO = path.join(STATE_DIR, "cache", "repo");
const GIT_URL =
  process.env.OPENCODE_GO_ROUTER_GIT_URL ||
  "https://github.com/shashankanil/opencode-go-router.git";

function log(msg) {
  process.stderr.write(`[opencode-go-router] ${msg}\n`);
}

function which(cmd) {
  const r = spawnSync(cmd, ["--version"], { encoding: "utf8" });
  return r.status === 0 ? cmd : null;
}

function requireUv() {
  const uv = which("uv");
  if (!uv) {
    log("uv is required (https://docs.astral.sh/uv/getting-started/installation/).");
    log("Install uv, ensure Python 3.11+ is available, then re-run.");
    process.exit(1);
  }
  return uv;
}

function projectRoot() {
  const local = path.join(PKG_ROOT, "pyproject.toml");
  if (fs.existsSync(local)) {
    return PKG_ROOT;
  }
  fs.mkdirSync(path.dirname(CACHE_REPO), { recursive: true });
  const marker = path.join(CACHE_REPO, ".git");
  if (!fs.existsSync(marker)) {
    log(`Cloning router source to ${CACHE_REPO} (one-time)...`);
    if (fs.existsSync(CACHE_REPO)) {
      fs.rmSync(CACHE_REPO, { recursive: true, force: true });
    }
    const clone = spawnSync("git", ["clone", "--depth", "1", GIT_URL, CACHE_REPO], {
      stdio: "inherit",
    });
    if (clone.status !== 0) {
      log("git clone failed. Clone the repo manually and run from that directory.");
      process.exit(1);
    }
  }
  return CACHE_REPO;
}

function ensureUserConfig(projectRootPath) {
  fs.mkdirSync(STATE_DIR, { recursive: true });
  const dest = path.join(STATE_DIR, "router.yaml");
  if (fs.existsSync(dest)) {
    return dest;
  }
  const bundled = path.join(projectRootPath, "config", "router.yaml");
  if (fs.existsSync(bundled)) {
    fs.copyFileSync(bundled, dest);
    log(`Default config: ${dest}`);
  }
  return dest;
}

function routerEnv(projectRootPath) {
  const env = { ...process.env };
  const cfg = ensureUserConfig(projectRootPath);
  if (!env.ROUTER_CONFIG_PATH) {
    env.ROUTER_CONFIG_PATH = cfg;
  }
  if (!env.ROUTER_LOG_PATH) {
    env.ROUTER_LOG_PATH = path.join(STATE_DIR, "router-decisions.jsonl");
  }
  return env;
}

function runUv(projectRootPath, args, extraEnv) {
  const uv = requireUv();
  const env = { ...routerEnv(projectRootPath), ...extraEnv };
  const child = spawn(uv, ["run", "--project", projectRootPath, ...args], {
    env,
    stdio: "inherit",
    cwd: projectRootPath,
  });
  child.on("exit", (code) => process.exit(code ?? 0));
}

function cmdStart() {
  const root = projectRoot();
  const env = routerEnv(root);
  const host = env.ROUTER_HOST || "127.0.0.1";
  const port = env.ROUTER_PORT || "8787";
  log(`Starting http://${host}:${port}/v1  (console: /console)`);
  log(`Config: ${env.ROUTER_CONFIG_PATH}`);
  if (!env.OPENCODE_GO_API_KEY) {
    log("Warning: OPENCODE_GO_API_KEY is not set.");
  }
  runUv(root, ["python", "-m", "router.main"], {});
}

function cmdInit() {
  const root = fs.existsSync(path.join(PKG_ROOT, "pyproject.toml"))
    ? PKG_ROOT
    : projectRoot();
  const cwd = process.cwd();
  for (const name of ["opencode.example.jsonc", ".env.example"]) {
    const src = path.join(root, name);
    const dest = path.join(cwd, name);
    if (!fs.existsSync(src)) {
      continue;
    }
    if (fs.existsSync(dest)) {
      log(`Skip (exists): ${name}`);
      continue;
    }
    fs.copyFileSync(src, dest);
    log(`Wrote ${name}`);
  }
  log("");
  log("1. Merge opencode.example.jsonc into your OpenCode config.");
  log("2. Set OPENCODE_GO_API_KEY in .env (copy from .env.example).");
  log("3. npx opencode-go-router");
}

function cmdDoctor() {
  const uv = which("uv");
  log(`node: ${process.version}`);
  log(`uv: ${uv ? "ok" : "MISSING"}`);
  const root = fs.existsSync(path.join(PKG_ROOT, "pyproject.toml")) ? PKG_ROOT : CACHE_REPO;
  log(`project root: ${root} (exists: ${fs.existsSync(path.join(root, "pyproject.toml"))})`);
  const env = routerEnv(root);
  log(`ROUTER_CONFIG_PATH: ${env.ROUTER_CONFIG_PATH}`);
  log(`OPENCODE_GO_API_KEY: ${env.OPENCODE_GO_API_KEY ? "set" : "missing"}`);
  if (uv && fs.existsSync(path.join(root, "pyproject.toml"))) {
    const r = spawnSync(uv, ["run", "--project", root, "python", "-c", "import router; print('router ok')"], {
      encoding: "utf8",
    });
    log(r.status === 0 ? r.stdout.trim() : `import failed: ${r.stderr || r.stdout}`);
  }
}

function cmdHelp() {
  console.log(`opencode-go-router — local OpenAI-compatible router for OpenCode Go

Usage:
  npx opencode-go-router [command]

Commands:
  start   Run the HTTP server (default)
  init    Copy opencode.example.jsonc and .env.example to cwd
  doctor  Check uv, paths, and env
  help    This message

Requires:
  uv (https://docs.astral.sh/uv/) and Python 3.11+
  Does NOT pip install into your user site-packages.

Environment:
  OPENCODE_GO_API_KEY   Upstream OpenCode Go API key (required for chat)
  ROUTER_API_KEY        Optional bearer for http://127.0.0.1:8787/v1
  ROUTER_HOST / ROUTER_PORT
  ROUTER_CONFIG_PATH    Default ~/.opencode-go-router/router.yaml

OpenCode model: go-router/auto  →  baseURL http://127.0.0.1:8787/v1
https://github.com/shashankanil/opencode-go-router
`);
}

function main() {
  const sub = process.argv[2] || "start";
  switch (sub) {
    case "start":
    case "run":
    case "serve":
      cmdStart();
      break;
    case "init":
      cmdInit();
      break;
    case "doctor":
      cmdDoctor();
      break;
    case "-h":
    case "--help":
    case "help":
      cmdHelp();
      break;
    default:
      log(`Unknown command: ${sub} (try help)`);
      process.exit(1);
  }
}

main();