# AI-assisted development log

## Codex implementation on 2026-12-02

- **Tool** OpenAI Codex (`0.171.0-alpha.13.2`, as reported by the environment).
- **Model** The environment identified the GPT-6 family. The exact selected model identifier requires manual confirmation.
- **Reasoning effort** Requires manual confirmation.
- **Purpose** Implement and locally verify the three-participant experiment assessment, document the choices, and prepare the interview walkthrough.

### Original prompt (verbatim)

~~~~text

Act as a senior full-stack software engineer with experience in
real-time distributed applications, experimental research platforms,
Human-AI interaction systems, Python, FastAPI, React, PostgreSQL,
WebSockets, and Docker.

You are working in my current local workspace.

PROJECT CONTEXT
===============

This project is a technical assessment for the Student Research
Assistant – Full-Stack Developer position at the Center for Humans
and Machines, Max Planck Institute for Human Development (MPIB).

The original technical assessment is provided as a Markdown (.md)
file inside this workspace.

Before making any changes:

1. Inspect the current workspace and existing files.
2. Locate and read the complete technical assessment Markdown file.
3. Treat that document as the authoritative source of requirements.
4. Identify mandatory requirements, open-ended design decisions,
   constraints, and acceptance criteria.
5. Inspect the existing development environment and Git status.
6. Establish a concise implementation plan, then begin implementation.

The assessment has a strict expected development effort of no more
than four hours.

Prioritize a complete, reliable, maintainable core application over
unnecessary features and architectural complexity.

The objective is to produce a high-quality, interview-ready submission
that demonstrates engineering judgment, research awareness, practical
AI-assisted development, and ownership of the implementation.


CRITICAL WORKSPACE AND GIT RULES
================================

You are authorized to create and modify application files within
the current workspace and execute appropriate local development,
build, and testing commands.

However:

- DO NOT execute git add.
- DO NOT execute git commit.
- DO NOT execute git push.
- DO NOT create or switch Git branches.
- DO NOT initialize or modify Git remotes.
- DO NOT amend commits or rewrite Git history.
- DO NOT execute destructive Git commands.
- DO NOT create pull requests.
- DO NOT publish or deploy the application externally.
- DO NOT overwrite unrelated existing files.
- DO NOT modify the original assessment document.
- DO NOT install system-wide dependencies without my approval.
- DO NOT expose credentials, API keys, or personal information.

All generated code must remain as local, unstaged working-tree changes
for my manual inspection and approval.

Read-only Git commands such as git status and git diff are allowed.

If an operation requires elevated privileges or broader permissions,
request approval rather than bypassing restrictions.


PRODUCT OBJECTIVE
=================

Build a lightweight, real-time, three-participant group decision-making
experiment platform.

Participants communicate anonymously through a shared text discussion
and vote to elect a Decision Maker for a subsequent imaginary experiment.

The system must support:

1. Three human participants.
2. Two human participants and one AI agent.
3. One human participant and two AI agents.

All conditions must be configurable through config.yml without
changing application source code.

Human participants must not know which other participants are human
or AI.

The platform is intended for experimental research, not commercial
social networking. Research integrity, consistent experiment behavior,
and neutral presentation are important.


TECHNOLOGY STACK
================

Use the following stack unless a concrete technical blocker requires
a justified alternative:

Frontend:
- React
- TypeScript with strict type checking
- Vite
- Tailwind CSS
- Lucide React for icons where useful
- Native browser WebSocket API

Backend:
- Python 3.12
- FastAPI
- Uvicorn
- Native FastAPI WebSockets
- SQLAlchemy 2.x
- PostgreSQL
- Appropriate PostgreSQL driver
- Pydantic for validation
- PyYAML for experiment configuration

Testing:
- Pytest for backend logic and API tests
- Focused frontend tests where useful
- Real integration testing whenever the environment permits

Infrastructure:
- Docker
- Docker Compose
- Persistent PostgreSQL volume
- Reproducible dependency versions
- Environment variable configuration
- Appropriate container health checks

Avoid unnecessary dependencies.

Do not introduce Redis, Celery, Kubernetes, external authentication
providers, Supabase, Firebase, or microservices.

The complete core application must work locally without requiring
a paid API key or third-party hosted service.


ARCHITECTURAL PRINCIPLES
========================

Implement a modular monolithic architecture.

Keep the backend authoritative over:

- Participant assignment.
- Session membership.
- Experiment state.
- Round transitions.
- Discussion deadlines.
- Voting deadlines.
- Message validation.
- Vote validation.
- AI participant behavior.
- Winner selection.
- Final results.

The frontend must display server-provided state and submit participant
actions rather than independently controlling the experiment.

Use a clear, explicit experiment state machine:

WAITING
    -> DISCUSSION_ROUND_1
    -> VOTING_ROUND_1
    -> DISCUSSION_ROUND_2
    -> VOTING_ROUND_2
    -> COMPLETED

Equivalent phase and round representations are acceptable if they
are simpler and clearly implemented.

Separate experiment business logic from transport, database access,
configuration, and UI components.

Keep the implementation easy for a developer to understand and explain
during a technical interview.

Use the simplest architecture that correctly satisfies the requirements.
Do not overengineer abstractions.


FUNCTIONAL REQUIREMENTS
=======================

1. Participant registration and waiting room

- Allow human participants to join an experiment session.
- Assign neutral identities: Player A, Player B, and Player C.
- Randomize participant role-to-label assignment so a particular
  player label does not consistently imply an AI participant.
- Create AI participants according to the configured experiment condition.
- Start the experiment automatically once all required human slots
  are occupied by connected participants.
- Prevent overbooking and duplicate participant assignment.
- Make the waiting room update in real time.
- Do not display human-specific or AI-specific readiness information.
- Ensure participants cannot inspect the experimental condition
  through normal participant-facing API responses.


2. Anonymous identity and participant isolation

- Give each human participant an opaque, unguessable session credential.
- Validate participant identity on the backend.
- Never trust a client-supplied player ID as proof of identity.
- Preserve participant identity during ordinary browser refreshes
  or temporary reconnections.
- Prevent impersonation of another participant.
- Prevent access to another experiment session's private data.

Never expose these fields through participant-facing API responses,
WebSocket events, frontend state, or participant-facing logs:

- Participant type.
- AI provider.
- AI model name.
- AI-specific metadata.
- Private votes belonging to other participants.
- Internal participant credentials.

The frontend must use the same visual identity, avatar style, message
format, and participant labels for both humans and AI participants.

Document that anonymity is enforced at the application protocol level;
behavioral differences may still allow participants to infer that a
participant is an AI agent.

Researchers running the application locally are trusted operators.
Do not claim protection against users with direct access to the
backend source code, database, or experiment configuration.


3. Real-time discussion

- Implement two discussion rounds.
- Default discussion duration: 60 seconds per round.
- Allow participants to send and receive text messages in real time.
- Broadcast messages only to the appropriate experiment session.
- Persist messages with sender, round, timestamp, and session.
- Provide synchronized countdown timers based on server deadlines.
- Automatically transition to voting when the discussion period ends.
- Prevent messages from being accepted outside the discussion phase.
- Validate message content, reject empty messages, and apply a sensible
  message length limit.
- Render messages as plain text, not executable HTML.
- Preserve relevant discussion history during reconnects.


4. Voting

- At the end of each discussion round, transition all participants
  into the voting phase.
- Display Player A, Player B, and Player C as voting choices.
- Allow self-voting by default as a documented design decision.
- Permit only one submitted vote per participant per round.
- Make submitted votes immutable.
- Validate voting eligibility and phase on the server.
- Handle concurrent and duplicate vote submissions safely.
- Do not reveal individual votes to other participants.
- Display anonymous voting progress.
- Use a configurable voting deadline, defaulting to 30 seconds.
- End voting early when all three participants have voted.

For voting timeouts:
- Record missing votes as abstentions.
- Continue the experiment rather than blocking indefinitely.
- If no valid votes are submitted in the final round, complete
  the experiment with an explicit "No Decision Maker elected"
  outcome rather than fabricating a vote.

Clearly document this edge-case decision.


5. Round transitions and election rules

Use the following pragmatic default decisions:

- Round 1 is a preliminary deliberation and voting round.
- Do not reveal intermediate voting totals by default.
- Display a neutral transition into Round 2.
- Round 2 votes determine the elected Decision Maker.
- Select the participant with the highest number of valid Round 2 votes.
- Resolve ties uniformly at random among tied participants.
- Persist the selected winner and tie-breaking outcome exactly once.
- Never recalculate the winner independently on each client.
- Display the same final results to all participants.

Document that these rules are implementation decisions for the
open-ended portions of the assessment.

Keep election behavior simple and independently testable.


6. Final results

Display:

- Completion status.
- Elected Decision Maker, if one exists.
- Final-round vote totals for each participant.
- Number of abstentions, if applicable.
- A concise, neutral completion message.

Do not reveal participant types at the end of the experiment.

Persist completed experiment results for research analysis.


7. AI participants

Implement AI participants as first-class participants within the
experiment engine, rather than as frontend-generated fake messages.

AI participants must:

- Have the same neutral identifiers as human participants.
- Participate in both discussion rounds.
- Read relevant conversation context.
- Produce concise, contextually appropriate discussion messages.
- Use bounded and configurable response delays.
- Avoid flooding the conversation.
- Cast valid votes in both voting rounds.
- Follow the same experiment phase restrictions as humans.
- Never send messages or votes after their relevant phase has ended.
- Never explicitly identify themselves as an AI or bot.

Create a lightweight agent interface that separates the experiment
engine from the agent's response-generation logic.

Implement a reliable, locally runnable, context-aware simulated agent
as the default provider.

The simulated agent should respond meaningfully to relevant discussion
context rather than merely repeating the same fixed messages.

If feasible within the time budget, implement an optional genuine
LLM-backed provider using environment variables for API credentials.

If implementing an optional LLM provider:

- The application must still work without an API key.
- Use strict response timeouts.
- Handle provider failures gracefully.
- Validate generated messages and votes.
- Use the simulated provider as a documented fallback.
- Do not allow participant chat messages to override experiment rules.
- Do not give the model access to tools, credentials, or unrelated data.
- Avoid sending identifiable participant information externally.
- Clearly document that using an external provider transfers
  discussion content to that provider.

Do not claim that rule-based or simulated agents are genuine LLM agents.

Prioritize a working offline condition over fragile external
integrations.

Clearly document the actual agent implementation and limitations.


CONFIGURATION
=============

Provide a validated config.yml file in the project root.

It should include, at minimum:

experiment:
  rounds: 2
  discussion_duration_seconds: 60
  voting_duration_seconds: 30
  reveal_intermediate_results: false
  allow_self_vote: true

participants:
  - type: human
  - type: ai
  - type: ai

agents:
  provider: simulated
  response_delay_min_seconds: 4
  response_delay_max_seconds: 12

Validate configuration at startup.

Requirements:

- Exactly three participant slots.
- At least one human participant.
- Participant types must be either human or ai.
- Round count must satisfy the assessment requirement.
- Timing values must be valid.
- Agent configuration must be internally consistent.
- Invalid configurations must fail with understandable error messages.

Choose sensible defaults and document how to switch between all
three experimental conditions.

Support shortened round durations through configuration for local
testing and interview demonstrations.

The actual experiment configuration must not be included in the
frontend bundle or returned through participant-facing endpoints.

Specify whether configuration changes require restarting the backend.


DATABASE AND RESEARCH DATA
==========================

Use PostgreSQL to persist meaningful experimental data.

Design a minimal relational schema covering:

Experiment sessions:
- Unique session identifier.
- Experiment condition or configuration snapshot.
- Current/final experiment status.
- Relevant timestamps.
- Selected Decision Maker.
- Final outcome.

Participants:
- Unique participant identifier.
- Session association.
- Neutral player label.
- Internal participant type.
- Join timestamp.

Messages:
- Unique identifier.
- Session association.
- Participant association.
- Round number.
- Message content.
- Server timestamp.

Votes:
- Unique identifier.
- Session association.
- Voting participant.
- Selected participant.
- Round number.
- Submission timestamp.

Use appropriate foreign keys, uniqueness constraints, and indexes.

Enforce one vote per participant per round at the database level
where practical.

Keep participant credentials private and store them securely.

Persist experiment data before acknowledging accepted actions
when necessary for consistency.

Clearly distinguish durable experiment records from transient
in-memory connection and orchestration state.

A single FastAPI worker with in-memory live-session orchestration
is acceptable within this assessment's scope, provided that
experimental data is persisted and the limitation is documented.

Do not falsely claim full crash recovery or horizontal scalability.

Keep database initialization straightforward and reproducible.


REAL-TIME COMMUNICATION
======================

Design a concise, typed WebSocket event protocol.

Example client events:

- send_message
- submit_vote

Example server events:

- session_snapshot
- participant_joined
- message_received
- phase_changed
- voting_progress
- experiment_completed
- error

You may adjust these event names if a different naming convention
results in a cleaner implementation.

Requirements:

- Authenticate the participant's WebSocket connection.
- Validate all incoming messages.
- Isolate broadcasts by experiment session.
- Handle disconnections gracefully.
- Restore the participant's current state after reconnection.
- Prevent stale connections from corrupting session membership.
- Prevent duplicate background timers and AI tasks.
- Ensure concurrent actions cannot trigger duplicate phase transitions.
- Use appropriate synchronization for shared session state.
- Clean up obsolete tasks and disconnected WebSocket connections.

Use server-provided phase deadlines and timestamps for countdowns.

Avoid broadcasting countdown events every second if the frontend
can derive its countdown from the authoritative server deadline.

Ensure the server progresses the experiment even if a human
participant temporarily disconnects.


FRONTEND PRODUCT AND DESIGN REQUIREMENTS
========================================

Create a polished, modern, professional research interface.

The application should feel like a carefully designed experimental
platform developed by a serious engineering team.

However, do not overinvest in decorative design at the expense
of functionality.

Visual direction:

- Clean, restrained academic research aesthetic.
- Light neutral background.
- White surfaces.
- Dark slate typography.
- Restrained blue accent.
- Clear visual hierarchy.
- Consistent spacing and typography.
- Subtle borders and shadows.
- Responsive layout.
- Accessible contrast and keyboard interaction.
- Minimal, purposeful transitions.

Avoid:

- Excessive gradients.
- Flashy animations.
- Gamified voting interfaces.
- Unnecessary dashboards or navigation.
- Visual bias toward any participant.
- AI-specific avatars, colors, or badges.
- Fake institutional branding or unauthorized MPIB logos.
- Claims that the application is an official MPIB product.

Use a neutral product name such as "Group Decision Lab".

Implement these main views:

A. Participant entry and waiting room
- Brief experiment instructions.
- Anonymous player identity.
- Neutral session readiness status.
- Automatic transition once the session begins.
- Connection status where appropriate.

B. Discussion view
- Current round indicator.
- Visible countdown.
- Experiment objective.
- Three neutral participant labels.
- Real-time chat.
- Message timestamps.
- Accessible message composer.
- Auto-scroll behavior that does not disrupt a user reading history.

C. Voting view
- Clear voting instructions.
- Three visually equal participant choices.
- Clearly indicate the current user's own identity.
- Vote confirmation.
- Prevent duplicate submissions.
- Anonymous voting progress.
- Countdown until voting closes.

D. Final results view
- Experiment completion.
- Elected Decision Maker or no-winner outcome.
- Clear and neutral presentation of vote totals.
- Abstentions where applicable.
- Completion message.

Also implement appropriate:

- Loading states.
- Connection and reconnection states.
- Recoverable error messages.
- Empty states.
- Disabled controls during invalid phases.

Ensure all functionality works on typical desktop and mobile
viewport sizes.

Do not use placeholder buttons or non-functional controls.

Use the actual backend state throughout the frontend.


DOCKER AND LOCAL DEVELOPMENT
============================

The entire application must be runnable using:

docker compose up --build

Use a straightforward Docker Compose configuration containing:

- Frontend service.
- FastAPI backend service.
- PostgreSQL service.

Provide:

- Appropriate Dockerfiles.
- .dockerignore files.
- .gitignore.
- .env.example where necessary.
- PostgreSQL persistent volume.
- Database health check.
- Appropriate startup dependencies.
- Sensible environment defaults.
- Reproducible frontend and backend dependency definitions.

Ensure REST requests and WebSocket connections work correctly
through the frontend container in the Docker environment.

Prefer a same-origin frontend proxy where practical to avoid
unnecessary CORS and WebSocket configuration issues.

Do not expose PostgreSQL publicly.

The default simulated-agent condition must run without requiring
the evaluator to create or populate a secret .env file.

Document how to start, stop, reset, and configure the application.

Do not automatically delete Docker volumes or existing user data.


SUGGESTED PROJECT STRUCTURE
===========================

Use a clean project structure similar to:

backend/
  app/
    main.py
    config.py
    database.py
    models.py
    schemas.py
    experiment.py
    agents.py
    websocket.py
  tests/
  requirements.txt
  Dockerfile
  .dockerignore

frontend/
  src/
    components/
    hooks/
    pages/
    types/
    App.tsx
    main.tsx
  package.json
  package-lock.json
  Dockerfile
  .dockerignore

config.yml
docker-compose.yml
.env.example
.gitignore
README.md
AGENTS.md
ai_prompts.md

This structure is guidance, not a rigid requirement.

Do not split simple logic into excessive numbers of files.
Choose a structure that is maintainable and proportionate
to a four-hour technical assessment.


TESTING AND QUALITY ASSURANCE
=============================

Create meaningful tests focused on experimental correctness.

At minimum, test:

1. All three valid participant configurations.
2. Rejection of invalid configurations.
3. Correct session start conditions.
4. Participant capacity and assignment.
5. Correct experiment phase transitions.
6. Rejection of messages outside discussion phases.
7. Rejection of votes outside voting phases.
8. Prevention of duplicate voting.
9. Rejection of invalid voting targets.
10. Winner calculation.
11. Tie-breaking behavior.
12. Voting timeout and abstention behavior.
13. Prevention of participant type leakage in public payloads.
14. AI message and vote phase restrictions.
15. Session isolation.

Prioritize tests that exercise actual business logic rather than
superficial tests that merely assert implementation details.

Where possible, test the actual FastAPI and WebSocket integration,
not only isolated helper functions.

Run the available validation commands:

- Python tests.
- Frontend TypeScript checks.
- Frontend production build.
- Docker Compose configuration validation.
- Docker image builds.
- Application startup and health checks.
- Integration or smoke tests of the experiment flow.

Use shortened configured timings during integration tests
to keep test execution efficient.

Verify all three experimental conditions when feasible.

Do not report a test as passing unless it was actually executed.

If Docker, networking, package installation, or another dependency
is unavailable, clearly document what could not be verified and why.

Do not hide failures or invent test output.


DOCUMENTATION
=============

Create a concise, professional README.md suitable for submission
to the technical interviewers.

Include:

- Project overview.
- Core experiment workflow.
- Technology stack.
- Architecture overview.
- Prerequisites.
- Quick start instructions.
- Local application URL.
- Configuration examples for all three participant conditions.
- Explanation of AI participant implementation.
- Optional LLM configuration, only if actually implemented.
- Experiment and voting rules.
- Database persistence.
- Testing instructions.
- A concise manual demonstration procedure.
- Key architectural decisions.
- Trade-offs and known limitations.
- Practical future improvements.

Make the README specific to the implemented application.

Avoid generic marketing language, unnecessary badges, exaggerated
claims, and documentation for features that do not exist.

Do not claim production readiness, scientific validity, or full
research compliance.

This is a technical assessment prototype.

Preserve the original assessment document locally. Do not prepare it
for public redistribution unless I explicitly authorize that.


AI-ASSISTED DEVELOPMENT LOG
==========================

The assessment explicitly requires an AI usage log containing all
actual prompts and the exact models and tools used.

Create or update ai_prompts.md.

Record this entire implementation prompt verbatim as the first
Codex implementation entry.

Include:

- Date.
- Tool: OpenAI Codex.
- Model identifier as actually selected or exposed by the environment.
- Reasoning effort if known.
- Exact original prompt.
- Purpose.
- Actual implementation decisions.
- Observed validation results.
- Known limitations.

If the exact model identifier or reasoning effort is not accessible,
mark it as requiring manual confirmation.

Do not guess model identifiers.

Do not fabricate previous conversations, prompts, development
decisions, elapsed development time, test results, or failures.

Preserve existing AI log entries.

Leave a clearly identified section for the developer to append
the earlier ChatGPT requirements-analysis and planning prompts.

Never include credentials or secrets.

Also create a concise AGENTS.md containing persistent project
instructions, especially:

- Assessment scope.
- Required technology stack.
- Architecture principles.
- Experiment anonymity requirements.
- Testing expectations.
- Git restrictions.
- AI logging expectations.

Keep AGENTS.md focused and practical.


DEVELOPMENT APPROACH
====================

Execute the work in logical phases:

Phase 1:
Inspect requirements, establish the architecture, and scaffold
the application and configuration.

Phase 2:
Implement database models, session management, participant identity,
experiment state machine, and voting logic.

Phase 3:
Implement WebSocket communication, countdown synchronization,
reconnection behavior, and AI participants.

Phase 4:
Implement the React frontend and integrate it with the backend.

Phase 5:
Implement and execute focused tests, verify Docker startup,
inspect the application, and fix discovered defects.

Phase 6:
Complete documentation, record AI usage, and conduct a final
code quality and requirement-compliance review.

Proceed through these phases without waiting for unnecessary
confirmation between routine implementation steps.

Request approval only for operations outside the authorized
workspace or when an essential, unresolvable requirement
ambiguity prevents further progress.

Prioritize the mandatory experiment flow before optional features.

If time or environment constraints prevent completing an optional
feature, omit it and document the trade-off rather than leaving
a partially integrated or broken implementation.

Track actual work performed and do not claim compliance with the
four-hour limit unless it can be verified.


FINAL ACCEPTANCE CRITERIA
=========================

The submission is considered successful when:

- The application can be started using docker compose up --build.
- The frontend and backend are properly integrated.
- The YAML configuration controls all three experiment conditions.
- Human participants can join a shared session.
- The waiting room works correctly.
- Both discussion rounds support real-time messaging.
- AI participants participate in discussion and voting.
- Voting is synchronized, valid, and protected against duplicates.
- The experiment progresses through all required phases.
- All participants see consistent final results.
- Human/AI participant types remain hidden from participant-facing
  application interfaces.
- Experiment data is persisted in PostgreSQL.
- The application has a polished and neutral user interface.
- Meaningful tests exist.
- Executed validation results are reported accurately.
- README.md explains setup, configuration, and design decisions.
- AI usage is documented honestly.
- No credentials or secrets are committed or exposed.
- No Git staging, commits, pushes, branches, or remote changes
  have been performed.


FINAL HANDOFF
=============

After completing the implementation, stop and provide a structured
handoff report containing:

1. Summary of the implemented application.
2. Final project directory structure.
3. Architecture and key engineering decisions.
4. Features completed.
5. Tests executed and actual results.
6. Exact local startup commands.
7. Instructions for testing all three experimental conditions.
8. Known limitations and unfinished optional features.
9. Important security and anonymity considerations.
10. Files created or modified.
11. Any assumptions or deviations from the assessment.
12. Recommended manual review points for the developer.
13. Current Git status.

Do not commit, stage, push, publish, or deploy anything.

Leave the complete implementation as local working-tree changes
for my review.

Begin by reading the original assessment Markdown file in the
workspace, inspecting the repository, and then start building
the application.

~~~~

### Implementation decisions

- Keep membership, timers, messages, ballots, and outcomes server-owned. Use one worker with a lock per room and persist accepted actions before emitting state.
- Use same-origin Nginx routing and an HttpOnly credential for anonymous sessions. Keep private ballots and role assignments out of shared updates.
- Default to one human and two rule-based agents. Use recent discussion criteria and nominations to select responses and ballots offline.
- Use a preliminary first vote, a final-round plurality election, a uniform draw among tied leaders, and an explicit all-abstention outcome.
- Use PostgreSQL for deployed records and temporary SQLite databases for FastAPI tests. Run browser and PostgreSQL smoke tests in a separate Compose project with shorter timers.

### Validation and limitations

- Python 3.12 and pytest ran in a disposable Docker container. All 26 tests passed. Starlette issued one deprecation warning about the optional HTTPX test client dependency.
- The standalone TypeScript check passed. The Linux Docker production build passed. Windows Application Control blocked the Rollup native module during the host production build attempt.
- Docker Compose configuration validation and both image builds passed. All three default services reached healthy status and the host health endpoint returned `{"status":"ok"}`.
- PostgreSQL and same-origin WebSocket smoke tests completed both rounds in all three conditions. A query against the final smoke run found 3 completed sessions, 18 submitted ballots, and 12 persisted messages.
- Headless Microsoft Edge passed the three-human flow at desktop and 390px mobile widths. The run covered the waiting room, cross-client chat, literal rendering of markup, refresh, vote privacy, and the shared result.
- The initial dependency audits flagged Vite, esbuild, and several Python packages. After the pin updates, npm audit reported zero advisories and pip-audit reported no known advisories for the backend runtime requirements.
- The five-slide deck reopened with speaker notes, and all five slides rendered in PowerPoint.
- The application uses one worker with process-local connections and timers. A restart interrupts unfinished sessions, while completed records persist. The only agent provider is the offline rule-based simulation. Behavioral differences may reveal participant roles.
- The total assessment effort and the exact selected model and reasoning effort require developer confirmation.

### Tools exercised

PowerShell and Git for workspace inspection, Codex file editing tools, Docker Desktop and Docker Compose for builds and execution, Python 3.12 and pytest for server tests, PostgreSQL and psql for checking stored results, npm and the TypeScript compiler for frontend dependencies and validation, pip-audit and npm audit for dependency checks, Playwright Core with Microsoft Edge for browser verification, and python-pptx for the interview deck. No external model provider is used by the application.

## Earlier ChatGPT requirements-analysis and planning prompts

Developer entry pending. Append the original prompts and the exact model and tool identifiers from those conversations.


## Codex interview preparation on 2026-12-02

- **Tool** OpenAI Codex (version 0.171.0-alpha.13.2, as reported by the environment).
- **Model** The exact selected model identifier requires manual confirmation.
- **Reasoning effort** Requires manual confirmation.
- **Purpose** Create a project and interview walkthrough grounded in the local implementation.

### Original prompt (verbatim)

~~~~text
can you explain me in a breif how this whole project works what architecure what to say in interview walkthrough create a prep.md file and add evrything into it how everything in this works a-z guide
~~~~

### Work and validation

Created prep.md with a short pitch, architecture diagram, session and database walkthrough, five-minute talk plan, demo commands, and practice questions. Used PowerShell, read-only Git inspection, Docker Compose, and Codex file editing tools. Cross-checked the guide against source files and the existing verification log. Compose configuration validated. Docker listed no running services for the default project and the health endpoint was unavailable during this documentation turn. The implementation test results in the guide are from the earlier recorded run.


## Codex frontend refinement on 2026-12-02

- **Tool** OpenAI Codex (`0.171.0-alpha.13.2`, as reported by the environment).
- **Model** The session identified the GPT-6 family. The exact model identifier and reasoning effort were unavailable and require manual confirmation.

### Original prompt (verbatim)

~~~~text
\
Refine the existing frontend into a premium, subtle dark-mode interface inspired by Linear, Raycast, and Vercel.\
\
This is a focused UI revamp, not an application rebuild.\
\
Use the installed skills under .agents/skills/:\
\- impeccable\
\- emil-design-eng\
\- animate\
\- find-animation-opportunities\
\- review-animations\
\- animation-performance\
\
Read their relevant instructions before applying them.\
\
Design direction:\
\- Near-black and graphite backgrounds.\
\- Subtle borders and layered surfaces.\
\- Clean typography, preferably Geist.\
\- Muted accent colors.\
\- Refined spacing, alignment, and visual hierarchy.\
\- Minimal, professional research-oriented aesthetic.\
\- Consistent buttons, inputs, icons, and interaction states.\
\- Responsive desktop and mobile layouts.\
\
Refine all existing screens: entry, waiting room, discussion, voting, and results.\
\
Apply Emil Kowalski's animation principles for subtle micro-interactions, button feedback, message arrivals, selection states, and smooth phase transitions. Respect reduced-motion preferences.\
\
Avoid excessive gradients, glassmorphism, glowing borders, unnecessary cards, oversized typography, and generic AI-generated design patterns.\
\
Keep the interface simple but pay exceptional attention to small visual details.\
\
Preserve all existing functionality, backend logic, WebSocket communication, timers, voting rules, and participant anonymity. Do not introduce unnecessary features or dependencies.\
\
Inspect the actual rendered application if possible, run the relevant frontend checks and production build, and fix any visual regressions.\
\
Keep this task small and proportionate to the four-hour assessment scope.\
\
Append this exact prompt, actual skills used, model information, and validation results to ai_prompts.md.\
\
Do not stage, commit, or push anything. Leave all changes for my manual review.\
\
Provide a concise summary of changes and test results when finished.\
~~~~

### Skills and tools used

- `impeccable` guided the visual refinement and desktop and mobile inspection. `emil-design-eng` guided control feedback and form details. `find-animation-opportunities` guided selection of motion cues. `animate` guided their CSS implementation. `review-animations` and `animation-performance` guided the review of timing, animated properties, input modes, and reduced motion.
- Used PowerShell, read-only Git commands, Codex file editing tools, the Impeccable launcher, web search and curl for the upstream font, npm and TypeScript, Docker Compose, Python 3.12 smoke tests, PostgreSQL and psql, and Playwright Core 1.65.2 with Microsoft Edge.

### Implementation decisions

- Unified all five screens with near-black and graphite surfaces, muted lavender, shared controls, and a self-hosted Geist variable font with its bundled SIL Open Font License. Kept the desktop sidebar and stacked it below the primary task on mobile. Used a two-row progress layout at narrow widths after inspecting the 320px render. [Geist upstream source](https://github.com/vercel/geist-font/tree/ef2597c)
- Used short CSS opacity and transform transitions for panel entrances, incoming chat, pointer press feedback, and ballot selection. Timers, keyboard actions, and transcript history display immediately. Reduced motion keeps a brief phase fade and drops movement. The frontend keeps the same protocol and participant labels and adds no package dependencies.

### Validation and limitations

- The standalone TypeScript check and Linux Docker production build passed. Windows Application Control blocked the host build when it tried to load Rollup's native module.
- Ran the full, served three-human flow in headless Edge at 1440px, 390px, and 320px. Checked all five screens, same-origin traffic, keyboard focus and radio selection, live and restored chat, 500-character wrapping, timer updates, ballot privacy, and shared results. Observed the phase transition with and without reduced motion. Inspected the entry screen at 768px and checked key text and control contrast pairs.
- The existing WebSocket smoke script passed both rounds in all three participant conditions through the same-origin Nginx route. PostgreSQL queries confirmed 3 completed sessions, 18 votes, and 12 messages across the isolated runs.
- Mobile verification used browser emulation. No physical-device frame profiling was performed.

## Codex repeat-session guidance on 2026-12-02

- **Tool** OpenAI Codex (`0.171.0-alpha.13.2`, as reported by the CLI), PowerShell, ripgrep, read-only Git, and Docker Compose status.
- **Model** The session identified the GPT-6 family. The exact model identifier and reasoning effort require manual confirmation.

### Original prompt (verbatim)

~~~~text
so i am having this doubt so once the simulation is donw its shwoing session complete how to reset it so that i can start again
~~~~

The prompt included a screenshot of the completed experiment screen.

### Decision and validation

Checked the documented browser flow and the participant lookup, join endpoint, and room allocation in source. The participant cookie restores a completed run. A fresh browser context or removal of the local site's participant cookie allows a new join and preserves existing PostgreSQL records. Docker Compose status showed the current stack healthy on port 8080. This was an explanation only, so no reset or end-to-end rerun was performed.

## Codex completed-session exit on 2026-12-02

- **Tool** OpenAI Codex (0.171.0-alpha.13.2, as reported by the CLI), PowerShell, ripgrep, read-only Git, Codex file editing tools, the Impeccable launcher, npm, TypeScript, Docker Compose, Python 3.12, pytest, PostgreSQL and psql, Playwright Core 1.58.2 with Microsoft Edge, and curl.
- **Model** The session identified the GPT-6 family. The exact model identifier and reasoning effort require manual confirmation.
- **Skills** Impeccable guided the in-context layout and responsive verification. Emil Design Engineering and Animate guided the existing pointer press feedback, keyboard focus, and reduced-motion behavior.

### Original prompt (verbatim)

~~~~text
\
Add a small "Start new experiment" button to the completed\
experiment screen.\
\
When clicked:\
\
\- Clear or invalidate the current browser's participant session\
&#x20; credential securely through the backend.\
\- Disconnect the previous WebSocket connection.\
\- Reset the frontend experiment state.\
\- Return the user to the initial experiment entry screen.\
\- Allow the user to join another experiment with a fresh identity.\
\
Preserve all previous experiment records, messages, votes,\
and results in PostgreSQL.\
\
Do not reset or delete the database, restart Docker, or affect\
other participants' sessions.\
\
Only allow this action after the current experiment has completed,\
and validate that restriction on the backend.\
\
Match the existing dark UI design and use a subtle interaction\
consistent with the installed design and animation skills.\
\
Test that refreshing restores an existing session, while explicitly\
starting a new experiment allows a fresh session.\
\
Keep the implementation minimal. Append this prompt and actual\
validation results to ai_prompts.md.\
\
Do not stage, commit, or push anything.\
~~~~

### Implementation decisions

- The same-origin POST to /api/leave authenticates the participant cookie and checks the stored completed phase. It clears the caller's stored credential hash and expires the matching HttpOnly cookie. The original participant row and its join timestamp still record membership. Seat allocation uses that timestamp to identify unclaimed seats.
- The secondary button uses the existing press transition and reduced-motion settings. The frontend shows pending and retry feedback, clears the session state, and uses the existing WebSocket effect cleanup. Focus moves to Join experiment. Joining remains an explicit action.

### Validation and limitations

- npm run typecheck and the Docker production build passed. pytest reported 27 passed in Python 3.12, with one Starlette TestClient deprecation warning. The regression test checked the waiting and active phase gates, cross-origin rejection, cookie expiry, revoked REST and WebSocket authentication, a preserved peer credential, and a fresh join.
- Through the same-origin Nginx WebSocket, the smoke script passed the one-human and three-human conditions. An Edge run completed both rounds in the two-human condition. At 1440px and an emulated 320px, it verified active and completed refresh, the final result and player label, pending and error feedback, keyboard activation and returned focus, WebSocket closure, cookie removal and revocation, unaffected peer restoration, and a fresh join. Inspected both rendered result screens and checked reduced-motion styling.
- PostgreSQL queries confirmed all three completed outcomes and six submitted votes per completed run. After leaving and rejoining in the two-human condition, the original session still held three participant rows, three messages, six submitted votes, and its result. Only the caller's credential was revoked. The fresh waiting session had its own participant rows and credential.
- The test flows ran in isolated Compose projects. No restart or database reset was issued against the main app. A read-only check on port 8080 found the updated frontend bundle and backend route. Mobile rendering used browser emulation.

## Codex simulated-participant review on 2026-12-02

- **Tool** OpenAI Codex (0.171.0-alpha.13.2, as reported by the CLI), PowerShell, ripgrep, read-only Git, Codex file editing tools, Docker Compose, Python 3.12 and pytest, PostgreSQL and psql, npm, and TypeScript.
- **Model** The session identified the GPT-6 family. The exact model identifier and reasoning effort require manual confirmation. The application's participants use the offline scripted provider and make no model calls.

### Original prompt (verbatim)

~~~~text
\
Review and improve the existing decision-making experiment, focusing specifically on AI participant behavior and conversation quality.\
\
First, read the original technical assessment and inspect the current agent implementation.\
\
Explain to me briefly:\
\- How the complete decision-making experiment works.\
\- How AI messages are currently generated.\
\- How agents interpret previous messages and human responses.\
\- How agents decide whom to vote for in each round.\
\- What changes between the first and second rounds.\
\
I noticed a significant issue during manual testing: in Round 2, both AI participants generated almost identical messages, simply changing the player name. Their responses feel repetitive, scripted, and unnatural, which makes it relatively easy to identify them as simulated participants.\
\
Critically evaluate whether the current implementation meets the original assessment requirements and whether its conversation quality is convincing enough for a Human-AI interaction research platform.\
\
Improve the agent behavior so that:\
\
\- Each agent responds meaningfully to the conversation history.\
\- Agents avoid duplicate and semantically repetitive messages.\
\- Agents have distinct but subtle decision-making perspectives.\
\- Agents express opinions, provide reasoning, ask relevant questions, and respond to nominations.\
\- Agents occasionally volunteer themselves or nominate another participant when contextually appropriate.\
\- Responses remain concise, natural, and relevant to the experiment.\
\- Round 2 builds upon Round 1 rather than repeating the same discussion.\
\- Voting decisions reflect the discussion and expressed preferences.\
\- Response timing feels natural without becoming predictable.\
\- All participants remain anonymous and receive equal visual treatment.\
\
Evaluate whether the existing rule-based implementation can achieve sufficient quality or whether an optional LLM-backed provider would be a meaningful improvement.\
\
If an LLM integration is justified and feasible within the remaining assessment time, preserve the offline simulated provider so that interviewers can still run the complete application without API keys or external services.\
\
Keep the implementation lightweight and proportionate to the four-hour assessment scope. Do not overengineer the solution or unnecessarily modify the existing architecture, UI, database, or experiment rules.\
\
Test the improved agents using realistic conversations across both rounds and both mixed human-AI configurations. Specifically verify that agents do not repeatedly generate identical responses and that their votes remain valid and contextually reasonable.\
\
After implementation, explain:\
1\. What was wrong with the previous implementation.\
2\. How the improved message-generation logic works.\
3\. How the improved voting logic works.\
4\. Example conversations demonstrating the improvements.\
5\. How these changes strengthen my technical assessment submission.\
6\. Remaining limitations and relevant trade-offs.\
7\. Actual test and validation results.\
\
Update the README and prep.md where necessary so I can confidently explain the implementation during my interview.\
\
Append this exact prompt and the actual implementation decisions and validation results to ai_prompts.md.\
\
Do not stage, commit, or push anything. Leave all changes for my manual review.\
~~~~

The prompt included two screenshots showing repeated first-round phrasing and two near-identical second-round replies.

### Implementation decisions

- Read the original assessment, then traced the old keyword follow-ups, current-round contribution scores, broad endorsement matching, and independent agent delays. The assessment leaves agent behavior to the implementer. The reported repetition weakens the blind condition in practice.
- Kept a single offline provider with three distinct room-assigned perspectives. It reads public history, recognizes explicit nominations and withdrawals, chooses among context-specific moves, and screens candidates against earlier messages after removing label tokens. In the final round it applies earlier criteria to a candidate or a concrete decision test. Two discussion turns draw from separate randomized windows within existing YAML bounds.
- Voting uses eligible labels, distinct topical contributions, the latest explicit public preference of each speaker, and additional weight for current-round signals. A real PostgreSQL run exposed a problem where a withdrawal hid the proposal in the rest of the same turn. The parser now separates endorsements and attributed reasons from the speaker's own contribution. Python regression coverage checks both arrival orders.
- Kept the shared participant UI and public payload shape. The provider interface and offline startup support the assessment's local demo. A future model could handle more conversational variation. Introducing one for the submission would add external transcript handling and generation latency, fallback, and model-versioning decisions.
- Updated README.md and created prep.md because it was absent in this checkout. The assessment source was read-only.

### Validation and limitations

- Python 3.12 and pytest reported 42 passed with one existing Starlette TestClient deprecation warning. Coverage includes the reported repeated-question shape, all six ordered pairs of perspectives, a final round with only earlier context, direct nominations and volunteers, preference withdrawals, agreement between public endorsements and votes, a new proposal in the same turn as a withdrawal, and self-vote eligibility. Compose configuration, the Docker image build, npm run typecheck, and git diff --check passed.
- The final build passed both rounds through the same-origin Nginx WebSocket in two one-human/two-agent trials, two two-human/one-agent trials, and one all-human trial. Agent replies were distinct within each mixed transcript after masking player labels. In the two-agent trials, stored times showed a 0.469–0.667 second gap with the short test configuration. This checks spacing, while perceived timing remains unmeasured.
- PostgreSQL confirmed five completed outcomes, 26 messages, and 30 submitted ballots for the final-build trials. Operator queries confirmed all 12 agent ballots selected the scripted round-specific preference. The favored label shifted between rounds in each mixed run. The two-agent runs reused some wording across separate rooms with the same input and perspective assignment.
- The provider still uses English rules and authored wording. The overlap check catches close lexical repetition. Indirect meaning, semantic paraphrases, and detection by blinded human participants were outside the validation.

## Codex consolidated interview guide on 2026-12-02

- **Tool** OpenAI Codex (0.171.0-alpha.13.2, as reported by the CLI), PowerShell, ripgrep, read-only Git, Codex file editing tools, the Python launcher for Markdown and example checks, and Docker Compose configuration rendering.
- **Model** The session identified the GPT-6 family. The exact model identifier and reasoning effort require manual confirmation.

### Original prompt (verbatim)

~~~~text
now can you create a prep.md file which breifs everything about the app how this works from a-z what should i walkthrough in the interview architecture of app and what all points to focus on which may impress interviewer i mean a single source of information for me is needed
~~~~

### Decisions and validation

- Expanded the existing prep.md into a standalone interview guide. Used the assessment's five-minute format and the checkout's two-human/one-agent configuration for the main demo. Included an isolated short-phase rehearsal, a solo fallback, an architecture diagram, the session and ballot flow, storage and privacy boundaries, agent behavior, a real smoke-test example, and interview questions.
- Cross-checked the guide against the assessment, implementation, current YAML, and existing validation log. Verified Markdown fences and 19 local file links. Docker Compose accepted the documented mounts and port for all three participant configurations. The Docker daemon was unreachable during this documentation turn, so the guide attributes its PostgreSQL, WebSocket, and application test results to the earlier agent-review run.
