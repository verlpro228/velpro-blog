<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import { usePreferredReducedMotion } from "@vueuse/core";

// Kokedama（苔玉）实时互动场景：MIT 开源作品 dotty-little-studio/kokedama
// 页面为单文件内联构建（public/kokedama/index.html），配合 sandbox="allow-scripts"
// 让同源部署下的 iframe 运行在独立 opaque-origin 进程/线程中，避免 WebGL 初始化卡主线程。
// 场景已精简掉水珠/浮尘/房间烘焙等重效果，保留苔玉拖拽摆动与叶片交互；出帧后由 ready 消息接管海报。

const IFRAME_SRC = "/kokedama/index.html?dpr=1&webgl";

const rootRef = ref<HTMLElement | null>(null);
const iframeRef = ref<HTMLIFrameElement | null>(null);
const iframeSrc = ref("");
const liveReady = ref(false);
const preferredReducedMotion = usePreferredReducedMotion();
const isReduced = preferredReducedMotion.value === "reduce";

let observer: IntersectionObserver | null = null;
let visible = true;

function postToFrame(type: string) {
  iframeRef.value?.contentWindow?.postMessage({ type }, "*");
}

function handleMessage(event: MessageEvent) {
  const data = event.data as { type?: string } | null;
  if (data?.type !== "kokedama:ready") return;

  liveReady.value = true;
  if (!visible) postToFrame("kokedama:pause");
}

onMounted(() => {
  if (isReduced) return;

  iframeSrc.value = IFRAME_SRC;
  window.addEventListener("message", handleMessage);

  observer = new IntersectionObserver(
    (entries) => {
      visible = entries[0]?.isIntersecting ?? true;
      if (liveReady.value) {
        postToFrame(visible ? "kokedama:play" : "kokedama:pause");
      }
    },
    { threshold: 0.05 },
  );

  if (rootRef.value) observer.observe(rootRef.value);
});

onBeforeUnmount(() => {
  window.removeEventListener("message", handleMessage);
  observer?.disconnect();
  observer = null;
});
</script>

<template>
  <div
    ref="rootRef"
    class="hero-kokedama"
    :class="{ 'is-live': liveReady }"
    style="border-radius: inherit"
  >
    <img
      class="hero-kokedama-poster"
      src="/kokedama/poster.png"
      alt=""
      aria-hidden="true"
    />
    <iframe
      v-if="iframeSrc"
      ref="iframeRef"
      class="hero-kokedama-scene"
      :src="iframeSrc"
      title="苔玉 Kokedama：可拖拽互动的苔藓球与红枫"
      loading="eager"
      allow="autoplay"
      sandbox="allow-scripts"
    />
  </div>
</template>

<style scoped>
.hero-kokedama {
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
  background: #130f0a;
}

.hero-kokedama-poster,
.hero-kokedama-scene {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.hero-kokedama-poster {
  display: block;
  object-fit: cover;
  opacity: 1;
  transition: opacity 0.5s ease;
}

.hero-kokedama-scene {
  display: block;
  border: 0;
  background: #130f0a;
  opacity: 0;
  transition: opacity 0.5s ease;
}

.hero-kokedama.is-live .hero-kokedama-poster {
  opacity: 0;
  pointer-events: none;
}

.hero-kokedama.is-live .hero-kokedama-scene {
  opacity: 1;
}
</style>
