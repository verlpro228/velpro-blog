/**
 * 写入/更新 <head> 里的 <meta name="...">。
 * 路由守卫与文章页共用，避免重复的 querySelector 样板代码。
 */
export function setMeta(name: string, content: string) {
  let tag = document.querySelector<HTMLMetaElement>(`meta[name="${name}"]`)

  if (!tag) {
    tag = document.createElement('meta')
    tag.name = name
    document.head.appendChild(tag)
  }

  tag.content = content
}

/**
 * 写入/更新 <head> 里的 <meta property="...">（Open Graph / Twitter Card 专用）。
 * OG 标签用 property 而非 name，与 setMeta 区分。
 */
export function setMetaProperty(property: string, content: string) {
  let tag = document.querySelector<HTMLMetaElement>(`meta[property="${property}"]`)

  if (!tag) {
    tag = document.createElement('meta')
    tag.setAttribute('property', property)
    document.head.appendChild(tag)
  }

  tag.content = content
}
