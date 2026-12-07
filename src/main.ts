import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import pinia from './store'
import { useTheme } from './hooks/useTheme'
import './styles/index.css'
import 'highlight.js/styles/atom-one-dark.css'
// Element Plus 按需引入（ElementPlusResolver + importStyle: 'css'）只会给「模板里写出来的组件」
// 自动带样式；在 JS 里直接调用的 ElMessage / ElMessageBox 不会，缺样式时消息会退化成
// position: static 的裸节点并被挤到视口外，用户完全看不到任何提示，这里手动补齐。
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'

const { initializeTheme } = useTheme()
initializeTheme()

const app = createApp(App)

app.use(pinia)
app.use(router)
app.mount('#app')
