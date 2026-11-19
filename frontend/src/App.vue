<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'

import MarketChart from './components/MarketChart.vue'
import {
  applyDashboardEvent,
  applyReplayEvent,
  createDashboardState,
  createReplayState,
  dataAgeSeconds,
  latestCandle,
  orderedCandles,
  type CandleRecord,
  type DashboardEvent,
  type FeedStatus,
  type ReplayEvent,
  type ReplaySpeed,
} from './marketState'

type ChartController = InstanceType<typeof MarketChart>
type ViewMode = 'live' | 'replay'

const liveDashboard = reactive(createDashboardState())
const replayDashboard = reactive(createDashboardState())
const replay = reactive(createReplayState())
const chart = ref<ChartController | null>(null)
const viewMode = ref<ViewMode>('live')
const now = ref(Date.now())
let liveSocket: WebSocket | undefined
let replaySocket: WebSocket | undefined
let reconnectTimer: number | undefined
let ageTimer: number | undefined

const isReplayMode = computed(() => viewMode.value === 'replay')
const activeDashboard = computed(() => (isReplayMode.value ? replayDashboard : liveDashboard))
const candles = computed(() => orderedCandles(activeDashboard.value))
const latest = computed(() => latestCandle(activeDashboard.value))
const displaySourceTime = computed(
  () => activeDashboard.value.feedStatus.last_source_time_utc ?? latest.value?.source_time_utc ?? null,
)
const displayReceiptTime = computed(
  () => activeDashboard.value.feedStatus.last_receipt_time_utc ?? latest.value?.received_at_utc ?? null,
)
const ageSeconds = computed(() =>
  dataAgeSeconds(
    {
      ...liveDashboard.feedStatus,
      last_source_time_utc: displaySourceTime.value,
      last_receipt_time_utc: displayReceiptTime.value,
    },
    now.value,
  ),
)
const isAttentionState = computed(
  () => !isReplayMode.value && ['stale', 'unavailable', 'reconnecting'].includes(liveDashboard.feedStatus.state),
)
const statusLabel = computed(() => liveDashboard.feedStatus.state.replace('_', ' '))
const activeConnected = computed(() =>
  isReplayMode.value ? replayDashboard.websocketConnected : liveDashboard.websocketConnected,
)
const connectionLabel = computed(() => {
  if (isReplayMode.value) return activeConnected.value ? 'Replay connected' : 'Replay disconnected'
  return activeConnected.value ? 'Dashboard connected' : 'Dashboard reconnecting'
})

function localWebSocketUrl(): string {
  const configured = import.meta.env.VITE_BACKEND_WS_URL as string | undefined
  if (configured) return configured
  const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${window.location.hostname}:8000/ws/market/AAPL`
}

function replayWebSocketUrl(): string {
  const configured = import.meta.env.VITE_BACKEND_WS_URL as string | undefined
  if (configured) return configured.replace(/\/ws\/market\/[^/]+$/, '/ws/replay/AAPL')
  const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${window.location.hostname}:8000/ws/replay/AAPL`
}

function reconnectingStatus(detail: string): FeedStatus {
  return {
    ...liveDashboard.feedStatus,
    state: 'reconnecting',
    observed_at_utc: new Date().toISOString(),
    detail,
  }
}

function redrawFor(change: string, candle?: CandleRecord): void {
  if (change === 'snapshot' || change === 'reconcile') {
    chart.value?.setCandles(candles.value)
  } else if (change === 'incremental' && candle) {
    chart.value?.updateLatestCandle(candle)
  }
}

function applyLiveEvent(event: DashboardEvent): void {
  const change = applyDashboardEvent(liveDashboard, event)
  if (viewMode.value !== 'live') return
  redrawFor(change, event.type === 'candle' ? event.candle : undefined)
}

function applyReplayMessage(event: ReplayEvent): void {
  const change = applyReplayEvent(replayDashboard, replay, event)
  if (viewMode.value !== 'replay') return
  redrawFor(change, event.type === 'replay_candle' ? event.candle : undefined)
}

function connectLive(): void {
  window.clearTimeout(reconnectTimer)
  liveSocket?.close()
  liveSocket = new WebSocket(localWebSocketUrl())
  liveSocket.addEventListener('open', () => {
    liveDashboard.websocketConnected = true
  })
  liveSocket.addEventListener('message', (message) => {
    try {
      applyLiveEvent(JSON.parse(String(message.data)) as DashboardEvent)
    } catch {
      applyDashboardEvent(liveDashboard, {
        type: 'feed_status',
        status: reconnectingStatus('The dashboard received an invalid event and will reconnect.'),
      })
    }
  })
  liveSocket.addEventListener('close', () => {
    liveDashboard.websocketConnected = false
    applyDashboardEvent(liveDashboard, {
      type: 'feed_status',
      status: reconnectingStatus('Local dashboard connection closed; reconnecting.'),
    })
    reconnectTimer = window.setTimeout(connectLive, 2_000)
  })
  liveSocket.addEventListener('error', () => liveSocket?.close())
}

function connectReplay(): void {
  if (replaySocket?.readyState === WebSocket.OPEN || replaySocket?.readyState === WebSocket.CONNECTING) return
  replaySocket = new WebSocket(replayWebSocketUrl())
  replaySocket.addEventListener('open', () => {
    replayDashboard.websocketConnected = true
  })
  replaySocket.addEventListener('message', (message) => {
    try {
      applyReplayMessage(JSON.parse(String(message.data)) as ReplayEvent)
    } catch {
      replay.detail = 'The replay connection received an invalid event. Reopen replay before starting it.'
    }
  })
  replaySocket.addEventListener('close', () => {
    replayDashboard.websocketConnected = false
    if (replay.playback !== 'completed') {
      replay.detail = 'Replay connection closed. Reopen replay before continuing.'
    }
  })
  replaySocket.addEventListener('error', () => replaySocket?.close())
}

function sendReplayControl(action: 'start' | 'pause' | 'reset'): void {
  if (replaySocket?.readyState !== WebSocket.OPEN) {
    replay.detail = 'Replay is connecting. Start is available once the local replay connection is ready.'
    connectReplay()
    return
  }
  replaySocket.send(
    JSON.stringify({
      type: 'replay_control',
      action,
      ...(action === 'start' ? { speed: replay.speed } : {}),
    }),
  )
}

function selectReplaySpeed(speed: number): void {
  if (speed !== 1 && speed !== 5 && speed !== 20) return
  replay.speed = speed as ReplaySpeed
  if (replay.playback === 'running') sendReplayControl('start')
}

async function selectView(mode: ViewMode): Promise<void> {
  viewMode.value = mode
  if (mode === 'replay') connectReplay()
  await nextTick()
  chart.value?.setCandles(candles.value)
}

function formatTimestamp(timestamp: string | null): string {
  if (!timestamp) return 'Not received yet'
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    second: '2-digit',
    timeZoneName: 'short',
  }).format(new Date(timestamp))
}

function formatAge(seconds: number | null): string {
  if (seconds === null) return 'Waiting for a timestamp'
  if (seconds < 60) return `${seconds}s ago`
  return `${Math.floor(seconds / 60)}m ${seconds % 60}s ago`
}

onMounted(async () => {
  await nextTick()
  chart.value?.setCandles(candles.value)
  connectLive()
  ageTimer = window.setInterval(() => {
    now.value = Date.now()
  }, 1_000)
})

onBeforeUnmount(() => {
  window.clearTimeout(reconnectTimer)
  window.clearInterval(ageTimer)
  liveSocket?.close()
  replaySocket?.close()
})
</script>

<template>
  <main class="page-shell">
    <section class="masthead">
      <div>
        <p class="eyebrow">Market Workstation · Assignment 4.1</p>
        <h1>{{ activeDashboard.symbol }} <span>· 1 minute</span></h1>
        <p class="subtitle">
          {{ isReplayMode ? 'Persisted SQLite observation replay · not live data' : `${activeDashboard.sourceLabel} · local observational dashboard` }}
        </p>
      </div>
      <div class="connection-chip" :class="{ connected: activeConnected }">
        {{ connectionLabel }}
      </div>
    </section>

    <section class="mode-controls" aria-label="Dashboard data mode">
      <button type="button" :class="{ selected: !isReplayMode }" :aria-pressed="!isReplayMode" @click="selectView('live')">Live dashboard</button>
      <button type="button" :class="{ selected: isReplayMode }" :aria-pressed="isReplayMode" @click="selectView('replay')">Replay persisted data</button>
    </section>

    <section v-if="isReplayMode" class="replay-controls" aria-label="Replay controls">
      <div>
        <span class="card-label">Replay speed</span>
        <div class="button-row">
          <button v-for="speed in [1, 5, 20]" :key="speed" type="button" :class="{ selected: replay.speed === speed }" :aria-pressed="replay.speed === speed" @click="selectReplaySpeed(speed)">{{ speed }}×</button>
        </div>
      </div>
      <div>
        <span class="card-label">Playback</span>
        <div class="button-row">
          <button type="button" :disabled="!replayDashboard.websocketConnected" @click="sendReplayControl('start')">Start</button>
          <button type="button" :disabled="!replayDashboard.websocketConnected" @click="sendReplayControl('pause')">Pause</button>
          <button type="button" :disabled="!replayDashboard.websocketConnected" @click="sendReplayControl('reset')">Reset</button>
        </div>
      </div>
      <p>{{ replay.cursor }} / {{ replay.total }} stored observation revisions</p>
    </section>

    <section class="status-grid" aria-label="Market feed details">
      <article class="status-card status-main" :class="isReplayMode ? 'status-replay' : `status-${liveDashboard.feedStatus.state}`">
        <span class="card-label">{{ isReplayMode ? 'Replay state' : 'Feed status' }}</span>
        <strong>{{ isReplayMode ? replay.playback : statusLabel }}</strong>
        <small>{{ isReplayMode ? replay.detail : liveDashboard.feedStatus.detail || 'Provider status received from the backend.' }}</small>
      </article>
      <article class="status-card">
        <span class="card-label">{{ isReplayMode ? 'Recorded receipt time' : 'Data age' }}</span>
        <strong :class="{ timestamp: isReplayMode }">{{ isReplayMode ? formatTimestamp(displayReceiptTime) : formatAge(ageSeconds) }}</strong>
        <small>{{ isReplayMode ? 'Original local receipt timestamp preserved from SQLite.' : 'Measured from the latest backend receipt time when available.' }}</small>
      </article>
      <article class="status-card">
        <span class="card-label">Latest source time</span>
        <strong class="timestamp">{{ formatTimestamp(displaySourceTime) }}</strong>
        <small>Original timestamp reported by Yahoo Finance.</small>
      </article>
      <article class="status-card">
        <span class="card-label">Latest receipt time</span>
        <strong class="timestamp">{{ formatTimestamp(displayReceiptTime) }}</strong>
        <small>Original UTC event receipt time at the local backend.</small>
      </article>
    </section>

    <section v-if="isReplayMode" class="replay-alert" role="status">
      <strong>Replay mode.</strong> These are stored observation revisions in original receipt-time order, not a live Yahoo Finance feed.
    </section>
    <section v-else-if="isAttentionState" class="feed-alert" role="alert">
      <strong>{{ liveDashboard.feedStatus.state === 'unavailable' ? 'Feed unavailable' : 'Feed needs attention' }}.</strong>
      The chart shows the latest persisted values; it is not claiming that they are live.
    </section>

    <section class="chart-panel">
      <div class="chart-heading">
        <div>
          <p class="eyebrow">{{ isReplayMode ? 'Persisted observation replay' : 'Persisted Yahoo historical context' }}</p>
          <h2>Price and volume</h2>
        </div>
        <p class="provisional-note">
          <span class="provisional-dot"></span>
          Active candle: {{ latest?.is_complete ? 'final' : 'provisional' }}. A candle is finalized after a newer one-minute interval arrives.
        </p>
      </div>
      <MarketChart ref="chart" />
      <p v-if="candles.length === 0" class="empty-state">{{ isReplayMode ? 'Choose Start to play persisted observation revisions.' : 'Waiting for persisted Yahoo historical context or a live update.' }}</p>
      <footer class="chart-footer">
        <span>{{ candles.length }} latest persisted candles</span>
        <span v-if="isReplayMode">{{ replay.cursor }} / {{ replay.total }} replayed revisions</span>
        <span v-else-if="latest">Latest revision {{ latest.revision }} · {{ latest.is_complete ? 'complete' : 'provisional' }}</span>
      </footer>
    </section>

    <p class="disclaimer">
      This coursework dashboard is observational only. Yahoo Finance data can be delayed, revised, stale, or unavailable; it is not trading advice.
    </p>
  </main>
</template>
