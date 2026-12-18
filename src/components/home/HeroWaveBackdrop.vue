<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import { usePreferredReducedMotion } from "@vueuse/core";

// 纯装饰背景层：不参与布局、不接收指针事件、不被 GSAP 选中。
// 视觉参考 Velo 首页的多色波形——一条水平基线 + 6 条在中间交汇、两端收敛的细线。
const canvasRef = ref<HTMLCanvasElement | null>(null);
const reducedMotion = usePreferredReducedMotion();

interface WaveLine {
  color: string;
  amplitude: number;
  frequency: number;
  speed: number;
  phase: number;
}

const lines: WaveLine[] = [
  { color: "#2563eb", amplitude: 68, frequency: 1.6, speed: 0.55, phase: 0 },
  { color: "#06b6d4", amplitude: 86, frequency: 2.1, speed: -0.42, phase: 1.1 },
  { color: "#8b5cf6", amplitude: 58, frequency: 2.7, speed: 0.68, phase: 2.3 },
  { color: "#f97316", amplitude: 78, frequency: 1.9, speed: -0.5, phase: 3.4 },
  { color: "#94a3b8", amplitude: 50, frequency: 3.2, speed: 0.36, phase: 4.5 },
  { color: "#eab308", amplitude: 65, frequency: 2.4, speed: -0.62, phase: 5.6 },
];

let ctx: CanvasRenderingContext2D | null = null;
let frameId: number | null = null;
let resizeObserver: ResizeObserver | null = null;
let intersectionObserver: IntersectionObserver | null = null;
let visible = true;
let width = 0;
let height = 0;

function resize() {
  const canvas = canvasRef.value;
  if (!canvas) return;

  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  width = rect.width;
  height = rect.height;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  ctx = canvas.getContext("2d");
  ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
}

function draw(time: number) {
  if (!ctx || width === 0 || height === 0) return;

  const isDark = document.documentElement.classList.contains("theme-dark");
  const centerY = height * 0.5;
  const seconds = time * 0.001;

  ctx.clearRect(0, 0, width, height);

  ctx.beginPath();
  ctx.strokeStyle = isDark ? "rgba(148, 163, 184, 0.20)" : "rgba(100, 116, 139, 0.16)";
  ctx.lineWidth = 1;
  ctx.moveTo(0, centerY);
  ctx.lineTo(width, centerY);
  ctx.stroke();

  ctx.lineWidth = 1.2;
  for (const line of lines) {
    ctx.beginPath();
    for (let x = 0; x <= width; x += 3) {
      const nx = x / width;
      // 两端收敛到 0、中间最大：让波形像被一条水平线“夹住”
      const envelope = Math.sin(Math.PI * nx) ** 2;
      const phase = nx * Math.PI * 2 * line.frequency + seconds * line.speed + line.phase;
      const y = centerY + Math.sin(phase) * line.amplitude * envelope;
      if (x === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = line.color;
    ctx.stroke();
  }
}

function render(now: number) {
  if (!visible) {
    frameId = null;
    return;
  }
  draw(now);
  frameId = window.requestAnimationFrame(render);
}

onMounted(() => {
  const canvas = canvasRef.value;
  if (!canvas) return;

  resize();
  resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas.parentElement ?? canvas);

  intersectionObserver = new IntersectionObserver((entries) => {
    visible = entries[0]?.isIntersecting ?? true;
    // 滚出视口时 rAF 会停止排帧；重新进入时需要显式重启
    if (visible && reducedMotion.value !== "reduce" && frameId === null) {
      frameId = window.requestAnimationFrame(render);
    }
  });
  intersectionObserver.observe(canvas);

  if (reducedMotion.value === "reduce") {
    draw(0);
  } else {
    frameId = window.requestAnimationFrame(render);
  }
});

onUnmounted(() => {
  if (frameId !== null) window.cancelAnimationFrame(frameId);
  resizeObserver?.disconnect();
  intersectionObserver?.disconnect();
});
</script>

<template>
  <canvas
    ref="canvasRef"
    class="hero-wave-backdrop pointer-events-none absolute inset-x-0 top-56 h-48 w-full"
    aria-hidden="true"
  />
</template>

<style scoped>
.hero-wave-backdrop {
  z-index: 0;
  opacity: 0.55;
  mask-image: linear-gradient(90deg, transparent 0%, #000 12%, #000 88%, transparent 100%);
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 12%, #000 88%, transparent 100%);
}

:root.theme-dark .hero-wave-backdrop {
  opacity: 0.4;
}
</style>
