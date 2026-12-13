<script lang="ts">
// 导航意图必须放在模块级：BaseLayout 用 :key="route.fullPath" 渲染路由视图，
// 每次切文都会销毁/新建组件实例，组件级变量会随旧实例丢失（selectDoc 置位的意图传不到新实例的 watcher）
let pendingTopScroll = false
</script>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useDebounceFn, onClickOutside } from '@vueuse/core'
import AppEmptyState from '@/components/common/AppEmptyState.vue'
import AppSkeletonLines from '@/components/common/AppSkeletonLines.vue'
import ProgressBar from '@/components/common/ProgressBar.vue'
import DocComments from '@/components/knowledge/DocComments.vue'
import DocFooterNav from '@/components/knowledge/DocFooterNav.vue'
import DocToc from '@/components/knowledge/DocToc.vue'
import KnowledgeArticleList from '@/components/knowledge/KnowledgeArticleList.vue'
import KnowledgeLightbox from '@/components/knowledge/KnowledgeLightbox.vue'
import KnowledgeReadingCard from '@/components/knowledge/KnowledgeReadingCard.vue'
import ReadingSettingsPanel from '@/components/knowledge/ReadingSettingsPanel.vue'
import { useArticleSpeech } from '@/hooks/useArticleSpeech'
import { useAsyncMarkdown } from '@/hooks/useAsyncMarkdown'
import { useKnowledgeSearch } from '@/hooks/useKnowledgeSearch'
import { useReadingProgress } from '@/hooks/useReadingProgress'
import { useReadingSettings } from '@/hooks/useReadingSettings'
import { useDocsStore } from '@/store/modules/docs'
import { useReadingStore } from '@/store/modules/reading'
import { useAiSummary } from '@/hooks/useAiSummary'
import { APP_NAME, SITE_DESCRIPTION } from '@/constants/app'
import { showToast } from '@/utils/toast'
import { setMeta, setMetaProperty } from '@/utils/meta'
import { extractToc } from '@/utils/markdown'
import { estimateReadingMinutes } from '@/utils/readingTime'
import {
  exportDocAsJson,
  exportDocAsMarkdown,
  exportDocAsPdf,
  type DocExportFormat,
} from '@/utils/docExport'

const docsStore = useDocsStore()
const readingStore = useReadingStore()
const route = useRoute()
const router = useRouter()
const articleContainerRef = ref<HTMLElement | null>(null)
const markdownBodyRef = ref<HTMLElement | null>(null)

const { contentStyle: readingContentStyle, articleStyle: readingArticleStyle } = useReadingSettings()
const {
  supported: speechSupported,
  status: speechStatus,
  toggle: toggleSpeech,
  stop: stopSpeech,
} = useArticleSpeech()

// 选中文字后浮出的「AI 解释」按钮位置（视口坐标）
const selectionAi = ref({ visible: false, text: '', x: 0, y: 0 })

function hideSelectionAi() {
  if (selectionAi.value.visible) {
    selectionAi.value.visible = false
  }
}

function extractSpeechText() {
  const root = markdownBodyRef.value

  if (!root) {
    return ''
  }

  // 代码块、表格读出来体验很差，朗读时剔除；行内代码保留
  const clone = root.cloneNode(true) as HTMLElement
  clone.querySelectorAll('pre, script, style, table').forEach((node) => node.remove())
  return (clone.innerText || clone.textContent || '').replace(/\n{3,}/g, '\n\n').trim()
}

function handleSpeechToggle() {
  const text = extractSpeechText()

  if (!text) {
    showToast('当前没有可朗读的内容', { type: 'info' })
    return
  }

  toggleSpeech(text)
}

function handleArticleMouseUp() {
  window.setTimeout(() => {
    const selection = window.getSelection()
    const text = selection?.toString().trim() ?? ''
    const root = markdownBodyRef.value
    const anchor = selection?.anchorNode
    const focus = selection?.focusNode

    if (
      !root ||
      !text ||
      text.length < 6 ||
      text.length > 800 ||
      !anchor ||
      !focus ||
      !root.contains(anchor) ||
      !root.contains(focus)
    ) {
      hideSelectionAi()
      return
    }

    const range = selection!.getRangeAt(0)
    const rect = range.getBoundingClientRect()

    if (!rect.width || !rect.height) {
      hideSelectionAi()
      return
    }

    selectionAi.value = {
      visible: true,
      text,
      x: Math.min(Math.max(rect.left + rect.width / 2, 80), window.innerWidth - 80),
      y: Math.max(52, rect.top),
    }
  }, 0)
}

function explainSelection() {
  const text = selectionAi.value.text
  hideSelectionAi()
  window.getSelection()?.removeAllRanges()

  if (text) {
    window.dispatchEvent(new CustomEvent('ai:explain', { detail: { text } }))
  }
}

// 阅读历史 / 收藏 / 进度以服务端为数据源：setup 阶段就发起拉取（首次接入会先把本机旧记录合并上报），
// 不要等到 onMounted，让侧栏尽早已服务端数据渲染
void readingStore.hydrate()

// ===== 文章独立 URL（/knowledge/:id）与 store 双向同步 =====
function readRouteDocId() {
  const id = route.params.id
  return typeof id === 'string' ? id : ''
}

// URL → store：直接访问 /knowledge/doc-xxx（分享链接、刷新、前进后退）时激活对应文章
// 滚动策略：无论以何种方式切到另一篇文章，正文渲染完成后一律回到文章顶部
watch(
  () => route.params.id,
  () => {
    const docId = readRouteDocId()

    if (docId && docId !== docsStore.activeDocId) {
      pendingTopScroll = true
      docsStore.setActiveDoc(docId)
    }
  },
  { immediate: true },
)

// store → URL：文章确定后补全地址栏，保证任何时刻链接都可分享。
// 用 replace 避免自动补全污染浏览器前进/后退历史。
// immediate 是必须的：activeDocId 被 pinia 持久化，刷新后它没有「变化」，
// 不加 immediate 时访问 /knowledge 不会把文章 id 补进地址栏。
watch(
  () => docsStore.activeDocId,
  (docId) => {
    if (route.name !== 'knowledge') {
      return
    }

    if (!docId) {
      // 搜索无结果等场景：清掉 URL 上的文章 id
      if (readRouteDocId()) {
        void router.replace({ name: 'knowledge' })
      }
      return
    }

    if (readRouteDocId() === docId) {
      return
    }

    void router.replace({ name: 'knowledge', params: { id: docId } })
  },
  { immediate: true },
)

// 显式点击文章走 push，保留浏览器前进/后退能力
function selectDoc(docId: string) {
  if (!docId || readRouteDocId() === docId) {
    return
  }

  pendingTopScroll = true
  void router.push({ name: 'knowledge', params: { id: docId } })
}

const exportWrapperRef = ref<HTMLElement | null>(null)
const isExportOpen = ref(false)

const exportOptions: Array<{ format: DocExportFormat; label: string; extension: string }> = [
  { format: 'markdown', label: 'Markdown 文档', extension: '.md' },
  { format: 'pdf', label: 'PDF 文档', extension: '.pdf' },
  { format: 'json', label: 'JSON 数据', extension: '.json' },
]

onClickOutside(exportWrapperRef, () => {
  isExportOpen.value = false
})

function toggleExportMenu() {
  isExportOpen.value = !isExportOpen.value
}

async function handleExport(format: DocExportFormat) {
  isExportOpen.value = false

  const doc = currentDoc.value

  if (!doc) {
    return
  }

  if (format === 'markdown') {
    exportDocAsMarkdown(doc)
    showToast(`已导出 Markdown：${doc.title}.md`, { type: 'success' })
    return
  }

  if (format === 'json') {
    exportDocAsJson(doc)
    showToast(`已导出 JSON：${doc.title}.json`, { type: 'success' })
    return
  }

  try {
    await exportDocAsPdf(doc, renderedContent.value)
    showToast(`已导出 PDF：${doc.title}.pdf`, { type: 'success' })
  }
  catch {
    showToast('PDF 导出失败，请重试', { type: 'error' })
  }
}

const currentDoc = computed(() => docsStore.currentDoc)
const markdownSource = computed(() => currentDoc.value?.content ?? '')

// ===== 分类筛选：只统计非空分类，空分类统一显示为「未分类」 =====
const activeCategory = ref('')

const categories = computed(() => {
  const counter = new Map<string, number>()

  for (const doc of docsStore.docs) {
    const name = doc.category?.trim()

    if (name) {
      counter.set(name, (counter.get(name) ?? 0) + 1)
    }
  }

  return [...counter.entries()]
    .sort((left, right) => right[1] - left[1])
    .map(([name, count]) => ({ name, count }))
})

const categorySource = computed(() =>
  activeCategory.value
    ? docsStore.docs.filter((doc) => (doc.category ?? '') === activeCategory.value)
    : docsStore.docs,
)

// 单篇文章页用文章标题与摘要覆盖站点级 meta，提升收录质量（后台/登录页由路由守卫设 noindex）
watch(
  currentDoc,
  (doc) => {
    if (!doc || route.name !== 'knowledge') {
      return
    }

    document.title = `${doc.title} | ${APP_NAME}`
    setMeta('description', doc.summary || SITE_DESCRIPTION)
    // 文章级 OG（服务端已注入，这里为真实浏览器二次补充，统一社交分享 meta）
    // 配图用站点固定位图：QQ/飞书/微信的分享卡片不认 SVG，必须是 jpg/png
    const baseUrl = window.location.origin
    setMetaProperty('og:type', 'article')
    setMetaProperty('og:site_name', APP_NAME)
    setMetaProperty('og:title', doc.title || APP_NAME)
    setMetaProperty('og:description', doc.summary || SITE_DESCRIPTION)
    setMetaProperty('og:url', `${baseUrl}/knowledge/${doc.id}`)
    setMetaProperty('og:image', `${baseUrl}/og-cover.jpg`)
    setMetaProperty('og:image:width', '1200')
    setMetaProperty('og:image:height', '630')
    setMetaProperty('article:published_time', doc.createTime || '')
    setMeta('twitter:card', 'summary_large_image')
    setMeta('twitter:title', doc.title || APP_NAME)
    setMeta('twitter:description', doc.summary || SITE_DESCRIPTION)
    setMeta('twitter:image', `${baseUrl}/og-cover.jpg`)
  },
  { immediate: true },
)

// ===== 社交分享：复制链接 / 系统分享 / QQ / 微信 / 飞书 / 钉钉 =====
const shareWrapperRef = ref<HTMLElement | null>(null)
const isShareOpen = ref(false)
const canNativeShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function'

const shareUrl = computed(() =>
  currentDoc.value ? `${window.location.origin}/knowledge/${currentDoc.value.id}` : window.location.href,
)

onClickOutside(shareWrapperRef, () => {
  isShareOpen.value = false
})

function toggleShareMenu() {
  isShareOpen.value = !isShareOpen.value
}

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    // 非安全上下文（http）下剪贴板 API 不可用，降级 execCommand
    const textarea = document.createElement('textarea')
    textarea.value = text
    textarea.style.position = 'fixed'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    textarea.remove()
  }
}

async function copyShareLink() {
  isShareOpen.value = false
  await copyText(shareUrl.value)
  showToast('链接已复制，可粘贴分享', { type: 'success' })
}

async function shareNative() {
  isShareOpen.value = false

  try {
    await navigator.share({
      title: currentDoc.value?.title ?? APP_NAME,
      text: currentDoc.value?.summary ?? '',
      url: shareUrl.value,
    })
  } catch {
    // 用户取消系统分享面板，无需提示
  }
}

function shareToQq() {
  isShareOpen.value = false
  window.open(
    `https://connect.qq.com/widget/shareqq/index.html?url=${encodeURIComponent(shareUrl.value)}&title=${encodeURIComponent(currentDoc.value?.title ?? APP_NAME)}&summary=${encodeURIComponent(currentDoc.value?.summary ?? '')}`,
    '_blank',
    'noopener,noreferrer',
  )
}

// 微信 / 飞书 / 钉钉没有通用的网页分享地址：
// 移动端优先调用系统分享面板（其中可直接选择对应 App），桌面端降级为复制链接并提示
async function shareToIm(label: string) {
  isShareOpen.value = false

  if (canNativeShare) {
    try {
      await navigator.share({
        title: currentDoc.value?.title ?? APP_NAME,
        text: currentDoc.value?.summary ?? '',
        url: shareUrl.value,
      })
    } catch {
      // 用户取消，不再降级复制，避免误触
    }
    return
  }

  await copyText(shareUrl.value)
  showToast(`链接已复制，打开${label}粘贴即可分享`, { type: 'info' })
}

const syncLabel = computed(() => {
  if (!docsStore.lastFetchedAt) {
    return '等待首次同步'
  }

  return new Date(docsStore.lastFetchedAt).toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
})

const { html: renderedContent, loading: renderingMarkdown } = useAsyncMarkdown(markdownSource, {
  codeCopy: true,
})

const { keyword, debouncedKeyword, results: visibleDocs, isSearching } = useKnowledgeSearch(
  categorySource,
  docsStore.keyword,
  docsStore.setKeyword,
)

// ===== 列表分页：先渲染一页，点「加载更多」追加，避免一次性铺满长列表 =====
const PAGE_SIZE = 12
const visibleLimit = ref(PAGE_SIZE)

const pagedDocs = computed(() => visibleDocs.value.slice(0, visibleLimit.value))
const hasMore = computed(() => visibleDocs.value.length > visibleLimit.value)

function loadMore() {
  visibleLimit.value += PAGE_SIZE
}

// 搜索词或分类变化后回到第一页
watch([debouncedKeyword, activeCategory], () => {
  visibleLimit.value = PAGE_SIZE
})

const { progress, activeHeadingId, syncHeadings, update, reset, scrollToHeading } =
  useReadingProgress(articleContainerRef, {
    mode: 'page',
    topOffset: 112,
  })

const resultText = computed(() => {
  if (!docsStore.docs.length) {
    return '当前还没有文档'
  }

  if (isSearching.value && debouncedKeyword.value) {
    return `关键词“${debouncedKeyword.value}”共匹配到 ${visibleDocs.value.length} 篇文档`
  }

  if (activeCategory.value) {
    return `分类“${activeCategory.value}”共 ${visibleDocs.value.length} 篇文档`
  }

  return `当前共 ${visibleDocs.value.length} 篇文档`
})

const readingMinutes = computed(() => estimateReadingMinutes(markdownSource.value))

const tocItems = computed(() => extractToc(renderedContent.value))
const isTocOpen = ref(false)

function handleTocJump(headingId: string) {
  isTocOpen.value = false
  scrollToHeading(headingId)
}

const currentDocIndex = computed(() =>
  docsStore.docs.findIndex((doc) => doc.id === currentDoc.value?.id),
)

// 上一篇 = 更早发布（列表按时间倒序，往后一位）
const prevDoc = computed(() =>
  currentDocIndex.value >= 0 ? docsStore.docs[currentDocIndex.value + 1] ?? null : null,
)

const nextDoc = computed(() =>
  currentDocIndex.value > 0 ? docsStore.docs[currentDocIndex.value - 1] ?? null : null,
)

const relatedDocs = computed(() => {
  const doc = currentDoc.value

  if (!doc) {
    return []
  }

  const tagSet = new Set(doc.tags)

  return docsStore.docs
    .filter((item) => item.id !== doc.id)
    .map((item) => ({ item, score: item.tags.filter((tag) => tagSet.has(tag)).length }))
    .filter((entry) => entry.score > 0)
    .sort((left, right) => right.score - left.score)
    .slice(0, 2)
    .map((entry) => entry.item)
})

const lightbox = ref({ open: false, src: '', alt: '' })

async function copyCodeBlock(button: HTMLElement) {
  const code = button.closest('.code-block')?.querySelector('pre code')?.textContent ?? ''

  if (!code) {
    return
  }

  try {
    await navigator.clipboard.writeText(code)
  } catch {
    // 非安全上下文（http）下剪贴板 API 不可用，降级 execCommand
    const textarea = document.createElement('textarea')
    textarea.value = code
    textarea.style.position = 'fixed'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    textarea.remove()
  }

  button.classList.add('is-copied')
  button.textContent = '已复制'
  window.setTimeout(() => {
    button.classList.remove('is-copied')
    button.textContent = '复制'
  }, 1600)
}

function handleArticleClick(event: MouseEvent) {
  const target = event.target as HTMLElement

  const copyButton = target.closest<HTMLElement>('[data-code-copy]')
  if (copyButton) {
    void copyCodeBlock(copyButton)
    return
  }

  const image = target.closest('img')
  if (image?.src) {
    lightbox.value = { open: true, src: image.src, alt: image.alt }
  }
}

const isLiked = computed(() => (currentDoc.value ? docsStore.isDocLiked(currentDoc.value.id) : false))

const isStarred = computed(() => (currentDoc.value ? readingStore.isStarred(currentDoc.value.id) : false))

// ===== 断点续读：记录阅读进度，进入文章时提示"上次读到 x%" =====
const resumeDismissedIds = ref(new Set<string>())

const resumePercent = computed(() => {
  const docId = currentDoc.value?.id
  const percent = docId ? readingStore.progressMap[docId] : undefined

  if (!docId || percent === undefined || resumeDismissedIds.value.has(docId)) {
    return null
  }

  return percent
})

const saveProgress = useDebounceFn((percent: number) => {
  const docId = currentDoc.value?.id

  if (docId) {
    readingStore.saveProgress(docId, percent)
    }
  }, 3000)

watch(progress, (value) => {
  if (currentDoc.value) {
    saveProgress(value)
  }
})

// 与 useReadingProgress 的 page 模式公式一致，按百分比反推滚动位置
function scrollToPercent(percent: number, behavior: ScrollBehavior = 'smooth') {
  const container = articleContainerRef.value

  if (!container) {
    return
  }

  const containerTop = window.scrollY + container.getBoundingClientRect().top
  const containerHeight = container.offsetHeight
  const viewportHeight = window.innerHeight
  const topOffset = 112
  const scrollStart = Math.max(0, containerTop - topOffset)
  const scrollEnd = Math.max(scrollStart + 1, containerTop + containerHeight - viewportHeight + topOffset)

  window.scrollTo({
    top: scrollStart + (Math.min(100, Math.max(0, percent)) / 100) * (scrollEnd - scrollStart),
    behavior,
  })
}

function continueReading() {
  const percent = resumePercent.value

  if (percent === null) {
    return
  }

  scrollToPercent(percent)

  if (currentDoc.value) {
    resumeDismissedIds.value = new Set([...resumeDismissedIds.value, currentDoc.value.id])
  }
}

function dismissResume() {
  const docId = currentDoc.value?.id

  if (docId) {
    resumeDismissedIds.value = new Set([...resumeDismissedIds.value, docId])
  }
}

function handleStar() {
  const doc = currentDoc.value

  if (!doc) {
    return
  }

  const starred = readingStore.toggleStar(doc)
  showToast(starred ? '已加入收藏' : '已取消收藏', { type: 'success' })
}

// 标签可点击筛选：填入搜索关键词即触发 Fuse 过滤
function applyTagFilter(tag: string) {
  keyword.value = tag
}

// ===== B1：文章 AI 总结（逻辑在 useAiSummary 单例，与右上角 AI 胶囊共享状态） =====
const { aiSummaryText, aiSummaryDocId, aiSummaryState, aiSummaryError, aiSummaryCollapsed, generate: generateAiSummary, dismiss: dismissAiSummary, expand: expandAiSummary, refresh: refreshAiSummary, restoreFor: restoreAiSummaryFor } = useAiSummary()

async function handleLike() {
  const doc = currentDoc.value

  if (!doc) {
    return
  }

  // 已赞 → 取消；未赞 → 点赞（乐观更新：UI 先行，请求后台同步）
  const nextLiked = !isLiked.value

  docsStore.likeDoc(doc.id, nextLiked).catch(() => {
    // 失败时 store 已回滚状态，拦截器已提示
  })
  showToast(nextLiked ? '感谢点赞！' : '已取消点赞', { type: nextLiked ? 'success' : 'info' })
}

const handleWindowScroll = () => {
  hideSelectionAi()
  update()
}

const handleWindowResize = () => {
  void syncHeadings().then(() => update())
}

// 注意：搜索过滤不回退激活文章。此前"当前文章被过滤掉就切到第一篇"的兜底会与
// Fuse 全文重索引产生的瞬态结果互相触发，导致上一篇/下一篇被莫名弹回，已移除；
// 过滤只影响左侧列表，右侧正文始终跟随路由参数。

// 阅读记录必须 immediate：activeDocId 从 localStorage 恢复时，下面这个 watch
// 建立前 id 就已有值；不 immediate 首次打开永远不会上报，服务端 history 一直为空。
watch(
  () => currentDoc.value?.id,
  (docId) => {
    if (docId && currentDoc.value) {
      readingStore.recordRead(currentDoc.value)
    }
  },
  { immediate: true },
)

watch(
  () => currentDoc.value?.id,
  (docId) => {
    if (!docId) {
      return
    }

    // 切换文章：停止上一篇文章的朗读，并收起选段 AI 按钮
    stopSpeech()
    hideSelectionAi()

    // 切换文档：终止进行中的总结请求，恢复该文档的已有摘要
    restoreAiSummaryFor(docId)

    isTocOpen.value = false

    // 浏览量字段由新接口返回；未部署后端前该字段为 undefined，不会发请求
    if (typeof currentDoc.value?.views === 'number') {
      void docsStore.reportView(docId)
    }

    void nextTick().then(async () => {
      // 立即回顶（正文尚未切换，容器顶部位置稳定）；正文渲染完成后再兜底一次
      reset({ behavior: 'auto' })
      update()
    })
  },
)

watch(renderedContent, async () => {
  await syncHeadings()
  update()

  // 新文章正文渲染完成后的兜底回顶：覆盖内容异步到达（挂载时还是骨架屏）的场景
  if (!pendingTopScroll) {
    return
  }

  pendingTopScroll = false
  reset({ behavior: 'auto' })
})

onMounted(() => {
  window.addEventListener('scroll', handleWindowScroll, { passive: true })
  window.addEventListener('resize', handleWindowResize)

  // :key=fullPath 让每次切文都重建实例：新实例挂载时路由、正文可能已全部就绪，
  // 任何 watcher 都等不到"变化"，回顶意图必须在这里消费（内容未就绪时由上方
  // renderedContent 兜底）。先置 false 再等 nextTick，确保 reset 时容器已挂载。
  if (pendingTopScroll) {
    pendingTopScroll = false
    void nextTick().then(() => {
      reset({ behavior: 'auto' })
      update()
    })
  }

  void docsStore.fetchDocs().then(async () => {
    await nextTick()
    await syncHeadings()
    update()

    // 延迟预热全文缓存（供正文检索），不占用首屏与当前阅读的加载
    window.setTimeout(() => {
      void docsStore.warmContentCache()
    }, 2000)
  })
})

onBeforeUnmount(() => {
  hideSelectionAi()
  window.removeEventListener('scroll', handleWindowScroll)
  window.removeEventListener('resize', handleWindowResize)
})
</script>

<template>
  <div class="knowledge-page px-3 pb-16 sm:px-6 sm:pb-20">
    <ProgressBar :percentage="progress" />

    <div class="mx-auto max-w-screen-2xl 2xl:max-w-[1760px]">
      <section class="knowledge-hero mb-6 px-4 sm:px-6">
        <div class="flex flex-wrap items-end justify-between gap-6">
          <div class="max-w-3xl">
            <p class="app-overline text-xs uppercase tracking-[0.32em]">知识库</p>
            <h1 class="knowledge-hero-title mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-[2.8rem]">
              构建你的前端知识图谱
            </h1>
            <p class="knowledge-hero-copy mt-4 text-sm leading-7 text-slate-600 sm:text-base sm:leading-8">
              精选核心文档，从基础原理到实战应用。每一次点击，都是一次更清晰的复盘与延展。
            </p>
          </div>

          <div class="knowledge-hero-meta w-full text-sm sm:w-auto">
            <p class="knowledge-hero-meta-label text-slate-500">最近同步</p>
            <p class="knowledge-hero-meta-value mt-2 text-lg font-semibold text-slate-800">{{ syncLabel }}</p>
            <p class="knowledge-hero-meta-copy mt-1 max-w-56 truncate text-xs text-slate-500">
              {{ currentDoc?.title ?? '请选择一篇文档开始阅读' }}
            </p>
          </div>
        </div>
      </section>

      <section class="flex flex-col gap-6 xl:flex-row xl:items-start xl:gap-6">
        <div class="xl:sticky xl:top-24 xl:flex xl:w-72 xl:flex-none xl:flex-col xl:self-start xl:h-[calc(100vh-7rem)]">
          <div class="xl:min-h-0 xl:flex-1">
            <KnowledgeArticleList
              :docs="pagedDocs"
              :active-doc-id="docsStore.activeDocId"
              :loading="docsStore.loading"
              :keyword="keyword"
              :result-text="resultText"
              :load-error="docsStore.loadError"
              :total="visibleDocs.length"
              :categories="categories"
              :active-category="activeCategory"
              :has-more="hasMore"
              @update:keyword="keyword = $event"
              @update:category="activeCategory = $event"
              @select="selectDoc"
              @retry="docsStore.refreshDocs()"
              @load-more="loadMore"
            />
          </div>

          <KnowledgeReadingCard class="mt-4 flex-none" @select="selectDoc" />
        </div>

        <div class="min-w-0 flex-1">
          <article
            ref="articleContainerRef"
            class="knowledge-content-card w-full rounded-[1.75rem] border border-slate-200 bg-white px-4 py-6 shadow-sm sm:px-8 sm:py-10 lg:px-10"
            :style="readingArticleStyle"
            @mouseup="handleArticleMouseUp"
          >
            <template v-if="currentDoc">
              <header class="knowledge-content-header mb-8 border-b border-slate-200 pb-6 sm:mb-10 sm:pb-8">
                <div class="flex flex-wrap items-center justify-between gap-3">
                  <div class="knowledge-content-meta flex flex-wrap items-center gap-3 text-sm text-slate-500">
                    <span
                      v-if="currentDoc.pinned"
                      class="rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-600"
                    >
                      置顶
                    </span>
                    <span
                      v-if="currentDoc.category"
                      class="rounded-full border border-[#0891b2]/30 bg-[#0891b2]/10 px-2.5 py-0.5 text-[11px] font-medium text-[#0891b2]"
                    >
                      {{ currentDoc.category }}
                    </span>
                    <span>{{ currentDoc.createTime }}</span>

                    <template v-if="currentDoc.updateTime && currentDoc.updateTime !== currentDoc.createTime">
                      <span class="knowledge-content-separator text-slate-300">•</span>
                      <span>更新于 {{ currentDoc.updateTime }}</span>
                    </template>

                    <span class="knowledge-content-separator text-slate-300">•</span>
                    <span>{{ currentDoc.tags.length }} 个标签</span>

                    <template v-if="readingMinutes">
                      <span class="knowledge-content-separator text-slate-300">•</span>
                      <span>约 {{ readingMinutes }} 分钟</span>
                    </template>

                    <template v-if="typeof currentDoc.views === 'number'">
                      <span class="knowledge-content-separator text-slate-300">•</span>
                      <span>{{ currentDoc.views }} 次阅读</span>
                    </template>

                    <button
                      v-if="typeof currentDoc.likes === 'number'"
                      type="button"
                      class="knowledge-like-btn inline-flex items-center gap-1 p-1 text-xs font-medium transition"
                      :class="{ 'is-liked': isLiked }"
                      :title="isLiked ? '已点赞，点击取消' : '点赞支持'"
                      @click="handleLike"
                    >
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="h-4 w-4" aria-hidden="true">
                        <path d="M7 10v12" />
                        <path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z" />
                      </svg>
                      <span>{{ currentDoc.likes }}</span>
                    </button>

                    <button
                      type="button"
                      class="knowledge-star-btn inline-flex items-center gap-1 p-1 text-xs font-medium transition"
                      :class="{ 'is-starred': isStarred }"
                      :title="isStarred ? '取消收藏' : '收藏本文'"
                      @click="handleStar"
                    >
                      <svg viewBox="0 0 24 24" :fill="isStarred ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="h-4 w-4" aria-hidden="true">
                        <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
                      </svg>
                    </button>
                  </div>

                  <!-- AI 总结 + 导出为一组，靠右相邻排列（此前 justify-between 把两者拆开显得割裂） -->
                  <div class="flex items-center gap-2">
                  <button
                    type="button"
                    class="knowledge-export-trigger inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:bg-white hover:text-slate-900"
                    :disabled="aiSummaryState === 'loading'"
                    title="用 AI 生成本文要点总结"
                    @click="currentDoc && generateAiSummary(currentDoc)"
                  >
                    <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                      <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z" />
                      <path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z" />
                    </svg>
                    <span>{{ aiSummaryState === 'loading' ? '生成中…' : 'AI 总结' }}</span>
                  </button>

                  <button
                    v-if="speechSupported"
                    type="button"
                    class="knowledge-export-trigger inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:bg-white hover:text-slate-900"
                    :title="speechStatus === 'playing' ? '暂停朗读' : speechStatus === 'paused' ? '继续朗读' : '朗读全文'"
                    @click="handleSpeechToggle"
                  >
                    <svg
                      v-if="speechStatus === 'playing'"
                      class="h-3.5 w-3.5"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                      aria-hidden="true"
                    >
                      <line x1="9" y1="5" x2="9" y2="19" />
                      <line x1="15" y1="5" x2="15" y2="19" />
                    </svg>
                    <svg
                      v-else
                      class="h-3.5 w-3.5"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                      aria-hidden="true"
                    >
                      <path d="M11 5 6 9H3v6h3l5 4z" />
                      <path d="M15.5 8.5a5 5 0 0 1 0 7" />
                    </svg>
                    <span>{{ speechStatus === 'playing' ? '暂停' : speechStatus === 'paused' ? '继续' : '朗读' }}</span>
                  </button>

                  <button
                    v-if="speechSupported && speechStatus !== 'idle'"
                    type="button"
                    class="knowledge-export-trigger inline-flex h-[30px] items-center justify-center rounded-full border border-slate-200 bg-slate-50 px-2.5 text-slate-500 transition hover:border-slate-300 hover:text-slate-800"
                    title="停止朗读"
                    aria-label="停止朗读"
                    @click="stopSpeech"
                  >
                    <svg class="h-3 w-3" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                      <rect x="6" y="6" width="12" height="12" rx="2" />
                    </svg>
                  </button>

                  <ReadingSettingsPanel />

                  <div ref="exportWrapperRef" class="relative">
                    <button
                      type="button"
                      class="knowledge-export-trigger inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:bg-white hover:text-slate-900"
                      :aria-expanded="isExportOpen"
                      aria-haspopup="menu"
                      @click="toggleExportMenu"
                    >
                      <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                        <polyline points="7 10 12 15 17 10" />
                        <line x1="12" y1="15" x2="12" y2="3" />
                      </svg>
                      <span>导出</span>
                      <svg
                        class="h-3 w-3 transition-transform"
                        :class="isExportOpen ? 'rotate-180' : ''"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                        aria-hidden="true"
                      >
                        <polyline points="6 9 12 15 18 9" />
                      </svg>
                    </button>

                    <Transition name="knowledge-export-fade">
                      <div
                        v-if="isExportOpen"
                        class="knowledge-export-menu absolute right-0 top-full z-20 mt-2 w-48 overflow-hidden rounded-2xl border border-slate-200 bg-white py-1.5 shadow-lg shadow-slate-200/60"
                        role="menu"
                      >
                        <button
                          v-for="option in exportOptions"
                          :key="option.format"
                          type="button"
                          class="knowledge-export-item flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
                          role="menuitem"
                          @click="handleExport(option.format)"
                        >
                          <svg class="h-3.5 w-3.5 flex-none text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                            <polyline points="14 2 14 8 20 8" />
                          </svg>
                          <span>{{ option.label }}</span>
                          <span class="knowledge-export-item-ext ml-auto text-[10px] uppercase tracking-wide text-slate-400">{{ option.extension }}</span>
                        </button>
                      </div>
                    </Transition>
                  </div>

                  <div ref="shareWrapperRef" class="relative">
                    <button
                      type="button"
                      class="knowledge-export-trigger inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:bg-white hover:text-slate-900"
                      :aria-expanded="isShareOpen"
                      aria-haspopup="menu"
                      @click="toggleShareMenu"
                    >
                      <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <circle cx="18" cy="5" r="3" />
                        <circle cx="6" cy="12" r="3" />
                        <circle cx="18" cy="19" r="3" />
                        <line x1="8.6" y1="10.5" x2="15.4" y2="6.5" />
                        <line x1="8.6" y1="13.5" x2="15.4" y2="17.5" />
                      </svg>
                      <span>分享</span>
                      <svg
                        class="h-3 w-3 transition-transform"
                        :class="isShareOpen ? 'rotate-180' : ''"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                        aria-hidden="true"
                      >
                        <polyline points="6 9 12 15 18 9" />
                      </svg>
                    </button>

                    <Transition name="knowledge-export-fade">
                      <div
                        v-if="isShareOpen"
                        class="knowledge-export-menu absolute right-0 top-full z-20 mt-2 w-44 overflow-hidden rounded-2xl border border-slate-200 bg-white py-1.5 shadow-lg shadow-slate-200/60"
                        role="menu"
                      >
                        <button
                          type="button"
                          class="knowledge-export-item flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
                          role="menuitem"
                          @click="copyShareLink"
                        >
                          <svg class="h-3.5 w-3.5 flex-none text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                            <path d="M10 13a5 5 0 0 0 7.1 0l2.4-2.4a5 5 0 0 0-7.1-7.1L11 4.9" />
                            <path d="M14 11a5 5 0 0 0-7.1 0l-2.4 2.4a5 5 0 0 0 7.1 7.1L13 19.1" />
                          </svg>
                          <span>复制链接</span>
                        </button>
                        <button
                          v-if="canNativeShare"
                          type="button"
                          class="knowledge-export-item flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
                          role="menuitem"
                          @click="shareNative"
                        >
                          <svg class="h-3.5 w-3.5 flex-none text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                            <rect x="3" y="4" width="18" height="16" rx="2" />
                            <path d="M12 16V8" />
                            <path d="m8 12 4-4 4 4" />
                          </svg>
                          <span>系统分享</span>
                        </button>
                        <button
                          type="button"
                          class="knowledge-export-item flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
                          role="menuitem"
                          @click="shareToQq"
                        >
                          <span
                            class="flex h-4 w-4 flex-none items-center justify-center rounded-full text-[9px] font-bold leading-none text-white"
                            style="background: #12b7f5"
                            aria-hidden="true"
                          >
                            Q
                          </span>
                          <span>分享到 QQ</span>
                        </button>
                        <button
                          type="button"
                          class="knowledge-export-item flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
                          role="menuitem"
                          @click="shareToIm('微信')"
                        >
                          <span
                            class="flex h-4 w-4 flex-none items-center justify-center rounded-full text-[9px] font-bold leading-none text-white"
                            style="background: #07c160"
                            aria-hidden="true"
                          >
                            微
                          </span>
                          <span>分享到微信</span>
                        </button>
                        <button
                          type="button"
                          class="knowledge-export-item flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
                          role="menuitem"
                          @click="shareToIm('飞书')"
                        >
                          <span
                            class="flex h-4 w-4 flex-none items-center justify-center rounded-full text-[9px] font-bold leading-none text-white"
                            style="background: #3370ff"
                            aria-hidden="true"
                          >
                            飞
                          </span>
                          <span>分享到飞书</span>
                        </button>
                        <button
                          type="button"
                          class="knowledge-export-item flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-xs text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
                          role="menuitem"
                          @click="shareToIm('钉钉')"
                        >
                          <span
                            class="flex h-4 w-4 flex-none items-center justify-center rounded-full text-[9px] font-bold leading-none text-white"
                            style="background: #0089ff"
                            aria-hidden="true"
                          >
                            钉
                          </span>
                          <span>分享到钉钉</span>
                        </button>
                      </div>
                    </Transition>
                  </div>
                  </div>
                </div>

                <div class="mt-4 flex flex-wrap gap-2">
                  <button
                    v-for="tag in currentDoc.tags"
                    :key="tag"
                    type="button"
                    class="knowledge-content-tag knowledge-content-tag--clickable rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-500"
                    :title="`筛选「${tag}」相关文档`"
                    @click="applyTagFilter(tag)"
                  >
                    {{ tag }}
                  </button>
                </div>

                <h2 class="knowledge-content-title mt-5 text-2xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
                  {{ currentDoc.title }}
                </h2>
                <p class="knowledge-content-summary mt-4 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base sm:leading-8">
                  {{ currentDoc.summary }}
                </p>
              </header>

              <div v-if="resumePercent !== null" class="knowledge-resume-bar mb-6 flex flex-wrap items-center gap-3 rounded-2xl border border-cyan-200 bg-cyan-50 px-4 py-3">
                <svg class="h-4 w-4 flex-none text-cyan-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="9" />
                  <polyline points="12 7 12 12 15 14" />
                </svg>
                <span class="text-sm text-slate-600">上次读到 <strong class="font-semibold text-cyan-700">{{ resumePercent }}%</strong>，从断点继续？</span>
                <button
                  type="button"
                  class="rounded-full bg-cyan-600 px-4 py-1.5 text-xs font-medium text-white transition hover:bg-cyan-700"
                  @click="continueReading"
                >
                  继续阅读
                </button>
                <button
                  type="button"
                  class="ml-auto text-xs text-slate-400 transition hover:text-slate-600"
                  @click="dismissResume"
                >
                  从头开始
                </button>
              </div>

              <div v-if="aiSummaryState !== 'idle' && aiSummaryDocId === currentDoc?.id" class="knowledge-ai-summary mb-8 rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:p-5">
                <div class="flex items-center justify-between gap-3">
                  <p class="flex items-center gap-2 text-sm font-semibold text-slate-800">
                    <svg class="h-4 w-4 text-cyan-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                      <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z" />
                    </svg>
                    AI 摘要
                    <span v-if="aiSummaryState === 'loading'" class="text-xs font-normal text-slate-400">生成中，请稍候…</span>
                  </p>

                  <div class="flex items-center gap-2">
                    <button
                      v-if="aiSummaryState === 'done' || aiSummaryState === 'error'"
                      type="button"
                      class="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-500 transition hover:text-slate-900"
                      @click="currentDoc && refreshAiSummary(currentDoc)"
                    >
                      重新生成
                    </button>
                    <button
                      type="button"
                      class="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-500 transition hover:text-slate-900"
                      @click="aiSummaryCollapsed ? expandAiSummary() : dismissAiSummary()"
                    >
                      {{ aiSummaryCollapsed ? '展开' : '收起' }}
                    </button>
                  </div>
                </div>

                <div v-show="!aiSummaryCollapsed">
                  <p v-if="aiSummaryError" class="mt-3 text-sm leading-6 text-rose-500">{{ aiSummaryError }}</p>

                  <p v-else class="ai-summary-content mt-3 whitespace-pre-wrap text-sm leading-7 text-slate-600">
                    {{ aiSummaryText }}<span v-if="aiSummaryState === 'loading'" class="ai-summary-cursor" aria-hidden="true">▍</span>
                  </p>

                  <p class="mt-3 text-[11px] leading-4 text-slate-400">由 AI 生成，仅供参考；同一个会话内切换文章会保留各自的摘要。</p>
                </div>
              </div>

              <div v-if="tocItems.length" class="doc-toc-inline mb-8 rounded-2xl border border-slate-200 bg-slate-50 xl:hidden">
                <button
                  type="button"
                  class="flex w-full items-center justify-between px-4 py-3 text-sm font-medium text-slate-700"
                  :aria-expanded="isTocOpen"
                  @click="isTocOpen = !isTocOpen"
                >
                  <span>目录 · 共 {{ tocItems.length }} 节</span>
                  <svg
                    class="h-4 w-4 transition-transform"
                    :class="isTocOpen ? 'rotate-180' : ''"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <polyline points="6 9 12 15 18 9" />
                  </svg>
                </button>
                <div v-show="isTocOpen" class="doc-toc-inline-scroll max-h-72 overflow-y-auto px-4 pb-4">
                  <DocToc :items="tocItems" :active-id="activeHeadingId" @jump="handleTocJump" />
                </div>
              </div>

              <div v-if="renderingMarkdown" class="space-y-4">
                <AppSkeletonLines :rows="7" />
                <AppSkeletonLines :rows="7" />
              </div>
              <div
                v-else
                ref="markdownBodyRef"
                class="markdown-body knowledge-markdown"
                :style="readingContentStyle"
                v-html="renderedContent"
                @click="handleArticleClick"
              />

              <DocFooterNav
                :prev-doc="prevDoc"
                :next-doc="nextDoc"
                :related-docs="relatedDocs"
                @select="selectDoc"
              />

              <DocComments :key="currentDoc.id" :doc-id="currentDoc.id" />
            </template>

            <AppEmptyState v-else title="暂无预览内容" description="从左侧选一篇文档，右侧会立即渲染 Markdown 内容。" />
          </article>
        </div>

        <!-- 外层占满整列高度（self-stretch），内层卡片 sticky：粘性空间=整篇文章高度，滚到底也不撞出视口 -->
        <!-- 目录双形态：xl（1280px）起右侧粘性常驻（滚动区高度跟随视口，接近页面高度），以下收进文章上方折叠条 -->
        <aside v-if="tocItems.length" class="hidden xl:block w-56 flex-none xl:self-stretch">
          <!-- 高度与左侧（文档列表+最近阅读）对齐：max-h 同为 100vh-7rem，内容多时到上限、
               内容少时随内容收缩（固定 h 会在 sticky 未吸顶时底部超出视口被裁） -->
          <div class="doc-toc-aside xl:sticky xl:top-24 xl:flex xl:max-h-[calc(100vh-7rem)] xl:flex-col">
            <p class="doc-toc-heading">目录</p>
            <div class="doc-toc-aside-scroll mt-3 min-h-0 flex-1 overflow-y-auto pr-1">
              <DocToc :items="tocItems" :active-id="activeHeadingId" @jump="handleTocJump" />
            </div>
          </div>
        </aside>
      </section>
    </div>

    <KnowledgeLightbox
      :open="lightbox.open"
      :src="lightbox.src"
      :alt="lightbox.alt"
      @close="lightbox.open = false"
    />

    <!-- 选中文字后的 AI 解释入口：Teleport 到 body，避免文章容器的定位/溢出影响 -->
    <Teleport to="body">
      <button
        v-if="selectionAi.visible"
        type="button"
        class="fixed z-[60] -translate-x-1/2 rounded-full px-3.5 py-1.5 text-xs font-medium shadow-lg transition hover:opacity-90"
        :style="{
          left: `${selectionAi.x}px`,
          top: `${selectionAi.y - 44}px`,
          background: 'var(--color-text-strong)',
          color: 'var(--color-bg-secondary)',
        }"
        @mousedown.prevent
        @click="explainSelection"
      >
        <span class="inline-flex items-center gap-1.5">
          <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z" />
            <path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z" />
          </svg>
          AI 解释
        </span>
      </button>
    </Teleport>
  </div>
</template>
