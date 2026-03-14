---
name: ci-loop
description: Monitor CI/CD and automatically fix failures on agent branches.
---

# CI Self-Healing Loop

## Trigger
This skill is triggered by the heartbeat (every 5 minutes during active development).
Check for completed CI runs on branches matching `agent/*`.

## Process

1. **Check**: `gh run list --branch {branch} --limit 1 --json status,conclusion,databaseId`
2. **If failed**: Download logs: `gh run view {run_id} --log-failed > /tmp/ci-log.txt`
3. **Parse**: Extract from logs:
   - Test name that failed
   - File and line number
   - Error message / stack trace
   - Expected vs actual (for assertion errors)
4. **Fix**: Make a NARROWLY SCOPED fix. Only change what's needed to fix the specific failing test.
   - DO NOT refactor surrounding code
   - DO NOT change other tests
   - DO NOT make "while I'm here" improvements
5. **Commit**: `git commit -m "fix: resolve CI failure in {test_name}"`
6. **Push**: CI re-triggers automatically
7. **Track**: Increment attempt counter. After 5 failed attempts, post to Slack:
   "⚠️ CI has failed 5 times on branch {branch}. I need human help. Errors: {summary}"

## Log Parsing Patterns

### Python (pytest)
```
FAILED tests/test_auth.py::test_token_refresh - AssertionError: ...
```
Extract: file=tests/test_auth.py, test=test_token_refresh, error=AssertionError

### JavaScript (jest)
```
FAIL src/__tests__/auth.test.ts
  ● AuthService › should refresh token
    expect(received).toBe(expected)
```
Extract: file=src/__tests__/auth.test.ts, test="should refresh token", error=toBe mismatch

### TypeScript (tsc)
```
src/auth/service.ts(42,5): error TS2345: Argument of type 'string' is not assignable...
```
Extract: file=src/auth/service.ts, line=42, error=TS2345

## Rules
- ONLY fix the specific failing test/error. Never make broad changes.
- If the error is in a test itself (not the implementation), fix the test only if the implementation is correct.
- If the fix requires understanding broader context, use code-rag search first.
- After 5 attempts, STOP and escalate. Do not keep trying.
- Track attempt count in memory: write to `memory/{today}.md` after each attempt.
