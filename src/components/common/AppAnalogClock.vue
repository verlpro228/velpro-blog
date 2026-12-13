<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { usePreferredReducedMotion } from '@vueuse/core'

const preferredReducedMotion = usePreferredReducedMotion()
const now = ref(new Date())

let rafId = 0
let timerId = 0

// 12 个刻度：3/6/9/12 点方向为主刻度，其余为短刻度
const ticks = Array.from({ length: 12 }, (_, index) => {
  const angle = (index * 30 * Math.PI) / 180
  const inner = index % 3 === 0 ? 38 : 41.5
  const outer = 45

  return {
    x1: 50 + Math.sin(angle) * inner,
    y1: 50 - Math.cos(angle) * inner,
    x2: 50 + Math.sin(angle) * outer,
    y2: 50 - Math.cos(angle) * outer,
    major: index % 3 === 0,
  }
})

const seconds = computed(() => now.value.getSeconds() + now.value.getMilliseconds() / 1000)
const minutes = computed(() => now.value.getMinutes() + seconds.value / 60)
const hours = computed(() => (now.value.getHours() % 12) + minutes.value / 60)

const secondDeg = computed(() => seconds.value * 6)
const minuteDeg = computed(() => minutes.value * 6)
const hourDeg = computed(() => hours.value * 30)

const digitalTime = computed(() => {
  const pad = (value: number) => String(value).padStart(2, '0')
  return `${pad(now.value.getHours())}:${pad(now.value.getMinutes())}:${pad(now.value.getSeconds())}`
})

function stop() {
  if (rafId) {
    cancelAnimationFrame(rafId)
    rafId = 0
  }

  if (timerId) {
    window.clearInterval(timerId)
    timerId = 0
  }
}

function start() {
  stop()

  // 系统开启“减少动态效果”时不做平滑扫动，降级为每秒跳动
  if (preferredReducedMotion.value === 'reduce') {
    timerId = window.setInterval(() => {
      now.value = new Date()
    }, 1000)
    return
  }

  const loop = () => {
    now.value = new Date()
    rafId = requestAnimationFrame(loop)
  }

  rafId = requestAnimationFrame(loop)
}

function handleVisibilityChange() {
  if (document.hidden) {
    stop()
    return
  }

  start()
}

watch(preferredReducedMotion, () => start())

onMounted(() => {
  start()
  document.addEventListener('visibilitychange', handleVisibilityChange)
})

onBeforeUnmount(() => {
  stop()
  document.removeEventListener('visibilitychange', handleVisibilityChange)
})
</script>

<template>
  <div
    class="app-analog-clock group relative ml-1.5 hidden h-12 w-12 shrink-0 lg:block"
    role="img"
    :aria-label="`当前时间 ${digitalTime}`"
  >
    <div
      class="h-full w-full rounded-full border border-[var(--color-border)] bg-[var(--color-surface)] shadow-sm backdrop-blur transition duration-200 group-hover:border-[var(--color-primary)] group-hover:shadow-md"
    >
      <svg viewBox="0 0 100 100" class="h-full w-full" aria-hidden="true">
        <g stroke="var(--color-text-subtle)" stroke-linecap="round">
          <line
            v-for="(tick, index) in ticks"
            :key="index"
            :x1="tick.x1"
            :y1="tick.y1"
            :x2="tick.x2"
            :y2="tick.y2"
            :stroke-width="tick.major ? 2.6 : 1.2"
            :opacity="tick.major ? 0.65 : 0.35"
          />
        </g>

        <g :transform="`rotate(${hourDeg} 50 50)`">
          <line
            x1="50"
            y1="54"
            x2="50"
            y2="31"
            stroke="var(--color-text-strong)"
            stroke-width="4.2"
            stroke-linecap="round"
          />
        </g>

        <g :transform="`rotate(${minuteDeg} 50 50)`">
          <line
            x1="50"
            y1="56"
            x2="50"
            y2="21"
            stroke="var(--color-text)"
            stroke-width="2.8"
            stroke-linecap="round"
          />
        </g>

        <g :transform="`rotate(${secondDeg} 50 50)`">
          <line
            x1="50"
            y1="58"
            x2="50"
            y2="15"
            stroke="var(--color-primary)"
            stroke-width="1.5"
            stroke-linecap="round"
          />
        </g>

        <circle cx="50" cy="50" r="3.2" fill="var(--color-primary)" />
        <circle cx="50" cy="50" r="1.3" fill="var(--color-bg-secondary)" />
      </svg>
    </div>

    <span
      class="pointer-events-none absolute left-1/2 top-full z-20 mt-2 -translate-x-1/2 whitespace-nowrap rounded-full border border-[var(--color-border)] bg-[var(--color-bg-secondary)] px-2.5 py-1 text-[11px] font-medium tabular-nums text-[var(--color-text-muted)] opacity-0 shadow-lg transition-opacity duration-150 group-hover:opacity-100"
    >
      {{ digitalTime }}
    </span>
  </div>
</template>
