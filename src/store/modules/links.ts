import { defineStore } from 'pinia'
import {
  createLinkApi,
  deleteLinkApi,
  deleteLinkApplicationApi,
  getAllLinksApi,
  getLinkApplicationsApi,
  getLinksApi,
  reviewLinkApplicationApi,
  submitLinkApplicationApi,
  updateLinkApi,
  updateLinkVisibilityApi,
} from '@/api/modules/links'
import type {
  FriendLink,
  FriendLinkApplication,
  LinkApplicationPayload,
  LinkMutationPayload,
} from '@/types/links'

interface LinksState {
  /** 前台展示用：仅包含开启展示的友链 */
  links: FriendLink[]
  /** 后台管理用：全部友链（含已隐藏） */
  adminLinks: FriendLink[]
  /** 后台审核用：全部申请记录 */
  applications: FriendLinkApplication[]
  loading: boolean
  adminLoading: boolean
  applicationsLoading: boolean
  saving: boolean
  submitting: boolean
  initialized: boolean
  adminInitialized: boolean
  applicationsInitialized: boolean
  lastFetchedAt: number
  adminLastFetchedAt: number
  applicationsLastFetchedAt: number
}

const CACHE_TTL = 60_000

const sortLinks = (links: FriendLink[]) => [...links].sort((left, right) => left.sortOrder - right.sortOrder)

export const useLinksStore = defineStore('links', {
  state: (): LinksState => ({
    links: [],
    adminLinks: [],
    applications: [],
    loading: false,
    adminLoading: false,
    applicationsLoading: false,
    saving: false,
    submitting: false,
    initialized: false,
    adminInitialized: false,
    applicationsInitialized: false,
    lastFetchedAt: 0,
    adminLastFetchedAt: 0,
    applicationsLastFetchedAt: 0,
  }),
  actions: {
    /** 数据发生变更后作废前台缓存，保证友链页拿到最新列表 */
    invalidatePublicLinks() {
      this.initialized = false
      this.lastFetchedAt = 0
    },
    async fetchLinks(options?: { force?: boolean }) {
      const cacheFresh = this.initialized && Date.now() - this.lastFetchedAt < CACHE_TTL
      if (cacheFresh && !options?.force) {
        return
      }

      this.loading = true

      try {
        this.links = sortLinks(await getLinksApi())
        this.initialized = true
        this.lastFetchedAt = Date.now()
      } catch {
        // http 拦截器已提示错误，保留本地缓存数据；前台此时可降级用常量数据
      } finally {
        this.loading = false
      }
    },
    async fetchAdminLinks(options?: { force?: boolean }) {
      const cacheFresh = this.adminInitialized && Date.now() - this.adminLastFetchedAt < CACHE_TTL
      if (cacheFresh && !options?.force) {
        return
      }

      this.adminLoading = true

      try {
        this.adminLinks = sortLinks(await getAllLinksApi())
        this.adminInitialized = true
        this.adminLastFetchedAt = Date.now()
      } catch {
        // http 拦截器已提示错误，保留本地缓存数据
      } finally {
        this.adminLoading = false
      }
    },
    async fetchApplications(options?: { force?: boolean }) {
      const cacheFresh =
        this.applicationsInitialized && Date.now() - this.applicationsLastFetchedAt < CACHE_TTL
      if (cacheFresh && !options?.force) {
        return
      }

      this.applicationsLoading = true

      try {
        this.applications = await getLinkApplicationsApi()
        this.applicationsInitialized = true
        this.applicationsLastFetchedAt = Date.now()
      } catch {
        // http 拦截器已提示错误
      } finally {
        this.applicationsLoading = false
      }
    },
    async submitApplication(payload: LinkApplicationPayload) {
      this.submitting = true

      try {
        const application = await submitLinkApplicationApi(payload)
        if (this.applicationsInitialized) {
          this.applications = [application, ...this.applications]
        }
        return application
      } finally {
        this.submitting = false
      }
    },
    async reviewApplication(applicationId: string, approved: boolean) {
      const application = await reviewLinkApplicationApi(applicationId, approved)

      if (this.applicationsInitialized) {
        const index = this.applications.findIndex((item) => item.id === applicationId)
        if (index !== -1) {
          const next = [...this.applications]
          next.splice(index, 1, application)
          this.applications = next
        }
      }

      // 通过后服务端自动创建了一条友链，后台列表需要刷新才能看到
      if (approved) {
        await this.fetchAdminLinks({ force: true })
      }

      this.invalidatePublicLinks()
      return application
    },
    async deleteApplication(applicationId: string) {
      await deleteLinkApplicationApi(applicationId)
      this.applications = this.applications.filter((item) => item.id !== applicationId)
    },
    async saveLink(payload: LinkMutationPayload & { id?: string }) {
      this.saving = true

      try {
        const link = payload.id ? await updateLinkApi(payload.id, payload) : await createLinkApi(payload)

        if (this.adminInitialized) {
          const index = this.adminLinks.findIndex((item) => item.id === link.id)
          if (index === -1) {
            this.adminLinks = sortLinks([...this.adminLinks, link])
          } else {
            const next = [...this.adminLinks]
            next.splice(index, 1, link)
            this.adminLinks = sortLinks(next)
          }
        }

        this.invalidatePublicLinks()
        return link
      } finally {
        this.saving = false
      }
    },
    async toggleLinkVisibility(linkId: string, visible: boolean) {
      const link = await updateLinkVisibilityApi(linkId, visible)

      const index = this.adminLinks.findIndex((item) => item.id === linkId)
      if (index !== -1) {
        const next = [...this.adminLinks]
        next.splice(index, 1, link)
        this.adminLinks = sortLinks(next)
      }

      this.invalidatePublicLinks()
      return link
    },
    async deleteLink(linkId: string) {
      this.saving = true

      try {
        await deleteLinkApi(linkId)
        this.adminLinks = this.adminLinks.filter((link) => link.id !== linkId)
        this.invalidatePublicLinks()
      } finally {
        this.saving = false
      }
    },
  },
})