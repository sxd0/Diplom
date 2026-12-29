<script setup lang="ts">
import { onMounted, ref, computed, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  Search,
  Plus,
  ArrowUpRight,
  CalendarDays,
  FileText,
  Download,
  Send,
  MessageSquare,
  Save,
} from "lucide-vue-next";
import {
  ApiError,
  api,
  post,
  patch,
  notify,
  statuses,
  date,
  datetime,
  download,
} from "../api";
import Modal from "../components/Modal.vue";
import ResumePreview from "../components/ResumePreview.vue";
const route = useRoute(),
  router = useRouter(),
  apps = ref<any[]>([]),
  search = ref(""),
  selected = ref<any>(null),
  events = ref<any[]>([]),
  note = ref(""),
  next = ref(""),
  eventText = ref(""),
  tab = ref("details"),
  busy = ref(false),
  loading = ref(true),
  loadError = ref(""),
  conflict = ref(false);
function eventLabel(text: string) {
  return text
    .split(" → ")
    .map((s) => statuses[s] || s)
    .join(" → ");
}
const visible = computed(() =>
  apps.value.filter((a) =>
    (a.vacancy_snapshot.company + " " + a.vacancy_snapshot.title)
      .toLowerCase()
      .includes(search.value.toLowerCase()),
  ),
);
async function load() {
  apps.value = await api("/applications");
}
async function open(a: any) {
  conflict.value = false;
  selected.value = structuredClone(JSON.parse(JSON.stringify(a)));
  note.value = a.note;
  next.value = a.next_action_at
    ? new Date(
        new Date(a.next_action_at).getTime() -
          new Date(a.next_action_at).getTimezoneOffset() * 60000,
      )
        .toISOString()
        .slice(0, 16)
    : "";
  tab.value = "details";
  events.value = await api("/applications/" + a.id + "/events");
}
async function openQuery() {
  const a = apps.value.find((a) => a.id === route.query.open);
  if (a) await open(a);
}
onMounted(async () => {
  try {
    await load();
    await openQuery();
  } catch (e) {
    loadError.value = (e as Error).message;
  } finally {
    loading.value = false;
  }
});
watch(
  () => route.query.open,
  () => openQuery().catch((e) => notify(e.message, true)),
);
function close() {
  selected.value = null;
  if (route.query.open) router.replace("/applications");
}
async function save() {
  busy.value = true;
  try {
    const a = await patch("/applications/" + selected.value.id, {
      expected_revision: selected.value.row_revision,
      status: selected.value.status,
      note: note.value,
      next_action_at: next.value ? new Date(next.value).toISOString() : null,
    });
    await load();
    await open(a);
    notify("Карточка обновлена");
  } catch (e) {
    if (e instanceof ApiError && e.status === 409) conflict.value = true;
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
async function reloadCard() {
  if (
    !window.confirm(
      "Заменить введённые значения актуальной сохранённой карточкой?",
    )
  )
    return;
  try {
    const id = selected.value.id;
    await load();
    const latest = apps.value.find((a) => a.id === id);
    if (latest) await open(latest);
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function addEvent() {
  busy.value = true;
  try {
    await post("/applications/" + selected.value.id + "/events", {
      text: eventText.value,
    });
    eventText.value = "";
    events.value = await api("/applications/" + selected.value.id + "/events");
    notify("Заметка добавлена в историю");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <div class="page applications-page">
    <div class="page-heading compact">
      <div>
        <p class="eyebrow">ИСТОРИЯ ВАШЕГО ПОИСКА</p>
        <h1>Каждая возможность на виду.</h1>
        <p class="muted">
          Документы, этапы и договорённости — рядом с нужной компанией.
        </p>
      </div>
      <RouterLink to="/vacancies" class="btn primary"
        ><Plus :size="18" />Новый отклик</RouterLink
      >
    </div>
    <div class="board-toolbar">
      <div class="search-field">
        <Search :size="18" /><input
          v-model="search"
          aria-label="Поиск по откликам"
          placeholder="Найти компанию или позицию"
        />
      </div>
      <span class="muted"
        >{{ visible.length }} карточек · статусы обновляются вручную</span
      >
    </div>
    <p v-if="loading" class="notice" role="status">Загружаем отклики…</p>
    <p v-else-if="loadError" class="error-text" role="alert">
      {{ loadError }} Перезагрузите страницу, чтобы повторить попытку.
    </p>
    <div v-else-if="!apps.length" class="panel empty-state">
      <Send :size="34" />
      <h2>Здесь будет история поиска</h2>
      <p>
        Выберите сохранённую вакансию и резюме, чтобы создать первую карточку
        отклика.
      </p>
      <RouterLink to="/vacancies" class="btn primary"
        >Подготовить отклик</RouterLink
      >
    </div>
    <div v-else class="kanban">
      <section
        v-for="(label, status) in statuses"
        :key="status"
        class="kanban-column"
      >
        <header>
          <span class="column-dot" :class="status" />
          <h2>{{ label }}</h2>
          <span>{{ visible.filter((a) => a.status === status).length }}</span>
        </header>
        <button
          v-for="a in visible.filter((a) => a.status === status)"
          :key="a.id"
          class="application-card"
          @click="open(a).catch((e) => notify(e.message, true))"
        >
          <div class="application-company">
            <span class="company-monogram">{{
              a.vacancy_snapshot.company[0]
            }}</span
            ><ArrowUpRight :size="16" />
          </div>
          <strong>{{ a.vacancy_snapshot.company }}</strong>
          <h3>{{ a.vacancy_snapshot.title }}</h3>
          <p>{{ a.vacancy_snapshot.salary || "Условия обсуждаются" }}</p>
          <div class="card-tags">
            <span><FileText :size="13" />Резюме сохранено</span>
          </div>
          <footer>
            <span>{{ date(a.created_at) }}</span
            ><span v-if="a.next_action_at"
              ><CalendarDays :size="13" />{{ date(a.next_action_at) }}</span
            >
          </footer>
        </button>
        <div
          v-if="!visible.some((a) => a.status === status)"
          class="column-empty"
        >
          Пока нет карточек
        </div>
      </section>
    </div>
    <p class="fine-print board-hint">
      Карточка хранит выбранное резюме и описание вакансии на момент создания.
      Текущие изменения документов не затрагивают эту копию.
    </p>
    <Modal
      v-if="selected"
      :title="selected.vacancy_snapshot.company"
      wide
      @close="close"
      ><div class="modal-body application-detail">
        <div>
          <span class="eyebrow">КАРТОЧКА ОТКЛИКА</span>
          <h2>{{ selected.vacancy_snapshot.title }}</h2>
          <p class="muted">
            {{ selected.vacancy_snapshot.salary }} ·
            {{ selected.vacancy_snapshot.location }}
          </p>
        </div>
        <div class="segmented">
          <button
            :class="{ active: tab === 'details' }"
            @click="tab = 'details'"
          >
            Детали и история</button
          ><button
            :class="{ active: tab === 'resume' }"
            @click="tab = 'resume'"
          >
            <FileText :size="15" />Сохранённое резюме</button
          ><button
            :class="{ active: tab === 'vacancy' }"
            @click="tab = 'vacancy'"
          >
            Вакансия
          </button>
        </div>
        <template v-if="tab === 'details'"
          ><div v-if="conflict" class="notice inline-status" role="alert">
            <p>
              Карточка изменилась в другой вкладке. Ваши значения остаются в
              форме.
            </p>
            <button class="text-link" @click="reloadCard">
              Загрузить актуальную карточку
            </button>
          </div>
          <form @submit.prevent="save">
            <div class="form-grid">
              <label
                >Текущий этап<select v-model="selected.status">
                  <option
                    v-for="(label, key) in statuses"
                    :key="key"
                    :value="key"
                  >
                    {{ label }}
                  </option>
                </select></label
              ><label
                >Дата следующего действия<input
                  v-model="next"
                  type="datetime-local"
              /></label>
            </div>
            <label
              >Рабочая заметка<textarea
                v-model="note"
                rows="4"
                maxlength="5000"
                placeholder="Контакты рекрутера, условия и договорённости"
              ></textarea>
            </label>
            <p class="fine-print">
              Отметка «Жду ответа» означает, что вы самостоятельно отправили
              отклик работодателю.
            </p>
            <button class="btn primary" :disabled="busy">
              <Save :size="16" />Сохранить изменения
            </button>
          </form>
          <div class="section-head">
            <h2>Хронология</h2>
            <MessageSquare :size="18" />
          </div>
          <form class="event-form" @submit.prevent="addEvent">
            <textarea
              v-model="eventText"
              required
              maxlength="3000"
              rows="2"
              placeholder="Что обсудили? Какой следующий шаг?"
            /><button
              class="btn secondary"
              :disabled="busy || !eventText.trim()"
            >
              Добавить
            </button>
          </form>
          <div class="timeline">
            <article v-for="e in events" :key="e.id">
              <span class="timeline-dot" /><small>{{
                datetime(e.created_at)
              }}</small>
              <p class="preserve">
                {{ e.type === "status" ? eventLabel(e.text) : e.text }}
              </p>
            </article>
          </div></template
        ><template v-else-if="tab === 'resume'"
          ><div class="notice">
            <FileText :size="17" />
            <p>
              Это копия выбранного документа на момент создания карточки. Она не
              меняется вместе с основным резюме.
            </p>
          </div>
          <button
            class="btn secondary"
            @click="download('/applications/' + selected.id + '/export')"
          >
            <Download :size="16" />Скачать сохранённую копию</button
          ><ResumePreview :content="selected.resume_snapshot" /></template
        ><template v-else
          ><p class="preserve vacancy-description">
            {{ selected.vacancy_snapshot.description }}
          </p>
          <a
            v-if="selected.vacancy_snapshot.url"
            :href="selected.vacancy_snapshot.url"
            target="_blank"
            rel="noopener noreferrer"
            class="text-link"
            >Открыть источник <ArrowUpRight :size="16" /></a
        ></template></div
    ></Modal>
  </div>
</template>
