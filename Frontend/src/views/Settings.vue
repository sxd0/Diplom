<script setup lang="ts">
import { ref } from "vue";
import {
  Server,
  Download,
  ShieldCheck,
  Trash2,
  ExternalLink,
} from "lucide-vue-next";
import { state, api, download, notify } from "../api";
import Modal from "../components/Modal.vue";
const deleting = ref(false),
  confirm = ref(""),
  busy = ref(false);
async function remove() {
  busy.value = true;
  try {
    await api("/account", { method: "DELETE" });
    state.user = null;
    deleting.value = false;
    notify("Аккаунт и его данные удалены");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <div class="page settings-page">
    <div class="page-heading compact">
      <div>
        <p class="eyebrow">ВАШЕ ПРОСТРАНСТВО</p>
        <h1>Настройки и данные.</h1>
        <p class="muted">
          Управляйте сохранёнными документами и личными данными.
        </p>
      </div>
    </div>
    <section class="panel">
      <div class="section-head">
        <div>
          <h2>Профиль</h2>
          <p class="muted">{{ state.user.name }} · {{ state.user.email }}</p>
        </div>
        <ShieldCheck :size="22" />
      </div>
      <p>
        Резюме, вакансии и отклики связаны с вашим аккаунтом. Вы можете скачать
        сохранённые сведения или удалить их вместе с аккаунтом.
      </p>
    </section>
    <section class="panel">
      <div class="section-head">
        <h2>Экспорт данных</h2>
        <Download :size="21" />
      </div>
      <p>
        Скачайте резюме, вакансии, результаты анализа и историю откликов одним
        JSON-файлом.
      </p>
      <button class="btn secondary" @click="download('/account/export')">
        <Download :size="16" />Скачать мои данные
      </button>
    </section>
    <section class="panel danger-zone">
      <h2>Удаление аккаунта</h2>
      <p class="muted">
        Резюме, версии, вакансии и отклики будут удалены. Действие нельзя
        отменить.
      </p>
      <button class="btn danger-outline" @click="deleting = true">
        <Trash2 :size="16" />Удалить аккаунт
      </button>
    </section>
    <Modal v-if="deleting" title="Удалить аккаунт?" @close="deleting = false"
      ><form class="modal-body" @submit.prevent="remove">
        <p>
          Все сохранённые данные будут удалены. При необходимости сначала
          скачайте экспорт.
        </p>
        <label
          >Введите УДАЛИТЬ<input
            v-model="confirm"
            placeholder="УДАЛИТЬ" /></label
        ><button
          class="btn danger-btn full"
          :disabled="confirm !== 'УДАЛИТЬ' || busy"
        >
          Удалить без возможности восстановления
        </button>
      </form></Modal
    >
  </div>
</template>
