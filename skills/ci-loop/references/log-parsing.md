# CI Log Parsing Patterns

## Downloading Logs

```bash
# Get latest run for current branch
RUN_ID=$(gh run list --branch $(git branch --show-current) --limit 1 --json databaseId --jq '.[0].databaseId')

# Download failed step logs only
gh run view $RUN_ID --log-failed > /tmp/ci-log.txt

# View the log
cat /tmp/ci-log.txt
```

## Parser Patterns by Framework

### pytest (Python)
```
FAILED tests/test_auth.py::TestAuthService::test_token_refresh - AssertionError: expected True, got False
```
Regex: `FAILED (\S+)::(\S+) - (.+)`
- Group 1: file path
- Group 2: test name
- Group 3: error message

Short form:
```
FAILED tests/test_auth.py::test_token_refresh
```

Stack trace follows the FAILED line — read down to find the assertion.

### Jest (JavaScript/TypeScript)
```
FAIL src/__tests__/auth.test.ts (5.123 s)
  ● AuthService › refresh token › should return new token

    expect(received).toEqual(expected)

    Expected: {"token": "new-token"}
    Received: {"token": "old-token"}

      42 |     expect(result).toEqual({ token: 'new-token' });
         |                    ^
      43 |   });
```
Extract: file, test path (`AuthService › refresh token › should return new token`), assertion.

### TypeScript Compiler (tsc)
```
src/auth/service.ts(42,5): error TS2345: Argument of type 'string' is not assignable to parameter of type 'number'.
```
Regex: `(\S+\.tsx?)\((\d+),(\d+)\): error (TS\d+): (.+)`
- Group 1: file
- Group 2: line
- Group 3: column
- Group 4: error code
- Group 5: message

### ESLint
```
/src/auth/service.ts
  42:5  error  'foo' is defined but never used  no-unused-vars
```

### Go (go test)
```
--- FAIL: TestTokenRefresh (0.00s)
    service_test.go:42: expected "new-token", got "old-token"
```

### Rust (cargo test)
```
test auth::test_token_refresh ... FAILED

failures:

---- auth::test_token_refresh stdout ----
thread 'auth::test_token_refresh' panicked at 'assertion failed: `(left == right)`
  left: `"new-token"`,
 right: `"old-token"`', src/auth/service.rs:42:5
```

## Common Failure Categories

| Error Pattern | Likely Cause | Fix Strategy |
|--------------|-------------|-------------|
| `AssertionError` / `toBe` mismatch | Logic error or changed return value | Check implementation vs test expectation |
| `ModuleNotFoundError` / `Cannot find module` | Missing import or wrong path | Fix import path |
| `TypeError` / `TS2345` | Type mismatch | Fix type annotation or conversion |
| `AttributeError` / `undefined is not a function` | Missing method or wrong object | Check object type |
| `TimeoutError` | Async operation too slow or deadlock | Check async logic, add timeout |
| `ConnectionRefusedError` | Missing service in CI | Check docker-compose or CI service config |
| `Permission denied` | File system issue in CI | Check paths and permissions |

## Reading the Fix Scope

After identifying the failure, read these files with code-rag BEFORE making any fix:
1. The failing test file (to understand expected behavior)
2. The file containing the implementation (to understand current behavior)
3. Any imports/dependencies mentioned in the stack trace

Only then make the narrowest fix that makes the test pass.
