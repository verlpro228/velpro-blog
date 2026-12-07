export interface DashboardOverview {
  docCount: number
  draftCount: number
  projectCount: number
  totalViews: number
  totalLikes: number
  /** 今日浏览（按站点统计时区计算"今天"） */
  todayViews: number
}

export interface TopDocItem {
  id: string
  title: string
  views: number
  likes: number
}

export interface TagStatItem {
  name: string
  count: number
}

export interface MonthlyPublishItem {
  month: string
  count: number
}

export interface ViewTrendItem {
  /** YYYY-MM-DD */
  date: string
  count: number
}

export interface DashboardStats {
  overview: DashboardOverview
  topDocs: TopDocItem[]
  tagStats: TagStatItem[]
  monthly: MonthlyPublishItem[]
  viewTrend: ViewTrendItem[]
}

/** 前台公开统计：口径不含草稿数（内部信息） */
export interface PublicStats {
  overview: Omit<DashboardOverview, 'draftCount'>
  topDocs: TopDocItem[]
  tagStats: TagStatItem[]
  monthly: MonthlyPublishItem[]
  viewTrend: ViewTrendItem[]
}
