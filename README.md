# Group Decision Lab

Group Decision Lab is a local research prototype for a three-participant experiment. Players discuss who should make a decision in a hypothetical follow-up experiment. They vote privately after each discussion and receive a shared final result after the second vote.

## Run locally

Use Docker with the Compose plugin. From the repository root, run:

```sh
docker compose up --build
```

Open [Group Decision Lab](http://127.0.0.1:8080) in one browser profile and select **Join experiment**. The default uses one human and two offline simulated agents, two 60-second discussions, and up to 30 seconds for each vote. The first discussion starts as soon as the human connects. Compose starts React behind Nginx, FastAPI, and PostgreSQL. Startup requires no external API or `.env` file.

```sh
docker compose ps
docker compose logs backend
docker compose down
```

`down` preserves research records in the PostgreSQL volume. For a fresh database while retaining existing records, stop the first stack and run `docker compose -p group-decision-lab-fresh up --build`. To erase a disposable project's records intentionally, use `docker compose down --volumes` with that project's name. This deletes its database volume.

The optional [.env.example](.env.example) lists the host port, local database password, and YAML source path. Set `EXPERIMENT_CONFIG` to an alternate file to keep the default config intact. The frontend is bound to the host's loopback interface.

## Configure a condition

Choose a `participants` list in [config.yml](config.yml). Each human seat needs an independent browser profile or an isolated browser context with its own cookies. Tabs in the same profile share a participant cookie and represent one seat.

| Condition | YAML |
|---|---|
| Three humans | `participants: [{type: human}, {type: human}, {type: human}]` |
| Two humans and one simulated agent | `participants: [{type: human}, {type: human}, {type: ai}]` |
| One human and two simulated agents (default) | `participants: [{type: human}, {type: ai}, {type: ai}]` |

The server validates the YAML at startup. It requires two rounds, three slots, at least one human, and positive phase durations. When agents are present, their maximum delay must be shorter than each phase. Config changes require a backend restart. Finish active experiments first, then apply changed values or a different YAML mount with:

```sh
docker compose up -d --force-recreate backend frontend
```

For a short demo, set `discussion_duration_seconds: 12`, `voting_duration_seconds: 8`, `response_delay_min_seconds: 0.8`, and `response_delay_max_seconds: 2` in their corresponding sections.

### Demonstrate the flow

1. Select **Join experiment** in each required profile. In multi-human conditions, the waiting room stays open until every human seat has a live connection.
2. Offer a concrete plan, such as giving quieter people a chance to raise an objection. In a mixed group, try nominating a player and giving a reason. Refresh to restore your label, discussion history, and remaining time.
3. Vote after each discussion. In Round 2, add a new constraint or explain why you changed your preference. Compare the final tally across human players if you are testing a multi-human condition.
4. On the results screen, select **Start new experiment**, then **Join experiment** to take a fresh seat. The first action clears your participant credential. Your previous research records and other players' sessions are preserved. In a multi-human condition, each returning player completes these steps in their own profile.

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

The participant interface and protocol conceal assigned roles. Waiting-room behavior, response timing, and conversational patterns can still give players clues. This prototype has no measured rate of role detection. In a group of three, a player may also infer some ballots from their own vote and the aggregate tally. Researchers with backend, config, or database access can inspect internal records.

### Simulated participants

The provider uses offline rules and authored replies. It reads the public transcript at each turn without making model or API calls. The server assigns each simulated participant a different perspective within the room, such as checking evidence, hearing objections, or making a practical decision. The agent can answer a relevant question, react to a nomination, offer a plan, or ask a follow-up. Round 2 can carry earlier criteria forward. A lexical check compares proposed wording across both rounds after stripping player labels, and an agent can skip a turn if every reply repeats earlier material.

Each agent contributes at most one message and one ballot per round. With the default delay bounds, two agents draw from separate randomized discussion windows. Ballots weigh relevant contributions and the latest explicit public preference of each speaker. Current-round signals carry more weight than earlier ones. A speaker's withdrawn preference is removed, and the server applies the same eligibility and persistence rules to each ballot.

### Prototype limits

The service uses one worker. PostgreSQL retains research records and completed results. Live sockets, timers, and agent turns are process-local. A restart marks unfinished sessions interrupted, and participants can join a new session. Waiting seats stay reserved until restart, so an abandoned seat can leave its group waiting. Credentials expire in the browser after 24 hours.

The offline simulation uses a small English vocabulary. It can miss indirect references, sarcasm, or paraphrases.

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

To smoke-test the default condition with PostgreSQL and the same-origin proxy, stop any stack using port 8080. Run the following from the repository root with the default `config.yml`. The named Compose project keeps smoke-test records separate.

```sh
docker compose config --quiet
docker compose -p gdl-smoke up --build --wait
docker compose -p gdl-smoke cp backend/tests/smoke.py backend:/tmp/gdl-smoke.py
docker compose -p gdl-smoke exec -T backend python /tmp/gdl-smoke.py --url http://frontend --humans 1
docker compose -p gdl-smoke down
```

Use `--humans 2` or `--humans 3` after switching to the corresponding condition. The smoke test creates a separate cookie jar for each human seat, completes both rounds, and checks that every human sees the same final result. In mixed conditions it also checks for distinct agent replies after removing player labels. See the [AI usage log](ai_prompts.md) for observed validation results.
