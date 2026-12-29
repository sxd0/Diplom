<script setup lang="ts">
import { ref, computed } from "vue";
const props = defineProps<{ preview: any; text: string; warnings: string[] }>();
const emit = defineEmits<{
  apply: [value: { fields: string[]; content: any }];
}>();
const values = ref(JSON.parse(JSON.stringify(props.preview)));
const selected = ref<string[]>([]);
const fields = [
  ["name", "Имя и фамилия"],
  ["role", "Целевая должность"],
  ["email", "Почта"],
  ["phone", "Телефон"],
  ["city", "Город"],
  ["summary", "О себе"],
  ["skills", "Навыки"],
  ["education", "Образование"],
];
const skills = computed({
  get: () => values.value.skills.join(", "),
  set: (v: string) =>
    (values.value.skills = v
      .split(",")
      .map((v) => v.trim())
      .filter(Boolean)),
});
</script>
<template>
  <p class="muted">
    Распознавание предварительное. Проверьте значения и отметьте только поля,
    которые хотите перенести. Сохранение версии выполняется отдельно в
    редакторе.
  </p>
  <div v-for="warning in warnings" :key="warning" class="notice inline-status">
    <p>{{ warning }}</p>
  </div>
  <section v-for="[key, title] in fields" :key="key" class="import-preview-row">
    <label class="check-label"
      ><input v-model="selected" type="checkbox" :value="key" />{{
        title
      }}</label
    >
    <input
      v-if="key === 'skills'"
      v-model="skills"
      :aria-label="'Распознано: ' + title"
    />
    <textarea
      v-else-if="['summary', 'education'].includes(key)"
      v-model="values[key]"
      :aria-label="'Распознано: ' + title"
      rows="4"
      :maxlength="key === 'summary' ? 4000 : 3000"
    />
    <input
      v-else
      v-model="values[key]"
      :aria-label="'Распознано: ' + title"
      :maxlength="
        key === 'email'
          ? 254
          : key === 'phone'
            ? 60
            : key === 'city'
              ? 120
              : 150
      "
    />
  </section>
  <section class="import-preview-row">
    <label class="check-label"
      ><input v-model="selected" type="checkbox" value="facts" />Опыт и проекты
      · {{ values.facts.length }}</label
    >
    <p class="fine-print">
      При выборе этот раздел заменит текущие записи опыта. Проверьте должности,
      организации, даты и описания.
    </p>
    <div v-for="(fact, index) in values.facts" :key="fact.id" class="fact-form">
      <label
        >Должность или проект {{ Number(index) + 1
        }}<input v-model="fact.title" maxlength="200" /></label
      ><label
        >Организация {{ Number(index) + 1
        }}<input v-model="fact.organization" maxlength="200" /></label
      ><label
        >Период {{ Number(index) + 1
        }}<input v-model="fact.period" maxlength="100" /></label
      ><label
        >Описание {{ Number(index) + 1
        }}<textarea v-model="fact.description" maxlength="4000" rows="4" />
      </label>
    </div>
  </section>
  <details class="evidence">
    <summary>Исходный текст документа</summary>
    <p class="preserve">{{ text }}</p>
  </details>
  <p class="fine-print">
    Выбранные поля и навыки заменят соответствующие разделы редактора. Остальные
    сведения сохранятся.
  </p>
  <button
    type="button"
    class="btn primary full"
    :disabled="!selected.length"
    @click="emit('apply', { fields: selected, content: values })"
  >
    Перенести выбранные поля в редактор
  </button>
</template>
