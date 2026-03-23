# Project Tracking System — Initialization Prompt
> Drop this prompt into any Claude Code session in a new repository to initialize a complete project tracking system.
> The system tracks: (1) development status, (2) research & planning, (3) activity log, (4) architectural decisions, (5) known issues, (6) component dependencies.

---

## HOW TO USE THIS PROMPT

Copy everything from the `--- PROMPT START ---` marker below and paste it as your first message in a new Claude Code session in the target repository. Claude will scan the repo, then build the full tracking system.

---

## WHAT GETS BUILT

```
docs/
├── INDEX.md                  ← navigation map (always read first)
├── STATUS.md                 ← development status snapshot (phase, task, blockers)
├── RESEARCH.md               ← decisions, findings, open questions + Staging Area
├── CHANGELOG.md              ← append-only audit log
├── KNOWN_ISSUES.md           ← ongoing bugs, workarounds, caveats
├── DEPENDENCY_MAP.md         ← component → files → phases map
├── adrs/
│   ├── ADR_TIMELINE.md       ← permanent decision log (lightweight, always-read)
│   └── ADR-001-doc-standard.md ← first ADR (the documentation strategy itself)
├── plans/
│   └── plan_v1.md            ← versioned plan manifest (step index + decisions)
└── phases/
    └── phase{N}_{slug}.md    ← per-phase task checklists

.claude/
└── commands/
    ├── update-status.md      ← /update-status skill
    ├── update-research.md    ← /update-research skill
    └── revise-plan.md        ← /revise-plan skill
└── skills/
    └── new-adr/
        └── SKILL.md          ← /new-adr skill

CLAUDE.md                     ← auto-updated with tracking instructions + skill triggers
memory/MEMORY.md              ← persistent session memory (Claude auto-memory dir)
```

---

## THE TRACKING DIMENSIONS

| # | Dimension | File | Question it answers |
|---|---|---|---|
| 1 | **Development status** | `docs/STATUS.md` | Where are we? What's in progress? What's blocked? |
| 2 | **Research & planning** | `docs/RESEARCH.md` | What do we know? What was decided and why? What's still open? |
| 3 | **Activity log** | `docs/CHANGELOG.md` | What happened and when? Full audit trail. |
| 4 | **Architectural decisions** | `docs/adrs/ADR_TIMELINE.md` | What was decided architecturally, and what does it affect? |
| 5 | **Known issues** | `docs/KNOWN_ISSUES.md` | What's broken or has workarounds? |
| 6 | **Dependency map** | `docs/DEPENDENCY_MAP.md` | If I touch X, what breaks? |

---

--- PROMPT START ---

# Initialize Project Tracking System

You are setting up a structured project tracking system in this repository. Your job is to scan the existing repo, understand the project, then build all tracking files from scratch with accurate content derived from what you find.

Work in phases as defined below. Within each phase, write all files simultaneously (parallel tool calls). Do NOT write files before their phase — phases have dependencies.

## Phase 1 — Scan (sequential, must be first)

Read the following (adjust if files don't exist):
- `README.md` or `readme.md` (project overview)
- `PLAN.md` or `plan.md` if it exists (any existing plan)
- Top-level directory listing
- Any existing `docs/` files
- `package.json`, `pyproject.toml`, `Cargo.toml`, or equivalent (tech stack)

From your scan, determine:
- **Project name** and one-sentence description
- **Current state** (early planning / in progress / stable)
- **Major work phases** — if no phases exist, infer 2–4 logical phases
- **Completed steps** (files that exist, tests that pass, features that work)
- **In-progress steps** (partially done, TODOs in code)
- **Not started steps** (planned but not yet touched)
- **Blockers** (anything waiting on a decision or external dependency)
- **Key decisions already made** (tech stack, architecture, naming)
- **Open research questions** (things still being evaluated)
- **Known issues** (bugs, workarounds, caveats found in code or docs)
- **Key components and their dependencies** (what breaks if X changes)

## Phase 2 — Directories (sequential, after Phase 1)

Run these commands:
```
mkdir -p docs/phases docs/plans docs/adrs .claude/commands .claude/skills/new-adr
```

## Phase 3 — Core docs (all parallel, after Phase 2)

Write these 8 files simultaneously. Every file must use content derived from the actual scan — no placeholder text.

### File 1: docs/INDEX.md

```markdown
# Documentation Index
> Entry point for all project docs. Read this first. Always.
> Last updated: {TODAY} | Plan: v1

---

## Quick Status → `STATUS.md`
For "where are we / what's next" — read STATUS.md only.

## Quick Research → `RESEARCH.md`
For "what was decided / what do we know" — read RESEARCH.md only.

## File Map

| File | Purpose | Size limit | Read when |
|---|---|---|---|
| `INDEX.md` | This file. Navigation map. | 70 lines | Always first |
| `STATUS.md` | Development snapshot: phase, task, blockers | 50 lines | Dev status queries |
| `RESEARCH.md` | Research & planning: decisions, findings, open questions | 90 lines | Planning queries |
| `CHANGELOG.md` | One-line-per-change activity log, newest first | 200 lines then rotate | Audit / history |
| `KNOWN_ISSUES.md` | Ongoing bugs, workarounds, caveats | 60 lines | Debugging / blockers |
| `DEPENDENCY_MAP.md` | Component → files → phases dependency map | 40 lines | Before touching any component |
| `adrs/ADR_TIMELINE.md` | Permanent log of all architectural decisions | 50 lines | Session start (step 3) |
| `adrs/ADR-NNN-*.md` | Individual ADR detail files | — | When decision detail needed |
| `plans/plan_v1.md` | Manifest for plan v1: step index + decisions | ref only | Plan diffs |
[one row per phase file: `phases/phase{N}_{slug}.md` | Task checklist for Phase N | 80 lines | Phase N work]

## Plan Versions

| Version | File | Covers | Date |
|---|---|---|---|
| v1 | `plans/plan_v1.md` | [summary of phases] | {TODAY} |

## Resume Point (mirror of STATUS.md)
**[Fill with current resume point]**
Details → `STATUS.md`

## Slash Commands
| Command | Trigger | Purpose |
|---|---|---|
| `/update-status` | End of work session / context limit | Syncs STATUS, CHANGELOG, phase files, KNOWN_ISSUES, memory |
| `/update-research` | After research, decisions, or planning discussions | Syncs RESEARCH.md, DEPENDENCY_MAP |
| `/revise-plan` | After PLAN.md is updated with new phases | Archives old plan, creates new phase files, updates INDEX |
| `/new-adr` | After any significant architectural decision | Creates local ADR file with auto-incremented ID |

## Conventions
- Task status: `✅` done · `🔄` in progress · `⬜` not started · `⏳` waiting on user/external
- Changelog format: `[DATE] Ph{N} St{N} — description | files`
- Phase files are the source of truth for task status
- Run `/update-status` at end of every session to sync docs
```

### File 2: docs/STATUS.md

```markdown
# Development Status
Last updated: {TODAY} | Plan: v1 | Updated by: init

## Resume Point
\`\`\`
Phase: {N} — {Phase Name}
Status: {✅/🔄/⬜} description of current state
Next dev task: Step {N} — {description}
\`\`\`

## Waiting On (User Actions Required)
[List any blockers or pending user decisions. Use "None." if clean.]

## Phase Summary
| Ph | Name | Status | Steps | Done |
|---|---|---|---|---|
[one row per phase]

## Notes
[1–2 lines max. Known issues moved to KNOWN_ISSUES.md.]
```

### File 3: docs/RESEARCH.md

```markdown
# Research & Planning Status
Last updated: {TODAY} | Updated by: init

---

## Decisions Made
> These are settled. Do not reopen without a documented reason.

| Decision | Choice | Rationale | Date | Affects |
|---|---|---|---|---|
[extract every architectural/tech/design decision visible in the repo or README]
| Tech stack | [language/framework] | [reason if known] | {TODAY} | [what this decision affects] |

---

## Research Findings
> Things learned that inform future decisions.

- **[Topic]:** [Finding]. Source: [file or conversation].

---

## Open Questions
> Things not yet decided. Each must be answered before the step that depends on it.

| # | Question | Blocking | Priority |
|---|---|---|---|
| 1 | [Question] | Step N | HIGH/MED/LOW |

---

## Evaluated Options (Rejected Paths)
> Why we did NOT choose these — so we don't re-evaluate them.

- **[Option]:** Rejected because [reason].

---

## Next Planning Task
[What's the next thing that needs a decision before development can proceed?]

---

## Staging Area (Unvetted Ideas)
> New research ideas land here FIRST. Before promoting to "Decisions Made":
> 1. Does this change an existing decision? → add "Superseded by" to old row
> 2. Check DEPENDENCY_MAP.md — what does this break?
> 3. Which phase/step does this impact?
> Only then move to Decisions Made with today's date and Affects filled in.

[empty]
```

### File 4: docs/CHANGELOG.md

```markdown
# Changelog
> Append-only. One line per atomic change. Newest entries at top.
> Format: `[DATE] Ph{N} St{N} — description | files`
> When file exceeds 200 lines: move entries older than 3 months to CHANGELOG_archive.md

---

## {TODAY}
[{TODAY}] misc — Initialized project tracking system | docs/, .claude/commands/, .claude/skills/, CLAUDE.md
```

### File 5: docs/KNOWN_ISSUES.md

```markdown
# Known Issues
> Ongoing problems, workarounds, and caveats. Maintained by /update-status.
> Remove entries when resolved (add resolution note to CHANGELOG).

## Active Issues

[Extract any issues found during scan, formatted as:
**[DATE] {Issue title}**
- Description of the problem
- Workaround (if any)
- Blocking: {what it blocks, or "nothing"}

If no issues found, write: "None identified at init."]

## Resolved Issues
None yet.

Last updated: {TODAY}
```

### File 6: docs/DEPENDENCY_MAP.md

```markdown
# Dependency Map
> Auto-maintained by /update-research. Check before touching any component.
> If X changes, rows with X in "Depends On" tell you what breaks.

| Component | Depends On | Files | Phases |
|---|---|---|---|
[seed from scan — real entries only, no placeholders. Min 3 rows.]

Last updated: {TODAY}
```

IMPORTANT: Every row must be real — derived from the actual project structure found in the scan. Do not include placeholder rows.

### File 7: docs/adrs/ADR_TIMELINE.md

```markdown
# ADR Timeline
> Permanent local log. Full ADR content lives in Notion second brain.
> Fetch specific ADRs from Notion only when detail is needed.

| ID | Date | Title | Affects | Notion |
|---|---|---|---|---|
| ADR-001 | {TODAY} | Adopt universal documentation standard | All docs, all projects | pending sync |

Last updated: {TODAY}
```

### File 8: docs/plans/plan_v1.md

```markdown
# Plan v1 — Manifest
Created: {TODAY} | Source: PLAN.md or inferred | Status: Active

## Coverage
[list all phases and their step ranges]

## Step Index
| Step | Phase | Description | Status |
|---|---|---|---|
[extract or infer every step. Mark ✅/🔄/⬜/⏳ based on scan]

## Key Decisions (v1)
[architectural/technical decisions already made]

## Initial State Notes
[what was found in the repo before this tracking system was initialized]
```

## Phase 4 — Phase files (all parallel, after Phase 3)

Write one file per phase: `docs/phases/phase{N}_{slug}.md`

```markdown
# Phase {N} — {Name}
Plan: v1 | Steps: {X}–{Y} | Status: {✅ Done / 🔄 In progress / ⬜ Not started}

## Tasks
- [x] **Step X** — description *(completed)*
- [ ] **Step Y** — description *(to do)*

## Key Files
[files that exist or will be created in this phase]

## Notes
[phase-specific constraints, rules, or context]
```

Mark steps `[x]` if the corresponding files/features exist in the repo. Keep each file ≤ 80 lines.

## Phase 5 — Skills (all parallel, after Phase 2)

Write these 4 skill files simultaneously.

### File 1: .claude/commands/update-status.md

```markdown
Use the Agent tool with subagent_type="general-purpose" to run the status update agent with the following prompt:

---

You are the project status update agent for {PROJECT_NAME} at {ABSOLUTE_REPO_PATH}.

Your job is to sync the documentation system based on what happened in this conversation. Work precisely and quickly. Do not add prose or explanations — only update files.

## Step 1 — Read current docs (required reads)
- docs/INDEX.md
- docs/STATUS.md
- docs/CHANGELOG.md (first 30 lines only)
- docs/phases/phase1_{slug}.md
[repeat for each phase file]

## Step 2 — Identify changes from this conversation
Look for:
- Files written or created (Write/Edit tool calls)
- Tasks completed or started
- Decisions made (architecture, tooling, naming)
- New phases or plans introduced
- Blockers found or resolved
- User actions completed

## Step 3 — Update docs/STATUS.md
- Update "Resume Point" to the next incomplete step
- Update "Phase Summary" table (tick off completed steps)
- Update "Waiting On" list (remove resolved items, add new ones)
- Update "Last updated" date to today
- Keep file ≤ 50 lines

## Step 4 — Append to docs/CHANGELOG.md
- Add new entries at the TOP, under a new `## YYYY-MM-DD` date header (or today's header if it exists)
- One line per atomic change: `[DATE] Ph{N} St{N} — description | files`
- If no step number applies, use `[DATE] misc — description | files`
- Do NOT rewrite existing entries
- If CHANGELOG.md exceeds 200 lines: move entries older than 3 months to CHANGELOG_archive.md (append), then delete them from CHANGELOG.md

## Step 5 — Update phase task files in docs/phases/
- Change `- [ ]` to `- [x]` for any completed steps
- Update the Status line at the top of the file
- Keep each file ≤ 80 lines

## Step 6 — Update docs/INDEX.md only if:
- A new plan version was introduced
- A new phase file was created
- The "Resume Point" mirror needs updating
- Do NOT rewrite INDEX.md for minor changes

## Step 7 — Update docs/plans/plan_v1.md step table
- Update Status column for any completed steps

## Step 7.5 — Update docs/KNOWN_ISSUES.md
- Add any new issues or bugs surfaced in this session
- Remove any issues that were resolved
- Note resolutions in CHANGELOG instead (one line: `[DATE] fix — resolved: [issue] | docs/KNOWN_ISSUES.md`)
- Update "Last updated" date

## Step 7.6 — Check for local ADR files
- List files in docs/adrs/ (exclude ADR_TIMELINE.md)
- If any ADR-NNN-*.md files exist: output this message:
  "Local ADR files found: [list]. Run /sync-adrs to push to Notion second brain.
   (Second brain not yet configured — add SECOND_BRAIN_NOTION_TOKEN to .env first)"
- If none: skip

## Step 8 — Update memory file
Find the Claude Code memory directory for this project:
- List files in ~/.claude/projects/ to find the directory matching this repo path
- Update MEMORY.md in that directory:
  - Update "Status" section to match new resume point
  - Keep file ≤ 50 lines

## Rules
- Today's date: use currentDate from context if available, else check via Bash `date +%Y-%m-%d`
- Never delete CHANGELOG entries (only rotate to archive)
- Never exceed file size limits — trim trailing notes if needed
- Never add prose to CHANGELOG — one line per change, no commentary
- If nothing changed in the conversation, write "No changes detected" and exit
- Use Edit tool for small changes, Write tool only if rewriting a whole file
```

### File 2: .claude/commands/update-research.md

```markdown
Use the Agent tool with subagent_type="general-purpose" to run the research update agent with the following prompt:

---

You are the research & planning update agent for {PROJECT_NAME} at {ABSOLUTE_REPO_PATH}.

Your job is to update docs/RESEARCH.md based on what was discussed, decided, or discovered in this conversation. Work precisely. Do not add prose — only update the file.

## Step 1 — Read current state
- docs/RESEARCH.md
- docs/INDEX.md (to understand plan version)

## Step 2 — Identify research changes from this conversation
Look for:
- New architectural or technical decisions made
- Options evaluated and accepted or rejected
- Research findings (external constraints, benchmarks, API behaviors, patterns)
- Open questions resolved (answer found)
- New open questions raised
- Planning discussions that produced a direction

## Step 3 — Update docs/RESEARCH.md
For each change type:

**New decision made:**
- Add row to "Decisions Made" table with decision, choice, rationale, today's date, and Affects

**New research finding:**
- Add bullet to "Research Findings" section

**Open question resolved:**
- Remove row from "Open Questions" table
- Add entry to "Decisions Made" if it resulted in a decision

**New open question:**
- Add row to "Open Questions" table with blocking step and priority

**Rejected option:**
- Add bullet to "Evaluated Options (Rejected Paths)"

**New unvetted idea:**
- Add to "Staging Area" section (not Decisions Made) until vetted

**Update "Next Planning Task"** to reflect the current most important unresolved question.

**Update "Last updated"** date at the top.

## Step 3.5 — Update docs/DEPENDENCY_MAP.md
- For each new or changed decision: add/update its row (component → depends on → files → phases)
- For superseded decisions: remove or update their row
- Keep file ≤ 40 lines
- Update "Last updated" date

## Step 4 — Append to docs/CHANGELOG.md
Add one line:
`[DATE] research — [brief description of what changed in RESEARCH.md] | docs/RESEARCH.md`

## Rules
- Today's date: use currentDate from context if available, else check via Bash `date +%Y-%m-%d`
- Never delete existing decisions — only add "Superseded by" notes if a decision changed
- Keep RESEARCH.md ≤ 90 lines — trim old findings to summaries if needed
- If nothing changed in the conversation, write "No research changes detected" and exit
```

### File 3: .claude/commands/revise-plan.md

```markdown
Use the Agent tool with subagent_type="general-purpose" to run the plan revision agent with the following prompt:

---

You are the plan revision agent for {PROJECT_NAME} at {ABSOLUTE_REPO_PATH}.

Your job is to upgrade the documentation system when PLAN.md has been revised with new phases or significant changes. Work precisely. Do not add prose — only update files.

## Step 1 — Read current state
- docs/INDEX.md (to find current plan version number)
- docs/STATUS.md
- PLAN.md (the updated living document)
- docs/plans/ (list existing plan_vN.md files to determine next version number)

Determine:
- Current plan version N (from INDEX.md "Plan Versions" table)
- New plan version = N + 1
- What phases exist in current PLAN.md
- What phase files already exist in docs/phases/

## Step 2 — Archive the previous plan version
Update `docs/plans/plan_v{N}.md`:
- Add a line: `Superseded by: plan_v{N+1} on {today}`
- Do NOT overwrite or delete it

Create `docs/plans/plan_v{N+1}.md`:
\`\`\`
# Plan v{N+1} — Manifest
Archived: {today} | Source: PLAN.md | Status: Active

## Coverage
[all phases from new PLAN.md]

## Step Index
| Step | Phase | Description | Status |
|---|---|---|---|
[every step from PLAN.md, mark existing completed steps ✅, new steps ⬜]

## Key Decisions (v{N+1})
[new architectural decisions from the new PLAN.md]

## Changes from v{N}
[bullet list: new phases added, steps added/removed, schema changes]
\`\`\`

## Step 3 — Create phase files for new phases only
For each phase in PLAN.md that does NOT already have a docs/phases/phase{N}_*.md file:

\`\`\`
# Phase {N} — {Name}
Plan: v{version} | Steps: {X}–{Y} | Status: ⬜ Not started

## Tasks
[steps from PLAN.md as - [ ] checkboxes]

## Key Files
[files created/modified in this phase]

## Notes
[phase-specific notes from PLAN.md]
\`\`\`

Keep each file ≤ 80 lines.

## Step 4 — Update docs/INDEX.md
- Add new row to "Plan Versions" table
- Add new row(s) to "File Map" for new phase files
- Update "Resume Point" to first incomplete step
- Keep file ≤ 70 lines

## Step 5 — Update docs/STATUS.md
- Update plan version reference
- Add new phases to Phase Summary table with ⬜ Not started
- Keep file ≤ 50 lines

## Step 6 — Append to docs/CHANGELOG.md
\`\`\`
[DATE] plan — Revised plan v{N}→v{N+1}: [brief summary] | PLAN.md, docs/plans/plan_v{N+1}.md
[DATE] docs — Created phase files for new phases | docs/phases/...
\`\`\`

## Step 7 — Update CLAUDE.md
If the /update-status command lists specific phase files, add any new phase files to that list.

## Step 8 — Update memory
Find the Claude Code memory directory for this project:
- List files in ~/.claude/projects/ to find the directory matching this repo path
- Update MEMORY.md — update "Status" section to mention new plan version

## Rules
- Never overwrite existing plan manifests — only append "Superseded by" line
- Never modify phase files that already exist
- Never delete CHANGELOG entries
- If PLAN.md has no new phases, skip Step 3
- Today's date: use currentDate from context if available, else check via Bash `date +%Y-%m-%d`
```

### File 4: .claude/skills/new-adr/SKILL.md

```markdown
Read docs/adrs/ADR_TIMELINE.md to find the highest existing ADR number. New ID = that number + 1.

Ask the user: "What decision are you recording? (one sentence)"
Ask the user: "What does this affect? (files, phases, or 'all')"

Create docs/adrs/ADR-{NNN}-{slug}.md with this template:

---
# ADR-{NNN}: {Title}
Date: {TODAY} | Status: ACCEPTED | Project: {project-name from CLAUDE.md}

## Context
{user describes the problem that forced this decision}

## Decision
{what was chosen}

## Alternatives Rejected
- {option}: rejected because {reason}

## Consequences
+ {benefit}
- {tradeoff}

## Affects
- files: {list}
- phases: {list}
- supersedes: {ADR-NNN if applicable, else none}
---

After creating the file, append a row to docs/adrs/ADR_TIMELINE.md:
| ADR-{NNN} | {TODAY} | {Title} | {Affects summary} | pending sync |

Confirm the file was created and tell the user: "ADR-{NNN} created. Run /update-status at end of session to sync to Notion."
```

## Phase 6 — Project config (sequential, after Phase 3 + Phase 5)

### Update or create CLAUDE.md

Add the following section to CLAUDE.md (append if it exists, create if not). Replace any existing tracking instructions with this:

```markdown
## Documentation & Tracking System

This project uses a structured tracking system. Always consult it.

**Before starting any work session:**
1. Read `docs/INDEX.md` (navigation map)
2. Read `docs/STATUS.md` (current phase, resume point, blockers)
3. Read `docs/adrs/ADR_TIMELINE.md` (what was decided + what it affects)
4. Read `docs/DEPENDENCY_MAP.md` if touching any non-trivial component
5. For planning/decisions context: read `docs/RESEARCH.md`

**Before ending any significant work session:**
- Run `/update-status` to sync development docs
- Run `/update-research` if any decisions or findings came up this session

**When context approaches token limit:**
- Run `/update-status` BEFORE the conversation compacts
- Run `/update-research` if decisions were made

**For a status report:** Read `docs/STATUS.md` only.
**For planning context:** Read `docs/RESEARCH.md` only.
**For audit trail:** Read `docs/CHANGELOG.md`.

## Slash Command Reference

| Command | When to run | Purpose |
|---|---|---|
| `/update-status` | End of any dev session / context limit approaching | Syncs STATUS, CHANGELOG, phase files, KNOWN_ISSUES, memory |
| `/update-research` | After decisions made, options evaluated, or research discussed | Syncs RESEARCH.md, DEPENDENCY_MAP |
| `/revise-plan` | After PLAN.md updated with new phases or significant restructuring | Archives old plan, creates new phase files, updates INDEX |
| `/new-adr` | After any significant architectural decision | Creates local ADR file with auto-incremented ID |

## Tracking Conventions
- Task symbols: `✅` done · `🔄` in progress · `⬜` not started · `⏳` waiting on user
- Changelog: one line per atomic change, `[DATE] Ph{N} St{N} — description | files`
- Phase files are the source of truth for task status
```

### Initialize memory file

Find the Claude Code memory directory for this project:
- List `~/.claude/projects/` to find the directory whose name matches the repo's absolute path (slashes become hyphens, leading slash becomes a hyphen)
- If the directory exists, create or update `MEMORY.md` inside it

```markdown
# Project Memory — {PROJECT_NAME}
Last updated: {TODAY}

## What This Project Does
{one paragraph description from README or inferred from scan}

## Status
- Plan: v1
- Current phase: Phase {N} — {Name}
- Resume point: Step {N} — {description}
- Next action: {what to do next}

## Key Facts
[3–7 important facts about this project's conventions, constraints, or architecture]

## Tracking System
- docs/STATUS.md — dev status (read for "where are we")
- docs/RESEARCH.md — decisions + findings (read for "what was decided")
- docs/adrs/ADR_TIMELINE.md — architectural decision log (read at session start)
- docs/DEPENDENCY_MAP.md — component dependencies (check before touching components)
- docs/KNOWN_ISSUES.md — bugs and workarounds
- docs/CHANGELOG.md — activity audit trail
- /update-status — run at end of every session
- /update-research — run when decisions or findings discussed
- /new-adr — run after significant architectural decisions
```

## Phase 7 — Verify (sequential, final)

After writing all files, confirm each file exists and output this summary:

```
## Tracking System Initialized

### Files created:
- docs/INDEX.md
- docs/STATUS.md
- docs/RESEARCH.md
- docs/CHANGELOG.md
- docs/KNOWN_ISSUES.md
- docs/DEPENDENCY_MAP.md
- docs/adrs/ADR_TIMELINE.md
- docs/adrs/ADR-001-doc-standard.md
- docs/plans/plan_v1.md
- docs/phases/phase{N}_{slug}.md (one per phase)
- .claude/commands/update-status.md
- .claude/commands/update-research.md
- .claude/commands/revise-plan.md
- .claude/skills/new-adr/SKILL.md
- CLAUDE.md (updated)
- memory/MEMORY.md (if directory found)

### Project summary (inferred from scan):
[2–3 sentences on what the project does and its current state]

### Phases identified:
[list phases with current status]

### Resume point:
[what to do next]

### To use the system:
- "give me a status update" → Claude reads STATUS.md
- "what was decided about X?" → Claude reads RESEARCH.md + ADR_TIMELINE.md
- "what changed recently?" → Claude reads CHANGELOG.md
- "what breaks if I change X?" → Claude reads DEPENDENCY_MAP.md
- "what's broken?" → Claude reads KNOWN_ISSUES.md
- /update-status → sync after any dev work
- /update-research → sync after any decisions/research
- /new-adr → record an architectural decision
- /revise-plan → sync after PLAN.md is revised
```

--- PROMPT END ---

---

## CUSTOMIZING AFTER INITIALIZATION

After the system is built, you may want to:

1. **Edit `.claude/commands/update-status.md`** — add project-specific instructions (e.g., always read a particular config file, check a specific test output)

2. **Edit `docs/RESEARCH.md`** — add known decisions or research that Claude couldn't infer from the repo alone

3. **Edit `docs/DEPENDENCY_MAP.md`** — add any missing component dependencies

4. **Edit `CLAUDE.md`** — add project-specific rules, conventions, tool preferences

5. **Verify phase files** — check that step checkboxes in `docs/phases/` accurately reflect what's done vs. not

---

## ONGOING USE — QUICK REFERENCE

| You say | Claude does |
|---|---|
| "project status" | Reads INDEX → STATUS → answers |
| "continue from last session" | Reads STATUS → resumes at resume point |
| "what did we decide about X?" | Reads RESEARCH.md + ADR_TIMELINE.md → answers |
| "what changed last week?" | Reads CHANGELOG.md → answers |
| "what's left in phase 2?" | Reads phases/phase2_*.md → answers |
| "what breaks if I change X?" | Reads DEPENDENCY_MAP.md → answers |
| "what's the known issue with Y?" | Reads KNOWN_ISSUES.md → answers |
| /update-status | Agent syncs STATUS + CHANGELOG + phases + KNOWN_ISSUES + memory |
| /update-research | Agent syncs RESEARCH.md + DEPENDENCY_MAP + appends CHANGELOG |
| /new-adr | Creates ADR file with auto-incremented ID, appends to ADR_TIMELINE |
| /revise-plan | Agent handles full plan version upgrade |

---

## SYSTEM DESIGN NOTES

### Why 6 dimensions instead of one?

Each dimension has a different access pattern and update frequency:
- **STATUS.md** — read every session start, written after every session (volatile)
- **RESEARCH.md** — read when planning, written when decisions are made (semi-stable)
- **CHANGELOG.md** — read for audit, append-only (permanent record)
- **ADR_TIMELINE.md** — read at session start, written when decisions are made (stable)
- **KNOWN_ISSUES.md** — read when debugging, written when issues found or resolved (sparse)
- **DEPENDENCY_MAP.md** — read before touching components, written after decisions (sparse)

Mixing them creates documents too long to be efficient. A 50-line STATUS.md is always fast to read.

### Why local ADR files?

ADR files are created locally first, then synced to the Notion second brain via `/sync-adrs`. This pattern:
- Works offline
- Doesn't require second brain to be configured before you can record decisions
- Gives a clear sync queue (any local ADR-NNN-*.md file = not yet synced)

### Why versioned plan manifests?

`PLAN.md` is a living document that changes. `docs/plans/plan_vN.md` is a frozen snapshot. You can always answer "what changed between v1 and v2?" without diffing git history.

### Why Haiku for update agents?

The update agents do mechanical file reads and writes — no reasoning required. Haiku is significantly faster and cheaper. Sonnet handles actual development work in the main session.
