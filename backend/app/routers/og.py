"""社交分享卡片（Open Graph）：为文章 URL 服务端返回带 og: meta 的 HTML。

为什么必须有这层：
- 社交爬虫（微信/飞书/X）抓取时不执行 JS，只读服务端首次返回的 HTML 的 <head>。
- SPA 所有页面首次都返回同一个 index.html，og:title/description 是"站点级"的，
  无法按文章区分。所以必须让服务端对 /knowledge/:id 返回一份"文章级"的 HTML。

本文件提供三个端点（根级，需 vercel.json 单独放行；本地由 vite 代理转发）：
- /knowledge/{doc_id}     返回带文章级 og: meta 的精简 HTML，真实浏览器会继续加载 SPA
- /_og-img/{doc_id}.svg   动态生成 1200x630 文章标题卡(SVG 纯文本，不占存储)
- /_og-img/logo.svg       站点级默认分享卡

按项目约束：不引入任何图片存储 / Pillow 等重库，SVG 为纯字符串拼装，对低内存 MySQL 友好。
"""

from functools import lru_cache
import re

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from ..core.config import ROOT_DIR, get_settings
from ..core.deps import get_db
from ..models import Doc

router = APIRouter()

# 与 dist/index.html 的站点级 OG 保持一致；作为文章缺摘要/标题时的兜底
SITE_NAME = "Velpro Blog"
SITE_DESC = "基于 Vue 3 + FastAPI 的个人技术知识博客，涵盖前端知识库、项目作品展示与 AI 流式答疑。"

# 三段式渐变，主打深色科技感；偏好与站点深色主题(GitHub Dark)呼应
CARD_STOPS = ["#0b3b64", "#083c4f", "#0f1224"]


def _escape(text: str) -> str:
    """转义 HTML 特殊字符，避免标题/描述中的 & < > 破坏 meta 或 SVG 结构。"""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def _svg_escape(text: str) -> str:
    """专用于注入 SVG 文本的转义（SVG 里 & < > 需转义，引号落到属性时才需要）。"""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


@lru_cache(maxsize=1)
def _spa_skeleton() -> str:
    """从构建产物 dist/index.html 提取 SPA 资源标签（主 JS 入口 + 全部样式表）。

    生产环境 article URL 由本路由返回 HTML，真实浏览器需要加载 Vite 生成的真实资源。
    hash 化的文件名每次构建都会变，因此不能硬编码，须解析 dist/index.html 得到。
    找不到 dist（本地开发）时返回空串，退化为只导 og meta（不影响真实浏览器本地 dev）。
    """
    index = ROOT_DIR / "dist" / "index.html"
    if not index.exists():
        return ""
    try:
        html = index.read_text(encoding="utf-8")
    except OSError:
        return ""

    parts: list[str] = []
    # 主入口：<script type="module" crossorigin src="/assets/index-*.js">（首个 module 脚本即入口）
    for match in re.finditer(
        r'<script[^>]*type="module"[^>]*src="(/assets/[^"]+\.js)"[^>]*>', html
    ):
        src = match.group(1)
        parts.append(f'<script type="module" crossorigin src="{src}"></script>')
        break  # 只要主入口（其余是 modulepreload 预加载，非必需，保持 header 简洁）

    # 样式表：OG 导入全部 CSS，避免真实浏览器二次渲染无样式
    for match in re.finditer(r'<link[^>]*rel="stylesheet"[^>]*href="(/assets/[^"]+\.css)"[^>]*/?>', html):
        href = match.group(1)
        parts.append(f'<link rel="stylesheet" crossorigin href="{href}"/>')

    return "\n".join(parts)


def build_og_svg(title: str, *, subtitle: str) -> str:
    """生成 1200x630 的文章分享卡片(SVG)。

    只含文字与渐变背景，不依赖任何图片资源；社交平台可用 `og:image` 抓取渲染。
    """
    stops = "".join(
        f'<stop offset="{i / max(len(CARD_STOPS) - 1, 1):.2f}" stop-color="{c}"/>'
        for i, c in enumerate(CARD_STOPS)
    )
    # 标题最多显示两行，过长省略号收尾（SVG 不会自动换行，按字符数粗分）
    title_safe = _svg_escape(title)
    if len(title_safe) > 56:
        title_safe = title_safe[:54] + "…"
    subtitle_safe = _svg_escape(subtitle)[:80]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      {stops}
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)"/>
  <circle cx="1050" cy="120" r="260" fill="#ffffff" opacity="0.05"/>
  <circle cx="180" cy="540" r="200" fill="#22d3ee" opacity="0.06"/>
  <text x="80" y="200" font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="34" fill="#7dd3fc" letter-spacing="2">{_svg_escape(SITE_NAME)}</text>
  <text x="80" y="330" font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-weight="600" font-size="56" fill="#f1f5f9">{title_safe}</text>
  <text x="80" y="430" font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="28" fill="#cbd5e1">{subtitle_safe}</text>
  <rect x="80" y="560" width="120" height="4" rx="2" fill="#22d3ee"/>
</svg>"""


def build_og_html(doc: Doc, doc_url: str, og_image: str) -> str:
    """为单篇文章生成带 og: meta 的精简 HTML。

    真实浏览器会通过 <script module> 继续加载 SPA（资源路径均来自 index.html）；
    社交爬虫只读 <head>，因此能拿到文章级 og:title/description/image。
    """
    site = get_settings().site_url.rstrip("/")
    title = _escape(doc.title or "")
    description = _escape(doc.summary or doc.title or "")
    assets = _spa_skeleton()

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<link rel="icon" href="/favicon.svg"/>
<meta name="robots" content="index,follow"/>
<meta name="description" content="{description}"/>
<meta property="og:type" content="article"/>
<meta property="og:site_name" content="{SITE_NAME}"/>
<meta property="og:title" content="{title}"/>
<meta property="og:description" content="{description}"/>
<meta property="og:url" content="{_escape(doc_url)}"/>
<meta property="og:image" content="{_escape(og_image)}"/>
<meta property="article:published_time" content="{_escape(doc.create_time or '')}"/>
{assets}
<title>{title}</title>
</head>
<body>
<div id="app"></div>
<script>window.__PRELOADED_OG__={{docId:"{_escape(doc.id)}"}}</script>
</body>
</html>"""


@router.get("/_og-img/logo.svg")
def og_logo():
    """站点级默认分享卡 SVG。"""
    svg = build_og_svg("Velpro Blog", subtitle=SITE_DESC)
    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, s-maxage=86400, stale-while-revalidate=604800"},
    )


@router.get("/_og-img/{doc_id}.svg")
def og_doc_image(doc_id: str, db: Session = Depends(get_db)):
    """单篇文章分享卡 SVG；仅在文档存在时生成，否则 404。"""
    doc = db.get(Doc, doc_id)
    if doc is None or doc.status != "published":
        return Response(content="", status_code=404)
    svg = build_og_svg(doc.title or "", subtitle=doc.summary or "")
    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, s-maxage=3600, stale-while-revalidate=86400"},
    )


@router.get("/knowledge/{doc_id}")
def og_page(doc_id: str, db: Session = Depends(get_db)):
    """为文章 URL 返回带 og: meta 的 HTML（首页级 OG 的按文章扩展）。"""
    doc = db.get(Doc, doc_id)
    if doc is None or doc.status != "published":
        # 草稿/不存在：交给 SPA 兜底渲染 404，避免直接暴露
        assets = _spa_skeleton()
        return Response(
            content=(
                f"<!doctype html><html><head>{assets}</head>"
                "<body><div id=\"app\"></div></body></html>"
            ),
            media_type="text/html",
        )

    site = get_settings().site_url.rstrip("/")
    doc_url = f"{site}/knowledge/{doc.id}"
    og_image = f"{site}/_og-img/{doc.id}.svg"
    html = build_og_html(doc, doc_url, og_image)
    return Response(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={"Cache-Control": "public, s-maxage=3600, stale-while-revalidate=300"},
    )