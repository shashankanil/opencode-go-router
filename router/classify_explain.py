from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from router.config import ClassifierConfig, RouterConfig, TaskTypeRule
from router.types import Override, TaskType


@dataclass
class RuleHit:
    rule: str
    detail: str


@dataclass
class ClassificationExplain:
    task_type: TaskType
    complexity: str
    risk: str
    rules_fired: list[RuleHit] = field(default_factory=list)


def includes(text: str, *needles: str) -> bool:
    low = text.lower()
    return any(needle.lower() in low for needle in needles)


def has_ext(files: tuple[str, ...], *exts: str) -> bool:
    return any(file.endswith(exts) for file in files)


def match_keyword(text: str, keywords: list[str]) -> str | None:
    low = text.lower()
    for keyword in keywords:
        if keyword.lower() in low:
            return keyword
    return None


def task_rule_matches(
    task: str,
    rule: TaskTypeRule,
    text: str,
    files: tuple[str, ...],
) -> tuple[bool, str]:
    low = text.lower()
    exts = tuple(rule.file_extensions)
    frontend = has_ext(files, *exts) if exts else False

    if task == "ui_frontend":
        hit = match_keyword(low, rule.keywords)
        if hit:
            return True, f"keyword:{hit}"
        if frontend and rule.visual_keywords:
            visual = match_keyword(low, rule.visual_keywords)
            if visual:
                return True, f"file+visual:{visual}"
        return False, ""

    if task == "react_component":
        if frontend:
            return True, "file_extension"
        return False, ""

    hit = match_keyword(low, rule.keywords)
    if hit:
        return True, f"keyword:{hit}"
    return False, ""


def detect_task_type_explain(
    text: str,
    files: tuple[str, ...],
    override: Override | None,
    config: RouterConfig,
) -> tuple[TaskType, list[RuleHit]]:
    hits: list[RuleHit] = []
    if override and override.task_type and not override.auto:
        hits.append(RuleHit("override", f"task_type={override.task_type}"))
        return override.task_type, hits

    clf = config.classifier
    precedence = clf.task_precedence or list(clf.task_rules.keys())
    for task in precedence:
        rule = clf.task_rules.get(task)
        if not rule:
            continue
        matched, detail = task_rule_matches(task, rule, text, files)
        if matched:
            hits.append(RuleHit(f"task:{task}", detail))
            return task, hits  # type: ignore[return-value]

    hits.append(RuleHit("task:unknown", "no rule matched"))
    return "unknown", hits


def failure_count(text: str, phrases: list[str]) -> int:
    low = text.lower()
    return sum(low.count(phrase.lower()) for phrase in phrases)


def detect_complexity_explain(
    text: str,
    token_count: int,
    files_count: int,
    config: RouterConfig,
) -> tuple[str, list[RuleHit]]:
    hits: list[RuleHit] = []
    c = config.classifier.complexity
    failures = failure_count(text, c.failure_recovery_phrases)
    if failures >= c.failure_recovery_min_count:
        hits.append(RuleHit("complexity:failure_recovery", f"phrases={failures}"))
        return "failure_recovery", hits

    kw = match_keyword(text, c.repo_wide_keywords)
    if kw:
        hits.append(RuleHit("complexity:repo_wide", f"keyword:{kw}"))
        return "repo_wide", hits

    if token_count > c.token_repo_wide_min or files_count >= c.files_repo_wide_min:
        hits.append(
            RuleHit(
                "complexity:repo_wide",
                f"tokens={token_count}>{c.token_repo_wide_min} or files={files_count}>={c.files_repo_wide_min}",
            )
        )
        return "repo_wide", hits

    if token_count > c.token_hard_min or files_count >= c.files_hard_min:
        hits.append(
            RuleHit(
                "complexity:hard",
                f"tokens={token_count}>{c.token_hard_min} or files={files_count}>={c.files_hard_min}",
            )
        )
        return "hard", hits

    mk = match_keyword(text, c.medium_keywords)
    if token_count > c.token_medium_min or mk:
        hits.append(RuleHit("complexity:medium", f"tokens={token_count} or keyword:{mk or '-'}"))
        return "medium", hits

    if token_count < c.token_tiny_max:
        hits.append(RuleHit("complexity:tiny", f"tokens={token_count}<{c.token_tiny_max}"))
        return "tiny", hits

    hits.append(RuleHit("complexity:small", "default"))
    return "small", hits


def detect_risk_explain(text: str, config: RouterConfig) -> tuple[str, list[RuleHit]]:
    hits: list[RuleHit] = []
    r = config.classifier.risk
    d = match_keyword(text, r.dangerous_keywords)
    if d:
        hits.append(RuleHit("risk:dangerous", f"keyword:{d}"))
        return "dangerous", hits
    h = match_keyword(text, r.high_keywords)
    if h:
        hits.append(RuleHit("risk:high", f"keyword:{h}"))
        return "high", hits
    m = match_keyword(text, r.medium_keywords)
    if m:
        hits.append(RuleHit("risk:medium", f"keyword:{m}"))
        return "medium", hits
    hits.append(RuleHit("risk:low", "default"))
    return "low", hits


def explain_classification(
    text: str,
    latest_user: str,
    files: tuple[str, ...],
    token_count: int,
    override: Override | None,
    config: RouterConfig,
) -> ClassificationExplain:
    task_hits: list[RuleHit] = []
    task_type, th = detect_task_type_explain(text, files, override, config)
    task_hits.extend(th)
    complexity, ch = detect_complexity_explain(text, token_count, len(files), config)
    risk, rh = detect_risk_explain(text, config)
    return ClassificationExplain(
        task_type=task_type,
        complexity=complexity,
        risk=risk,
        rules_fired=task_hits + ch + rh,
    )