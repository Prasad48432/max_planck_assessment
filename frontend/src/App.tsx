import {
  ArrowDown, ArrowRight, Check, ChevronRight, Clock3, Flag, MessageSquare, Send, Shield, UsersRound, Vote,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { PhaseStage } from './PhaseStage'
import { labels } from './protocol'
import type { Label, Result, Round, Snapshot } from './protocol'
import { useCountdown, useSession } from './useSession'
import type { Connection } from './useSession'

const objective = 'Choose one player to make a decision on behalf of your group in a hypothetical follow-up experiment.'
const timeFormat = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit', second: '2-digit' })

export function App() {
  const [entry, setEntry] = useState<'loading' | 'ready' | 'returned' | 'joining' | 'joined' | 'failed'>('loading')
  const [entryError, setEntryError] = useState('')
  const [revision, setRevision] = useState(0)
  const session = useSession(entry === 'joined')
  const { snapshot, connection } = session
  const remaining = useCountdown(session.expiresAt)

  useEffect(() => {
    const request = new AbortController()
    async function resume() {
      try {
        const response = await fetch('/api/participant', { signal: request.signal })
        if (response.ok) setEntry('joined')
        else if (response.status === 401) setEntry('ready')
        else throw new Error()
      } catch {
        if (!request.signal.aborted) {
          setEntry('failed')
          setEntryError('The experiment is temporarily unavailable.')
        }
      }
    }
    void resume()
    return () => request.abort()
  }, [revision])

  async function join() {
    setEntryError('')
    if (entry === 'failed') {
      setEntry('loading')
      setRevision((value) => value + 1)
      return
    }
    setEntry('joining')
    try {
      const response = await fetch('/api/join', { method: 'POST' })
      if (!response.ok) throw new Error()
      session.reconnect()
      setEntry('joined')
    } catch {
      setEntryError('The session could not be opened. Please try again.')
      setEntry('ready')
    }
  }

  function returnToEntry() {
    session.reset()
    setEntryError('')
    setEntry('returned')
  }

  const showEntry = entry !== 'joined' || connection === 'expired'
  const controlsEnabled = connection === 'connected' && remaining !== 0

  return (
    <div className="app-shell">
      <header className="site-header">
        <div className="header-inner">
          <div className="brand">
            <span className="brand-mark"><UsersRound size={20} aria-hidden="true" /></span>
            <span>Group Decision Lab</span>
          </div>
          {!showEntry && <ConnectionState connection={connection} />}
          {showEntry && <span className="header-caption">Research session</span>}
        </div>
      </header>

      <main className={showEntry ? 'main entry-main' : 'main'} id="main">
        {showEntry ? (
          <Entry
            busy={entry === 'loading' || entry === 'joining'}
            error={entryError || (connection === 'expired' ? 'Your previous session has ended. You can join a new session.' : '')}
            label={entry === 'loading' ? 'Checking session…' : entry === 'joining' ? 'Joining…' : entry === 'failed' ? 'Try again' : 'Join experiment'}
            focusJoin={entry === 'returned'}
            join={() => void join()}
          />
        ) : (
          <>
            {connection === 'replaced' && (
              <Notice>
                <span>Your session is open in another tab.</span>
                <button className="text-button" onClick={session.reconnect}>Use this tab</button>
              </Notice>
            )}
            {connection === 'reconnecting' && <Notice>Connection interrupted. Reconnecting to your session…</Notice>}
            {session.error && (
              <Notice>
                <span>{session.error}</span>
                <button className="text-button" onClick={session.dismiss}>Dismiss</button>
              </Notice>
            )}
            {snapshot ? (
              <ExperimentView state={snapshot} session={session} remaining={remaining} enabled={controlsEnabled}
                onReturn={returnToEntry} />
            ) : (
              <section className="surface loading-card" aria-live="polite">
                <span className="section-icon"><UsersRound size={20} aria-hidden="true" /></span>
                <h1>Opening your session</h1>
                <p>Your player identity will appear when the connection is ready.</p>
              </section>
            )}
          </>
        )}
      </main>
      <footer className="footer">
        <span>Research prototype</span>
      </footer>
    </div>
  )
}

function ConnectionState({ connection }: { connection: Connection }) {
  const names: Record<Connection, string> = {
    connecting: 'Connecting', connected: 'Connected', reconnecting: 'Reconnecting',
    replaced: 'Session in another tab', expired: 'Session ended', finished: 'Session complete',
  }
  return <span className={`connection ${connection}`} role="status"><i aria-hidden="true" />{names[connection]}</span>
}

function Notice({ children }: { children: ReactNode }) {
  return <div className="notice" role="status">{children}</div>
}

function Entry({ busy, error, label, focusJoin, join }: {
  busy: boolean; error: string; label: string; focusJoin: boolean; join: () => void
}) {
  return (
    <section className="surface entry-card" aria-labelledby="entry-heading">
      <div className="entry-copy">
        <span className="section-icon"><UsersRound size={22} aria-hidden="true" /></span>
        <h1 id="entry-heading">Choose a Decision Maker</h1>
        <p className="lead">{objective}</p>
        <button className="primary-button entry-button" disabled={busy} autoFocus={focusJoin} onClick={join}>
          {label}<ArrowRight size={17} aria-hidden="true" />
        </button>
        {error && <p className="entry-error" role="status">{error}</p>}
      </div>
      <div className="entry-guide">
        <h2>How it works</h2>
        <ol className="guide-steps">
          <li>
            <MessageSquare size={17} aria-hidden="true" />
            <div><h3>Discuss with your group</h3><p>Talk about what makes someone a good fit for the role.</p></div>
          </li>
          <li>
            <Vote size={17} aria-hidden="true" />
            <div><h3>Vote after each discussion</h3><p>Choose privately. The second vote determines the result.</p></div>
          </li>
          <li>
            <Flag size={17} aria-hidden="true" />
            <div><h3>See the group’s result</h3><p>Everyone receives the same final tally.</p></div>
          </li>
        </ol>
      </div>
      <div className="entry-privacy"><Shield size={16} aria-hidden="true" />Use player labels and avoid sharing personal information.</div>
    </section>
  )
}

function Avatar({ label }: { label: Label }) {
  return <span className="avatar" aria-hidden="true">{label}</span>
}

function Participants({ you }: { you: Label }) {
  return (
    <section className="surface participant-card" aria-labelledby="players-title">
      <div className="card-title"><UsersRound size={17} aria-hidden="true" /><h2 id="players-title">Participants</h2></div>
      <ul className="player-list">
        {labels.map((label) => (
          <li key={label}>
            <Avatar label={label} /><span>Player {label}</span>
            {label === you && <span className="you-badge">You</span>}
          </li>
        ))}
      </ul>
    </section>
  )
}

const steps = [
  { phase: 'discussion', round: 1, title: 'Discussion 1' },
  { phase: 'voting', round: 1, title: 'Vote 1' },
  { phase: 'discussion', round: 2, title: 'Discussion 2' },
  { phase: 'voting', round: 2, title: 'Vote 2' },
] as const

function Progress({ state }: { state: Snapshot }) {
  const current = state.phase === 'completed' ? steps.length
    : steps.findIndex(({ phase, round }) => phase === state.phase && round === state.round)
  return (
    <ol className="progress" aria-label="Experiment progress">
      {steps.map(({ title }, index) => (
        <li key={title} aria-current={index === current ? 'step' : undefined}
          className={index === current ? 'current' : index < current ? 'done' : ''}>
          <span className="step-symbol" aria-hidden="true">
            {index < current ? <Check size={12} /> : index + 1}
          </span>
          <span>{title}</span>
          {index < steps.length - 1 && <ChevronRight className="step-chevron" size={14} aria-hidden="true" />}
        </li>
      ))}
    </ol>
  )
}

function Timer({ seconds }: { seconds: number }) {
  const time = `${Math.floor(seconds / 60)}:${String(
    seconds % 60
  ).padStart(2, '0')}`

  const timerClass =
    seconds < 5
      ? 'timer-critical'
      : seconds <= 15
        ? 'timer-low'
        : ''

  return (
    <div className={`timer ${timerClass}`}>
      <Clock3 size={17} aria-hidden="true" />
      <div>
        <span>Time remaining</span>
        <strong
          role="timer"
          aria-label={`${seconds} seconds remaining`}
        >
          {time}
        </strong>
      </div>
    </div>
  )
}

function ExperimentView({ state, session, remaining, enabled, onReturn }: {
  state: Snapshot; session: ReturnType<typeof useSession>; remaining: number | null; enabled: boolean
  onReturn: () => void
}) {
  const round = state.round as Round
  const waiting = state.phase === 'waiting'
  const discussion = state.phase === 'discussion'
  const result = state.phase === 'completed' ? state.result : null
  const heading = waiting ? 'Waiting room'
    : result ? 'Experiment complete'
    : discussion ? 'Group discussion'
    : round === 2 ? 'Final vote' : 'Preliminary vote'
  const description = result ? 'Thank you for taking part. You may close this page.'
    : discussion && round === 2 ? 'Continue the discussion before the final vote.' : objective

  return (
    <>
      {!waiting && <Progress state={state} />}
      <div className="session-heading">
        <h1>{heading}</h1>
        <p>{description}</p>
        {result && <StartNewExperiment onReturn={onReturn} />}
        {!waiting && !result && remaining !== null && (
          <Timer key={`${state.phase}-${round}`} seconds={remaining} />
        )}
      </div>
      <div className="experiment-grid">
        <PhaseStage phaseKey={`${state.phase}-${round}`}>
          {waiting ? (
            <section className="surface waiting-card" aria-live="polite">
              <span className="section-icon"><UsersRound size={22} aria-hidden="true" /></span>
              <h2>Waiting for the group</h2>
              <p>You are Player {state.you}. The first discussion starts automatically when the group is ready.</p>
              <span className="waiting-status"><i aria-hidden="true" />Waiting to begin</span>
            </section>
          ) : result ? (
            <section className="surface result-card" aria-labelledby="outcome-title">
              <div className="outcome">
                <span className="section-icon"><Flag size={20} aria-hidden="true" /></span>
                <h2 id="outcome-title">{result.winner ? `Player ${result.winner} is the Decision Maker` : 'No Decision Maker elected'}</h2>
              </div>
              <div className="result-tally">
                <h3>Final-round vote totals</h3>
                <Tally result={result} />
              </div>
            </section>
          ) : discussion ? (
            <Discussion state={state} round={round} enabled={enabled}
              send={(text) => session.send({ type: 'send_message', round, text })} />
          ) : (
            <Voting state={state} round={round} enabled={enabled}
              rejection={session.receipt} send={(choice) => session.send({ type: 'submit_vote', round, choice })} />
          )}
        </PhaseStage>
        {waiting || result ? <Participants you={state.you} /> : <aside className="sidebar">
          <Participants you={state.you} />
          <section className="sidebar-note">
            <div className="card-title"><Shield size={17} aria-hidden="true" /><h2>{discussion ? 'Your identity' : 'Private ballot'}</h2></div>
            <p>{discussion
              ? 'You appear as Player ' + state.you + '. Keep the conversation focused on the task.'
              : 'The group sees how many ballots have been submitted. Your selection is recorded privately.'}</p>
          </section>
          {state.preliminary && (
            <section className="sidebar-note">
              <div className="card-title"><Vote size={17} aria-hidden="true" /><h2>Preliminary tally</h2></div>
              <Tally result={state.preliminary} />
            </section>
          )}
        </aside>}
      </div>
    </>
  )
}

function StartNewExperiment({ onReturn }: { onReturn: () => void }) {
  const [status, setStatus] = useState<'idle' | 'pending' | 'failed'>('idle')

  async function leave() {
    setStatus('pending')
    try {
      const response = await fetch('/api/leave', { method: 'POST' })
      if (!response.ok && response.status !== 401) throw new Error()
      onReturn()
    } catch {
      setStatus('failed')
    }
  }

  return (
    <div className="result-actions">
      <button type="button" className="secondary-button" disabled={status === 'pending'} onClick={() => void leave()}>
        {status === 'pending' ? 'Returning to entry…' : 'Start new experiment'}
      </button>
      {status === 'failed' && <span className="result-action-error" role="status">Could not leave this session. Try again.</span>}
    </div>
  )
}

function Discussion({ state, round, enabled, send }: {
  state: Snapshot; round: Round; enabled: boolean; send: (text: string) => boolean
}) {
  const [draft, setDraft] = useState('')
  const [hasUpdates, setHasUpdates] = useState(false)
  const log = useRef<HTMLDivElement>(null)
  const nearBottom = useRef(true)
  const messageCount = state.messages.length
  const previousCount = useRef(0)
  const snapshotTime = Date.parse(state.server_time)

  function scrollToLatest() {
    if (log.current) log.current.scrollTop = log.current.scrollHeight
    nearBottom.current = true
    setHasUpdates(false)
  }

  useEffect(() => {
    if (nearBottom.current) scrollToLatest()
    else if (previousCount.current < messageCount) setHasUpdates(true)
    previousCount.current = messageCount
  }, [messageCount])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (enabled && draft.trim() && send(draft.trim())) {
      setDraft('')
      scrollToLatest()
    }
  }

  return (
    <section className="surface discussion-card" aria-labelledby="chat-title">
      <div className="panel-heading"><MessageSquare size={18} aria-hidden="true" /><h2 id="chat-title">Discussion</h2></div>
      <div className="conversation">
        <div className="chat-log" ref={log} role="log" aria-label="Discussion messages" tabIndex={0} onScroll={() => {
          const element = log.current
          if (!element) return
          nearBottom.current = element.scrollHeight - element.scrollTop - element.clientHeight < 48
          if (nearBottom.current) setHasUpdates(false)
        }}>
          {state.messages.length === 0 && (
            <div className="chat-empty"><span className="section-icon"><MessageSquare size={19} aria-hidden="true" /></span>
              <h3>Start the discussion</h3><p>What qualities would you look for in a Decision Maker?</p>
            </div>
          )}
          {Array.from({ length: round }, (_, index) => index + 1).map((number) => {
            const messages = state.messages.filter((message) => message.round === number)
            if (messages.length === 0) return null
            return (
              <div key={number}>
                <div className="chat-separator"><span>Round {number}</span></div>
                {messages.map((message) => {
                  // Messages already included in a snapshot should appear immediately.
                  const arrival = message.sender !== state.you && Date.parse(message.sent_at) > snapshotTime
                  return (
                    <article className={arrival ? 'chat-message message-arrival' : 'chat-message'} key={message.id}>
                      <Avatar label={message.sender} />
                      <div className="message-body">
                        <div className="message-meta">
                          <strong>Player {message.sender}</strong>
                          {message.sender === state.you && <span className="message-you">You</span>}
                          <time dateTime={message.sent_at}>{timeFormat.format(new Date(message.sent_at))}</time>
                        </div>
                        <p>{message.text}</p>
                      </div>
                    </article>
                  )
                })}
              </div>
            )
          })}
        </div>
        {hasUpdates && <button className="latest-button" onClick={scrollToLatest}>Latest messages <ArrowDown size={14} aria-hidden="true" /></button>}
      </div>
      <form className="composer" onSubmit={submit}>
        <label htmlFor="chat-input" className="sr-only">Your message</label>
        <div className="composer-row">
          <textarea id="chat-input" value={draft} maxLength={500} rows={2} placeholder="Write a message…"
            disabled={!enabled} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }} />
          <button type="submit" className="primary-button send-button" disabled={!enabled || !draft.trim()}>
            Send <Send size={15} aria-hidden="true" />
          </button>
        </div>
        <div className="composer-meta"><span>Enter to send · Shift + Enter for a new line</span><span>{draft.length}/500</span></div>
      </form>
    </section>
  )
}

function Voting({ state, round, enabled, rejection, send }: {
  state: Snapshot; round: Round; enabled: boolean; rejection: number; send: (choice: Label) => boolean
}) {
  const [selection, setSelection] = useState<Label | null>(null)
  const [pendingAt, setPendingAt] = useState<number | null>(null)
  const locked = !enabled || state.your_vote !== null || pendingAt === rejection
  const received = state.votes_received ?? 0
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!locked && selection && send(selection)) setPendingAt(rejection)
  }
  return (
    <section className="surface vote-card" aria-labelledby="voting-title">
      <div className="panel-heading"><Vote size={18} aria-hidden="true" /><h2 id="voting-title">Cast your vote</h2></div>
      <form onSubmit={submit}>
        <fieldset disabled={locked}>
          <legend>{round === 1 ? 'Who would you choose at this point?' : 'Who should be the Decision Maker?'}</legend>
          <p className="vote-instructions">{round === 1 ? 'This vote is preliminary. You will vote again after the second discussion.' : 'The final-round votes determine the election.'}</p>
          {labels.map((label) => {
            const self = label === state.you
            const ineligible = self && !state.allow_self_vote
            return (
              <label className={`vote-option ${ineligible ? 'ineligible' : ''}`} key={label}>
                <Avatar label={label} /><span>Player {label}</span>
                {self && <span className="you-badge">You</span>}
                {ineligible && <span className="ineligible-label">Ineligible</span>}
                <input type="radio" name="candidate" value={label} disabled={ineligible}
                  checked={(state.your_vote ?? selection) === label} onChange={() => setSelection(label)} />
              </label>
            )
          })}
        </fieldset>
        <div className="vote-actions">
          {state.your_vote ? (
            <span className="vote-confirmed" role="status">
              <Check className={pendingAt === rejection ? 'vote-receipt-icon' : undefined}
                size={17} aria-hidden="true" />
              Your vote for Player {state.your_vote} is recorded.
            </span>
          ) : (
            <button type="submit" className="primary-button" disabled={locked || !selection}>
              {pendingAt === rejection ? 'Submitting…' : 'Submit vote'}<ArrowRight size={17} aria-hidden="true" />
            </button>
          )}
          <span className="vote-progress" role="status">{received} of 3 ballots submitted</span>
        </div>
      </form>
    </section>
  )
}

function Tally({ result }: { result: Result }) {
  return (
    <div className="tally">
      <ul>
        {labels.map((label) => {
          const total = result.totals[label]
          return (
            <li key={label}><Avatar label={label} /><span>Player {label}</span>
              <span className="tally-track" aria-hidden="true">
                {total > 0 && <i style={{ width: `${total / 3 * 100}%` }} />}
              </span>
              <strong>{total} {total === 1 ? 'vote' : 'votes'}</strong>
            </li>
          )
        })}
      </ul>
      <p>{result.abstentions} {result.abstentions === 1 ? 'abstention' : 'abstentions'}</p>
    </div>
  )
}
