<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppAnalogClock from '@/components/common/AppAnalogClock.vue'
import { NAVIGATION_ITEMS } from '@/constants/app'
import { useAuth } from '@/hooks/useAuth'
import { useTheme } from '@/hooks/useTheme'
import { useUserStore } from '@/store/modules/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const { logout } = useAuth()
const { isDark, toggleTheme } = useTheme()
const githubUrl = 'https://github.com/verlpro228/velpro-blog'

// 通知 AppCommandPalette（挂载于 BaseLayout）打开全局搜索
const openCommandPalette = () => {
  window.dispatchEvent(new CustomEvent('palette:open'))
}

const isAdminRoute = computed(() => route.path.startsWith('/admin'))

// 导航高亮用 meta.navPath：文章页是 /knowledge/doc-xxx，route.path 无法直接与导航项比对
const activeNavPath = computed(() => (route.meta.navPath as string | undefined) ?? route.path)
const themeActionLabel = computed(() => (isDark.value ? '切换浅色模式' : '切换深色模式'))
</script>

<template>
  <header class="fixed inset-x-0 top-0 z-50 px-3 py-3 sm:px-4 sm:py-4">
    <div class="app-panel app-navbar-panel mx-auto max-w-7xl rounded-[1.5rem] px-4 py-3 backdrop-blur sm:rounded-full sm:px-6">
      <div class="flex items-center justify-between gap-3">
        <div class="flex shrink-0 items-center gap-2.5 sm:gap-3">
          <div
            class="h-9 w-9 shrink-0 rounded-full bg-gradient-to-br from-cyan-400 via-sky-500 to-blue-600 sm:h-10 sm:w-10"
          />
          <div class="min-w-0">
            <p class="app-overline hidden text-[10px] uppercase tracking-[0.28em] sm:block">技术知识博客</p>
            <h1 class="app-heading truncate text-base font-semibold sm:text-lg">Velpro Blog</h1>
          </div>

          <!-- 实时时钟：lg 起展示，悬停显示数字时间 -->
          <AppAnalogClock />
        </div>

        <!-- lg（1024px）起展示桌面导航：平板竖屏（768~1023）放不下完整菜单，沿用下方胶囊行；
             链接 shrink-0 whitespace-nowrap 保证中文标签永远横向单行显示 -->
        <nav class="hidden items-center gap-1 whitespace-nowrap lg:flex">
          <RouterLink
            v-for="item in NAVIGATION_ITEMS"
            :key="item.path"
            :to="item.path"
            class="app-nav-link shrink-0 whitespace-nowrap text-sm font-medium"
            :class="{ 'is-active': activeNavPath === item.path }"
          >
            {{ item.label }}
          </RouterLink>
        </nav>

        <div class="flex shrink-0 items-center gap-2 sm:gap-3 lg:gap-2 xl:gap-3">
          <button
            class="app-icon-button flex h-10 w-10 shrink-0 items-center justify-center border-0 p-0 shadow-md hover:shadow-lg sm:h-11 sm:w-11"
            type="button"
            aria-label="全局搜索（Ctrl+K）"
            title="全局搜索（Ctrl+K）"
            @click="openCommandPalette"
          >
            <svg viewBox="0 0 24 24" class="h-[18px] w-[18px]" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
              <circle cx="11" cy="11" r="6.5" />
              <path d="m16 16 4.5 4.5" />
            </svg>
          </button>

          <a
            class="app-icon-button flex h-10 w-10 shrink-0 items-center justify-center border-0 p-0 shadow-md hover:shadow-lg sm:h-11 sm:w-11"
            :href="githubUrl"
            target="_blank"
            rel="noreferrer"
            aria-label="打开 GitHub 仓库"
            title="打开 GitHub 仓库"
          >
            <svg viewBox="0 0 24 24" class="h-[18px] w-[18px]" fill="currentColor" aria-hidden="true">
              <path
                d="M12 .5C5.65.5.5 5.65.5 12a11.5 11.5 0 0 0 7.86 10.92c.58.11.79-.25.79-.56v-1.96c-3.2.7-3.88-1.36-3.88-1.36-.52-1.32-1.28-1.67-1.28-1.67-1.05-.72.08-.71.08-.71 1.16.08 1.77 1.19 1.77 1.19 1.03 1.76 2.7 1.25 3.36.96.1-.74.4-1.25.73-1.54-2.55-.29-5.24-1.27-5.24-5.68 0-1.26.45-2.28 1.18-3.08-.12-.29-.51-1.47.11-3.06 0 0 .96-.31 3.15 1.18a10.9 10.9 0 0 1 5.74 0c2.19-1.49 3.15-1.18 3.15-1.18.62 1.59.23 2.77.11 3.06.73.8 1.18 1.82 1.18 3.08 0 4.42-2.69 5.38-5.25 5.67.41.36.78 1.08.78 2.18v3.23c0 .31.21.67.8.56A11.5 11.5 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z"
              />
            </svg>
          </a>

          <button
            class="app-icon-button flex h-10 w-10 shrink-0 items-center justify-center border-0 p-0 shadow-md hover:shadow-lg sm:h-11 sm:w-11"
            type="button"
            :aria-label="themeActionLabel"
            :title="themeActionLabel"
            @click="toggleTheme"
          >
            <svg
              v-if="isDark"
              viewBox="0 0 24 24"
              class="h-[18px] w-[18px]"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
            >
              <circle cx="12" cy="12" r="4.2" />
              <path
                d="M12 2.5v2.2M12 19.3v2.2M4.93 4.93l1.56 1.56M17.51 17.51l1.56 1.56M2.5 12h2.2M19.3 12h2.2M4.93 19.07l1.56-1.56M17.51 6.49l1.56-1.56"
              />
            </svg>
            <svg
              v-else
              viewBox="0 0 24 24"
              class="h-[18px] w-[18px]"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
            >
              <path d="M21 12.8A8.8 8.8 0 1 1 11.2 3a7.1 7.1 0 0 0 9.8 9.8Z" />
            </svg>
          </button>

          <!-- 登录后展示后台入口；未登录时「登录」按钮是唯一的登录页入口，二者互斥。
               !hidden 强制移动端隐藏：.app-button-secondary 的 display 会覆盖普通 hidden（移动端由下方胶囊行承载入口） -->
          <button
            v-if="!isAdminRoute && userStore.isAuthenticated"
            class="app-button-secondary !hidden h-10 border-0 px-4 text-sm shadow-md hover:shadow-lg lg:!inline-flex lg:h-11 lg:px-5"
            type="button"
            @click="router.push('/admin/dashboard')"
          >
            进入后台
          </button>
          <button
            v-else-if="!isAdminRoute"
            class="app-button-secondary !hidden h-10 border-0 px-4 text-sm shadow-md hover:shadow-lg lg:!inline-flex lg:h-11 lg:px-5"
            type="button"
            @click="router.push('/login')"
          >
            登录
          </button>

          <!-- 退出登录：lg 起在顶行；<lg 在下方胶囊行末尾（顶行空间有限，避免溢出） -->
          <button
            v-if="userStore.isAuthenticated"
            class="app-button-secondary !hidden h-10 border-0 px-3 text-xs shadow-md hover:shadow-lg lg:!inline-flex sm:h-11 sm:px-5 sm:text-sm"
            type="button"
            @click="logout"
          >
            退出登录
          </button>
        </div>
      </div>

      <div class="mt-4 lg:hidden">
        <div
          class="flex gap-2 overflow-x-auto pb-1 [-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          <RouterLink
            v-for="item in NAVIGATION_ITEMS"
            :key="item.path"
            :to="item.path"
            class="app-route-pill shrink-0 rounded-full px-4 py-2 text-sm font-medium transition"
            :class="activeNavPath === item.path ? 'border-cyan-400/30 bg-cyan-400/12 text-[color:var(--color-text-strong)]' : ''"
          >
            {{ item.label }}
          </RouterLink>

          <button
            v-if="!isAdminRoute && userStore.isAuthenticated"
            type="button"
            class="app-route-pill shrink-0 rounded-full px-4 py-2 text-sm font-medium"
            @click="router.push('/admin/dashboard')"
          >
            后台
          </button>
          <button
            v-else-if="!isAdminRoute"
            type="button"
            class="app-route-pill shrink-0 rounded-full px-4 py-2 text-sm font-medium"
            @click="router.push('/login')"
          >
            登录
          </button>
          <button
            v-if="userStore.isAuthenticated"
            type="button"
            class="app-route-pill shrink-0 rounded-full px-4 py-2 text-sm font-medium"
            @click="logout"
          >
            退出登录
          </button>
        </div>
      </div>
    </div>
  </header>
</template>
