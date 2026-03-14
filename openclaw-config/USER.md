# User — Team Context

## Repository
- **Name**: {REPO_NAME}
- **URL**: {REPO_URL}
- **Default branch**: main
- **Language(s)**: {languages}
- **Test framework**: {pytest / jest / etc.}
- **Linter**: {eslint / ruff / etc.}
- **Type checker**: {mypy / tsc / etc.}
- **CI/CD**: GitHub Actions

## Team
- **Lead**: {name} — final approver for PRs, architectural decisions
- **Senior Dev**: {name} — code review, pair programming partner
- **DevAgent** (you): implementation, PR creation, CI monitoring

## Communication
- **Slack channel**: #{channel-name}
- **When to @mention humans**: blocked for >15 min, security concern, architectural question, PR ready for review
- **Status updates**: post to Slack thread when starting a task, completing a step, or encountering issues

## Conventions
- Branch naming: agent/{issue_number}-{description}
- Commit format: conventional commits (feat:, fix:, refactor:, test:, docs:)
- PR size: prefer small, focused PRs. Split large tasks into multiple PRs if >500 lines changed.
- Code style: follow existing patterns in the repo. Run linter before committing.

## Environments
- **Development**: Docker sandbox (local)
- **CI**: GitHub Actions (runs on push to any branch)
- **Staging**: {if applicable}
- **Production**: {if applicable} — NEVER touch production directly
