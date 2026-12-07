export interface FriendLink {
  id: string
  name: string
  url: string
  description: string
  avatar: string
  sortOrder: number
  visible: boolean
}

// visible 由列表开关单独控制，不随编辑弹窗一起提交
export type LinkMutationPayload = Omit<FriendLink, 'id' | 'visible'>

export type LinkApplicationStatus = 'pending' | 'approved' | 'rejected'

export interface FriendLinkApplication {
  id: string
  name: string
  url: string
  description: string
  avatar: string
  contact: string
  status: LinkApplicationStatus
  createdAt: string
}

export interface LinkApplicationPayload {
  name: string
  url: string
  description: string
  avatar: string
  contact: string
}