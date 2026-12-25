<script setup lang="ts">
import { onMounted, onUnmounted, ref, computed } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import {
  Plus,
  FileText,
  Download,
  Save,
  History,
  Trash2,
  Upload,
  ChevronDown,
  ArrowRight,
  Pencil,
} from "lucide-vue-next";
import {
  state,
  api,
  post,
  patch,
  notify,
  blankContent,
  download,
  date,
} from "../api";
import ResumePreview from "../components/ResumePreview.vue";
import VersionComparison from "../components/VersionComparison.vue";
import Modal from "../components/Modal.vue";
const list = ref<any[]>([]),
  selected = ref<any>(null),
  content = ref<any>(null),
  busy = ref(false),
  tab = ref("edit"),
  title = ref(""),
  newModal = ref(false),
  history = ref<any>(null),
  imported = ref(""),
  extracting = ref(false),
  loading = ref(true),
  loadError = ref(""),
  baseline = ref(""),
  comparing = ref(false),
  renameOpen = ref(false),
  renameTitle = ref(""),
  deleteOpen = ref(false);
const dirty = computed(
  () => !!content.value && JSON.stringify(content.value) !== baseline.value,
);
import { watch } from "vue";
watch(dirty, (value) => (state.hasUnsavedChanges = value), { immediate: true });
function mayDiscard() {
  return (
    !dirty.value ||
    window.confirm(
      "В резюме есть несохранённые изменения. Продолжить без сохранения?",
    )
  );
}
function preventUnload(e: BeforeUnloadEvent) {
  if (dirty.value) {
    e.preventDefault();
    e.returnValue = "";
  }
}
onMounted(() => window.addEventListener("beforeunload", preventUnload));
onUnmounted(() => {
  window.removeEventListener("beforeunload", preventUnload);
  state.hasUnsavedChanges = false;
});
onBeforeRouteLeave(() => mayDiscard());
const skillText = computed({
  get: () => content.value?.skills.join(", ") || "",
  set: (v: string) =>
    (content.value.skills = v
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean)),
});
async function load() {
  list.value = await api("/resumes");
}
async function choose(id: string, force = false) {
  if (!force && (selected.value?.id === id || !mayDiscard())) return;
  try {
    selected.value = await api("/resumes/" + id);
    content.value = JSON.parse(JSON.stringify(selected.value.current.content));
    baseline.value = JSON.stringify(content.value);
    imported.value = "";
    tab.value = "edit";
  } catch (e) {
    notify((e as Error).message, true);
  }
}
onMounted(async () => {
  try {
    await load();
    if (list.value.length) await choose(list.value[0].id);
  } catch (e) {
    loadError.value = (e as Error).message;
  } finally {
    loading.value = false;
  }
});
async function create() {
  if (!mayDiscard()) return;
  busy.value = true;
  try {
    const r = await post("/resumes", {
      title: title.value,
      content: blankContent(),
    });
    newModal.value = false;
    title.value = "";
    await load();
    await choose(r.id, true);
    notify("Резюме создано");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
async function rename() {
  busy.value = true;
  try {
    const updated = await patch("/resumes/" + selected.value.id, {
      title: renameTitle.value.trim(),
      expected_revision: selected.value.revision,
    });
    selected.value.title = updated.title;
    await load();
    renameOpen.value = false;
    notify("Название изменено");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
async function removeResume() {
  if (!mayDiscard()) return;
  busy.value = true;
  try {
    await api("/resumes/" + selected.value.id, { method: "DELETE" });
    deleteOpen.value = false;
    selected.value = null;
    content.value = null;
    baseline.value = "";
    await load();
    if (list.value.length) await choose(list.value[0].id, true);
    notify("Резюме убрано из списка. Документы в откликах сохранены.");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
async function save() {
  busy.value = true;
  try {
    await post("/resumes/" + selected.value.id + "/versions", {
      content: content.value,
      label: "Изменение в редакторе",
      expected_revision: selected.value.revision,
    });
    await choose(selected.value.id, true);
    await load();
    notify("Сохранена новая версия резюме");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
function addFact() {
  content.value.facts.push({
    id: crypto.randomUUID(),
    title: "",
    organization: "",
    period: "",
    description: "",
  });
}
async function restore(v: any) {
  if (!mayDiscard()) return;
  busy.value = true;
  try {
    await post("/resumes/" + selected.value.id + "/versions", {
      content: v.content,
      label: "Восстановление версии " + v.revision,
      expected_revision: selected.value.revision,
    });
    await choose(selected.value.id, true);
    notify("Создана новая версия на основе выбранной");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
async function extract(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  extracting.value = true;
  try {
    const form = new FormData();
    form.append("file", file);
    const r = await api("/documents/extract", { method: "POST", body: form });
    imported.value = r.text;
    notify("Текст извлечён. Проверьте его перед переносом в разделы.");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    extracting.value = false;
    input.value = "";
  }
}
</script>
<template>
  <div class="page">
    <div class="page-heading compact">
      <div>
        <p class="eyebrow">ВАШ ПРОФЕССИОНАЛЬНЫЙ ОПЫТ</p>
        <h1>Резюме, за которым стоите вы.</h1>
        <p class="muted">
          Соберите факты один раз. Сохраняйте отдельную версию для каждого
          направления.
        </p>
      </div>
      <button class="btn primary" @click="newModal = true">
        <Plus :size="18" />Новое резюме
      </button>
    </div>
    <p v-if="loading" class="notice" role="status">Загружаем резюме…</p>
    <p v-else-if="loadError" class="error-text" role="alert">
      {{ loadError }} Перезагрузите страницу, чтобы повторить попытку.
    </p>
    <div class="resume-tabs">
      <button
        v-for="r in list"
        :key="r.id"
        class="resume-tab"
        :class="{ active: selected?.id === r.id }"
        @click="choose(r.id)"
      >
        <FileText :size="17" />{{ r.title }}<span>v{{ r.revision }}</span>
      </button>
    </div>
    <div v-if="!loading && !loadError && !selected" class="panel empty-state">
      <FileText :size="34" />
      <h2>Начните с вашего опыта</h2>
      <p>Создайте резюме и добавьте работу, учебные или личные проекты.</p>
      <button class="btn primary" @click="newModal = true">
        Создать первое резюме
      </button>
    </div>
    <template v-if="selected"
      ><div class="editor-toolbar">
        <div class="segmented">
          <button :class="{ active: tab === 'edit' }" @click="tab = 'edit'">
            Редактор</button
          ><button
            :class="{ active: tab === 'history' }"
            @click="tab = 'history'"
          >
            <History :size="15" />История · {{ selected.versions.length }}
          </button>
        </div>
        <div class="button-row">
          <button
            class="icon-btn"
            aria-label="Переименовать резюме"
            @click="
              renameTitle = selected.title;
              renameOpen = true;
            "
          >
            <Pencil :size="17" />
          </button>
          <button
            class="icon-btn danger"
            aria-label="Удалить резюме"
            @click="deleteOpen = true"
          >
            <Trash2 :size="17" />
          </button>
          <button
            class="btn secondary small"
            @click="
              download(
                '/versions/' + selected.current.id + '/export?format=docx',
              )
            "
          >
            DOCX</button
          ><button
            class="btn secondary small"
            @click="download('/versions/' + selected.current.id + '/export')"
          >
            <Download :size="16" />PDF</button
          ><button
            v-if="tab === 'edit'"
            class="btn primary small"
            :disabled="busy || !dirty"
            @click="save"
          >
            <Save :size="16" />{{ busy ? "Сохраняем…" : "Сохранить версию" }}
          </button>
        </div>
      </div>
      <div v-if="tab === 'edit'" class="editor-grid">
        <form class="panel editor-form" @submit.prevent="save">
          <div class="section-head">
            <h2>Основная информация</h2>
            <span class="tag">v{{ selected.revision }}</span>
          </div>
          <div class="form-grid">
            <label
              >Имя и фамилия<input
                v-model="content.name"
                maxlength="150"
                placeholder="Александр Смирнов" /></label
            ><label
              >Целевая должность<input
                v-model="content.role"
                maxlength="150"
                placeholder="Например, специалист по закупкам" /></label
            ><label
              >Почта<input
                v-model="content.email"
                maxlength="254"
                placeholder="you@example.com" /></label
            ><label
              >Телефон<input
                v-model="content.phone"
                maxlength="60"
                placeholder="+7 …" /></label
            ><label class="span-2"
              >Город и формат работы<input
                v-model="content.city"
                maxlength="120"
                placeholder="Москва · удалённо"
            /></label>
          </div>
          <label
            >О себе<textarea
              v-model="content.summary"
              rows="4"
              maxlength="4000"
              placeholder="На каких задачах специализируетесь? Чем хотите заниматься?"
            ></textarea></label
          ><label
            >Навыки через запятую<input
              v-model="skillText"
              placeholder="Переговоры, Excel, управление проектами"
          /></label>
          <div class="form-section-title">
            <h2>Опыт и проекты</h2>
            <button type="button" class="text-link" @click="addFact">
              <Plus :size="16" />Добавить
            </button>
          </div>
          <div v-if="!content.facts.length" class="soft-empty">
            Учебные и личные проекты тоже подходят. Опишите реальные задачи и
            свой вклад.
          </div>
          <div
            v-for="(f, index) in content.facts"
            :key="f.id"
            class="fact-form"
          >
            <div class="fact-head">
              <span>ЗАПИСЬ {{ Number(index) + 1 }}</span
              ><button
                type="button"
                class="icon-btn danger"
                aria-label="Удалить запись опыта"
                @click="content.facts.splice(index, 1)"
              >
                <Trash2 :size="16" />
              </button>
            </div>
            <label
              >Название проекта или должность<input
                v-model="f.title"
                required
                maxlength="200"
                placeholder="Должность или название проекта"
            /></label>
            <div class="form-grid">
              <label
                >Организация<input
                  v-model="f.organization"
                  maxlength="200"
                  placeholder="Компания или личный проект" /></label
              ><label
                >Период<input
                  v-model="f.period"
                  maxlength="100"
                  placeholder="2025 — настоящее время"
              /></label>
            </div>
            <label
              >Задачи и результаты<textarea
                v-model="f.description"
                required
                rows="5"
                maxlength="4000"
                placeholder="Что вы сделали, с помощью каких инструментов и с каким результатом?"
              ></textarea></label
            ><small class="muted"
              >Не добавляйте метрики, которые не можете подтвердить.</small
            >
          </div>
          <label
            >Образование<textarea
              v-model="content.education"
              rows="3"
              maxlength="3000"
              placeholder="Вуз, направление, годы обучения"
            ></textarea>
          </label>
          <div class="import-box">
            <Upload :size="20" />
            <div>
              <strong>Уже есть готовый документ?</strong>
              <p>
                Извлеките текст из PDF, DOCX или TXT и перенесите нужные
                сведения в поля.
              </p>
              <label class="text-link upload-link"
                >{{ extracting ? "Читаем документ…" : "Выбрать файл до 5 МБ"
                }}<input
                  type="file"
                  accept=".pdf,.docx,.txt"
                  @change="extract"
                  :disabled="extracting"
                  hidden
              /></label>
            </div>
          </div>
          <label v-if="imported"
            >Текст из документа<textarea v-model="imported" rows="8" /></label
          ><button class="btn primary" :disabled="busy">
            <Save :size="17" />Сохранить новую версию
          </button>
        </form>
        <aside class="preview-column">
          <p class="preview-label">
            <span />ПРЕДПРОСМОТР ·
            {{
              dirty ? "ЕСТЬ НЕСОХРАНЁННЫЕ ИЗМЕНЕНИЯ" : "ВСЕ ИЗМЕНЕНИЯ СОХРАНЕНЫ"
            }}
          </p>
          <ResumePreview :content="content" />
          <p class="fine-print">
            Экспорт использует последнюю сохранённую версию.<br />Сначала
            сохраните изменения в редакторе.
          </p>
        </aside>
      </div>
      <section v-else class="panel">
        <div class="section-head">
          <div>
            <h2>История резюме</h2>
            <p class="muted">
              Старые версии сохраняются после каждого изменения.
            </p>
          </div>
          <button
            class="btn secondary small"
            :disabled="selected.versions.length < 2"
            @click="comparing = true"
          >
            Сравнить версии
          </button>
        </div>
        <p v-if="dirty" class="notice">
          Изменения редактора ещё не сохранены. Они остаются в редакторе;
          сравнение использует сохранённые версии.
        </p>
        <div v-for="v in selected.versions" :key="v.id" class="version-row">
          <span class="version-number">v{{ v.revision }}</span>
          <div>
            <strong>{{ v.label }}</strong
            ><small>{{ date(v.created_at) }}</small>
          </div>
          <span v-if="v.id === selected.current.id" class="pill">Текущая</span
          ><button class="btn secondary small" @click="history = v">
            Посмотреть</button
          ><button
            v-if="v.id !== selected.current.id"
            class="text-link"
            :disabled="busy"
            @click="restore(v)"
          >
            Восстановить
          </button>
        </div>
      </section></template
    ><Modal v-if="newModal" title="Новое резюме" @close="newModal = false"
      ><form class="modal-body" @submit.prevent="create">
        <p class="muted">
          Назовите направление, чтобы различать резюме в списке.
        </p>
        <label
          >Название<input
            v-model="title"
            required
            maxlength="150"
            placeholder="Например, Python · backend" /></label
        ><button class="btn primary full" :disabled="busy">
          Создать резюме <ArrowRight :size="17" />
        </button></form></Modal
    ><Modal
      v-if="history"
      :title="'Версия ' + history.revision"
      wide
      @close="history = null"
      ><div class="modal-body"><ResumePreview :content="history.content" /></div
    ></Modal>
    <Modal v-if="renameOpen" title="Название резюме" @close="renameOpen = false"
      ><form class="modal-body" @submit.prevent="rename">
        <label
          >Название<input
            v-model="renameTitle"
            required
            maxlength="150" /></label
        ><button
          class="btn primary full"
          :disabled="busy || !renameTitle.trim()"
        >
          Сохранить название
        </button>
      </form></Modal
    >
    <Modal
      v-if="deleteOpen"
      title="Убрать резюме из списка?"
      @close="deleteOpen = false"
      ><div class="modal-body">
        <p>
          Резюме и его версии будут скрыты из списка. Ранее созданные отклики
          сохранят приложенные документы.
        </p>
        <button
          class="btn danger-btn full"
          :disabled="busy"
          @click="removeResume"
        >
          Убрать резюме
        </button>
      </div></Modal
    >
    <Modal
      v-if="comparing"
      title="Сравнение версий резюме"
      wide
      @close="comparing = false"
      ><div class="modal-body">
        <VersionComparison :versions="selected.versions" /></div
    ></Modal>
  </div>
</template>
