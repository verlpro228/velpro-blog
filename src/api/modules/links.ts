import http from '@/api/http'
import type { ApiResponse } from '@/types/api'
import type {
  FriendLink,
  FriendLinkApplication,
  LinkApplicationPayload,
  LinkMutationPayload,
} from '@/types/links'

export async function getLinksApi() {
  const response = await http.get<ApiResponse<FriendLink[]>>('/links')
  return response.data.data
}

// 后台管理用：返回全部友链（含已隐藏），需登录
export async function getAllLinksApi() {
  const response = await http.get<ApiResponse<FriendLink[]>>('/links/manage')
  return response.data.data
}

// 后台审核用：返回全部申请记录（含已处理），需登录
export async function getLinkApplicationsApi() {
  const response = await http.get<ApiResponse<FriendLinkApplication[]>>('/links/applications')
  return response.data.data
}

// 前台提交友链申请（公开，服务端限流 + URL 去重）
export async function submitLinkApplicationApi(payload: LinkApplicationPayload) {
  const response = await http.post<ApiResponse<FriendLinkApplication>>('/links/apply', payload)
  return response.data.data
}

// 后台审核申请：approved=true 通过并自动上架，false 拒绝
export async function reviewLinkApplicationApi(id: string, approved: boolean) {
  const response = await http.post<ApiResponse<FriendLinkApplication>>(
    `/links/applications/${id}/review`,
    { approved },
  )
  return response.data.data
}

// 后台删除申请记录（如拒绝后清理）
export async function deleteLinkApplicationApi(id: string) {
  const response = await http.delete<ApiResponse<{ success: boolean }>>(
    `/links/applications/${id}`,
  )
  return response.data.data
}

export async function createLinkApi(payload: LinkMutationPayload) {
  const response = await http.post<ApiResponse<FriendLink>>('/links', payload)
  return response.data.data
}

export async function updateLinkApi(id: string, payload: LinkMutationPayload) {
  const response = await http.put<ApiResponse<FriendLink>>(`/links/${id}`, payload)
  return response.data.data
}

export async function updateLinkVisibilityApi(id: string, visible: boolean) {
  const response = await http.put<ApiResponse<FriendLink>>(`/links/${id}/visibility`, { visible })
  return response.data.data
}

export async function deleteLinkApi(id: string) {
  const response = await http.delete<ApiResponse<{ success: boolean }>>(`/links/${id}`)
  return response.data.data
}