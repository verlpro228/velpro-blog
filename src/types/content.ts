export type DocStatus = 'published' | 'draft'

export interface KnowledgeDoc {
  id: string
  title: string
  summary: string
  content: string
  tags: string[]
  // 分类：单篇归属一个分类，空字符串表示未分类
  category?: string
  createTime: string
  // 最后更新时间，缺省时回退到 createTime
  updateTime?: string
  // 以下字段由新版后端接口返回；后端未部署前为 undefined，前台相应 UI 自动隐藏
  views?: number
  likes?: number
  status?: DocStatus
  pinned?: boolean
}

export interface DocMutationPayload {
  title: string
  summary: string
  content: string
  tags: string[]
  category?: string
  status?: DocStatus
  pinned?: boolean
}

export interface TocItem {
  id: string
  level: number
  text: string
}

export interface ProjectMetric {
  label: string
  value: string
}

export interface ProjectCard {
  id: string
  title: string
  summary: string
  cover: string
  techStacks: string[]
  category: string
  period: string
  role: string
  highlights: string[]
  features: string[]
  outcomes: string[]
  responsibilities: string[]
  metrics: ProjectMetric[]
  sortOrder: number
  visible: boolean
}

// visible 由列表开关单独控制，不随编辑弹窗一起提交
export type ProjectMutationPayload = Omit<ProjectCard, 'id' | 'visible'>

export interface ContactItem {
  label: string
  value: string
  href: string
}

export interface SkillGroup {
  title: string
  items: string[]
}

export interface ExperienceItem {
  company: string
  position: string
  period: string
  content: string
}

export interface EducationItem {
  school: string
  major: string
  period: string
  honors: string
}

export interface SiteProfile {
  name: string
  target: string
  summary: string
  contacts: ContactItem[]
  skillGroups: SkillGroup[]
  skillDetails: string
  experiences: ExperienceItem[]
  education: EducationItem[]
  timeline: TimelineItem[]
}

export interface TimelineItem {
  id: string
  title: string
  period: string
  description: string
}
