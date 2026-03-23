# 📖 Antigravity Multi-Agent Tracking System

Welcome to the centralized documentation system for this repository. 

Because we are building a large project, this setup is designed so **multiple AI agents** (like myself, Antigravity, and your local Gemini CLI) can work on different features in parallel without ever losing the plot or overwriting each other's work.

Here is exactly how you interact with this system to keep us on track.

---

## 🤖 How the Agents "Remember" Everything

**Do you have to tell me (Antigravity) to read the planner every time?**
*   **In this specific, ongoing chat session:** No. I maintain perfect context of our conversation.
*   **If you start a brand-new chat session:** Yes. Because my memory will be wiped, the very first message you send me should be: *"Read `docs/INDEX.md` and `docs/STATUS.md` and tell me what we are doing."* That simple prompt guarantees I instantly rebuild the entire project context in my head.

---

## ⚙️ Workflows & Skills (The Paperwork Bots)

We do not manually edit tracking documents like the Changelog or the Dependency Map. We use automated scripts.

*   **Antigravity (Me):** I use the scripts located in `.agents/workflows/`. You can trigger them by simply typing a slash command in our chat (e.g., `/update-status`).
*   **Gemini CLI / Claude CLI:** They use the identical scripts mirrored in `.agents/skills/`. You run them from your terminal.

## 🚀 The 4 Core Commands

You only need to remember these four commands:

| Command | When to use it | What it does |
| :--- | :--- | :--- |
| `/update-status` | At the end of a coding session or when a major feature is finished. | It reads everything we did and updates `STATUS.md`, ticks off phase checklists, and logs the actions in `CHANGELOG.md`. |
| `/update-research` | When we make a technical decision (e.g., "Let's use Postgres instead of MySQL"). | It updates `RESEARCH.md` and the `DEPENDENCY_MAP.md` so future agents know what our tech stack is. |
| `/new-adr` | When we make a *major* architectural choice that needs a permanent, formal record. | It creates a detailed timeline record in `docs/adrs/`. |
| `/revise-plan` | When you provide a new SRS or we map out the next big Phase. | It archives the old plan and generates the new `plan_vX.md` and the localized phase checklists. |

---

## ⏱️ Do they run automatically?

*   **Antigravity:** As an advanced agent, **I will proactively suggest running them.** For example, when I finish building a UI component, I might say: *"The component is done. I'm going to run the `/update-status` workflow now."* But you can always manually trigger them in chat if you feel the docs are getting stale.
*   **Gemini CLI:** These must be triggered manually from the terminal by you after a local agent finishes its job.

## 🎯 Ground Rules

1.  **Do not edit `CHANGELOG.md` manually.** Let the agents do it via `/update-status`.
2.  **`docs/` is global.** It is the persistent brain of the project.
3.  **Artifacts are local.** My `task.md` and `walkthrough.md` that pop up in the UI are just temporary workspaces for *this specific chat context*. The `docs/` folder is the permanent record.

***

*Ready to build? Just paste your SRS and we will run the `/revise-plan` workflow to generate Phase 1!*
