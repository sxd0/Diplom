<script setup lang="ts">
import { onMounted, computed, ref } from "vue";
import { useRouter } from "vue-router";
import {
  Plus,
  BriefcaseBusiness,
  Search,
  ScanLine,
  ArrowRight,
  Pencil,
} from "lucide-vue-next";
import { api, post, notify } from "../api";
import Modal from "../components/Modal.vue";
const router = useRouter();
const vacancies = ref<any[]>([]),
  resumes = ref<any[]>([]),
  loading = ref(true),
  error = ref(""),
  search = ref("");
const selected = ref<any>(null),
  editing = ref(""),
  formOpen = ref(false),
  saving = ref(false),
  applicationOpen = ref(false),
  creating = ref(false),
  resumeId = ref(""),
  note = ref("");
const blank = () => ({
  company: "",
  title: "",
  description: "",
  url: "",
  salary: "",
  location: "",
});
const form = ref(blank());
const filtered = computed(() =>
  vacancies.value.filter((v) =>
    `${v.title} ${v.company} ${v.location}`
      .toLowerCase()
      .includes(search.value.toLowerCase()),
  ),
);
async function load() {
  loading.value = true;
  error.value = "";
  try {
    [vacancies.value, resumes.value] = await Promise.all([
      api("/vacancies"),
      api("/resumes"),
    ]);
    selected.value =
      vacancies.value.find((v) => v.id === selected.value?.id) ||
      vacancies.value[0] ||
      null;
    resumeId.value ||= resumes.value[0]?.id || "";
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    loading.value = false;
  }
}
onMounted(load);
function edit(v?: any) {
  editing.value = v?.id || "";
  form.value = v
    ? (Object.fromEntries(
        Object.keys(blank()).map((k) => [k, v[k] || ""]),
      ) as ReturnType<typeof blank>)
    : blank();
  formOpen.value = true;
}
async function save() {
  saving.value = true;
  try {
    const saved = await api(
      editing.value ? "/vacancies/" + editing.value : "/vacancies",
      {
        method: editing.value ? "PUT" : "POST",
        body: JSON.stringify(form.value),
      },
    );
    selected.value = saved;
    formOpen.value = false;
    await load();
    notify("Вакансия сохранена");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    saving.value = false;
  }
}
async function createApplication() {
  if (!selected.value || !resumeId.value) return;
  creating.value = true;
  try {
    const resume = await api("/resumes/" + resumeId.value);
    const application = await post("/applications", {
      vacancy_id: selected.value.id,
      version_id: resume.current.id,
      note: note.value,
    });
    applicationOpen.value = false;
    notify("Карточка отклика создана");
    await router.push({
      path: "/applications",
      query: { open: application.id },
    });
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    creating.value = false;
  }
}
</script>
<template>
  <div class="page vacancies-page">
    <div class="page-heading compact">
      <div>
        <p class="eyebrow">ВОЗМОЖНОСТИ ДЛЯ ПОИСКА</p>
        <h1>Вакансии.</h1>
        <p class="muted">
          Сохраните описание и выберите резюме для отклика. Анализ — по желанию.
        </p>
      </div>
      <button class="btn primary" @click="edit()">
        <Plus :size="18" />Добавить вакансию
      </button>
    </div>
    <p v-if="loading" class="notice" role="status">Загружаем вакансии…</p>
    <div v-else-if="error" class="panel empty-state" role="alert">
      <p>{{ error }}</p>
      <button class="btn secondary" @click="load">Повторить загрузку</button>
    </div>
    <section v-else-if="!vacancies.length" class="panel empty-state">
      <BriefcaseBusiness :size="34" />
      <h2>Сохраните интересную вакансию</h2>
      <p>
        Скопируйте описание с сайта работодателя или площадки поиска работы.
      </p>
      <button class="btn primary" @click="edit()">
        <Plus :size="17" />Добавить первую вакансию
      </button>
    </section>
    <div v-else class="analysis-layout">
      <aside class="analysis-sidebar">
        <section class="panel">
          <label class="vacancy-search"
            >Поиск<input
              v-model="search"
              type="search"
              placeholder="Компания или должность"
          /></label>
          <p v-if="!filtered.length" class="soft-empty">Совпадений нет</p>
          <button
            v-for="v in filtered"
            :key="v.id"
            class="vacancy-option"
            :class="{ active: selected?.id === v.id }"
            @click="selected = v"
          >
            <span class="company-monogram">{{ v.company[0] }}</span>
            <div>
              <strong>{{ v.company }}</strong>
              <p>{{ v.title }}</p>
              <small>{{ v.location || "Условия в описании" }}</small>
            </div>
            <ArrowRight :size="15" />
          </button>
        </section>
      </aside>
      <section v-if="selected" class="panel vacancy-workspace">
        <div class="section-head">
          <div>
            <p class="eyebrow">{{ selected.company }}</p>
            <h2>{{ selected.title }}</h2>
            <p class="muted">
              {{
                [selected.salary, selected.location].filter(Boolean).join(" · ")
              }}
            </p>
          </div>
          <button
            class="icon-btn"
            aria-label="Изменить вакансию"
            @click="edit(selected)"
          >
            <Pencil :size="18" />
          </button>
        </div>
        <div class="button-row vacancy-actions">
          <button
            class="btn primary"
            @click="
              applicationOpen = true;
              note = '';
            "
          >
            <Plus :size="17" />Создать отклик</button
          ><RouterLink
            class="btn secondary"
            :to="{ path: '/analysis', query: { vacancy: selected.id } }"
            ><ScanLine :size="17" />Разобрать с резюме</RouterLink
          ><a
            v-if="selected.url"
            class="text-link"
            :href="selected.url"
            target="_blank"
            rel="noopener noreferrer"
            >Источник <ArrowRight :size="15"
          /></a>
        </div>
        <h3>Описание вакансии</h3>
        <p class="preserve vacancy-description">{{ selected.description }}</p>
      </section>
    </div>
    <Modal
      v-if="formOpen"
      :title="editing ? 'Изменить вакансию' : 'Новая вакансия'"
      wide
      @close="formOpen = false"
      ><form class="modal-body" @submit.prevent="save">
        <div class="form-grid">
          <label
            >Компания<input
              v-model="form.company"
              required
              maxlength="150"
              placeholder="Название компании" /></label
          ><label
            >Должность<input
              v-model="form.title"
              required
              maxlength="200"
              placeholder="Например, специалист по закупкам" /></label
          ><label
            >Зарплата<input
              v-model="form.salary"
              maxlength="150"
              placeholder="От 80 000 ₽" /></label
          ><label
            >Место и формат<input
              v-model="form.location"
              maxlength="150"
              placeholder="Москва · удалённо"
          /></label>
        </div>
        <label
          >Ссылка на источник<input
            v-model="form.url"
            type="url"
            maxlength="2000"
            placeholder="https://…" /></label
        ><label
          >Полный текст вакансии<textarea
            v-model="form.description"
            required
            minlength="20"
            maxlength="14000"
            rows="10"
            placeholder="Задачи, требования и условия"
          />
        </label>
        <p class="fine-print">
          Скопируйте текст вручную: ссылка сохраняется как источник.
        </p>
        <button class="btn primary full" :disabled="saving">
          {{ saving ? "Сохраняем…" : "Сохранить вакансию" }}
        </button>
      </form></Modal
    >
    <Modal
      v-if="applicationOpen"
      title="Новый отклик"
      @close="applicationOpen = false"
      ><form class="modal-body" @submit.prevent="createApplication">
        <h3>{{ selected.title }}</h3>
        <p class="muted">{{ selected.company }}</p>
        <template v-if="resumes.length"
          ><label
            >Какое резюме приложить?<select v-model="resumeId" required>
              <option v-for="r in resumes" :key="r.id" :value="r.id">
                {{ r.title }} · v{{ r.revision }}
              </option>
            </select></label
          ><label
            >Заметка<textarea
              v-model="note"
              rows="3"
              maxlength="4000"
              placeholder="Контакт рекрутера, договорённости или важные детали"
            />
          </label>
          <p class="fine-print">
            Карточка сохранит выбранную версию резюме и описание вакансии.
            Отправьте резюме работодателю самостоятельно, затем измените статус
            отклика.
          </p>
          <button class="btn primary full" :disabled="creating">
            {{ creating ? "Создаём…" : "Создать карточку отклика"
            }}<ArrowRight :size="17" /></button></template
        ><template v-else
          ><p>
            Сначала создайте резюме, которое хотите сохранить с этим откликом.
          </p>
          <RouterLink to="/resumes" class="btn primary"
            >Создать резюме <ArrowRight :size="17" /></RouterLink
        ></template></form
    ></Modal>
  </div>
</template>
