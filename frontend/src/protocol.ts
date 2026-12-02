export const labels = ['A', 'B', 'C'] as const
export type Label = (typeof labels)[number]
export type Round = 1 | 2
export type Phase = 'waiting' | 'discussion' | 'voting' | 'completed'

export interface Message {
  id: string
  sender: Label
  round: Round
  text: string
  sent_at: string
}

export interface Result {
  winner: Label | null
  totals: Record<Label, number>
  abstentions: number
}

export interface Snapshot {
  type: 'snapshot'
  you: Label
  phase: Phase
  round: 0 | Round
  server_time: string
  deadline: string | null
  allow_self_vote: boolean
  messages: Message[]
  votes_received: number | null
  your_vote: Label | null
  preliminary: Result | null
  result: Result | null
}

export type ServerEvent = Snapshot | { type: 'message'; message: Message }
  | { type: 'error'; message: string }

export type Action = { type: 'send_message'; round: Round; text: string }
  | { type: 'submit_vote'; round: Round; choice: Label }
