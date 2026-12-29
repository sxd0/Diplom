import { createApp } from "vue";
import { createRouter, createWebHistory } from "vue-router";
import App from "./App.vue";
import Dashboard from "./views/Dashboard.vue";
import Resumes from "./views/Resumes.vue";
import Analysis from "./views/Analysis.vue";
import Applications from "./views/Applications.vue";
import Vacancies from "./views/Vacancies.vue";
import Settings from "./views/Settings.vue";
import "./style.css";
import "./theme.css";
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", component: Dashboard },
    { path: "/resumes", component: Resumes },
    { path: "/vacancies", component: Vacancies },
    { path: "/analysis", component: Analysis },
    { path: "/applications", component: Applications },
    { path: "/settings", component: Settings },
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
});
createApp(App).use(router).mount("#app");
