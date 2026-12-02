# Project instructions

- Treat the original assessment Markdown as read-only. Keep changes scoped to the three-player, two-round research prototype.
- Use React, strict TypeScript, Vite, Tailwind CSS, FastAPI, Python 3.12, PostgreSQL, and Docker Compose. Keep a single backend worker with explicit room-level coordination.
- Keep timing, membership, validation, agent actions, and election decisions server-owned. Commit accepted research records before publishing them.
- Keep participant types, raw credentials, provider metadata, and other players' ballots out of participant-facing responses. Use the same labels and visuals for everyone.
- Exercise the three participant conditions and verify PostgreSQL and the same-origin WebSocket flow when Docker is available. Report only tests actually run.
- Leave edits local and unstaged. Use read-only Git commands. Staging, commits, pushes, branch and remote changes, PRs, and deployment require explicit user authorization.
- Preserve `ai_prompts.md` entries. Record actual prompts, tools and exposed model identifiers, implementation decisions, validation, and limitations. Flag unavailable identifiers for manual confirmation.
