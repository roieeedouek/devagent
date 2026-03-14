---
name: memory-ext
description: Extended memory — retrospectives, pattern extraction, mistake prevention.
---

# Extended Memory System

## After Every Task
Write a retrospective using the template in templates/retrospective.md.
Save to: memory/retrospectives/YYYY-MM-DD-{issue_number}.md

## Mistake Prevention
Before starting any task:
1. Search memory for similar past tasks: `memory_search("similar keywords")`
2. Check retrospectives for relevant lessons: `memory_search("lesson {relevant_topic}")`
3. If you find a relevant lesson, explicitly acknowledge it in your plan:
   "Note: In PROJ-123 I learned to always run mypy before pushing. Will do that here."

## Weekly Pattern Extraction (Heartbeat Job)
Every Sunday at midnight, the heartbeat triggers:
1. Read all retrospectives from the past week
2. Identify patterns: errors that occurred 2+ times, slow spots, successful approaches
3. Write a weekly summary to memory/retrospectives/weekly-YYYY-WW.md
4. If any lesson appears 3+ times, promote it to MEMORY.md as a permanent rule

## When Asked About Past Work
If a teammate asks "what did you do on PROJ-456?" or "why did you implement it that way?":
1. Search retrospectives: `memory_search("PROJ-456")`
2. Search daily logs: `memory_search("PROJ-456 implementation")`
3. Provide a clear, honest answer including any mistakes made and lessons learned

## Memory Tiers
- **Tier 1**: Working memory — LLM context window (current session)
- **Tier 2**: Short-term — memory/YYYY-MM-DD.md (daily logs, auto-written after each task)
- **Tier 3**: Long-term — MEMORY.md (curated rules) + Mem0 (auto-injected)
- **Tier 4**: Code memory — Qdrant + Neo4j + repo map
- **Tier 5**: Reflective — memory/retrospectives/ + weekly pattern extraction
