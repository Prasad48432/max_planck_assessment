# AI-assisted engineering record

This document summarizes the development prompts, engineering decisions, and observed outcomes. The [historical archive](ai_logs/original_prompts.md) contains selected prompts, model metadata, and detailed validation notes.

## Tools and workflow

The developer supplied the assessment, set implementation constraints, reviewed the application, and ran manual scenarios. **OpenAI Codex** implemented and tested the project in stages. Local turn metadata confirms `gpt-6.2-sol` with high reasoning effort for the implementation and recorded follow-ups, including the final motion pass. **OpenAI ChatGPT** supported early requirements analysis, tool selection, and preparation of the initial Codex prompt. The developer reported the GPT-6.2 family for ChatGPT. Exact historical ChatGPT model IDs and reasoning effort remain unavailable.

Codex used Git and PowerShell for inspection, Docker Compose for isolated runs, pytest and PostgreSQL queries for backend checks, npm and TypeScript for frontend builds, and Playwright with Edge and Chrome for browser verification. Elapsed assessment effort was not independently verified.

## Engineering decisions and refinements

- **Architecture.** The initial prompt called for three participants, two discussion and voting rounds, neutral labels, and three YAML-configurable human and agent mixes. The React and strict TypeScript client renders server events using Vite for builds and Tailwind for styling. One FastAPI worker owns enrollment, timing, validation, agent turns, and election decisions. Per-room locks serialize changes, and Nginx keeps HTTP and WebSocket traffic same-origin.
- **Session management and voting.** PostgreSQL stores the configuration, participants, messages, ballots, and outcome. The server commits accepted actions before publishing updates. A hashed participant credential supports reconnecting to the same seat. **Start new experiment** revokes the caller's completed-session credential and preserves the prior run and peer access. Public events expose neutral labels and aggregate ballot progress. Each participant can submit one immutable ballot per round. Round 1 is preliminary. Round 2 determines the winner by plurality, with a random draw among tied leaders and an explicit all-abstention outcome.
- **Simulated participants.** Repeated dialogue prompted the move to distinct room-assigned perspectives, staggered speaking windows, and a lexical check for near-duplicate replies. Agents use public history to choose authored responses and weight recognized preferences and topical contributions when voting. A PostgreSQL trial exposed a parser issue where a withdrawal hid a new proposal in the same message. The revised parser separates endorsements and attributed reasons from the writer's contributions, with regression cases for both arrival orders.
- **Frontend and motion.** The five screens use shared controls, a self-hosted Geist font, and responsive layouts. Browser recordings showed that immediate React unmounting cut off exit motion and exposed a stale countdown sample on phase changes. The implementation retains an inert outgoing panel briefly and samples the server-anchored clock before paint. Chat arrivals, vote options, and final tallies use short transitions. Keyboard selection and restored chat appear immediately, and reduced motion removes translation, staggering, and bar growth.

## Observed validation

| Check | Recorded result |
| --- | --- |
| Automated backend tests | Python 3.12 and pytest progressed from 26 passing tests to 42. The final suite covered phase validation, reconnect and room isolation, private and immutable ballots, abstentions, ties, and agent behavior. One Starlette TestClient deprecation warning remained. |
| Build and Compose | TypeScript, the Linux production build, and Compose validation passed. A Linux Docker build bypassed an earlier Windows Application Control block on native Rollup. Retrying after a Docker Desktop restart recovered an interrupted build. Dependency updates cleared the advisories reported in the initial audit. |
| Real-time and browser flows | All three conditions completed both rounds through Nginx with PostgreSQL. Browser runs exercised waiting, live and restored chat, keyboard voting, reconnect, shared results, and reduced-motion behavior at desktop and emulated mobile sizes. |
| Final engineering review | At revision `133ae6b`, a read-only comparison found zero tally or winner mismatches across 30 historical completed sessions. The disputed 2-1 result contained two human ballots for A despite both humans supporting C in chat. In a separate browser replay, both humans submitted C, the refreshed client recovered its confirmed ballot, and PostgreSQL and both clients agreed on C winning. The review also identified a timing discrepancy between the tracked YAML and README. |
| Submission verification | The restored 60-second discussion and 30-second voting defaults completed both rounds through Nginx and PostgreSQL. The other two conditions passed with shortened timings. A PostgreSQL recount matched all three final tallies. The frontend typecheck and production build also passed. |

## Trade-offs and limits

The offline provider makes local runs independent of external model services and gives researchers a stable set of rules to inspect. Authored phrasing, timing, and narrow English preference parsing can reveal behavioral differences. The protocol conceals assigned roles, and behavioral blinding remains unmeasured. One worker keeps coordination simple. A restart interrupts live sessions, while completed records persist. Mobile checks used browser emulation, and physical-device performance was not measured.
