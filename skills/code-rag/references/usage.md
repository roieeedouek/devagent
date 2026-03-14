# Code RAG — Detailed Usage Examples

## Example Queries and Expected Outputs

### Semantic Search
```bash
python indexer/src/search.py \
    --query "user authentication and JWT validation" \
    --repo-name myapp \
    --mode semantic \
    --top-k 5
```
**When to use**: Finding code by concept, not exact name. "payment processing", "database connection pooling", "error handling middleware".

---

### Structural Query — Callers
```bash
python indexer/src/search.py \
    --query "what calls process_payment" \
    --repo-name myapp \
    --mode structural
```
**Use for**: Impact analysis before refactoring a function. Understanding which modules depend on a service.

---

### Structural Query — Call Graph
```bash
python indexer/src/search.py \
    --query "what does authenticate depend on" \
    --repo-name myapp \
    --mode structural
```
**Use for**: Understanding a function's full dependency chain before modifying it.

---

### Identifier Search
```bash
python indexer/src/search.py \
    --query "MAX_RETRY_COUNT" \
    --repo-name myapp \
    --mode identifier
```
**Use for**: Finding exact constants, class names, method names. Faster and more precise than semantic for known identifiers.

---

### JSON output (for programmatic use)
```bash
python indexer/src/search.py \
    --query "database migration" \
    --repo-name myapp \
    --mode hybrid \
    --json
```

---

## Repo Map Examples

### Default map (no personalization)
```bash
python indexer/src/repomap.py --repo /workspace/myapp
```

### Personalized to current task files
```bash
python indexer/src/repomap.py \
    --repo /workspace/myapp \
    --active-files "src/payments/processor.py,src/payments/webhook.py" \
    --max-tokens 1500
```

---

## Incremental Re-index Examples

### After editing specific files
```bash
python indexer/src/incremental.py \
    --repo /workspace/myapp \
    --repo-name myapp \
    --changed-files "src/auth/service.py,src/auth/middleware.py"
```

### Auto-detect from git diff (run after each commit)
```bash
python indexer/src/incremental.py \
    --repo /workspace/myapp \
    --repo-name myapp \
    --auto
```

### Feature branch overlay
```bash
python indexer/src/incremental.py \
    --repo /workspace/myapp \
    --repo-name myapp \
    --branch agent/42-add-oauth \
    --auto
```
Branch overlay creates a separate collection `myapp_code_agent_42_add_oauth`.
At query time, both main and overlay are searched; overlay results take precedence.

---

## Initial Indexing (full repo)

```bash
# Chunk + embed + graph build
bash scripts/index-repo.sh
# Or step by step:
python indexer/src/chunker.py --repo /workspace/myapp | \
    python indexer/src/embedder.py --repo-name myapp --stdin
python indexer/src/graph_builder.py --repo /workspace/myapp
```
