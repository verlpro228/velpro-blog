<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import AppSkeletonLines from '@/components/common/AppSkeletonLines.vue'
import { useDocsStore } from '@/store/modules/docs'
import type { KnowledgeDoc } from '@/types/content'

const docsStore = useDocsStore()
const router = useRouter()

const yearGroups = computed(() => {
  const groups = new Map<string, KnowledgeDoc[]>()

  for (const doc of docsStore.docs) {
    const year = doc.createTime.slice(0, 4)

    if (!groups.has(year)) {
      groups.set(year, [])
    }

    groups.get(year)!.push(doc)
  }

  // docs 已按创建时间倒序，分组按年份倒序排列
  return [...groups.entries()]
    .sort((left, right) => right[0].localeCompare(left[0]))
    .map(([year, docs]) => ({ year, docs }))
})

type TimelineNode =
  | { kind: 'year'; year: string; count: number }
  | { kind: 'doc'; doc: KnowledgeDoc; side: 'left' | 'right' }

// 扁平化成「年份节点 + 文档卡片」序列，文档卡片左右交替，供之字形时间线渲染
const timelineNodes = computed<TimelineNode[]>(() => {
  const nodes: TimelineNode[] = []
  let docIndex = 0

  for (const group of yearGroups.value) {
    nodes.push({ kind: 'year', year: group.year, count: group.docs.length })

    for (const doc of group.docs) {
      nodes.push({
        kind: 'doc',
        doc,
        side: docIndex % 2 === 0 ? 'left' : 'right',
      })
      docIndex += 1
    }
  }

  return nodes
})

onMounted(() => {
  if (!docsStore.docs.length) {
    void docsStore.fetchDocs()
  }
})

function openDoc(docId: string) {
  docsStore.setActiveDoc(docId)
  // 直接跳到文章独立 URL，链接可分享
  void router.push({ name: 'knowledge', params: { id: docId } })
}
</script>

<template>
  <div class="archive-page px-3 pb-16 sm:px-6 sm:pb-20">
    <div class="mx-auto max-w-screen-xl">
      <section class="archive-hero mb-6 px-4 sm:px-6">
        <p class="app-overline text-xs uppercase tracking-[0.32em]">文档归档</p>
        <h1 class="archive-hero-title mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-[2.8rem]">
          时间线里的每一篇沉淀
        </h1>
        <p class="archive-hero-copy mt-4 text-sm leading-7 text-slate-600 sm:text-base sm:leading-8">
          按年份回看全部已发布文档，共 {{ docsStore.docs.length }} 篇。点击任意一篇即可进入知识库阅读。
        </p>
      </section>

      <div v-if="docsStore.loading && !docsStore.docs.length" class="rounded-[1.75rem] border border-slate-200 bg-white p-6 shadow-sm">
        <AppSkeletonLines :rows="8" />
      </div>

      <div v-else class="archive-timeline">
        <template v-for="node in timelineNodes" :key="node.kind === 'year' ? `year-${node.year}` : node.doc.id">
          <div v-if="node.kind === 'year'" class="archive-timeline-year">
            <span class="archive-timeline-year-badge">
              {{ node.year }}
              <span class="archive-timeline-year-count">{{ node.count }} 篇</span>
            </span>
          </div>

          <div v-else class="archive-timeline-row" :class="node.side === 'left' ? 'is-left' : 'is-right'">
            <button type="button" class="archive-timeline-card group" @click="openDoc(node.doc.id)">
              <div class="flex items-start justify-between gap-3">
                <div class="min-w-0">
                  <p class="archive-timeline-date">{{ node.doc.createTime }}</p>
                  <h3 class="archive-timeline-title">{{ node.doc.title }}</h3>
                </div>
                <svg
                  class="archive-timeline-arrow h-4 w-4 flex-none transition-transform duration-200 group-hover:translate-x-0.5"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <path d="M5 12h14" />
                  <path d="m12 5 7 7-7 7" />
                </svg>
              </div>

              <div class="mt-3 flex flex-wrap gap-1.5">
                <span v-if="node.doc.category" class="archive-timeline-category">
                  {{ node.doc.category }}
                </span>
                <span v-for="tag in node.doc.tags.slice(0, 3)" :key="tag" class="archive-timeline-tag">
                  {{ tag }}
                </span>
              </div>
            </button>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ===== 之字形时间线：中央竖线 + 左右交替卡片 ===== */
.archive-timeline {
  position: relative;
  padding: 4px 0 12px;
}

/* 中央连线：两端淡出，避免生硬截断 */
.archive-timeline::before {
  content: '';
  position: absolute;
  left: 50%;
  top: 0;
  bottom: 0;
  width: 2px;
  transform: translateX(-50%);
  background: linear-gradient(
    to bottom,
    transparent,
    rgba(8, 145, 178, 0.28) 4%,
    rgba(8, 145, 178, 0.28) 96%,
    transparent
  );
}

/* 年份节点：实心胶囊盖住中央线 */
.archive-timeline-year {
  position: relative;
  z-index: 2;
  display: flex;
  justify-content: center;
  margin: 26px 0 22px;
}

.archive-timeline-year:first-child {
  margin-top: 0;
}

.archive-timeline-year-badge {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  padding: 7px 20px;
  border-radius: 999px;
  border: 1px solid rgba(8, 145, 178, 0.28);
  background: var(--color-bg-secondary);
  color: var(--color-text-strong);
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.01em;
  box-shadow: 0 8px 20px rgba(8, 145, 178, 0.1);
}

.archive-timeline-year-count {
  font-size: 11px;
  font-weight: 500;
  color: var(--color-text-subtle);
}

/* 卡片行：左侧卡片贴左，右侧卡片贴右 */
.archive-timeline-row {
  position: relative;
  display: flex;
  margin-bottom: 18px;
}

.archive-timeline-row.is-left {
  justify-content: flex-start;
}

.archive-timeline-row.is-right {
  justify-content: flex-end;
}

/* 卡片到中央线的横向连接线：46px 正好等于卡片与中线的间距 */
.archive-timeline-row::after {
  content: '';
  position: absolute;
  top: 30px;
  width: 46px;
  height: 2px;
  background: rgba(8, 145, 178, 0.28);
}

.archive-timeline-row.is-left::after {
  right: 50%;
}

.archive-timeline-row.is-right::after {
  left: 50%;
}

/* 中央线上的节点圆点 */
.archive-timeline-row::before {
  content: '';
  position: absolute;
  left: 50%;
  top: 26px;
  z-index: 2;
  width: 10px;
  height: 10px;
  border-radius: 999px;
  background: #0891b2;
  transform: translateX(-50%);
  box-shadow: 0 0 0 4px var(--color-bg);
}

.archive-timeline-card {
  position: relative;
  width: calc(50% - 46px);
  padding: 18px 20px;
  text-align: left;
  border-radius: 22px;
  border: 1px solid var(--color-border);
  background: var(--color-bg-secondary);
  color: var(--color-text);
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.06);
  transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
  cursor: pointer;
}

.archive-timeline-card:hover {
  transform: translateY(-2px);
  border-color: rgba(8, 145, 178, 0.35);
  box-shadow: 0 16px 32px rgba(8, 145, 178, 0.12);
}

.archive-timeline-date {
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--color-text-subtle);
}

.archive-timeline-title {
  margin-top: 6px;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.5;
  color: var(--color-text-strong);
}

.archive-timeline-arrow {
  color: var(--color-text-subtle);
  opacity: 0.6;
}

.archive-timeline-card:hover .archive-timeline-arrow {
  opacity: 1;
  color: #0891b2;
}

.archive-timeline-category,
.archive-timeline-tag {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 2px 9px;
  font-size: 10px;
  line-height: 1.4;
}

.archive-timeline-category {
  color: #0891b2;
  border: 1px solid rgba(8, 145, 178, 0.3);
  background: rgba(8, 145, 178, 0.1);
}

.archive-timeline-tag {
  color: var(--color-text-subtle);
  border: 1px solid var(--color-border);
  background: var(--color-surface-soft);
}

/* 移动端：中线移到左侧，卡片单列，隐藏横向连接线 */
@media (max-width: 767px) {
  .archive-timeline::before {
    left: 7px;
  }

  .archive-timeline-year {
    justify-content: flex-start;
    padding-left: 28px;
    margin: 22px 0 18px;
  }

  .archive-timeline-row {
    justify-content: flex-start !important;
    padding-left: 28px;
  }

  .archive-timeline-row::after {
    display: none;
  }

  .archive-timeline-row::before {
    left: 7px;
    top: 26px;
  }

  .archive-timeline-card {
    width: 100%;
  }
}
</style>
