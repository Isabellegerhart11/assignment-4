import { describe, expect, it } from 'vitest'

import {
  applyDashboardEvent,
  createDashboardState,
  dataAgeSeconds,
  latestCandle,
  orderedCandles,
  type CandleRecord,
} from './marketState'

function candle(start: string, revision: number, close = '101'): CandleRecord {
  return {
    observation_id: `observation-${start}-${revision}`,
    source: 'yahoo-finance',
    source_observation_id: 'AAPL',
    symbol: 'AAPL',
    interval_seconds: 60,
    candle_start_at_utc: start,
    source_time_utc: start,
    received_at_utc: start,
    open: '100',
    high: '102',
    low: '99',
    close,
    volume: '20',
    revision,
    is_complete: revision > 1,
    payload_hash: 'a'.repeat(64),
    raw_payload_json: '{}',
    created_at_utc: start,
  }
}

describe('dashboard event state', () => {
  it('loads historical context and incrementally applies the newest live candle', () => {
    const state = createDashboardState()
    const early = candle('2026-11-17T14:30:00Z', 1)
    const current = candle('2026-11-17T14:31:00Z', 1)

    expect(
      applyDashboardEvent(state, {
        type: 'snapshot',
        data_origin: 'historical_context',
        source_label: 'Yahoo Finance via yfinance',
        symbol: 'AAPL',
        interval_seconds: 60,
        candles: [current, early],
      }),
    ).toBe('snapshot')
    expect(orderedCandles(state).map((item) => item.candle_start_at_utc)).toEqual([
      early.candle_start_at_utc,
      current.candle_start_at_utc,
    ])

    const newest = candle('2026-11-17T14:32:00Z', 1, '103')
    expect(applyDashboardEvent(state, { type: 'candle', data_origin: 'live', candle: newest })).toBe(
      'incremental',
    )
    expect(latestCandle(state)?.close).toBe('103')
  })

  it('reconciles an out-of-order revision and visibly retains unavailable status', () => {
    const state = createDashboardState()
    applyDashboardEvent(state, {
      type: 'snapshot',
      data_origin: 'historical_context',
      source_label: 'Yahoo Finance via yfinance',
      symbol: 'AAPL',
      interval_seconds: 60,
      candles: [
        candle('2026-11-17T14:30:00Z', 1),
        candle('2026-11-17T14:31:00Z', 1),
      ],
    })

    const correction = candle('2026-11-17T14:30:00Z', 2, '98')
    expect(
      applyDashboardEvent(state, { type: 'candle', data_origin: 'live', candle: correction }),
    ).toBe('reconcile')
    expect(orderedCandles(state)[0]?.close).toBe('98')

    applyDashboardEvent(state, {
      type: 'feed_status',
      status: {
        state: 'unavailable',
        source: 'yahoo-finance',
        symbol: 'AAPL',
        observed_at_utc: '2026-11-17T14:33:00Z',
        last_source_time_utc: '2026-11-17T14:31:00Z',
        last_receipt_time_utc: '2026-11-17T14:31:01Z',
        reconnect_attempt: 3,
        detail: 'Forced demonstration',
      },
    })
    expect(state.feedStatus.state).toBe('unavailable')
    expect(orderedCandles(state)).toHaveLength(2)
    expect(dataAgeSeconds(state.feedStatus, Date.parse('2026-11-17T14:31:21Z'))).toBe(20)
  })
})
