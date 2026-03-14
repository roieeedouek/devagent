# GitHub App API Patterns

## Authentication

DevAgent uses a **GitHub App** (not a Personal Access Token) for all GitHub operations. The `gh` CLI is pre-authenticated using the app's installation token.

### Token Refresh
The GitHub App installation token expires every hour and is auto-refreshed by the OpenClaw github plugin. If you receive a 401 error:
1. Check that `GITHUB_APP_ID`, `GITHUB_APP_PRIVATE_KEY_PATH`, and `GITHUB_INSTALLATION_ID` are set in `.env`
2. Verify the private key file exists at the configured path
3. Confirm the app is still installed on the target repository

### Required App Permissions
```
Contents:        Read & Write   (clone, push, create branches)
Issues:          Read & Write   (read assignments, update labels)
Pull Requests:   Read & Write   (create, update, read reviews)
Actions:         Read           (view CI run status and logs)
Metadata:        Read           (required by GitHub for all apps)
```

## Common Patterns

### Check if branch exists
```bash
git ls-remote --heads origin agent/{issue_number}-{slug}
# Returns empty if branch doesn't exist
```

### Push branch for the first time
```bash
git push -u origin agent/{issue_number}-{slug}
```

### Get PR number for current branch
```bash
gh pr view --json number --jq '.number'
```

### Mark PR ready for review (convert from draft)
```bash
gh pr ready {pr_number}
```

### Request reviewers
```bash
gh pr edit {pr_number} --add-reviewer {username}
```

### Get CI run ID for branch
```bash
gh run list --branch {branch} --limit 1 --json databaseId --jq '.[0].databaseId'
```

### Check if all CI checks passed
```bash
gh run list --branch {branch} --limit 1 --json conclusion --jq '.[0].conclusion'
# Returns: "success" | "failure" | "cancelled" | null (still running)
```

### Download full CI logs (not just failures)
```bash
gh run view {run_id} --log
```

## Rate Limits
- GitHub App tokens: 5,000 requests/hour per installation
- The `gh` CLI handles rate limit headers automatically
- If approaching limits, the CI loop will back off automatically
