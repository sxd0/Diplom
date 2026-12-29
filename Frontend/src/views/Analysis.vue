<script setup lang="ts">
import { useRoute, useRouter } from "vue-router";
import { onMounted, onUnmounted, ref, computed } from "vue";
import {
  Plus,
  ScanLine,
  ArrowRight,
  Check,
  ChevronRight,
  FileText,
  Clock3,
  AlertCircle,
  BookOpen,
  Send,
  Download,
  RotateCcw,
} from "lucide-vue-next";
import { state, ApiError, api, post, notify, download, date } from "../api";
import ResumePreview from "../components/ResumePreview.vue";
import Modal from "../components/Modal.vue";
const route = useRoute(),
  router = useRouter();
const resumes = ref<any[]>([]),
  vacancies = ref<any[]>([]),
  analyses = ref<any[]>([]),
  resumeId = ref(""),
  vacancyId = ref(""),
  resume = ref<any>(null),
  analysis = ref<any>(null),
  sourceContent = ref<any>(null),
  busy = ref(false),
  appBusy = ref(false),
  selected = ref<string[]>([]),
  vacancyModal = ref(false),
  detail = ref<any>(null),
  saving = ref(false),
  loading = ref(true),
  loadError = ref(""),
  historyVersion = ref<any>(null),
  applicationVersion = ref<any>(null),
  historyLoading = ref(false),
  historyDocument = ref(false),
  externalConsent = ref(false),
  formRevision = ref<number | undefined>(),
  vacancyConflict = ref(false);
let historyRequest = 0,
  resumeRequest = 0;
const blankVacancy = () => ({
  company: "",
  title: "",
  description: "",
  url: "",
  salary: "",
  location: "",
});
const vacancyForm = ref(blankVacancy()),
  editing = ref("");
let timer: ReturnType<typeof setTimeout> | undefined;
let alive = true;
const vacancy = computed(() =>
  vacancies.value.find((v) => v.id === vacancyId.value),
);
const running = computed(() =>
  ["queued", "processing"].includes(analysis.value?.status),
);
const result = computed(() => analysis.value?.result);
const paidAnalysis = computed(
  () => state.meta?.analysis_provider === "deepseek",
);
const hhBlocked = computed(() => {
  if (!paidAnalysis.value || !vacancy.value) return false;
  if (vacancy.value.source === "hh_api") return true;
  try {
    const host = new URL(vacancy.value.url).hostname.toLowerCase();
    return host === "hh.ru" || host.endsWith(".hh.ru");
  } catch {
    return false;
  }
});
const canApply = computed(
  () =>
    !!resume.value &&
    !!analysis.value &&
    resume.value.current.id === analysis.value.version_id,
);
function resetAnalysis() {
  historyRequest++;
  analysis.value = null;
  selected.value = [];
  sourceContent.value = null;
  historyVersion.value = null;
  applicationVersion.value = null;
  externalConsent.value = false;
  historyLoading.value = false;
  clearTimeout(timer);
}

const trialAnalysis = computed(() =>
  ["demo", "stub"].includes(
    result.value?.provider || state.meta?.analysis_provider,
  ),
);
onMounted(async () => {
  try {
    [resumes.value, vacancies.value, analyses.value] = await Promise.all([
      api("/resumes"),
      api("/vacancies"),
      api("/analyses"),
    ]);
    if (resumes.value.length) {
      resumeId.value = resumes.value[0].id;
      await selectResume();
    }
    if (vacancies.value.length)
      vacancyId.value =
        vacancies.value.find((v) => v.id === route.query.vacancy)?.id ||
        vacancies.value[0].id;
  } catch (e) {
    loadError.value = (e as Error).message;
  } finally {
    loading.value = false;
  }
});
onUnmounted(() => {
  alive = false;
  clearTimeout(timer);
});
async function selectResume() {
  resetAnalysis();
  const request = ++resumeRequest;
  resume.value = null;
  if (!resumeId.value) return;
  try {
    const head = await api("/resumes/" + resumeId.value);
    if (request === resumeRequest) {
      resume.value = head;
      applicationVersion.value = head.current;
    }
  } catch (e) {
    notify((e as Error).message, true);
  }
}
function selectVacancy(id: string) {
  resetAnalysis();
  vacancyId.value = id;
  applicationVersion.value = resume.value?.current || null;
}
async function poll(id: string) {
  try {
    const a = await api("/analyses/" + id);
    if (!alive || analysis.value?.id !== id) return;
    analysis.value = a;
    if (["queued", "processing"].includes(a.status))
      timer = setTimeout(() => poll(id), 1000);
    else analyses.value = await api("/analyses");
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function run() {
  if (
    !resume.value ||
    !vacancy.value ||
    hhBlocked.value ||
    (paidAnalysis.value && !externalConsent.value)
  )
    return;
  busy.value = true;
  selected.value = [];
  historyVersion.value = resume.value.current;
  applicationVersion.value = resume.value.current;
  sourceContent.value = structuredClone(
    JSON.parse(JSON.stringify(resume.value.current.content)),
  );
  try {
    analysis.value = await post("/analyses", {
      version_id: resume.value.current.id,
      vacancy_id: vacancyId.value,
      external_processing_consent: paidAnalysis.value && externalConsent.value,
    });
    poll(analysis.value.id);
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
    externalConsent.value = false;
  }
}
async function openHistory(a: any) {
  resetAnalysis();
  resumeRequest++;
  const request = historyRequest;
  resume.value = null;
  resumeId.value = "";
  historyLoading.value = true;
  try {
    const record = await api("/analyses/" + a.id);
    const version = await api("/versions/" + record.version_id);
    let head = null;
    try {
      head = await api("/resumes/" + version.resume_id);
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 404)) throw e;
    }
    if (request !== historyRequest || !alive) return;
    analysis.value = record;
    historyVersion.value = version;
    applicationVersion.value = version;
    sourceContent.value = version.content;
    vacancyId.value = record.vacancy_id;
    resume.value = head;
    resumeId.value = head?.id || "";
    if (["queued", "processing"].includes(record.status)) poll(record.id);
  } catch (e) {
    if (request === historyRequest) notify((e as Error).message, true);
  } finally {
    if (request === historyRequest) historyLoading.value = false;
  }
}
function editVacancy(v?: any) {
  if (v?.source === "hh_api") return;
  formRevision.value = v?.row_revision;
  vacancyConflict.value = false;
  editing.value = v?.id || "";
  vacancyForm.value = v
    ? {
        company: v.company,
        title: v.title,
        description: v.description,
        url: v.url,
        salary: v.salary,
        location: v.location,
      }
    : blankVacancy();
  vacancyModal.value = true;
}
async function saveVacancy() {
  saving.value = true;
  try {
    const v = await api(
      editing.value ? "/vacancies/" + editing.value : "/vacancies",
      {
        method: editing.value ? "PUT" : "POST",
        body: JSON.stringify({
          ...vacancyForm.value,
          ...(editing.value ? { expected_revision: formRevision.value } : {}),
        }),
      },
    );
    vacancies.value = await api("/vacancies");
    selectVacancy(v.id);
    vacancyModal.value = false;
    notify("Вакансия сохранена");
  } catch (e) {
    if (e instanceof ApiError && e.status === 409) vacancyConflict.value = true;
    notify((e as Error).message, true);
  } finally {
    saving.value = false;
  }
}
async function apply() {
  if (!canApply.value) return;
  appBusy.value = true;
  try {
    await post("/analyses/" + analysis.value.id + "/apply", {
      suggestion_ids: selected.value,
      expected_revision: resume.value.revision,
    });
    resume.value = await api("/resumes/" + resumeId.value);
    applicationVersion.value = resume.value.current;
    selected.value = [];
    notify("Создана адаптированная версия. Она выбрана для нового отклика.");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    appBusy.value = false;
  }
}
async function createApplication() {
  if (!applicationVersion.value || !vacancy.value) return;
  appBusy.value = true;
  try {
    const created = await post("/applications", {
      vacancy_id: vacancyId.value,
      version_id: applicationVersion.value.id,
      note: "",
    });
    notify("Карточка отклика создана");
    await router.push({ path: "/applications", query: { open: created.id } });
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    appBusy.value = false;
  }
}
function sourceFacts(suggestion: any) {
  return (sourceContent.value?.facts || []).filter((fact: any) =>
    (suggestion.fact_ids || []).includes(fact.id),
  );
}
const matchLabels: Record<string, string> = {
  documented: "Есть пример",
  mentioned: "Только в навыках",
  not_documented: "Нет сведений",
};
</script>
<template>
  <div class="page">
    <div class="page-heading compact">
      <div>
        <p class="eyebrow">ПОДГОТОВКА К ОТКЛИКУ</p>
        <h1>Найдите точки соприкосновения.</h1>
        <p class="muted">
          Сопоставьте требования с опытом. Решите, что подчеркнуть в резюме.
        </p>
      </div>
      <button class="btn primary" @click="editVacancy()">
        <Plus :size="18" />Добавить вакансию
      </button>
    </div>
    <p v-if="loading" class="notice" role="status">
      Загружаем резюме и вакансии…
    </p>
    <p v-else-if="loadError" class="error-text" role="alert">
      {{ loadError }} Перезагрузите страницу, чтобы повторить попытку.
    </p>
    <div v-else class="analysis-layout">
      <div
        v-if="trialAnalysis"
        class="notice analysis-trial-notice"
        role="status"
      >
        <AlertCircle :size="18" />
        <p>
          Сейчас доступна пробная проверка по правилам. Она сопоставляет текст
          по ограниченному набору признаков и не выполняет полноценный
          ИИ-анализ. Проверьте выводы перед изменением резюме.
        </p>
      </div>
      <aside class="analysis-sidebar">
        <section class="panel">
          <div class="section-head">
            <h2>Мои вакансии</h2>
            <span class="tag">{{ vacancies.length }}</span>
          </div>
          <div v-if="!vacancies.length" class="soft-empty">
            Сохраните текст вакансии, чтобы начать анализ.
          </div>
          <button
            v-for="v in vacancies"
            :key="v.id"
            class="vacancy-option"
            :class="{ active: vacancyId === v.id }"
            @click="selectVacancy(v.id)"
          >
            <span class="company-monogram">{{ v.company[0] }}</span>
            <div>
              <strong>{{ v.company }}</strong>
              <p>{{ v.title }}</p>
              <small>{{ v.location || "Условия в описании" }}</small>
            </div>
            <ChevronRight :size="15" />
          </button>
        </section>
        <section v-if="analyses.length" class="panel history-panel">
          <div class="section-head">
            <h2>Недавние разборы</h2>
            <Clock3 :size="17" />
          </div>
          <button
            v-for="a in analyses.slice(0, 6)"
            :key="a.id"
            class="history-option"
            @click="openHistory(a).catch((e) => notify(e.message, true))"
          >
            <ScanLine :size="16" />
            <div>
              <strong>{{ a.vacancy_snapshot.company }}</strong
              ><small
                >{{ date(a.created_at) }} ·
                {{
                  a.status === "completed"
                    ? "готово"
                    : a.status === "failed"
                      ? "ошибка"
                      : "в работе"
                }}</small
              >
            </div>
            <ChevronRight :size="14" />
          </button>
        </section>
      </aside>
      <div class="analysis-main">
        <section class="panel analysis-controls">
          <div class="section-head">
            <div>
              <h2>Что будем сопоставлять?</h2>
              <p class="muted">
                Используется последняя сохранённая версия выбранного резюме.
              </p>
            </div>
            <ScanLine :size="22" />
          </div>
          <div class="analysis-input-row">
            <label
              >Резюме<select v-model="resumeId" @change="selectResume">
                <option value="" disabled>Выберите резюме</option>
                <option v-for="r in resumes" :key="r.id" :value="r.id">
                  {{ r.title }}
                </option>
              </select></label
            ><button
              class="btn primary"
              :disabled="
                !resume ||
                !vacancy ||
                busy ||
                running ||
                historyLoading ||
                hhBlocked ||
                (paidAnalysis && !externalConsent)
              "
              @click="run"
            >
              <ScanLine :size="17" />{{
                running ? "Анализируем…" : "Разобрать вакансию"
              }}
            </button>
          </div>
          <p v-if="hhBlocked" class="notice inline-status">
            Описание с hh.ru нельзя передавать внешнему ИИ-провайдеру. Вакансию
            можно сохранить и вести отклик без внешнего анализа.
          </p>
          <div v-else-if="paidAnalysis" class="notice inline-status">
            <label class="check-label"
              ><input v-model="externalConsent" type="checkbox" />Разрешаю
              отправить DeepSeek текст опыта, навыки, должность, раздел «О себе»
              и описание вакансии для этого анализа. Контактные поля не
              передаются, но свободный текст может содержать персональные
              данные. Проверьте его перед отправкой.</label
            >
          </div>
          <p v-if="!resumes.length" class="inline-hint">
            Сначала <RouterLink to="/resumes">создайте резюме</RouterLink> с
            описанием опыта.
          </p>
          <div v-if="vacancy" class="selected-vacancy">
            <div>
              <strong>{{ vacancy.title }}</strong>
              <p>
                {{ vacancy.company }}
                <span v-if="vacancy.salary">· {{ vacancy.salary }}</span>
              </p>
            </div>
            <button class="text-link" @click="detail = vacancy">
              Описание <ArrowRight :size="15" />
            </button>
          </div>
        </section>
        <section v-if="historyLoading" class="panel empty-state">
          <p>Загружаем сохранённые документы разбора…</p>
        </section>
        <section v-if="analysis && historyVersion" class="notice inline-status">
          <div>
            <p>
              Разбор относится к версии v{{ historyVersion.revision }} и
              сохранённому описанию «{{ analysis.vacancy_snapshot.title }}» ({{
                analysis.vacancy_snapshot.company
              }}).
              {{
                !resume
                  ? "Рабочее резюме скрыто; доступна его сохранённая редакция."
                  : ""
              }}
            </p>
            <button class="text-link" @click="historyDocument = true">
              Посмотреть исходное резюме
            </button>
            <details class="evidence">
              <summary>Описание вакансии на момент анализа</summary>
              <p class="preserve">
                {{ analysis.vacancy_snapshot.description }}
              </p>
            </details>
          </div>
        </section>
        <section v-if="running" class="panel empty-state">
          <div class="spinner" />
          <h2>Изучаем требования и ваш опыт</h2>
          <p>
            Запрос сохранён. Можно перейти в другой раздел<br />и позже открыть
            его в истории разборов.
          </p>
        </section>
        <section
          v-else-if="analysis?.status === 'failed'"
          class="panel empty-state"
        >
          <AlertCircle :size="30" />
          <h2>Анализ не завершён</h2>
          <p>{{ analysis.error }}</p>
          <button class="btn secondary" @click="run">
            <RotateCcw :size="16" />Попробовать ещё раз
          </button>
        </section>
        <template v-else-if="result"
          ><section class="analysis-summary">
            <div class="summary-icon"><BookOpen :size="24" /></div>
            <div>
              <span class="eyebrow">РЕЗУЛЬТАТ СОПОСТАВЛЕНИЯ</span>
              <h2>
                {{ result.matches.length }} пунктов для внимательного просмотра
              </h2>
              <p>{{ result.summary }}</p>
            </div>
          </section>
          <div v-for="warning in result.warnings" :key="warning" class="notice">
            <AlertCircle :size="17" />
            <p>{{ warning }}</p>
          </div>
          <section class="panel">
            <div class="section-head">
              <div>
                <h2>Требования и примеры</h2>
                <p class="muted">
                  Выводы относятся к сохранённым данным резюме, а не к вашим
                  способностям.
                </p>
              </div>
            </div>
            <div v-if="!result.matches.length" class="soft-empty">
              Не удалось выделить требования. Уточните описание вакансии или
              сохраните отклик без анализа в разделе «Вакансии».
            </div>
            <article
              v-for="(m, index) in result.matches"
              :key="index"
              class="match-row"
            >
              <div class="match-title">
                <span class="match-index">{{
                  String(Number(index) + 1).padStart(2, "0")
                }}</span>
                <h3>{{ m.requirement }}</h3>
                <span class="status-pill" :class="m.status">{{
                  matchLabels[m.status]
                }}</span>
              </div>
              <p>{{ m.explanation }}</p>
              <details v-if="m.evidence.length" class="evidence">
                <summary>Показать основание · {{ m.evidence.length }}</summary>
                <blockquote v-for="e in m.evidence" :key="e.fact_id">
                  {{ e.quote
                  }}<small>{{
                    sourceContent?.facts?.find((f: any) => f.id === e.fact_id)
                      ?.title || "Основание в сохранённом резюме"
                  }}</small>
                </blockquote>
              </details>
            </article>
          </section>
          <section class="panel">
            <div class="section-head">
              <div>
                <h2>Предложения для резюме</h2>
                <p class="muted">
                  Выберите изменения. Исходная версия останется в истории.
                </p>
              </div>
            </div>
            <div v-if="!result.suggestions.length" class="soft-empty">
              Безопасных предложений пока нет. Дополните опыт реальными
              примерами и повторите анализ.
            </div>
            <article
              v-for="s in result.suggestions"
              :key="s.id"
              class="suggestion"
            >
              <label class="check-label"
                ><input
                  v-model="selected"
                  type="checkbox"
                  :value="s.id"
                  :disabled="!sourceFacts(s).length"
                /><strong>{{
                  s.title ||
                  (s.type === "summary"
                    ? "Уточнить раздел «О себе»"
                    : "Уточнить описание опыта")
                }}</strong></label
              >
              <p>{{ s.reason }}</p>
              <details
                v-if="sourceFacts(s).length"
                class="evidence suggestion-sources"
              >
                <summary>
                  Источники предложения · {{ sourceFacts(s).length }}
                </summary>
                <blockquote v-for="fact in sourceFacts(s)" :key="fact.id">
                  <strong>{{ fact.title || "Запись опыта" }}</strong>
                  <p class="preserve">{{ fact.description }}</p>
                </blockquote>
              </details>
              <p v-else class="fine-print">
                Источник в анализируемой версии не найден. Это предложение
                нельзя применить.
              </p>
              <div class="diff-grid">
                <div>
                  <small>ТЕКУЩИЙ ТЕКСТ</small>
                  <p class="preserve">{{ s.before || "Раздел не заполнен" }}</p>
                </div>
                <div>
                  <small>ПРЕДЛОЖЕННЫЙ ТЕКСТ</small>
                  <p class="preserve">{{ s.after }}</p>
                </div>
              </div>
            </article>
            <div v-if="result.suggestions.length" class="panel-actions">
              <button
                class="btn primary"
                :disabled="!selected.length || appBusy || !canApply"
                @click="apply"
              >
                <Check :size="17" />Применить выбранное</button
              ><span class="fine-print">{{
                !canApply
                  ? "Резюме изменено. Для новых правок запустите анализ повторно."
                  : "Только после вашего подтверждения"
              }}</span>
            </div>
          </section>
          <section class="panel">
            <div class="section-head">
              <h2>Структура резюме</h2>
              <FileText :size="18" />
            </div>
            <div class="audit-grid">
              <div
                v-for="c in result.checks"
                :key="c.code"
                :class="{ passed: c.passed }"
              >
                <Check v-if="c.passed" :size="17" /><AlertCircle
                  v-else
                  :size="17"
                />{{ c.label }}
              </div>
            </div>
          </section>
          <section class="ready-card">
            <div>
              <h2>Готовы к следующему шагу?</h2>
              <p>
                Для карточки выбрана версия v{{ applicationVersion?.revision }}.
                Сохранится текущее описание вакансии. Отправку работодателю вы
                выполняете самостоятельно.
              </p>
            </div>
            <div class="button-row">
              <button
                class="btn secondary"
                @click="
                  download('/versions/' + applicationVersion.id + '/export')
                "
              >
                <Download :size="16" />Скачать</button
              ><button
                class="btn primary"
                :disabled="appBusy || !applicationVersion || !vacancy"
                @click="createApplication"
              >
                <Plus :size="17" />Создать карточку отклика
              </button>
            </div>
          </section></template
        >
        <section v-else class="panel analysis-placeholder">
          <div class="placeholder-orbit"><ScanLine :size="32" /></div>
          <h2>Хороший отклик начинается с понимания</h2>
          <p>
            Выберите вакансию и резюме.<br />Здесь появятся требования, примеры
            из опыта и предложения по адаптации.
          </p>
          <div class="process-line">
            <span>Вакансия</span><ArrowRight :size="16" /><span>Опыт</span
            ><ArrowRight :size="16" /><span>Резюме</span>
          </div>
        </section>
      </div>
    </div>
    <Modal
      v-if="vacancyModal"
      :title="editing ? 'Изменить вакансию' : 'Новая вакансия'"
      wide
      @close="vacancyModal = false"
      ><form class="modal-body" @submit.prevent="saveVacancy">
        <p v-if="vacancyConflict" class="notice" role="alert">
          Вакансия изменилась в другой вкладке. Введённый текст оставлен в
          форме. Закройте форму и заново откройте актуальную вакансию в разделе
          «Вакансии», сохранив нужные правки.
        </p>
        <div class="form-grid">
          <label
            >Компания<input
              v-model="vacancyForm.company"
              required
              maxlength="150"
              placeholder="Название компании" /></label
          ><label
            >Должность<input
              v-model="vacancyForm.title"
              required
              maxlength="200"
              placeholder="Например, менеджер по работе с клиентами" /></label
          ><label
            >Зарплата<input
              v-model="vacancyForm.salary"
              maxlength="150"
              placeholder="Например, от 120 000 ₽" /></label
          ><label
            >Место и формат<input
              v-model="vacancyForm.location"
              maxlength="150"
              placeholder="Москва · удалённо"
          /></label>
        </div>
        <label
          >Ссылка на источник<input
            v-model="vacancyForm.url"
            type="url"
            maxlength="2000"
            placeholder="https://…" /></label
        ><label
          >Полный текст вакансии<textarea
            v-model="vacancyForm.description"
            rows="10"
            minlength="20"
            maxlength="14000"
            required
            placeholder="Вставьте описание, задачи и требования"
          ></textarea>
        </label>
        <p class="fine-print">
          Текст сохраняется в сервисе. Автоматическая загрузка по ссылке не
          выполняется.
        </p>
        <button class="btn primary full" :disabled="saving">
          {{ saving ? "Сохраняем…" : "Сохранить вакансию" }}
        </button>
      </form></Modal
    ><Modal v-if="detail" :title="detail.company" wide @close="detail = null"
      ><div class="modal-body">
        <h2>{{ detail.title }}</h2>
        <p class="muted">{{ detail.salary }} · {{ detail.location }}</p>
        <p class="preserve vacancy-description">{{ detail.description }}</p>
        <div class="button-row">
          <a
            v-if="detail.url"
            :href="detail.url"
            target="_blank"
            rel="noopener noreferrer"
            class="btn secondary"
            >Источник</a
          ><button
            class="btn primary"
            :disabled="detail.source === 'hh_api'"
            @click="
              editVacancy(detail);
              detail = null;
            "
          >
            Редактировать
          </button>
        </div>
      </div></Modal
    >
    <Modal
      v-if="historyDocument && sourceContent"
      title="Резюме на момент анализа"
      wide
      @close="historyDocument = false"
      ><div class="modal-body"><ResumePreview :content="sourceContent" /></div
    ></Modal>
  </div>
</template>
