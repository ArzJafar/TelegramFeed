import { createApp } from "vue"
import { createPinia } from "pinia"
import App from "./App.vue"
import { router } from "./router"
import { i18n } from "./i18n"
import { useUiStore } from "./stores/ui"
import "./styles.css"
import "./styles/tf.css"
import "./styles/foundation.css"
import "./styles/feed.css"
import "./styles/feed-a.css"
import "./styles/feed-b.css"
import "./styles/shell.css"
import "./styles/pages.css"

const pinia = createPinia()
const app = createApp(App)
app.use(pinia)
app.use(i18n)
app.use(router)
// Initialise once before mount so system theme listeners and root attributes are live.
useUiStore(pinia)
app.mount("#app")
