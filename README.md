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
3. Offer a concrete plan, such as giving quieter people a chance to raise an objection. In a mixed group, try nominating a player and giving a reason. Refresh a participant's tab to verify that their label, discussion history, and remaining time return.
4. Vote after each discussion. In Round 2, add a new constraint or explain why you changed your preference. Compare the final tally across players. Withhold a vote in the three-human condition to demonstrate abstentions.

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

The offline provider reads the public transcript at the time of each turn. The server assigns each simulated participant a different perspective within the room, such as checking evidence, hearing objections, or making a practical decision. It uses this perspective to answer a relevant question, react to a nomination, offer a plan, or ask a follow-up. Round 2 carries earlier criteria forward into a final choice or a concrete test. The provider checks proposed wording against both rounds, ignoring player names, and can skip a turn if every candidate repeats earlier material.

Each agent contributes at most one message and one ballot per round. Two agents draw from separate randomized discussion windows within the configured bounds. Ballots weigh relevant contributions and the latest explicit public preference of each speaker. Final-round signals carry more weight. A speaker's withdrawn preference is removed, and the server applies the same eligibility and persistence rules to each ballot.

### Prototype limits

The service uses one worker. PostgreSQL retains research records and completed results. Live sockets, timers, and agent turns are process-local. A restart marks unfinished sessions interrupted, and participants can join a new session. Waiting seats stay reserved until restart, so an abandoned seat can leave its group waiting. Credentials expire in the browser after 24 hours.

The offline simulation uses a small English vocabulary, authored replies, and a lexical repetition check. It can miss indirect references, sarcasm, or paraphrases. The blind condition uses neutral visuals and protocol payloads. Participants may still infer roles from the conversation or timing, and this prototype has no measured blinded-detection rate. An optional LLM provider could broaden dialogue in a future study and would require decisions about transcript handling, latency, fallback, and model versioning.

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

The mixed-condition smoke runs use different prompts in each round and check that agent replies are distinct after removing player labels. See the [AI usage log](ai_prompts.md) for observed validation results and the [interview prep guide](prep.md) for the walkthrough.
