<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import {
  LayoutDashboard,
  FileText,
  BriefcaseBusiness,
  ScanLine,
  PanelsTopLeft,
  Settings,
  ArrowUpRight,
  LogOut,
  ArrowRight,
  Check,
  Layers,
  Menu,
  X,
} from "lucide-vue-next";
import { clearResumeDrafts } from "./drafts";
import { theme, setTheme, type Theme } from "./theme";
import { state, api, post, notify, authenticated } from "./api";
const route = useRoute(),
  loading = ref(true),
  busy = ref(false),
  register = ref(false),
  mobile = ref(false);
const email = ref(""),
  password = ref(""),
  name = ref(""),
  error = ref(""),
  hhAgreement = ref(false);
const testAccess = import.meta.env.DEV;
const links = [
  { to: "/", label: "Обзор", icon: LayoutDashboard },
  { to: "/resumes", label: "Мои резюме", icon: FileText },
  { to: "/vacancies", label: "Вакансии", icon: BriefcaseBusiness },
  { to: "/analysis", label: "Разбор вакансии", icon: ScanLine },
  { to: "/applications", label: "Мои отклики", icon: PanelsTopLeft },
];
onMounted(async () => {
  try {
    state.meta = await api("/meta");
    const user = await api("/auth/me").catch(() => null);
    if (user) authenticated(user);
  } catch (e) {
    error.value =
      "Не удалось связаться с сервисом. Обновите страницу или попробуйте позже.";
  } finally {
    loading.value = false;
  }
});
async function login(demo = false) {
  busy.value = true;
  error.value = "";
  try {
    const user = await post(
      register.value && !demo ? "/auth/register" : "/auth/login",
      demo
        ? { email: "demo@careerflow.local", password: "DemoCareer2026!" }
        : {
            email: email.value,
            password: password.value,
            ...(register.value
              ? { name: name.value, hh_agreement_accepted: hhAgreement.value }
              : {}),
          },
    );
    register.value = false;
    authenticated(user);
    password.value = "";
    notify(
      demo
        ? "Открыт демонстрационный аккаунт"
        : "Добро пожаловать в CareerFlow",
    );
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
async function logout() {
  if (
    state.hasUnsavedChanges &&
    !window.confirm(
      "В резюме есть несохранённые изменения. Выйти без сохранения?",
    )
  )
    return;
  clearResumeDrafts();
  try {
    await post("/auth/logout", {});
    state.user = null;
  } catch (e) {
    notify((e as Error).message, true);
  }
}
</script>
<template>
  <label class="theme-switch"
    >Тема<select
      :value="theme"
      aria-label="Тема оформления"
      @change="setTheme(($event.target as HTMLSelectElement).value as Theme)"
    >
      <option value="system">Как в системе</option>
      <option value="light">Светлая</option>
      <option value="dark">Тёмная</option>
    </select></label
  >
  <div v-if="loading" class="boot">
    <span class="brand-mark">c<span>f</span></span>
    <p>Открываем рабочее пространство…</p>
  </div>
  <div v-else-if="!state.user" class="auth-layout">
    <section class="auth-story">
      <a class="brand" href="/">
        <span class="brand-mark">c<span>f</span></span> CareerFlow</a
      >
      <div>
        <p class="eyebrow">ВАШ СЛЕДУЮЩИЙ ШАГ</p>
        <h1>Поиск работы,<br />в котором всё<br /><em>на своих местах.</em></h1>
        <p>
          Опыт, резюме и отклики — в одном пространстве.<br />От первой правки
          до нового предложения.
        </p>
        <div class="auth-points">
          <span><Check :size="17" /> Резюме под конкретную вакансию</span
          ><span><Check :size="17" /> История документов и собеседований</span
          ><span><Check :size="17" /> Контроль над каждой формулировкой</span>
        </div>
      </div>
      <small>CareerFlow · резюме и поиск работы</small>
    </section>
    <section class="auth-form-wrap">
      <form class="auth-form" @submit.prevent="login()">
        <span class="pill">РАБОЧЕЕ ПРОСТРАНСТВО СОИСКАТЕЛЯ</span>
        <h2>{{ register ? "Начнём с знакомства" : "С возвращением" }}</h2>
        <p class="muted">
          {{
            register
              ? "Создайте аккаунт и подготовьте первый отклик."
              : "Продолжите свой поиск с того места, где остановились."
          }}
        </p>
        <label v-if="register"
          >Как вас зовут<input
            v-model="name"
            required
            minlength="2"
            autocomplete="name"
            placeholder="Имя и фамилия" /></label
        ><label
          >Электронная почта<input
            v-model="email"
            type="email"
            required
            autocomplete="email"
            placeholder="you@example.com" /></label
        ><label
          >Пароль<input
            v-model="password"
            type="password"
            required
            minlength="10"
            :autocomplete="register ? 'new-password' : 'current-password'"
            placeholder="Не менее 10 символов"
        /></label>
        <label v-if="register && state.meta?.hh_enabled" class="check-label"
          ><input v-model="hhAgreement" type="checkbox" required />Принимаю
          <a
            href="https://hh.ru/account/agreement"
            target="_blank"
            rel="noopener noreferrer"
            class="text-link"
            >соглашение об оказании услуг по содействию в трудоустройстве
            (оферту) hh.ru</a
          ></label
        >
        <p v-if="error" class="error-text" role="alert">{{ error }}</p>
        <button class="btn primary full" :disabled="busy">
          {{
            busy
              ? "Открываем…"
              : register
                ? "Создать аккаунт"
                : "Войти в пространство"
          }}<ArrowRight :size="18" /></button
        ><button
          v-if="testAccess && state.meta?.demo_available"
          type="button"
          class="btn secondary full"
          :disabled="busy"
          @click="login(true)"
        >
          Ознакомиться с примером <ArrowUpRight :size="17" />
        </button>
        <p class="auth-switch">
          {{ register ? "Уже есть аккаунт?" : "Впервые здесь?" }}
          <button
            type="button"
            @click="
              register = !register;
              error = '';
            "
          >
            {{ register ? "Войти" : "Создать аккаунт" }}
          </button>
        </p>
        <p v-if="testAccess && state.meta?.demo_available" class="fine-print">
          Пример содержит вымышленные вакансии и резюме.<br />Для личных
          документов создайте отдельный аккаунт.
        </p>
      </form>
    </section>
  </div>
  <div v-else class="app-shell">
    <button
      class="mobile-menu icon-btn"
      aria-label="Открыть меню"
      @click="mobile = !mobile"
    >
      <Menu />
    </button>
    <aside class="sidebar" :class="{ open: mobile }">
      <a class="brand" href="/">
        <span class="brand-mark">c<span>f</span></span> CareerFlow</a
      >
      <p class="nav-label">РАБОЧЕЕ ПРОСТРАНСТВО</p>
      <nav>
        <RouterLink
          v-for="link in links"
          :key="link.to"
          :to="link.to"
          :class="{ active: route.path === link.to }"
          @click="mobile = false"
          ><component :is="link.icon" :size="19" />{{ link.label
          }}<span v-if="route.path === link.to" class="nav-dot"
        /></RouterLink>
      </nav>
      <div class="sidebar-note">
        <Layers :size="22" /><strong
          >Каждый отклик —<br />со своей историей</strong
        >
        <p>Сохраняйте версии резюме,<br />чтобы помнить важное.</p>
        <RouterLink to="/applications"
          >Открыть отклики <ArrowUpRight :size="15"
        /></RouterLink>
      </div>
      <div class="sidebar-bottom">
        <RouterLink
          to="/settings"
          :class="{ active: route.path === '/settings' }"
          ><Settings :size="18" />Настройки</RouterLink
        >
        <div class="user-block">
          <span class="avatar">{{ state.user.name[0] }}</span>
          <div>
            <strong>{{ state.user.name }}</strong
            ><small>{{ state.user.email }}</small>
          </div>
          <button class="icon-btn" @click="logout" aria-label="Выйти">
            <LogOut :size="18" />
          </button>
        </div>
      </div>
    </aside>
    <div v-if="mobile" class="nav-scrim" @click="mobile = false" />
    <main class="workspace">
      <header class="topbar">
        <span
          >Личный кабинет <span class="topbar-slash">/</span>
          <strong>{{
            links.find((l) => l.to === route.path)?.label || "Настройки"
          }}</strong></span
        >
      </header>
      <RouterView />
    </main>
  </div>
  <Transition name="toast"
    ><div
      v-if="state.toast"
      class="toast"
      :class="{ error: state.error }"
      role="status"
    >
      {{ state.toast
      }}<button
        class="icon-btn"
        aria-label="Закрыть уведомление"
        @click="state.toast = ''"
      >
        <X :size="16" />
      </button></div
  ></Transition>
</template>
