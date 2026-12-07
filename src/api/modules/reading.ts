import http from '@/api/http'
import type { ApiResponse } from '@/types/api'
import type { ReadingState, ReadingSyncPayload } from '@/types/reading'

// 阅读状态属于「后台静默同步」：失败由 store 回滚或降级，不弹全局错误提示，
// 因此每个请求都带 silent 标记（见 http.ts 的拦截器）。

export async function getReadingStateApi() {
  const response = await http.get<ApiResponse<ReadingState>>('/reading/state', { silent: true })
  return response.data.data
}

export async function recordReadApi(docId: string) {
  const response = await http.post<ApiResponse<ReadingState>>('/reading/read', { docId }, { silent: true })
  return response.data.data
}

export async function setStarApi(docId: string, starred: boolean) {
  const response = await http.put<ApiResponse<ReadingState>>('/reading/star', { docId, starred }, { silent: true })
  return response.data.data
}

export async function saveProgressApi(docId: string, percent: number) {
  const response = await http.put<ApiResponse<ReadingState>>('/reading/progress', { docId, percent }, { silent: true })
  return response.data.data
}

export async function removeHistoryApi(docId: string) {
  const response = await http.delete<ApiResponse<ReadingState>>('/reading/history/' + docId, { silent: true })
  return response.data.data
}

export async function clearHistoryApi() {
  const response = await http.delete<ApiResponse<ReadingState>>('/reading/history', { silent: true })
  return response.data.data
}

export async function syncReadingApi(payload: ReadingSyncPayload) {
  const response = await http.post<ApiResponse<ReadingState>>('/reading/sync', payload, { silent: true })
  return response.data.data
}
