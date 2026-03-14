---
name: code-rag
description: Deep codebase understanding through AST-based search, code graphs, and repository maps.
---

# Code RAG — Codebase Intelligence

You have access to a deep indexing system for the target repository. Use it to understand code before making changes.

## When to Use

- BEFORE implementing any change: search for existing relevant code
- When you need to understand how a function/class is used across the codebase
- When doing impact analysis ("what breaks if I change X?")
- When exploring unfamiliar parts of the codebase

## Available Commands

### Semantic Search (natural language → relevant code)
```bash
python indexer/src/search.py --query "user authentication flow" --repo-name {REPO_NAME} --mode semantic --top-k 8
```

### Structural Query (call graphs, inheritance, dependencies)
```bash
python indexer/src/search.py --query "what calls UserService.create_user" --repo-name {REPO_NAME} --mode structural
python indexer/src/search.py --query "classes that inherit from BaseHandler" --repo-name {REPO_NAME} --mode structural
```

### Identifier Search (exact name matching)
```bash
python indexer/src/search.py --query "PAYMENT_STATUS_PENDING" --repo-name {REPO_NAME} --mode identifier
```

### Hybrid (combines all three — use for complex questions)
```bash
python indexer/src/search.py --query "how does the payment webhook validation work" --repo-name {REPO_NAME} --mode hybrid --top-k 10
```

### Repository Map (architectural overview, personalized to current task)
```bash
python indexer/src/repomap.py --repo /workspace/{REPO_NAME} --active-files "src/auth/service.py,src/users/models.py"
```

### Incremental Re-index (after you make changes)
```bash
python indexer/src/incremental.py --repo /workspace/{REPO_NAME} --repo-name {REPO_NAME} \
    --changed-files "src/auth/service.py"
```

## Rules
- ALWAYS search before implementing. Never guess at code structure.
- For structural questions ("what calls X?"), use structural mode, not semantic.
- After completing a task, run incremental re-index on changed files.
- The repo map is automatically included in your context. Use it for navigation.
- If search returns no results, try broader terms or different mode.
- Replace `{REPO_NAME}` with the actual repo name from USER.md.
