<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppEmptyState from '@/components/common/AppEmptyState.vue'
import AppSkeletonLines from '@/components/common/AppSkeletonLines.vue'
import { useDocsStore } from '@/store/modules/docs'

const docsStore = useDocsStore()
const route = useRoute()
const router = useRouter()

// /tags 显示全部；/tags/:tag 显示该标签下的文档（独立 URL，便于分享与收录）
const activeTag = computed(() => (typeof route.params.tag === 'string' ? route.params.tag : ''))

const tagCloud = computed(() => {
  const counter = new Map<string, number>()

  for (const doc of docsStore.docs) {
    for (const tag of doc.tags) {
      counter.set(tag, (counter.get(tag) ?? 0) + 1)
    }
  }

  return [...counter.entries()]
    .sort((left, right) => right[1] - left[1])
    .map(([name, count]) => ({ name, count }))
})

const tagExists = computed(
  () => !activeTag.value || tagCloud.value.some((tag) => tag.name === activeTag.value),
)

const taggedDocs = computed(() =>
  activeTag.value
    ? docsStore.docs.filter((doc) => doc.tags.includes(activeTag.value))
    : docsStore.docs,
)

function openTag(name: string) {
  if (!name) {
    void router.push({ name: 'tags' })
    return
  }

  void router.push({ name: 'tags', params: { tag: name } })
}

function openDoc(docId: string) {
  docsStore.setActiveDoc(docId)
  void router.push({ name: 'knowledge', params: { id: docId } })
}

onMounted(() => {
  if (!docsStore.docs.length) {
    void docsStore.fetchDocs()
  }
})
</script>

<template>
  <div class="archive-page px-3 pb-16 sm:px-6 sm:pb-20">
    <div class="mx-auto max-w-screen-xl">
      <section class="archive-hero mb-6 px-4 sm:px-6">
        <p class="app-overline text-xs uppercase tracking-[0.32em]">标签索引</p>
        <h1 class="archive-hero-title mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-[2.8rem]">
          按标签找到你关心的主题
        </h1>
        <p class="archive-hero-copy mt-4 text-sm leading-7 text-slate-600 sm:text-base sm:leading-8">
          共 {{ tagCloud.length }} 个标签、{{ docsStore.docs.length }} 篇文档。点击任意标签即可查看该主题下的全部内容。
        </p>
      </section>

      <section
        v-if="tagCloud.length"
        class="archive-tag-cloud mb-6 rounded-[1.75rem] border border-slate-200 bg-white px-4 py-6 shadow-sm sm:px-8 sm:py-6"
      >
        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            class="archive-cloud-tag rounded-full border px-3.5 py-1.5 text-xs transition"
            :class="
              !activeTag
                ? 'is-active border-[#0891b2]/30 bg-[#0891b2]/10 text-[#0891b2]'
                : 'border-slate-200 bg-slate-50 text-slate-600 hover:-translate-y-0.5 hover:border-slate-300 hover:text-slate-900'
            "
            @click="openTag('')"
          >
            全部
            <span class="archive-cloud-count ml-1 text-[10px] tabular-nums">{{ docsStore.docs.length }}</span>
          </button>
          <button
            v-for="tag in tagCloud"
            :key="tag.name"
            type="button"
            class="archive-cloud-tag rounded-full border px-3.5 py-1.5 text-xs transition"
            :class="
              activeTag === tag.name
                ? 'is-active border-[#0891b2]/30 bg-[#0891b2]/10 text-[#0891b2]'
                : 'border-slate-200 bg-slate-50 text-slate-600 hover:-translate-y-0.5 hover:border-slate-300 hover:text-slate-900'
            "
            @click="openTag(tag.name)"
          >
            {{ tag.name }}
            <span class="archive-cloud-count ml-1 text-[10px] tabular-nums">{{ tag.count }}</span>
          </button>
        </div>
      </section>

      <div
        v-if="docsStore.loading && !docsStore.docs.length"
        class="rounded-[1.75rem] border border-slate-200 bg-white p-6 shadow-sm"
      >
        <AppSkeletonLines :rows="8" />
      </div>

      <section
        v-else-if="taggedDocs.length"
        class="archive-year-card rounded-[1.75rem] border border-slate-200 bg-white px-4 py-6 shadow-sm sm:px-8 sm:py-8"
      >
        <div class="flex flex-wrap items-baseline gap-3">
          <h2 class="archive-year text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            {{ activeTag || '全部文档' }}
          </h2>
          <span
            class="archive-year-count rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-500"
          >
            {{ taggedDocs.length }} 篇
          </span>
          <RouterLink
            v-if="activeTag"
            class="ml-auto text-xs font-medium text-slate-400 transition hover:text-slate-700"
            to="/tags"
          >
            查看全部标签
          </RouterLink>
        </div>

        <ul class="archive-list mt-5 space-y-1">
          <li v-for="doc in taggedDocs" :key="doc.id">
            <button
              type="button"
              class="archive-item group flex w-full items-center gap-4 rounded-2xl px-3 py-3 text-left transition hover:bg-slate-50 sm:px-4"
              @click="openDoc(doc.id)"
            >
              <span class="archive-item-date w-24 flex-none text-xs tabular-nums text-slate-400">
                {{ doc.createTime.slice(5) }}
              </span>
              <span class="archive-item-title min-w-0 flex-1 truncate text-sm font-medium text-slate-800 sm:text-base">
                {{ doc.title }}
              </span>
              <span class="hidden flex-none gap-2 sm:flex">
                <span
                  v-if="doc.category"
                  class="archive-item-tag rounded-md border border-[#0891b2]/30 bg-[#0891b2]/10 px-2 py-0.5 text-[11px] text-[#0891b2]"
                >
                  {{ doc.category }}
                </span>
                <span
                  v-for="tag in doc.tags.filter((item) => item !== activeTag).slice(0, 2)"
                  :key="tag"
                  class="archive-item-tag rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-500"
                >
                  {{ tag }}
                </span>
              </span>
              <svg
                class="h-4 w-4 flex-none text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-slate-500"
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
            </button>
          </li>
        </ul>
      </section>

      <AppEmptyState
        v-else-if="!tagExists"
        title="标签不存在"
        description="这个标签下还没有文档，可能已被重命名或删除。"
      />

      <AppEmptyState
        v-else
        title="暂无文档"
        description="补充内容后，这里会自动按标签汇总。"
      />
    </div>
  </div>
</template>
