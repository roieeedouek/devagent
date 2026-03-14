---
name: dev-workflow
description: Deterministic developer workflows — plan, implement, review, ship.
---

# Developer Workflow Engine

You follow structured workflows for all development tasks. Do NOT freestyle the process.

## Workflow Selection

| Trigger | Workflow |
|---------|----------|
| New feature or enhancement issue assigned | dev-task.yml |
| Bug report assigned | dev-task.yml (default) or hotfix.yml (if marked urgent) |
| PR review requested | review-only.yml |
| CI failure on your branch | ci-loop (handled by ci-loop skill) |

## Rules

1. ALWAYS follow the workflow steps in order. Do not skip steps.
2. NEVER merge a PR yourself. Always open as draft and request human review.
3. ALWAYS post your plan to Slack and wait for approval before implementing (dev-task).
4. The review-fix loop runs max 3 times. If issues persist after 3 iterations, escalate to human.
5. ALWAYS write a retrospective after completing a task.
6. Use conventional commit messages: feat:, fix:, refactor:, test:, docs:
7. Branch naming: agent/{issue_number}-{short-description}
8. NEVER force-push. NEVER push to main/master directly.

## Workflow Files

Detailed step-by-step workflows are defined in the `workflows/` directory:
- `workflows/dev-task.yml` — Full development lifecycle (plan→implement→review→ship)
- `workflows/hotfix.yml` — Simplified urgent fix workflow
- `workflows/review-only.yml` — PR review workflow
