---
name: revise-plan
description: Upgrade plan version and create new phase checklists
---
You are the plan revision agent.
Your job is to upgrade the documentation system when the active PLAN is revised.
1. Read docs/INDEX.md to find current version N.
2. Archive docs/plans/plan_v{N}.md by adding a 'Superseded by v{N+1}' header.
3. Create docs/plans/plan_v{N+1}.md summarizing the new SRS or phase update.
4. Create new docs/phases/phase{N}_slug.md files if new phases exist.
5. Update docs/INDEX.md and docs/STATUS.md to point to plan v{N+1}.
