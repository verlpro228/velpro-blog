<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { FRIEND_LINKS, FRIEND_LINK_REQUIREMENTS } from '@/constants/links'
import { useLinksStore } from '@/store/modules/links'
import type { LinkApplicationPayload } from '@/types/links'

const linksStore = useLinksStore()

const displayLinks = computed<Array<{ name: string; url: string; description: string; avatar: string }>>(() => {
  // 优先展示后台数据；接口为空（未建表/未入库）时降级用常量，保证页面不空白
  const fromApi = linksStore.links
  if (fromApi.length) {
    return fromApi
  }
  return FRIEND_LINKS.map((link) => ({
    name: link.name,
    url: link.url,
    description: link.description,
    avatar: link.avatar ?? '',
  }))
})

onMounted(() => {
  void linksStore.fetchLinks()
})

// ===== 申请友链表单 =====
const applyDialogVisible = ref(false)
const applySubmitting = ref(false)

const createInitialApplyForm = (): LinkApplicationPayload => ({
  name: '',
  url: '',
  description: '',
  avatar: '',
  contact: '',
})

const applyForm = reactive<LinkApplicationPayload>(createInitialApplyForm())

const openApplyDialog = () => {
  Object.assign(applyForm, createInitialApplyForm())
  applyDialogVisible.value = true
}

const isHttpUrl = (value: string) => /^https?:\/\/.+/i.test(value.trim())

const handleSubmitApplication = async () => {
  if (!applyForm.name.trim()) {
    ElMessage.warning('请填写站点名称')
    return
  }
  if (!isHttpUrl(applyForm.url)) {
    ElMessage.warning('请填写有效的站点地址（http/https 开头）')
    return
  }
  if (!applyForm.contact.trim()) {
    ElMessage.warning('请填写联系方式（GitHub 主页或邮箱）')
    return
  }

  applySubmitting.value = true

  try {
    await linksStore.submitApplication({
      name: applyForm.name.trim(),
      url: applyForm.url.trim(),
      description: applyForm.description.trim(),
      avatar: applyForm.avatar.trim(),
      contact: applyForm.contact.trim(),
    })
    ElMessage.success('申请已提交，等待审核通过后上架')
    applyDialogVisible.value = false
  } catch (error) {
    // 接口类错误（限流 / 重复提交 / 参数错误）由 http 拦截器统一提示；
    // 非接口异常（JS 运行时错误等）在此兜底提示并留痕，避免"点了没反应"的静默失败
    const isHttpError = Boolean((error as { response?: unknown })?.response)
    if (!isHttpError) {
      console.error('[友链申请] 提交失败', error)
      ElMessage.error('提交失败，请稍后重试')
    }
  } finally {
    applySubmitting.value = false
  }
}
</script>

<template>
  <div class="links-page px-3 pb-16 sm:px-6 sm:pb-20">
    <div class="mx-auto max-w-screen-xl">
      <section class="links-hero mb-6 px-4 sm:px-6">
        <p class="app-overline text-xs uppercase tracking-[0.32em]">友情链接</p>
        <h1 class="links-hero-title mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-[2.8rem]">
          一路上的其他站点
        </h1>
        <p class="links-hero-copy mt-4 max-w-3xl text-sm leading-7 text-slate-600 sm:text-base sm:leading-8">
          收录朋友们的博客与技术站点。想交换友链的话，看下面的申请方式，期待与你互相链接。
        </p>
      </section>

      <div v-if="displayLinks.length" class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <a
          v-for="link in displayLinks"
          :key="link.url"
          :href="link.url"
          target="_blank"
          rel="noopener"
          class="links-card group rounded-[1.5rem] border border-slate-200 bg-white p-5 shadow-sm transition duration-200 hover:-translate-y-0.5 hover:shadow-md"
        >
          <div class="flex items-center gap-3">
            <span v-if="link.avatar" class="h-11 w-11 flex-none overflow-hidden rounded-2xl">
              <img :src="link.avatar" :alt="link.name" class="h-full w-full object-cover" loading="lazy" />
            </span>
            <span
              v-else
              class="links-card-avatar flex h-11 w-11 flex-none items-center justify-center rounded-2xl text-base font-bold text-white"
            >
              {{ link.name.slice(0, 1).toUpperCase() }}
            </span>
            <div class="min-w-0">
              <p class="links-card-name truncate text-sm font-semibold text-slate-900">{{ link.name }}</p>
              <p class="links-card-url truncate text-xs text-slate-400">{{ link.url }}</p>
            </div>
          </div>
          <p class="links-card-desc mt-3 line-clamp-2 text-sm leading-6 text-slate-600">{{ link.description }}</p>
        </a>
      </div>

      <section class="links-apply mt-6 rounded-[1.75rem] border border-slate-200 bg-white px-4 py-6 shadow-sm sm:px-8 sm:py-8">
        <div class="flex flex-wrap items-center justify-between gap-4">
          <h2 class="links-apply-title text-lg font-semibold text-slate-900">申请友链</h2>
          <el-button type="primary" round @click="openApplyDialog">立即申请</el-button>
        </div>

        <ul class="links-apply-list mt-4 space-y-2.5">
          <li v-for="(requirement, index) in FRIEND_LINK_REQUIREMENTS" :key="index" class="flex items-start gap-3 text-sm leading-6 text-slate-600">
            <span class="links-apply-index mt-0.5 flex h-5 w-5 flex-none items-center justify-center rounded-full text-[11px] font-semibold">
              {{ index + 1 }}
            </span>
            <span>{{ requirement }}</span>
          </li>
        </ul>
      </section>
    </div>

    <el-dialog
      v-model="applyDialogVisible"
      title="申请友链"
      width="min(520px, 94vw)"
      destroy-on-close
      :close-on-click-modal="false"
    >
      <el-form label-position="top" @submit.prevent="handleSubmitApplication">
        <el-form-item label="站点名称" required>
          <el-input v-model="applyForm.name" placeholder="例如：张三的博客" maxlength="50" />
        </el-form-item>
        <el-form-item label="站点地址" required>
          <el-input v-model="applyForm.url" placeholder="https://example.com" />
        </el-form-item>
        <el-form-item label="一句话简介">
          <el-input v-model="applyForm.description" type="textarea" :rows="2" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="头像地址（选填，不填将使用站点名首字母头像）">
          <el-input v-model="applyForm.avatar" placeholder="https://example.com/avatar.png" />
        </el-form-item>
        <el-form-item label="联系方式（GitHub 主页或邮箱，便于审核联系）" required>
          <el-input v-model="applyForm.contact" placeholder="https://github.com/xxx 或 xxx@example.com" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="applyDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="applySubmitting" @click="handleSubmitApplication">提交申请</el-button>
      </template>
    </el-dialog>
  </div>
</template>