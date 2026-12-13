<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useLinksStore } from '@/store/modules/links'
import { updateLinkApi } from '@/api/modules/links'
import type { FriendLink, FriendLinkApplication, LinkMutationPayload } from '@/types/links'

const linksStore = useLinksStore()

const activeTab = ref('links')

// ===== 友链管理（增删改 + 显示开关 + 拖拽排序） =====
const dialogVisible = ref(false)
const isEditMode = ref(false)
const visibilityUpdatingId = ref('')
const reorderSaving = ref(false)

interface LinkFormState extends LinkMutationPayload {
  id: string
}

const createInitialForm = (): LinkFormState => ({
  id: '',
  name: '',
  url: '',
  description: '',
  avatar: '',
  sortOrder: 0,
})

const formState = reactive<LinkFormState>(createInitialForm())

const resetForm = () => Object.assign(formState, createInitialForm())

const fillForm = (link: FriendLink) => {
  formState.id = link.id
  formState.name = link.name
  formState.url = link.url
  formState.description = link.description
  formState.avatar = link.avatar
  formState.sortOrder = link.sortOrder
}

onMounted(() => {
  void linksStore.fetchAdminLinks()
  void linksStore.fetchApplications()
})

const handleToggleVisibility = async (link: FriendLink, visible: boolean) => {
  visibilityUpdatingId.value = link.id

  try {
    await linksStore.toggleLinkVisibility(link.id, visible)
    ElMessage.success(visible ? `「${link.name}」已在前台展示` : `「${link.name}」已隐藏，前台不再展示`)
  } catch {
    // http 拦截器已提示，switch 绑定的是服务端数据，失败会自动回滚
  } finally {
    visibilityUpdatingId.value = ''
  }
}

const openCreateDialog = () => {
  resetForm()
  // 新友链默认排在末位，具体位置由列表拖动排序调整
  formState.sortOrder = linksStore.adminLinks.length
  isEditMode.value = false
  dialogVisible.value = true
}

const openEditDialog = (link: FriendLink) => {
  fillForm(link)
  isEditMode.value = true
  dialogVisible.value = true
}

const isHttpUrl = (value: string) => /^https?:\/\/.+/i.test(value.trim())

const handleSave = async () => {
  if (!formState.name.trim()) {
    ElMessage.warning('请填写友链名称')
    return
  }
  if (!isHttpUrl(formState.url)) {
    ElMessage.warning('请填写有效的站点地址（http/https 开头）')
    return
  }

  const payload: LinkMutationPayload = {
    name: formState.name.trim(),
    url: formState.url.trim(),
    description: formState.description.trim(),
    avatar: formState.avatar.trim(),
    sortOrder: formState.sortOrder,
  }

  try {
    await linksStore.saveLink(isEditMode.value ? { ...payload, id: formState.id } : payload)
    ElMessage.success(isEditMode.value ? '友链已更新' : '友链已创建')
    dialogVisible.value = false
  } catch {
    // http 拦截器已提示
  }
}

const handleDelete = async (link: FriendLink) => {
  try {
    await ElMessageBox.confirm(`确定删除友链「${link.name}」吗？删除后不可恢复。`, '删除确认', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  try {
    await linksStore.deleteLink(link.id)
    ElMessage.success('友链已删除')
  } catch {
    // http 拦截器已提示
  }
}

// ===== 拖动排序：复刻项目管理的手柄拖拽模式 =====
const tableWrapperRef = ref<HTMLDivElement | null>(null)
const dragFromIndex = ref(-1)
const dragToIndex = ref(-1)

const findRow = (target: EventTarget | null): HTMLTableRowElement | null => {
  const el = target as HTMLElement | null
  return (el?.closest?.('tr.el-table__row') as HTMLTableRowElement | undefined) ?? null
}

const rowIndex = (row: HTMLTableRowElement): number =>
  Array.from(row.parentElement?.children ?? []).indexOf(row)

const clearIndicators = () => {
  tableWrapperRef.value
    ?.querySelectorAll('tr.drag-over-top, tr.drag-over-bottom')
    .forEach((row) => row.classList.remove('drag-over-top', 'drag-over-bottom'))
}

const onHandleMouseDown = (event: MouseEvent) => {
  const handle = (event.target as HTMLElement).closest('.link-drag-handle')
  if (!handle) return
  const row = findRow(handle)
  if (row) row.draggable = true
}

const onDragStart = (event: DragEvent) => {
  const row = findRow(event.target)
  if (!row || !row.draggable) return
  dragFromIndex.value = rowIndex(row)
  dragToIndex.value = -1
  row.classList.add('is-dragging')
  event.dataTransfer?.setData('text/plain', String(dragFromIndex.value))
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'
}

const onDragOver = (event: DragEvent) => {
  if (dragFromIndex.value < 0) return
  const row = findRow(event.target)
  if (!row) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'

  const overIndex = rowIndex(row)
  if (overIndex === dragFromIndex.value) {
    dragToIndex.value = -1
    clearIndicators()
    return
  }

  const rect = row.getBoundingClientRect()
  const before = event.clientY < rect.top + rect.height / 2
  dragToIndex.value = before ? overIndex : overIndex + 1
  clearIndicators()
  row.classList.add(before ? 'drag-over-top' : 'drag-over-bottom')
}

const onDragEnd = () => {
  clearIndicators()
  resetDraggableRows()

  const from = dragFromIndex.value
  const to = dragToIndex.value
  dragFromIndex.value = -1
  dragToIndex.value = -1
  if (from < 0 || to < 0 || from === to) return

  const rows = [...linksStore.adminLinks]
  const [moved] = rows.splice(from, 1)
  rows.splice(to > from ? to - 1 : to, 0, moved)
  linksStore.adminLinks = rows
  void persistOrder()
}

const resetDraggableRows = () => {
  tableWrapperRef.value
    ?.querySelectorAll('tr[draggable="true"]')
    .forEach((row) => ((row as HTMLTableRowElement).draggable = false))
}

const persistOrder = async () => {
  const rows = linksStore.adminLinks
  const changed = rows
    .map((link, index) => ({ link, index }))
    .filter(({ link, index }) => link.sortOrder !== index)

  if (!changed.length) return

  reorderSaving.value = true
  try {
    // 本地先归一化为 0..n-1，仅把序号变化的行提交到服务端
    rows.forEach((link, index) => {
      link.sortOrder = index
    })
    await Promise.all(
      changed.map(({ link, index }) => {
        const { id, visible: _visible, ...payload } = link
        void _visible
        return updateLinkApi(id, { ...payload, sortOrder: index })
      }),
    )
    ElMessage.success('排序已保存')
  } catch {
    // http 拦截器已提示；强制刷新让列表回到服务端的真实顺序
    await linksStore.fetchAdminLinks({ force: true })
  } finally {
    reorderSaving.value = false
  }
}

// ===== 申请审核 =====
const reviewSubmittingId = ref('')

const statusTypeMap: Record<FriendLinkApplication['status'], 'warning' | 'success' | 'danger'> = {
  pending: 'warning',
  approved: 'success',
  rejected: 'danger',
}

const statusLabelMap: Record<FriendLinkApplication['status'], string> = {
  pending: '待审核',
  approved: '已通过',
  rejected: '已拒绝',
}

const handleReview = async (application: FriendLinkApplication, approved: boolean) => {
  try {
    await ElMessageBox.confirm(
      approved ? `通过后将为「${application.name}」自动创建友链并在前台展示，确定通过吗？` : `确定拒绝「${application.name}」的申请吗？`,
      approved ? '通过申请' : '拒绝申请',
      {
        confirmButtonText: approved ? '通过并上架' : '拒绝',
        cancelButtonText: '取消',
        type: approved ? 'success' : 'warning',
      },
    )
  } catch {
    return
  }

  reviewSubmittingId.value = application.id

  try {
    await linksStore.reviewApplication(application.id, approved)
    ElMessage.success(approved ? `「${application.name}」已通过并上架` : `已拒绝「${application.name}」的申请`)
  } catch {
    // http 拦截器已提示
  } finally {
    reviewSubmittingId.value = ''
  }
}

const handleDeleteApplication = async (application: FriendLinkApplication) => {
  try {
    await ElMessageBox.confirm(`确定删除「${application.name}」的这条申请记录吗？`, '删除确认', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  try {
    await linksStore.deleteApplication(application.id)
    ElMessage.success('申请记录已删除')
  } catch {
    // http 拦截器已提示
  }
}

const formatTime = (value: string) => {
  if (!value) return '-'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { hour12: false })
}
</script>

<template>
  <div class="p-4 sm:p-8">
    <div class="mb-6 flex flex-wrap items-center justify-between gap-4">
      <div>
        <p class="app-overline text-xs uppercase tracking-[0.28em]">站点关系</p>
        <h2 class="app-heading mt-2 text-xl font-semibold">友链管理</h2>
        <p class="app-caption mt-2 text-sm">友链页数据来源；申请审核通过后自动上架</p>
      </div>

      <el-button type="primary" @click="openCreateDialog">新增友链</el-button>
    </div>

    <el-tabs v-model="activeTab" class="links-admin-tabs">
      <el-tab-pane label="友链列表" name="links">
        <div
          ref="tableWrapperRef"
          class="app-panel rounded-[1.75rem] p-4 sm:p-6"
          v-loading="linksStore.adminLoading || reorderSaving"
          element-loading-text="正在保存排序…"
          @mousedown="onHandleMouseDown"
          @mouseup="resetDraggableRows"
          @dragstart="onDragStart"
          @dragover="onDragOver"
          @dragend="onDragEnd"
          @drop.prevent
        >
          <div class="flex flex-wrap items-center justify-end gap-3">
            <el-button plain :loading="linksStore.adminLoading" @click="linksStore.fetchAdminLinks({ force: true })">
              刷新
            </el-button>
          </div>

          <el-table :data="linksStore.adminLinks" row-key="id" v-loading="linksStore.adminLoading">
            <el-table-column label="排序" width="90" align="center">
              <template #default="{ $index }">
                <span class="link-drag-handle" title="按住拖动调整顺序">⠿</span>
                <span class="ml-1 text-xs text-slate-400">{{ $index + 1 }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="name" label="站点名" min-width="160" />
            <el-table-column prop="url" label="地址" min-width="220" show-overflow-tooltip />
            <el-table-column prop="description" label="简介" min-width="200" show-overflow-tooltip />
            <el-table-column label="页面展示" width="110" align="center">
              <template #default="{ row }">
                <el-switch
                  :model-value="row.visible"
                  :loading="visibilityUpdatingId === row.id"
                  @change="(value: string | number | boolean) => handleToggleVisibility(row, Boolean(value))"
                />
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150" align="center" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEditDialog(row)">编辑</el-button>
                <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>

          <p v-if="!linksStore.adminLinks.length && !linksStore.adminLoading" class="app-caption mt-4 text-sm">
            暂无友链，点击右上角「新增友链」添加，或在申请审核页通过申请自动上架。
          </p>
        </div>
      </el-tab-pane>

      <el-tab-pane label="申请审核" name="applications">
        <div class="app-panel rounded-[1.75rem] p-4 sm:p-6">
          <div class="flex flex-wrap items-center justify-end gap-3">
            <el-button
              plain
              :loading="linksStore.applicationsLoading"
              @click="linksStore.fetchApplications({ force: true })"
            >
              刷新
            </el-button>
          </div>

          <el-table
            :data="linksStore.applications"
            row-key="id"
            v-loading="linksStore.applicationsLoading"
            empty-text="暂无申请记录"
          >
            <el-table-column prop="name" label="站点名" min-width="150" />
            <el-table-column prop="url" label="地址" min-width="200" show-overflow-tooltip />
            <el-table-column prop="contact" label="联系方式" min-width="160" show-overflow-tooltip />
            <el-table-column prop="description" label="简介" min-width="180" show-overflow-tooltip />
            <el-table-column label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag :type="statusTypeMap[row.status as FriendLinkApplication['status']]" size="small">
                  {{ statusLabelMap[row.status as FriendLinkApplication['status']] }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="申请时间" width="180">
              <template #default="{ row }">{{ formatTime(row.createdAt) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="200" align="center" fixed="right">
              <template #default="{ row }">
                <template v-if="row.status === 'pending'">
                  <el-button
                    link
                    type="success"
                    :loading="reviewSubmittingId === row.id"
                    @click="handleReview(row, true)"
                  >
                    通过
                  </el-button>
                  <el-button link type="warning" :loading="reviewSubmittingId === row.id" @click="handleReview(row, false)">
                    拒绝
                  </el-button>
                </template>
                <el-button v-else link type="danger" @click="handleDeleteApplication(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog
      v-model="dialogVisible"
      :title="isEditMode ? '编辑友链' : '新增友链'"
      width="min(560px, 94vw)"
      top="8vh"
      destroy-on-close
    >
      <el-form label-position="top" @submit.prevent="handleSave">
        <el-form-item label="站点名称" required>
          <el-input v-model="formState.name" placeholder="例如：张三的博客" maxlength="50" />
        </el-form-item>
        <el-form-item label="站点地址" required>
          <el-input v-model="formState.url" placeholder="https://example.com" />
        </el-form-item>
        <el-form-item label="一句话简介">
          <el-input v-model="formState.description" type="textarea" :rows="2" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="头像地址（选填，不填将使用站点名首字母头像）">
          <el-input v-model="formState.avatar" placeholder="https://example.com/avatar.png" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="linksStore.saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.link-drag-handle {
  cursor: grab;
  padding: 2px 6px;
  border-radius: 6px;
  color: var(--color-text-subtle);
  font-size: 14px;
  line-height: 1;
  user-select: none;
  touch-action: none;
  transition:
    color 0.2s ease,
    background-color 0.2s ease;
}

.link-drag-handle:hover {
  color: var(--color-primary);
  background: var(--color-surface-soft);
}

.link-drag-handle:active {
  cursor: grabbing;
}

:deep(tr.is-dragging) {
  opacity: 0.45;
}

:deep(tr.drag-over-top td.el-table__cell) {
  box-shadow: inset 0 2px 0 var(--color-primary);
}

:deep(tr.drag-over-bottom td.el-table__cell) {
  box-shadow: inset 0 -2px 0 var(--color-primary);
}
</style>