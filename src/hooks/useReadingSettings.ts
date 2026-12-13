import { computed, ref } from 'vue'
import { STORAGE_KEYS } from '@/constants/app'
import { getLocalStorage, setLocalStorage } from '@/utils/storage'

export type ReadingWidth = 'narrow' | 'standard' | 'wide'

interface ReadingSettings {
  fontSize: number
  lineHeight: number
  width: ReadingWidth
}

export const FONT_SIZE_OPTIONS = [14, 15, 16, 17, 18, 20] as const
export const LINE_HEIGHT_OPTIONS = [
  { value: 1.6, label: '紧凑' },
  { value: 1.85, label: '标准' },
  { value: 2, label: '宽松' },
] as const
export const WIDTH_OPTIONS: Array<{ value: ReadingWidth; label: string }> = [
  { value: 'narrow', label: '窄' },
  { value: 'standard', label: '标准' },
  { value: 'wide', label: '宽' },
]

const DEFAULTS: ReadingSettings = {
  fontSize: 16,
  lineHeight: 1.85,
  width: 'standard',
}

const WIDTH_MAP: Record<ReadingWidth, string> = {
  narrow: '760px',
  standard: '1024px',
  wide: '100%',
}

const stored = getLocalStorage<Partial<ReadingSettings> | null>(STORAGE_KEYS.readingSettings, null)
const settings = ref<ReadingSettings>({ ...DEFAULTS, ...(stored ?? {}) })

function persist() {
  setLocalStorage(STORAGE_KEYS.readingSettings, settings.value)
}

export function useReadingSettings() {
  const contentStyle = computed(() => ({
    fontSize: `${settings.value.fontSize}px`,
    lineHeight: String(settings.value.lineHeight),
  }))

  // 版心宽度作用在整张文章卡片上，窄屏时仍由 w-full 撑满
  const articleStyle = computed(() => ({
    maxWidth: WIDTH_MAP[settings.value.width],
    marginLeft: 'auto',
    marginRight: 'auto',
  }))

  function setFontSize(fontSize: number) {
    settings.value = { ...settings.value, fontSize }
    persist()
  }

  function setLineHeight(lineHeight: number) {
    settings.value = { ...settings.value, lineHeight }
    persist()
  }

  function setWidth(width: ReadingWidth) {
    settings.value = { ...settings.value, width }
    persist()
  }

  function reset() {
    settings.value = { ...DEFAULTS }
    persist()
  }

  return {
    settings,
    contentStyle,
    articleStyle,
    setFontSize,
    setLineHeight,
    setWidth,
    reset,
  }
}
