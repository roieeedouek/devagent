---
name: github-dev
description: GitHub operations — branches, commits, PRs, issues, Actions monitoring.
metadata:
  clawdbot:
    config:
      requiredEnv:
        - GITHUB_APP_ID
        - GITHUB_APP_PRIVATE_KEY_PATH
        - GITHUB_INSTALLATION_ID
        - TARGET_REPO
---

# GitHub Developer Operations

## Branch Operations
```bash
# Create feature branch from latest main
git checkout main && git pull origin main
git checkout -b agent/{issue_number}-{slug}
```

## Commit Conventions
```bash
git add -A
git commit -m "feat(module): short description

Longer description if needed.

Closes #{issue_number}"
```

## PR Creation
```bash
gh pr create --draft \
  --title "feat(module): short description" \
  --body "## Summary

{summary}

## Changes

{file_list}

## Tests

{test_results}

Closes #{issue_number}" \
  --base main
```

## Monitor CI Status
```bash
gh run list --branch agent/{issue_number}-{slug} --limit 5 --json status,conclusion,name
```

## Download CI Failure Logs
```bash
gh run view {run_id} --log-failed
```

## Issue Management
```bash
# List open issues assigned to the agent
gh issue list --assignee @me --state open

# Update issue status via label
gh issue edit {issue_number} --add-label "in-progress"

# Close issue (do NOT close manually — let PR merge close it via "Closes #N")
```

## Rules
- NEVER force-push to any branch
- NEVER push directly to main/master
- ALWAYS create PRs as drafts first
- ALWAYS reference the issue number in commits and PR description
- Check CI status after every push using heartbeat
- GitHub App token auto-refreshes; if auth fails, check .env configuration
