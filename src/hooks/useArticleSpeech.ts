import { onBeforeUnmount, ref } from 'vue'

export type SpeechStatus = 'idle' | 'playing' | 'paused'

export function useArticleSpeech() {
  const supported =
    typeof window !== 'undefined' &&
    'speechSynthesis' in window &&
    typeof SpeechSynthesisUtterance !== 'undefined'

  const status = ref<SpeechStatus>('idle')

  let chunks: string[] = []
  let index = 0
  // 每次开始/停止递增，旧语音的 onend 回调据此忽略，避免停止后继续朗读
  let generation = 0

  // 长文本分片：Chrome 对超长 utterance 容易提前中断，按句子切成约 180 字一段
  function splitIntoChunks(text: string, maxLength = 180): string[] {
    const normalized = text.replace(/\s+/g, ' ').trim()
    const sentences = normalized.match(/[^。！？!?；;.\n]+[。！？!?；;.\n]?/g) ?? [normalized]
    const result: string[] = []
    let current = ''

    for (const sentence of sentences) {
      const next = sentence.trim()

      if (!next) {
        continue
      }

      if (current && current.length + next.length > maxLength) {
        result.push(current)
        current = next
      } else {
        current += next
      }
    }

    if (current) {
      result.push(current)
    }

    return result
  }

  function speakNext(gen: number) {
    if (!supported || gen !== generation) {
      return
    }

    if (index >= chunks.length) {
      status.value = 'idle'
      return
    }

    const utterance = new SpeechSynthesisUtterance(chunks[index])
    index += 1
    utterance.lang = 'zh-CN'
    utterance.rate = 1
    utterance.pitch = 1
    utterance.onend = () => speakNext(gen)
    utterance.onerror = () => {
      if (gen === generation) {
        status.value = 'idle'
      }
    }

    window.speechSynthesis.speak(utterance)
  }

  function stop() {
    if (!supported) {
      return
    }

    generation += 1
    chunks = []
    index = 0
    window.speechSynthesis.cancel()
    status.value = 'idle'
  }

  function start(text: string) {
    if (!supported || !text.trim()) {
      return false
    }

    stop()

    const gen = generation
    chunks = splitIntoChunks(text)
    index = 0
    status.value = 'playing'
    speakNext(gen)
    return true
  }

  function pause() {
    if (!supported || status.value !== 'playing') {
      return
    }

    window.speechSynthesis.pause()
    status.value = 'paused'
  }

  function resume() {
    if (!supported || status.value !== 'paused') {
      return
    }

    window.speechSynthesis.resume()
    status.value = 'playing'
  }

  function toggle(text: string) {
    if (status.value === 'playing') {
      pause()
      return
    }

    if (status.value === 'paused') {
      resume()
      return
    }

    start(text)
  }

  onBeforeUnmount(() => {
    stop()
  })

  return {
    supported,
    status,
    start,
    pause,
    resume,
    stop,
    toggle,
  }
}
