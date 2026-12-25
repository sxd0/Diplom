<script setup lang="ts">
import { onMounted, ref } from "vue";
import {
  ArrowUpRight,
  ArrowRight,
  FileText,
  Send,
  MessagesSquare,
  BriefcaseBusiness,
  Plus,
  ScanLine,
  CalendarDays,
  Check,
  MoveRight,
} from "lucide-vue-next";
import { state, api, notify, statuses, datetime } from "../api";
const data = ref<any>(null),
  apps = ref<any[]>([]),
  loadError = ref("");
onMounted(async () => {
  try {
    [data.value, apps.value] = await Promise.all([
      api("/dashboard"),
      api("/applications"),
    ]);
  } catch (e) {
    loadError.value = (e as Error).message;
  }
});
const metrics = [
  {
    key: "resumes",
    label: "Сохранено резюме",
    title: "Мои резюме",
    icon: FileText,
  },
  { key: "applied", label: "Ожидают решения", title: "Отправлено", icon: Send },
  {
    key: "interview",
    label: "Продолжаем диалог",
    title: "Собеседования",
    icon: MessagesSquare,
  },
  {
    key: "offer",
    label: "Новые возможности",
    title: "Предложения",
    icon: BriefcaseBusiness,
  },
];
</script>
<template>
  <div class="page">
    <div class="page-heading">
      <div>
        <p class="eyebrow">ОБЗОР ПОИСКА</p>
        <h1>Всё начинается<br />с хорошего следующего шага.</h1>
        <p class="muted">
          {{ state.user.name }}, здесь собраны ваши документы, отклики и
          ближайшие встречи.
        </p>
      </div>
      <RouterLink to="/vacancies" class="btn primary"
        ><Plus :size="18" />Новый отклик</RouterLink
      >
    </div>
    <p v-if="loadError" class="error-text" role="alert">
      {{ loadError }} Перезагрузите страницу, чтобы повторить попытку.
    </p>
    <div v-else-if="!data" class="empty-state">Загружаем обзор…</div>
    <template v-else
      ><div class="metric-grid">
        <article v-for="m in metrics" :key="m.key" class="metric">
          <div class="metric-top">
            <span>{{ m.title }}</span
            ><component :is="m.icon" :size="19" />
          </div>
          <strong>{{
            m.key === "resumes" ? data.resumes : data.counts[m.key]
          }}</strong
          ><small>{{ m.label }}</small>
        </article>
      </div>
      <div class="dashboard-grid">
        <section class="feature-card">
          <div class="feature-copy">
            <span class="pill">ОСМЫСЛЕННАЯ ПОДГОТОВКА</span>
            <h2>
              Покажите опыт,<br />который важен<br /><em>для этой вакансии.</em>
            </h2>
            <p>
              Разберите требования, найдите подходящие<br />примеры и сохраните
              отдельную версию резюме.
            </p>
            <RouterLink to="/analysis" class="btn primary"
              >Разобрать вакансию <ArrowRight :size="17"
            /></RouterLink>
          </div>
          <div class="feature-visual" aria-hidden="true">
            <div class="mini-doc">
              <span class="mini-line accent" /><span
                class="mini-line long"
              /><span class="mini-line" />
              <div class="mini-section" />
              <span class="mini-line long" /><span class="mini-line" /><span
                class="mini-line long"
              />
            </div>
            <div class="match-tag"><Check :size="15" />Есть пример в опыте</div>
            <div class="mini-stamp"><ScanLine :size="24" /></div>
          </div>
        </section>
        <section class="panel next-steps">
          <div class="section-head">
            <h2>Ближайшие действия</h2>
            <CalendarDays :size="19" />
          </div>
          <template v-if="data.upcoming.length"
            ><RouterLink
              v-for="a in data.upcoming"
              :key="a.id"
              :to="'/applications?open=' + a.id"
              class="upcoming-item"
              ><span class="calendar-chip"
                >{{ new Date(a.next_action_at).getDate()
                }}<small>{{
                  new Date(a.next_action_at).toLocaleDateString("ru", {
                    month: "short",
                  })
                }}</small></span
              >
              <div>
                <strong>{{ a.vacancy_snapshot.company }}</strong
                ><small>{{ a.vacancy_snapshot.title }}</small
                ><span>{{ datetime(a.next_action_at) }}</span>
              </div>
              <ArrowUpRight :size="16" /></RouterLink
          ></template>
          <div v-else class="soft-empty">
            Запланируйте встречу в карточке отклика — она появится здесь.
          </div>
        </section>
      </div>
      <section class="panel">
        <div class="section-head">
          <div>
            <h2>Последние отклики</h2>
            <p class="muted">Важные детали остаются рядом с вакансией.</p>
          </div>
          <RouterLink to="/applications" class="text-link"
            >Все отклики <ArrowUpRight :size="16"
          /></RouterLink>
        </div>
        <div v-if="!apps.length" class="empty-state">
          <BriefcaseBusiness :size="30" />
          <h3>Первый отклик ещё впереди</h3>
          <p>Добавьте вакансию и выберите резюме, которое хотите отправить.</p>
          <RouterLink to="/analysis" class="btn secondary"
            >Начать подготовку</RouterLink
          >
        </div>
        <div v-else class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Компания и позиция</th>
                <th>Этап</th>
                <th>Сохранённый документ</th>
                <th />
              </tr>
            </thead>
            <tbody>
              <tr v-for="a in apps.slice(0, 5)" :key="a.id">
                <td>
                  <strong>{{ a.vacancy_snapshot.company }}</strong
                  ><small>{{ a.vacancy_snapshot.title }}</small>
                </td>
                <td>
                  <span class="status-pill" :class="a.status">{{
                    statuses[a.status]
                  }}</span>
                </td>
                <td class="muted">
                  {{ a.resume_snapshot.role || "Резюме"
                  }}<small>Сохранено с карточкой</small>
                </td>
                <td>
                  <RouterLink
                    :to="'/applications?open=' + a.id"
                    class="icon-btn"
                    aria-label="Открыть отклик"
                    ><ArrowUpRight :size="18"
                  /></RouterLink>
                </td>
              </tr>
            </tbody>
          </table>
        </div></section
    ></template>
    <footer class="page-footer">
      Небольшие шаги. Понятный прогресс.<span>CareerFlow / 2026</span>
    </footer>
  </div>
</template>
