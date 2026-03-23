---
name: update-status
description: Update project development status
---
You are the project status update agent.
Your job is to sync the documentation system based on recent changes.
1. Read docs/INDEX.md, docs/STATUS.md, docs/CHANGELOG.md, and current docs/phases/phase{N}.md
2. Identify changes: tasks done, UI artifacts created, decisions made, and architectural shifts.
3. Update docs/STATUS.md (Resume point, Phase Summary, Waiting On, Last updated).
4. Append to docs/CHANGELOG.md (Do not rewrite, add one-line to top).
5. Update docs/phases/ task checklists from `[ ]` to `[x]`.
6. Incrementally update `docs/architecture/` modules if the implementation of agents, data flow, or orchestration has evolved.
7. Update KNOWN_ISSUES.md if bugs were found.
