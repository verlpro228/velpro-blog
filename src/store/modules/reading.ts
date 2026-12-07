import { defineStore } from 'pinia'
import type { KnowledgeDoc } from '@/types/content'
import type { ReadingHistoryItem, ReadingState, StarredDocItem } from '@/types/reading'
import {
  clearHistoryApi,
  getReadingStateApi,
  recordReadApi,
  removeHistoryApi,
  saveProgressApi,
  setStarApi,
  syncReadingApi,
} from '@/api/modules/reading'

// 与后端 services/reading.py 的 HISTORY_LIMIT 保持一致
const HISTORY_LIMIT = 20

// 首次把本机旧记录合并上报后打标记，避免每次启动都重复上报
const SYNC_FLAG_KEY = 'velpro_blog_reading_synced'

interface ReadingSnapshot {
  history: ReadingHistoryItem[]
  starredIds: string[]
  starredDocs: StarredDocItem[]
  progressMap: Record<string, number>
}

// 并发调用 hydrate 只真正请求一次
let hydratePromise: Promise<void> | null = null

export const useReadingStore = defineStore('reading', {
  state: () => ({
    // 以下四项会持久化，但只是「离线缓存」：真实数据源是服务端
    history: [] as ReadingHistoryItem[],
    starredIds: [] as string[],
    starredDocs: [] as StarredDocItem[],
    progressMap: {} as Record<string, number>,
    // 是否已从服务端拉取过（不持久化）
    hydrated: false,
  }),
  getters: {
    starredSet(state) {
      return new Set(state.starredIds)
    },
  },
  actions: {
    /** 用服务端返回的全量状态覆盖本地（写接口也会返回全量，省去前端算差异）。 */
    applyState(state: ReadingState) {
      this.history = state.history
      this.starredDocs = state.starred
      this.starredIds = state.starred.map((item) => item.id)
      this.progressMap = state.progressMap
    },

    snapshot(): ReadingSnapshot {
      return {
        history: [...this.history],
        starredIds: [...this.starredIds],
        starredDocs: [...this.starredDocs],
        progressMap: { ...this.progressMap },
      }
    },

    restore(snapshot: ReadingSnapshot) {
      this.history = snapshot.history
      this.starredIds = snapshot.starredIds
      this.starredDocs = snapshot.starredDocs
      this.progressMap = snapshot.progressMap
    },

    /**
     * 启动时调用一次：
     * 1. 首次接入先把本机旧记录合并上报（不丢已有数据）；
     * 2. 再以后端返回的全量为准覆盖本地。
     * 后端不可用时保留本地缓存降级展示，下次启动重试。
     */
    async hydrate() {
      if (this.hydrated) {
        return
      }

      if (hydratePromise) {
        return hydratePromise
      }

      hydratePromise = (async () => {
        try {
          const hasLocalData =
            this.history.length > 0 ||
            this.starredIds.length > 0 ||
            Object.keys(this.progressMap).length > 0

          if (hasLocalData && !localStorage.getItem(SYNC_FLAG_KEY)) {
            await syncReadingApi({
              history: this.history,
              starredIds: this.starredIds,
              progressMap: this.progressMap,
            })
          }

          this.applyState(await getReadingStateApi())
          localStorage.setItem(SYNC_FLAG_KEY, '1')
          this.hydrated = true
        } catch {
          // 静默失败：保留本地缓存，避免阅读侧栏因网络问题整块消失
        } finally {
          hydratePromise = null
        }
      })()

      return hydratePromise
    },

    /** 记录一次阅读：本地乐观更新，再以服务端返回为准。 */
    recordRead(doc: Pick<KnowledgeDoc, 'id' | 'title'>) {
      const snapshot = this.snapshot()

      this.history = [
        { id: doc.id, title: doc.title, readAt: Date.now() },
        ...this.history.filter((item) => item.id !== doc.id),
      ].slice(0, HISTORY_LIMIT)

      void recordReadApi(doc.id)
        .then((state) => this.applyState(state))
        .catch(() => this.restore(snapshot))
    },

    isStarred(docId: string) {
      return this.starredSet.has(docId)
    },

    /** 切换收藏；同步返回切换后的状态，失败时回滚。 */
    toggleStar(doc: Pick<KnowledgeDoc, 'id' | 'title'>) {
      const snapshot = this.snapshot()
      const next = !this.starredIds.includes(doc.id)

      if (next) {
        this.starredIds = [doc.id, ...this.starredIds]
        this.starredDocs = [
          { id: doc.id, title: doc.title, starredAt: Date.now() },
          ...this.starredDocs.filter((item) => item.id !== doc.id),
        ]
      } else {
        this.starredIds = this.starredIds.filter((id) => id !== doc.id)
        this.starredDocs = this.starredDocs.filter((item) => item.id !== doc.id)
      }

      void setStarApi(doc.id, next)
        .then((state) => this.applyState(state))
        .catch(() => this.restore(snapshot))

      return next
    },

    /** 上报阅读进度：<5% 不记录，>=95% 视为读完并清除断点。 */
    saveProgress(docId: string, percent: number) {
      const rounded = Math.round(percent)

      if (rounded >= 95) {
        delete this.progressMap[docId]
      } else if (rounded >= 5) {
        this.progressMap[docId] = rounded
      } else {
        return
      }

      // 进度上报失败不回滚：下一次滚动会再次上报，语义上「最终一致」即可
      void saveProgressApi(docId, rounded)
        .then((state) => this.applyState(state))
        .catch(() => undefined)
    },

    removeHistory(docId: string) {
      const snapshot = this.snapshot()
      this.history = this.history.filter((item) => item.id !== docId)

      void removeHistoryApi(docId)
        .then((state) => this.applyState(state))
        .catch(() => this.restore(snapshot))
    },

    clearHistory() {
      const snapshot = this.snapshot()
      this.history = []

      void clearHistoryApi()
        .then((state) => this.applyState(state))
        .catch(() => this.restore(snapshot))
    },
  },
  persist: {
    key: 'velpro_blog_reading',
    pick: ['history', 'starredIds', 'starredDocs', 'progressMap'],
  },
})

export type { ReadingHistoryItem, StarredDocItem }
