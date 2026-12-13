<script setup lang="ts">
import { ref } from 'vue'
import { onClickOutside } from '@vueuse/core'
import {
  FONT_SIZE_OPTIONS,
  LINE_HEIGHT_OPTIONS,
  WIDTH_OPTIONS,
  useReadingSettings,
} from '@/hooks/useReadingSettings'

const { settings, setFontSize, setLineHeight, setWidth, reset } = useReadingSettings()

const wrapperRef = ref<HTMLElement | null>(null)
const isOpen = ref(false)

onClickOutside(wrapperRef, () => {
  isOpen.value = false
})

function toggle() {
  isOpen.value = !isOpen.value
}

function chooseFontSize(size: number) {
  setFontSize(size)
}

function chooseLineHeight(value: number) {
  setLineHeight(value)
}

function chooseWidth(value: (typeof WIDTH_OPTIONS)[number]['value']) {
  setWidth(value)
}

function handleReset() {
  reset()
}
</script>

<template>
  <div ref="wrapperRef" class="relative">
    <button
      type="button"
      class="knowledge-export-trigger inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:bg-white hover:text-slate-900"
      :aria-expanded="isOpen"
      aria-haspopup="dialog"
      title="调整字号、行距与版心宽度"
      @click="toggle"
    >
      <span class="text-[13px] font-semibold leading-none">Aa</span>
      <span>排版</span>
    </button>

    <Transition name="knowledge-export-fade">
      <div
        v-if="isOpen"
        class="knowledge-reading-settings absolute right-0 top-full z-20 mt-2 w-[268px] rounded-2xl border border-slate-200 bg-white p-4 shadow-lg shadow-slate-200/60"
        role="dialog"
        aria-label="阅读排版设置"
      >
        <div class="flex items-center justify-between">
          <p class="text-xs font-semibold text-slate-700">字号</p>
          <span class="text-[11px] tabular-nums text-slate-400">{{ settings.fontSize }}px</span>
        </div>
        <div class="mt-2 grid grid-cols-6 gap-1">
          <button
            v-for="size in FONT_SIZE_OPTIONS"
            :key="size"
            type="button"
            class="rounded-lg border py-1.5 text-[11px] tabular-nums transition"
            :class="
              settings.fontSize === size
                ? 'border-[#0891b2]/30 bg-[#0891b2]/10 font-semibold text-[#0891b2]'
                : 'border-slate-200 bg-slate-50 text-slate-500 hover:border-slate-300 hover:text-slate-800'
            "
            @click="chooseFontSize(size)"
          >
            {{ size }}
          </button>
        </div>

        <p class="mt-4 text-xs font-semibold text-slate-700">行距</p>
        <div class="mt-2 grid grid-cols-3 gap-1">
          <button
            v-for="option in LINE_HEIGHT_OPTIONS"
            :key="option.value"
            type="button"
            class="rounded-lg border py-1.5 text-[11px] transition"
            :class="
              settings.lineHeight === option.value
                ? 'border-[#0891b2]/30 bg-[#0891b2]/10 font-semibold text-[#0891b2]'
                : 'border-slate-200 bg-slate-50 text-slate-500 hover:border-slate-300 hover:text-slate-800'
            "
            @click="chooseLineHeight(option.value)"
          >
            {{ option.label }}
          </button>
        </div>

        <p class="mt-4 text-xs font-semibold text-slate-700">版心宽度</p>
        <div class="mt-2 grid grid-cols-3 gap-1">
          <button
            v-for="option in WIDTH_OPTIONS"
            :key="option.value"
            type="button"
            class="rounded-lg border py-1.5 text-[11px] transition"
            :class="
              settings.width === option.value
                ? 'border-[#0891b2]/30 bg-[#0891b2]/10 font-semibold text-[#0891b2]'
                : 'border-slate-200 bg-slate-50 text-slate-500 hover:border-slate-300 hover:text-slate-800'
            "
            @click="chooseWidth(option.value)"
          >
            {{ option.label }}
          </button>
        </div>

        <button
          type="button"
          class="mt-4 w-full rounded-lg border border-slate-200 bg-white py-1.5 text-[11px] font-medium text-slate-500 transition hover:border-slate-300 hover:text-slate-800"
          @click="handleReset"
        >
          恢复默认
        </button>
      </div>
    </Transition>
  </div>
</template>
