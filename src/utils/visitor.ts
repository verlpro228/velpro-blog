/**
 * 匿名访客标识：服务端用它把「阅读历史 / 收藏 / 阅读进度」归属到具体访客。
 *
 * 存 localStorage 而不是 cookie：前端完全可控，也不会被服务端 Set-Cookie 覆盖。
 * 代价是清除站点数据会换新标识、旧记录成为孤儿（服务端按 updated_at 定期清理）。
 */

const STORAGE_KEY = 'velpro_blog_visitor_id'

// 与后端 core/deps.py 的 VISITOR_ID_PATTERN 保持一致
const ID_PATTERN = /^[A-Za-z0-9_-]{8,64}$/

let memoryFallback = ''

function createVisitorId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }

  // 非安全上下文（http 局域网调试）没有 randomUUID，退化为时间戳 + 随机串
  return `v-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`
}

export function getVisitorId(): string {
  try {
    const cached = localStorage.getItem(STORAGE_KEY)

    if (cached && ID_PATTERN.test(cached)) {
      return cached
    }

    const created = createVisitorId()
    localStorage.setItem(STORAGE_KEY, created)
    return created
  } catch {
    // 隐私模式等场景 localStorage 不可用：退化为内存标识，至少保证本次会话内一致
    if (!memoryFallback) {
      memoryFallback = createVisitorId()
    }

    return memoryFallback
  }
}
