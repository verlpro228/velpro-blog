/** 访客阅读状态：阅读历史 / 收藏 / 阅读进度（数据源为服务端）。 */

export interface ReadingHistoryItem {
  id: string
  title: string
  /** 毫秒时间戳 */
  readAt: number
}

export interface StarredDocItem {
  id: string
  title: string
  /** 毫秒时间戳 */
  starredAt: number
}

/** 服务端返回的全量状态；写接口也会返回它，前端直接覆盖本地缓存。 */
export interface ReadingState {
  history: ReadingHistoryItem[]
  starred: StarredDocItem[]
  likedIds: string[]
  progressMap: Record<string, number>
}

/** 首次接入时把本机旧记录合并上报的载荷。 */
export interface ReadingSyncPayload {
  history: ReadingHistoryItem[]
  starredIds: string[]
  likedIds: string[]
  progressMap: Record<string, number>
}
