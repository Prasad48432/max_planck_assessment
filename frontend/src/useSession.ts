import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { Action, ServerEvent, Snapshot } from './protocol'

export type Connection = 'connecting' | 'connected' | 'reconnecting' | 'replaced' | 'expired' | 'finished'

export function useSession(joined: boolean) {
  const socket = useRef<WebSocket | null>(null)
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null)
  const [connection, setConnection] = useState<Connection>('connecting')
  const [error, setError] = useState('')
  const [receipt, setReceipt] = useState(0)
  const [expiresAt, setExpiresAt] = useState<number | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!joined) return
    let active = true
    let retry: number | undefined
    let failures = 0
    let finished = false

    function connect() {
      const url = new URL('/api/events', window.location.href)
      url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(url)
      socket.current = ws
      let receivedSnapshot = false

      ws.onmessage = ({ data }) => {
        if (!active || socket.current !== ws) return
        let event: ServerEvent
        try {
          event = JSON.parse(data) as ServerEvent
        } catch {
          setError('An update could not be read. The connection will resynchronize.')
          ws.close()
          return
        }
        if (event.type === 'snapshot') {
          finished = event.phase === 'completed'
          failures = 0
          setConnection(finished ? 'finished' : 'connected')
          setExpiresAt(event.deadline
            ? performance.now() + Date.parse(event.deadline) - Date.parse(event.server_time)
            : null)
          setSnapshot(event)
          if (!receivedSnapshot) {
            receivedSnapshot = true
            setReceipt((count) => count + 1)
          }
        } else if (event.type === 'message') {
          setSnapshot((previous) => previous
            ? { ...previous, messages: [...previous.messages, event.message] }
            : previous)
        } else if (event.type === 'error') {
          setError(event.message)
          setReceipt((count) => count + 1)
        }
      }

      ws.onclose = ({ code }) => {
        if (!active || socket.current !== ws) return
        socket.current = null
        if (finished) return
        if (code === 4401) {
          setSnapshot(null)
          setConnection('expired')
        } else if (code === 4409) {
          setConnection('replaced')
        } else {
          setConnection('reconnecting')
          retry = window.setTimeout(connect, Math.min(800 * 2 ** failures++, 8000))
        }
      }
    }

    connect()
    return () => {
      active = false
      window.clearTimeout(retry)
      socket.current?.close()
      socket.current = null
    }
  }, [joined, attempt])

  function send(action: Action) {
    if (socket.current?.readyState !== WebSocket.OPEN || connection !== 'connected') {
      setError('The connection is unavailable. Try again once it reconnects.')
      return false
    }
    setError('')
    socket.current.send(JSON.stringify(action))
    return true
  }

  function reconnect() {
    setError('')
    setConnection('connecting')
    setAttempt((value) => value + 1)
  }

  function reset() {
    setSnapshot(null)
    setConnection('connecting')
    setError('')
    setReceipt(0)
    setExpiresAt(null)
  }

  return { snapshot, connection, error, receipt, expiresAt, send, reconnect, reset, dismiss: () => setError('') }
}

export function useCountdown(expiresAt: number | null) {
  const [now, setNow] = useState(() => performance.now())
  useLayoutEffect(() => {
    if (expiresAt === null) return
    const sampleClock = () => setNow(performance.now())
    sampleClock()
    const timer = window.setInterval(sampleClock, 200)
    return () => window.clearInterval(timer)
  }, [expiresAt])
  return expiresAt === null ? null : Math.max(0, Math.ceil((expiresAt - now) / 1000))
}
