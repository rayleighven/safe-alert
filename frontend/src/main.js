import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { installRequiredFieldValidation } from './services/formValidation'
import { getPostSignOutRoute } from './services/rememberedSignIn'
import { SESSION_ENDED_EVENT } from './services/sessionEvents'
import router from './router'
import './styles/tokens.css'
import './assets/main.css'
import './styles/mobile.css'
 
const app = createApp(App)
installRequiredFieldValidation()
app.use(createPinia())
app.use(router)

// The axios layer only reports that the session ended; the router owns the
// redirect so the SPA is never reloaded and unsaved state is not thrown away
// by a full page navigation. Manual logout keeps its existing component-level
// navigation.
const UNAUTHENTICATED_ROUTES = new Set(['landing', 'access-select', 'login'])
window.addEventListener(SESSION_ENDED_EVENT, () => {
  if (!UNAUTHENTICATED_ROUTES.has(router.currentRoute.value.name)) {
    router.replace(getPostSignOutRoute())
  }
})

app.mount('#app')
