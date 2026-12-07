"""社交分享卡片（Open Graph）：为文章 URL 服务端返回带 og: meta 的 HTML。

为什么必须有这层：
- 社交爬虫（微信/QQ/飞书/X）抓取时不执行 JS，只读服务端首次返回的 HTML 的 <head>。
- SPA 所有页面首次都返回同一个 index.html，og:title/description 是"站点级"的，
  无法按文章区分。所以必须让服务端对 /knowledge/:id 返回一份"文章级"的 HTML。

本文件只提供一个端点（根级，需 vercel.json 单独放行；本地由 vite 代理转发）：
- /knowledge/{doc_id}   返回带文章级 og: meta 的精简 HTML，真实浏览器会继续加载 SPA

配图踩坑记录（勿回退到 SVG）：
最初用 `/_og-img/{id}.svg` 动态生成文章标题卡（纯文本拼装，不占存储）。
但实测 QQ / 飞书 / 微信的分享卡片只接受位图（jpg/png/gif），SVG 会被直接忽略，
卡片退化成"只有标题+描述、没有配图"。因此改为站点固定位图 `public/og-cover.jpg`
（1200x630，约 180KB），标题与摘要本身已由 og:title / og:description 呈现，信息不丢失。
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

# 分享卡配图：固定位图（源码位于 public/og-cover.jpg，构建后输出到 /og-cover.jpg）
# 必须给绝对 URL —— 社交爬虫不解析相对路径；width/height 帮平台免去二次探测
OG_IMAGE_PATH = "/og-cover.jpg"
OG_IMAGE_WIDTH = 1200
OG_IMAGE_HEIGHT = 630


def _escape(text: str) -> str:
    """转义 HTML 特殊字符，避免标题/描述中的 & < > 破坏 meta 结构。"""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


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
<link rel="icon" type="image/png" sizes="192x192" href="{site}/favicon-192x192.png"/>
<link rel="apple-touch-icon" href="{site}/apple-touch-icon.png"/>
<meta name="robots" content="index,follow"/>
<meta name="description" content="{description}"/>
<meta property="og:type" content="article"/>
<meta property="og:site_name" content="{SITE_NAME}"/>
<meta property="og:title" content="{title}"/>
<meta property="og:description" content="{description}"/>
<meta property="og:url" content="{_escape(doc_url)}"/>
<meta property="og:image" content="{_escape(og_image)}"/>
<meta property="og:image:secure_url" content="{_escape(og_image)}"/>
<meta property="og:image:type" content="image/jpeg"/>
<meta property="og:image:width" content="{OG_IMAGE_WIDTH}"/>
<meta property="og:image:height" content="{OG_IMAGE_HEIGHT}"/>
<meta property="og:image:alt" content="{title}"/>
<meta property="article:published_time" content="{_escape(doc.create_time or '')}"/>
<meta name="twitter:card" content="summary_large_image"/>
<meta name="twitter:title" content="{title}"/>
<meta name="twitter:description" content="{description}"/>
<meta name="twitter:image" content="{_escape(og_image)}"/>
<link rel="image_src" href="{_escape(og_image)}"/>
{assets}
<title>{title}</title>
</head>
<body>
<div id="app"></div>
<script>window.__PRELOADED_OG__={{docId:"{_escape(doc.id)}"}}</script>
</body>
</html>"""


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
    og_image = f"{site}{OG_IMAGE_PATH}"
    html = build_og_html(doc, doc_url, og_image)
    return Response(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={"Cache-Control": "public, s-maxage=3600, stale-while-revalidate=300"},
    )
