import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { installRequiredFieldValidation } from './services/formValidation'
import router from './router'
import './assets/main.css'
 
const app = createApp(App)
installRequiredFieldValidation()
app.use(createPinia())
app.use(router)
app.mount('#app')
