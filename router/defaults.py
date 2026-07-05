"""Default classifier / routing policy when omitted from router.yaml."""

from __future__ import annotations

from typing import Any

TASK_PRECEDENCE: list[str] = [
    "ui_frontend",
    "react_component",
    "css_tailwind",
    "debugging",
    "test_generation",
    "refactor",
    "repo_wide",
    "architecture",
    "security_auth",
    "devops_infra",
    "documentation",
    "explanation",
    "writing",
    "database",
    "backend_api",
]

TASK_RULES: dict[str, dict[str, Any]] = {
    "ui_frontend": {
        "keywords": [
            "ui",
            "frontend",
            "landing page",
            "dashboard",
            "screen",
            "responsive",
            "make it look",
            "polish",
            "layout",
            "premium",
            "clean design",
            "visual",
            "ux",
        ],
        "file_extensions": [".tsx", ".jsx", ".vue", ".svelte"],
        "visual_keywords": [
            "design",
            "style",
            "layout",
            "responsive",
            "tailwind",
            "polish",
            "visual",
            "ux",
            "ui",
        ],
    },
    "react_component": {
        "file_extensions": [".tsx", ".jsx", ".vue", ".svelte"],
    },
    "css_tailwind": {
        "keywords": [
            "css",
            "tailwind",
            "html",
            "animation",
            "shadcn",
            "framer",
            "responsive styling",
        ],
    },
    "debugging": {
        "keywords": [
            "traceback",
            "stack trace",
            "exception",
            "failing test",
            "test failed",
            "error:",
            "bug",
            "debug",
            "crash",
        ],
    },
    "test_generation": {
        "keywords": [
            "write tests",
            "unit test",
            "integration test",
            "e2e",
            "pytest",
            "jest",
            "vitest",
            "playwright",
        ],
    },
    "refactor": {
        "keywords": [
            "refactor",
            "clean up",
            "rewrite this module",
            "split into",
            "simplify this code",
        ],
    },
    "repo_wide": {
        "keywords": [
            "entire repo",
            "across the repo",
            "all files",
            "migrate",
            "large refactor",
            "end-to-end feature",
        ],
    },
    "architecture": {
        "keywords": [
            "architecture",
            "design the system",
            "scalable",
            "approach",
            "plan",
            "tradeoff",
            "technical design",
        ],
    },
    "security_auth": {
        "keywords": [
            "auth",
            "jwt",
            "oauth",
            "payment",
            "stripe",
            "encryption",
            "xss",
            "csrf",
            "sql injection",
            "permission",
            "admin",
            "secrets",
        ],
    },
    "devops_infra": {
        "keywords": [
            "docker",
            "nginx",
            "kubernetes",
            "k8s",
            "terraform",
            "github actions",
            "ci/cd",
            "deployment",
            "helm",
        ],
    },
    "documentation": {
        "keywords": [
            "readme",
            "docs",
            "document",
            "comment",
            "changelog",
            "commit message",
        ],
    },
    "explanation": {
        "keywords": [
            "explain",
            "what does this do",
            "why is this happening",
            "how does this work",
        ],
    },
    "writing": {
        "keywords": [
            "rewrite",
            "rephrase",
            "summarize",
            "write a message",
            "write an email",
            "make this professional",
        ],
    },
    "database": {
        "keywords": [
            "migration",
            "schema",
            "sql",
            "prisma",
            "alembic",
            "sequelize",
            "drizzle",
            "database",
            "table",
            "index",
        ],
    },
    "backend_api": {
        "keywords": [
            "api",
            "endpoint",
            "server",
            "backend",
            "fastapi",
            "express",
            "django",
            "rails",
        ],
    },
}

COMPLEXITY_DEFAULTS: dict[str, Any] = {
    "failure_recovery_phrases": [
        "failed again",
        "still failing",
        "same error",
        "retry failed",
    ],
    "failure_recovery_min_count": 2,
    "repo_wide_keywords": [
        "entire repo",
        "across the repo",
        "all files",
        "migrate",
        "large refactor",
        "end-to-end feature",
    ],
    "medium_keywords": ["multiple files", "integration", "end-to-end"],
    "token_tiny_max": 4000,
    "token_medium_min": 15000,
    "token_hard_min": 60000,
    "token_repo_wide_min": 180000,
    "files_hard_min": 4,
    "files_repo_wide_min": 8,
}

RISK_DEFAULTS: dict[str, Any] = {
    "dangerous_keywords": [
        "delete database",
        "drop table",
        "production",
        "prod",
        "secrets",
        ".env",
        "terraform apply",
        "irreversible",
        "delete all",
    ],
    "high_keywords": [
        "auth",
        "jwt",
        "oauth",
        "payment",
        "stripe",
        "encryption",
        "permission",
        "admin",
        "sql injection",
        "xss",
        "csrf",
        "database migration",
    ],
    "medium_keywords": [
        "migration",
        "deploy",
        "database",
        "billing",
        "credentials",
    ],
}

ROUTING_BIAS_DEFAULTS: dict[str, float] = {
    "visual_quality": 0.0,
    "debug_depth": 0.0,
    "cost_saving": 0.0,
    "safety_strictness": 0.9,
}



ROUTING_MODE_DEFAULT = "deterministic"

ROUTING_AGENT_DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "model": "deepseek-v4-flash",
    "timeout_ms": 5000,
    "max_output_tokens": 256,
    "temperature": 0.1,
    "max_user_chars": 4000,
    "fallback_to_deterministic": True,
}

FAST_PATH_DEFAULTS: dict[str, Any] = {
    "skip_agent_when_override": True,
    "min_confidence": 0.75,
    "max_tokens_for_skip": 2000,
    "require_low_risk_for_token_skip": True,
}

HYBRID_DEFAULTS: dict[str, Any] = {
    "confidence_below": 0.6,
    "task_types": ["unknown"],
    "complexity_in": ["repo_wide", "failure_recovery"],
}

ROUTING_POLICY_DEFAULTS: dict[str, Any] = {
    "strong_models": ["glm-5.2", "kimi-k2.7-code"],
    "complexity_repo_wide_model": "kimi-k2.7-code",
    "complexity_exceptions": [
        "ui_frontend",
        "react_component",
        "css_tailwind",
        "security_auth",
        "architecture",
    ],
    "risk_high_model_preference": "glm-5.2",
}