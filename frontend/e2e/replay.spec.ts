import { expect, test } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    type Control = { action: string; speed?: number }
    const controls: Control[] = []
    const replayTime = '2026-11-17T14:30:00Z'

    const candle = (start: string, revision: number, close: string, received: string) => ({
      observation_id: `${start}-${revision}`,
      source: 'yahoo-finance',
      source_observation_id: 'AAPL',
      symbol: 'AAPL',
      interval_seconds: 60,
      candle_start_at_utc: start,
      source_time_utc: start,
      received_at_utc: received,
      open: '100',
      high: '102',
      low: close === '98' ? '98' : '99',
      close,
      volume: '20',
      revision,
      is_complete: revision > 1,
      payload_hash: 'a'.repeat(64),
      raw_payload_json: '{}',
      created_at_utc: received,
    })

    class MockWebSocket extends EventTarget {
      static readonly CONNECTING = 0
      static readonly OPEN = 1
      static readonly CLOSING = 2
      static readonly CLOSED = 3
      readyState = MockWebSocket.CONNECTING
      readonly url: string

      constructor(url: string) {
        super()
        this.url = url
        queueMicrotask(() => {
          this.readyState = MockWebSocket.OPEN
          this.dispatchEvent(new Event('open'))
          if (url.includes('/ws/market/')) {
            this.emit({
              type: 'snapshot',
              data_origin: 'historical_context',
              source_label: 'Yahoo Finance via yfinance',
              symbol: 'AAPL',
              interval_seconds: 60,
              candles: [],
            })
            this.emit({
              type: 'feed_status',
              status: {
                state: 'unavailable',
                source: 'yahoo-finance',
                symbol: 'AAPL',
                observed_at_utc: replayTime,
                last_source_time_utc: null,
                last_receipt_time_utc: null,
                reconnect_attempt: 0,
                detail: 'Forced local unavailable check.',
              },
            })
          } else {
            ;(window as Window & { __replaySocket?: MockWebSocket }).__replaySocket = this
            this.emit({
              type: 'replay_snapshot',
              data_origin: 'replay',
              source_label: 'Persisted SQLite observations',
              symbol: 'AAPL',
              interval_seconds: 60,
              candles: [],
            })
            this.emit({
              type: 'replay_status',
              data_origin: 'replay',
              state: 'paused',
              symbol: 'AAPL',
              speed: 1,
              cursor: 0,
              total: 3,
              detail: 'Replay paused. Stored observations are not live data.',
            })
          }
        })
      }

      send(value: string): void {
        const message = JSON.parse(value) as { action?: string; speed?: number }
        if (!message.action) return
        controls.push({ action: message.action, speed: message.speed })
        if (message.action === 'reset') {
          this.emit({ type: 'replay_snapshot', data_origin: 'replay', source_label: 'Persisted SQLite observations', symbol: 'AAPL', interval_seconds: 60, candles: [] })
        }
        this.emit({
          type: 'replay_status',
          data_origin: 'replay',
          state: message.action === 'start' ? 'running' : 'paused',
          symbol: 'AAPL',
          speed: message.speed ?? 20,
          cursor: 0,
          total: 3,
          detail: message.action === 'start' ? 'Replaying persisted observations in original receipt-time order.' : 'Replay paused. Stored records are not live data.',
        })
      }

      close(): void {
        this.readyState = MockWebSocket.CLOSED
        this.dispatchEvent(new Event('close'))
      }

      emit(payload: unknown): void {
        this.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(payload) }))
      }
    }

    Object.assign(window, {
      WebSocket: MockWebSocket,
      __replayControls: controls,
      __emitReplayRecords: () => {
        const socket = (window as Window & { __replaySocket?: MockWebSocket }).__replaySocket
        socket?.emit({ type: 'replay_candle', data_origin: 'replay', sequence: 1, candle: candle('2026-11-17T14:31:00Z', 1, '102', '2026-11-17T14:30:00Z') })
        socket?.emit({ type: 'replay_candle', data_origin: 'replay', sequence: 2, candle: candle('2026-11-17T14:30:00Z', 1, '101', '2026-11-17T14:30:01Z') })
        socket?.emit({ type: 'replay_candle', data_origin: 'replay', sequence: 3, candle: candle('2026-11-17T14:30:00Z', 2, '98', '2026-11-17T14:30:02Z') })
        socket?.emit({ type: 'replay_status', data_origin: 'replay', state: 'completed', symbol: 'AAPL', speed: 20, cursor: 3, total: 3, detail: 'Replay completed. Stored records are not live data.' })
      },
    })
  })
})

test('replay controls, labels, speed, and revisions work without presenting records as live', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Replay persisted data' }).click()

  await expect(page.getByText('Replay mode.')).toBeVisible()
  await expect(page.getByText(/not a live Yahoo Finance feed/i)).toBeVisible()
  await expect(page.getByText('paused', { exact: true })).toBeVisible()

  await page.getByRole('button', { name: '20×' }).click()
  await page.getByRole('button', { name: 'Start' }).click()
  await expect(page.getByText('running', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Pause' }).click()
  await expect(page.getByText('paused', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Reset' }).click()
  await expect(page.getByText('0 / 3 stored observation revisions')).toBeVisible()

  await expect
    .poll(() =>
      page.evaluate(() => (window as Window & { __replayControls: { action: string; speed?: number }[] }).__replayControls),
    )
    .toContainEqual({ action: 'start', speed: 20 })

  await page.evaluate(() => (window as Window & { __emitReplayRecords: () => void }).__emitReplayRecords())
  await expect(page.getByText('completed', { exact: true })).toBeVisible()
  await expect(page.getByText('3 / 3 replayed revisions')).toBeVisible()
  await expect(page.getByText('2 latest persisted candles')).toBeVisible()
})
