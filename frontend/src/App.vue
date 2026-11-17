<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'

import MarketChart from './components/MarketChart.vue'
import {
  applyDashboardEvent,
  createDashboardState,
  dataAgeSeconds,
  latestCandle,
  orderedCandles,
  type DashboardEvent,
  type FeedStatus,
} from './marketState'

type ChartController = InstanceType<typeof MarketChart>

const dashboard = reactive(createDashboardState())
const chart = ref<ChartController | null>(null)
const now = ref(Date.now())
let socket: WebSocket | undefined
let reconnectTimer: number | undefined
let ageTimer: number | undefined

const candles = computed(() => orderedCandles(dashboard))
const latest = computed(() => latestCandle(dashboard))
const displaySourceTime = computed(
  () => dashboard.feedStatus.last_source_time_utc ?? latest.value?.source_time_utc ?? null,
)
const displayReceiptTime = computed(
  () => dashboard.feedStatus.last_receipt_time_utc ?? latest.value?.received_at_utc ?? null,
)
const ageSeconds = computed(() =>
  dataAgeSeconds(
    {
      ...dashboard.feedStatus,
      last_source_time_utc: displaySourceTime.value,
      last_receipt_time_utc: displayReceiptTime.value,
    },
    now.value,
  ),
)
const isAttentionState = computed(() =>
  ['stale', 'unavailable', 'reconnecting'].includes(dashboard.feedStatus.state),
)
const statusLabel = computed(() => dashboard.feedStatus.state.replace('_', ' '))

function localWebSocketUrl(): string {
  const configured = import.meta.env.VITE_BACKEND_WS_URL as string | undefined
  if (configured) return configured
  const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${window.location.hostname}:8000/ws/market/AAPL`
}

function reconnectingStatus(detail: string): FeedStatus {
  return {
    ...dashboard.feedStatus,
    state: 'reconnecting',
    observed_at_utc: new Date().toISOString(),
    detail,
  }
}

function applyEvent(event: DashboardEvent): void {
  const change = applyDashboardEvent(dashboard, event)
  if (change === 'snapshot' || change === 'reconcile') {
    chart.value?.setCandles(candles.value)
  } else if (change === 'incremental' && event.type === 'candle') {
    chart.value?.updateLatestCandle(event.candle)
  }
}

function connect(): void {
  window.clearTimeout(reconnectTimer)
  socket?.close()
  socket = new WebSocket(localWebSocketUrl())
  socket.addEventListener('open', () => {
    dashboard.websocketConnected = true
  })
  socket.addEventListener('message', (message) => {
    try {
      applyEvent(JSON.parse(String(message.data)) as DashboardEvent)
    } catch {
      applyDashboardEvent(dashboard, {
        type: 'feed_status',
        status: reconnectingStatus('The dashboard received an invalid event and will reconnect.'),
      })
    }
  })
  socket.addEventListener('close', () => {
    dashboard.websocketConnected = false
    applyDashboardEvent(dashboard, {
      type: 'feed_status',
      status: reconnectingStatus('Local dashboard connection closed; reconnecting.'),
    })
    reconnectTimer = window.setTimeout(connect, 2_000)
  })
  socket.addEventListener('error', () => socket?.close())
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
  connect()
  ageTimer = window.setInterval(() => {
    now.value = Date.now()
  }, 1_000)
})

onBeforeUnmount(() => {
  window.clearTimeout(reconnectTimer)
  window.clearInterval(ageTimer)
  socket?.close()
})
</script>

<template>
  <main class="page-shell">
    <section class="masthead">
      <div>
        <p class="eyebrow">Market Workstation · Assignment 4.1</p>
        <h1>{{ dashboard.symbol }} <span>· 1 minute</span></h1>
        <p class="subtitle">{{ dashboard.sourceLabel }} · local observational dashboard</p>
      </div>
      <div class="connection-chip" :class="{ connected: dashboard.websocketConnected }">
        {{ dashboard.websocketConnected ? 'Dashboard connected' : 'Dashboard reconnecting' }}
      </div>
    </section>

    <section class="status-grid" aria-label="Market feed details">
      <article class="status-card status-main" :class="`status-${dashboard.feedStatus.state}`">
        <span class="card-label">Feed status</span>
        <strong>{{ statusLabel }}</strong>
        <small>{{ dashboard.feedStatus.detail || 'Provider status received from the backend.' }}</small>
      </article>
      <article class="status-card">
        <span class="card-label">Data age</span>
        <strong>{{ formatAge(ageSeconds) }}</strong>
        <small>Measured from the latest backend receipt time when available.</small>
      </article>
      <article class="status-card">
        <span class="card-label">Latest source time</span>
        <strong class="timestamp">{{ formatTimestamp(displaySourceTime) }}</strong>
        <small>Timestamp reported by Yahoo Finance.</small>
      </article>
      <article class="status-card">
        <span class="card-label">Latest receipt time</span>
        <strong class="timestamp">{{ formatTimestamp(displayReceiptTime) }}</strong>
        <small>UTC event receipt time at the local backend.</small>
      </article>
    </section>

    <section v-if="isAttentionState" class="feed-alert" role="alert">
      <strong>{{ dashboard.feedStatus.state === 'unavailable' ? 'Feed unavailable' : 'Feed needs attention' }}.</strong>
      The chart shows the latest persisted values; it is not claiming that they are live.
    </section>

    <section class="chart-panel">
      <div class="chart-heading">
        <div>
          <p class="eyebrow">Persisted Yahoo historical context</p>
          <h2>Price and volume</h2>
        </div>
        <p class="provisional-note">
          <span class="provisional-dot"></span>
          Active candle: {{ latest?.is_complete ? 'final' : 'provisional' }}. A candle is finalized after a newer one-minute interval arrives.
        </p>
      </div>
      <MarketChart ref="chart" />
      <p v-if="candles.length === 0" class="empty-state">Waiting for persisted Yahoo historical context or a live update.</p>
      <footer class="chart-footer">
        <span>{{ candles.length }} latest persisted candles</span>
        <span v-if="latest">Latest revision {{ latest.revision }} · {{ latest.is_complete ? 'complete' : 'provisional' }}</span>
      </footer>
    </section>

    <p class="disclaimer">
      This coursework dashboard is observational only. Yahoo Finance data can be delayed, revised, stale, or unavailable; it is not trading advice.
    </p>
  </main>
</template>
