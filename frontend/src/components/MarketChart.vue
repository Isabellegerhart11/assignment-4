<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import {
  CandlestickSeries,
  ColorType,
  createChart,
  HistogramSeries,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'

import type { CandleRecord } from '../marketState'

const host = ref<HTMLDivElement | null>(null)
let chart: IChartApi | undefined
let candleSeries: ISeriesApi<'Candlestick'> | undefined
let volumeSeries: ISeriesApi<'Histogram'> | undefined
let resizeObserver: ResizeObserver | undefined

function chartTime(timestamp: string): UTCTimestamp {
  return Math.floor(Date.parse(timestamp) / 1000) as UTCTimestamp
}

function setCandles(candles: CandleRecord[]): void {
  if (!candleSeries || !volumeSeries) return
  const ordered = [...candles].sort((left, right) =>
    left.candle_start_at_utc.localeCompare(right.candle_start_at_utc),
  )
  candleSeries.setData(
    ordered.map((candle) => ({
      time: chartTime(candle.candle_start_at_utc),
      open: Number(candle.open),
      high: Number(candle.high),
      low: Number(candle.low),
      close: Number(candle.close),
    })),
  )
  volumeSeries.setData(
    ordered.map((candle) => ({
      time: chartTime(candle.candle_start_at_utc),
      value: Number(candle.volume),
      color: Number(candle.close) >= Number(candle.open) ? '#22c55e88' : '#fb718588',
    })),
  )
  chart?.timeScale().fitContent()
}

function updateLatestCandle(candle: CandleRecord): void {
  if (!candleSeries || !volumeSeries) return
  candleSeries.update({
    time: chartTime(candle.candle_start_at_utc),
    open: Number(candle.open),
    high: Number(candle.high),
    low: Number(candle.low),
    close: Number(candle.close),
  })
  volumeSeries.update({
    time: chartTime(candle.candle_start_at_utc),
    value: Number(candle.volume),
    color: Number(candle.close) >= Number(candle.open) ? '#22c55e88' : '#fb718588',
  })
}

defineExpose({ setCandles, updateLatestCandle })

onMounted(() => {
  if (!host.value) return
  chart = createChart(host.value, {
    autoSize: true,
    layout: {
      background: { type: ColorType.Solid, color: '#101827' },
      textColor: '#dbeafe',
      fontFamily: 'Inter, ui-sans-serif, system-ui, sans-serif',
    },
    grid: {
      vertLines: { color: '#1f2a3b' },
      horzLines: { color: '#1f2a3b' },
    },
    rightPriceScale: { borderColor: '#334155' },
    timeScale: { borderColor: '#334155', timeVisible: true, secondsVisible: false },
  })
  candleSeries = chart.addSeries(CandlestickSeries, {
    upColor: '#38bdf8',
    downColor: '#fb7185',
    borderVisible: false,
    wickUpColor: '#7dd3fc',
    wickDownColor: '#fda4af',
  })
  volumeSeries = chart.addSeries(HistogramSeries, {
    priceFormat: { type: 'volume' },
    priceScaleId: '',
  })
  volumeSeries.priceScale().applyOptions({
    scaleMargins: { top: 0.78, bottom: 0 },
  })
  resizeObserver = new ResizeObserver(() => chart?.applyOptions({ width: host.value?.clientWidth ?? 0 }))
  resizeObserver.observe(host.value)
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  chart?.remove()
})
</script>

<template>
  <div ref="host" class="market-chart" aria-label="Candlestick and volume chart"></div>
</template>

<style scoped>
.market-chart {
  height: min(60vh, 520px);
  min-height: 340px;
  width: 100%;
}
</style>
