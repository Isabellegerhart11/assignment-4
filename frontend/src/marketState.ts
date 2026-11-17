export interface CandleRecord {
  observation_id: string
  source: string
  source_observation_id: string | null
  symbol: string
  interval_seconds: number
  candle_start_at_utc: string
  source_time_utc: string | null
  received_at_utc: string
  open: string
  high: string
  low: string
  close: string
  volume: string
  revision: number
  is_complete: boolean
  payload_hash: string
  raw_payload_json: string | null
  created_at_utc: string
}

export type FeedState = 'connecting' | 'live' | 'stale' | 'reconnecting' | 'unavailable'

export interface FeedStatus {
  state: FeedState
  source: string
  symbol: string
  observed_at_utc: string
  last_source_time_utc: string | null
  last_receipt_time_utc: string | null
  reconnect_attempt: number
  detail: string | null
}

export interface SnapshotEvent {
  type: 'snapshot'
  data_origin: 'historical_context'
  source_label: string
  symbol: string
  interval_seconds: number
  candles: CandleRecord[]
}

export interface CandleEvent {
  type: 'candle'
  data_origin: 'live'
  candle: CandleRecord
}

export interface FeedStatusEvent {
  type: 'feed_status'
  status: FeedStatus
}

export type DashboardEvent = SnapshotEvent | CandleEvent | FeedStatusEvent
export type ChartChange = 'snapshot' | 'incremental' | 'reconcile' | 'status' | 'ignored'

export interface DashboardState {
  symbol: string
  intervalSeconds: number
  sourceLabel: string
  feedStatus: FeedStatus
  candlesByStart: Map<string, CandleRecord>
  websocketConnected: boolean
}

const initialFeedStatus: FeedStatus = {
  state: 'connecting',
  source: 'yahoo-finance',
  symbol: 'AAPL',
  observed_at_utc: new Date(0).toISOString(),
  last_source_time_utc: null,
  last_receipt_time_utc: null,
  reconnect_attempt: 0,
  detail: 'Waiting for the local dashboard connection.',
}

export function createDashboardState(): DashboardState {
  return {
    symbol: 'AAPL',
    intervalSeconds: 60,
    sourceLabel: 'Yahoo Finance via yfinance',
    feedStatus: { ...initialFeedStatus },
    candlesByStart: new Map(),
    websocketConnected: false,
  }
}

export function applyDashboardEvent(state: DashboardState, event: DashboardEvent): ChartChange {
  if (event.type === 'snapshot') {
    state.symbol = event.symbol
    state.intervalSeconds = event.interval_seconds
    state.sourceLabel = event.source_label
    state.candlesByStart.clear()
    for (const candle of event.candles) {
      const existing = state.candlesByStart.get(candle.candle_start_at_utc)
      if (!existing || candle.revision >= existing.revision) {
        state.candlesByStart.set(candle.candle_start_at_utc, candle)
      }
    }
    return 'snapshot'
  }

  if (event.type === 'feed_status') {
    state.feedStatus = event.status
    state.symbol = event.status.symbol
    return 'status'
  }

  const candle = event.candle
  const current = state.candlesByStart.get(candle.candle_start_at_utc)
  if (current && candle.revision <= current.revision) {
    return 'ignored'
  }
  const newestBefore = orderedCandles(state).at(-1)
  state.candlesByStart.set(candle.candle_start_at_utc, candle)
  if (newestBefore && candle.candle_start_at_utc < newestBefore.candle_start_at_utc) {
    return 'reconcile'
  }
  return 'incremental'
}

export function orderedCandles(state: DashboardState): CandleRecord[] {
  return [...state.candlesByStart.values()].sort((left, right) =>
    left.candle_start_at_utc.localeCompare(right.candle_start_at_utc),
  )
}

export function latestCandle(state: DashboardState): CandleRecord | undefined {
  return orderedCandles(state).at(-1)
}

export function dataAgeSeconds(status: FeedStatus, now = Date.now()): number | null {
  const timestamp = status.last_receipt_time_utc ?? status.last_source_time_utc
  if (!timestamp) return null
  return Math.max(0, Math.floor((now - Date.parse(timestamp)) / 1000))
}
