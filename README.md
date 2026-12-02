# Group Decision Lab

Group Decision Lab is a local research prototype for a three-participant experiment. Players discuss who should make a decision in a hypothetical follow-up experiment. They vote privately after each discussion and receive a shared final result after the second vote.

## Run locally

Use Docker with the Compose plugin. From the repository root, run:

```sh
docker compose up --build
```

Open [Group Decision Lab](http://127.0.0.1:8080). The default condition uses one human and two simulated agents. Compose starts React behind Nginx, FastAPI, and PostgreSQL. The simulated condition needs no external API or `.env` file.

```sh
docker compose ps
docker compose logs backend
docker compose down
```

`down` preserves research records in the PostgreSQL volume. For a fresh database while retaining existing records, stop the first stack and run `docker compose -p group-decision-lab-fresh up --build`. To erase a disposable project's records intentionally, use `docker compose down --volumes` with that project's name. This deletes its database volume.

The optional [.env.example](.env.example) lists the host port, local database password, and YAML source path. Set `EXPERIMENT_CONFIG` to an alternate file to keep the default config intact. The frontend is bound to the host's loopback interface.

## Configure a condition

Choose **one** `participants` list in [config.yml](config.yml).

| Condition | YAML |
|---|---|
| Three humans | `participants: [{type: human}, {type: human}, {type: human}]` |
| Two humans and one simulated agent | `participants: [{type: human}, {type: human}, {type: ai}]` |
| One human and two simulated agents | `participants: [{type: human}, {type: ai}, {type: ai}]` |

The server validates the YAML at startup. It requires two rounds, three slots, at least one human, and positive phase durations. When agents are present, their maximum delay must be shorter than each phase. Config changes require a backend restart. Finish active experiments first, then apply changed values or a different YAML mount with:

```sh
docker compose up -d --force-recreate backend frontend
```

For a short demo, set `discussion_duration_seconds: 12`, `voting_duration_seconds: 8`, `response_delay_min_seconds: 0.8`, and `response_delay_max_seconds: 2` in their corresponding sections.

### Demonstrate the flow

1. Open a separate browser profile or browser context per human slot. Tabs in the same profile share a participant cookie. Use fresh profiles or clear site data between trials.
2. Select **Join experiment** in each profile. Observe the waiting room in the multi-human conditions. The first discussion starts when every human seat in the group has a live connection.
3. Send a message about evidence or fairness, then refresh a participant's tab to verify that their label, discussion history, and remaining time return. In a simulated condition, look for a short response that follows the topic of the discussion.
4. Vote after each discussion. Compare the final tally across players. Withhold a vote in the three-human condition to demonstrate abstentions.

## Experiment rules

The server shuffles human and agent roles across Player A, B, and C when it creates a group. It fills open seats in one group at a time and creates a new group when the current one is full. After joining, it advances through:

```text
Waiting → Discussion 1 → Voting 1 → Discussion 2 → Voting 2 → Completed
```

- Discussion defaults to 60 seconds and accepts trimmed plain-text messages up to 500 characters. Voting defaults to 30 seconds and closes early when all three eligible ballots arrive.
- Each player can submit one immutable ballot per round. Self-voting is enabled by default. A missing ballot is recorded as an abstention when voting closes.
- Round 1 is preliminary. Its totals are hidden by default. Enabling `reveal_intermediate_results` shares the aggregate tally during Round 2.
- Round 2 elects the player with the most votes. A uniform random draw among tied leaders happens once on the server. An all-abstention final round ends with **No Decision Maker elected**.

## Architecture and data

- **React and TypeScript** render server snapshots and message events with Tailwind CSS and Lucide icons. The client calculates the visible countdown from the server clock and deadline. It waits for the server to change phases.
- **FastAPI, Uvicorn, and WebSockets** handle registration and live updates. Nginx proxies REST and the WebSocket upgrade on the same origin. The engine serializes actions, deadline transitions, and agent turns under a lock per room. It commits accepted actions before publishing them. Connection replacement, bounded outgoing queues, and reconnect snapshots keep clients synchronized.
- **PostgreSQL and SQLAlchemy** store `experiment_sessions`, `participants`, `messages`, and `votes`. The session record includes a config snapshot and final outcome with any tie candidates. Composite foreign keys keep message authors and ballots in their own session. A unique constraint enforces one ballot per voter per round. Tables initialize at startup.
- **Credentials and anonymity.** The server creates an opaque HttpOnly, SameSite cookie for each human and stores only its SHA-256 digest. The cookie authenticates REST and WebSocket requests. Public events expose neutral labels, aggregate ballot progress, and each recipient's own selection during voting. Browser clients share the same avatar and message format for every player.

Anonymity applies to the application protocol. Participants may infer roles from conversational patterns or timing. In a group of three, a player may also infer some ballots from their own vote and the aggregate tally. Researchers with backend, config, or database access are trusted and can inspect internal records.

### Simulated participants

The default provider is a context-aware, rule-based simulation. A server-side agent reads the discussion and can ask about a recent criterion or nomination. It contributes at most one message and one ballot per round after a bounded randomized delay. Its voting heuristic weighs contributions about decision-making and explicit endorsements, then chooses among the highest-scoring eligible labels. It uses the same server phase and persistence rules as human actions. The provider interface keeps response generation separate from orchestration.

### Prototype limits

The service uses one worker. PostgreSQL retains research records and completed results. Live sockets, timers, and agent turns are process-local. A restart marks unfinished sessions interrupted, and participants can join a new session. Waiting seats stay reserved until restart, so an abandoned seat can leave its group waiting. Credentials expire in the browser after 24 hours.

The offline simulation has limited language understanding. An optional LLM provider was left out. For a longer study, useful next steps would be an operator-controlled waiting-seat reset, schema migrations, and a recovery policy for interrupted sessions.

## Tests

The pytest suite uses temporary SQLite databases and exercises the FastAPI HTTP and WebSocket entry points. Run it with Python 3.12 from the repository root:

```sh
python -m venv .venv
# Activate .venv for your shell, then run:
python -m pip install -r backend/requirements-dev.txt
cd backend
python -m pytest -q
```

For the frontend, use Node 24:

```sh
cd frontend
npm ci
npm run typecheck
npm run build
```

For a smoke test with real PostgreSQL and the same-origin proxy, start a Compose stack using the desired condition. Use an isolated Compose project to keep demonstration records out of your main database. From the repository root, use the Python environment above and match `--humans` to the YAML:

```sh
docker compose config --quiet
python backend/tests/smoke.py --humans 1
```

See the [AI usage log](ai_prompts.md) for observed validation results and the [five-minute interview deck](docs/interview-demo.pptx) for the development walkthrough.
