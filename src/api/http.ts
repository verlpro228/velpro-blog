import axios from 'axios'
import router from '@/router'
import type { ApiResponse } from '@/types/api'
import { useUserStore } from '@/store/modules/user'
import { showToast } from '@/utils/toast'
import { getVisitorId } from '@/utils/visitor'

declare module 'axios' {
  interface AxiosRequestConfig {
    /** 为 true 时不弹全局错误提示（后台静默同步的请求用，如阅读状态） */
    silent?: boolean
  }
}

const http = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

http.interceptors.request.use(
  (config) => {
    const userStore = useUserStore()

    if (userStore.token) {
      config.headers.Authorization = `Bearer ${userStore.token}`
    }

    // 匿名访客标识：阅读历史 / 收藏 / 阅读进度靠它归属到具体访客
    config.headers['X-Visitor-Id'] = getVisitorId()

    return config
  },
  (error) => Promise.reject(error),
)

http.interceptors.response.use(
  (response) => {
    const responseData = response.data as ApiResponse<unknown>

    if (responseData.code !== 0) {
      if (!response.config.silent) {
        showToast(responseData.message || '请求异常', { type: 'error' })
      }

      return Promise.reject(new Error(responseData.message || '请求异常'))
    }

    return response
  },
  (error) => {
    const userStore = useUserStore()
    const status = error.response?.status

    if (status === 401) {
      userStore.clearSession()

      // History 模式下用 router 跳转（不再改 location.hash）
      if (router.currentRoute.value.name !== 'login') {
        void router.replace({ name: 'login' })
      }
    }

    if (!error.config?.silent) {
      showToast(error.response?.data?.message || error.message || '网络开小差了', { type: 'error' })
    }

    return Promise.reject(error)
  },
)

export default http
