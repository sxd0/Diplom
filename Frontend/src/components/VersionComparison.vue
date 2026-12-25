<script setup lang="ts">
import { computed, ref } from "vue";
const props = defineProps<{ versions: any[] }>();
const sorted = computed(() =>
  [...props.versions].sort((a, b) => a.revision - b.revision),
);
const left = ref(sorted.value.at(-2)?.id || ""),
  right = ref(sorted.value.at(-1)?.id || "");
const onlyChanged = ref(true);
const a = computed(() => props.versions.find((v) => v.id === left.value));
const b = computed(() => props.versions.find((v) => v.id === right.value));
type Token = { text: string; changed: boolean };
function diff(
  before: string,
  after: string,
): { before: Token[]; after: Token[] } {
  const x = before.match(/\s+|[^\s]+/g) || [],
    y = after.match(/\s+|[^\s]+/g) || [];
  if (x.length * y.length > 250000)
    return {
      before: [{ text: before, changed: before !== after }],
      after: [{ text: after, changed: before !== after }],
    };
  const rows = Array.from(
    { length: x.length + 1 },
    () => new Uint16Array(y.length + 1),
  );
  for (let i = x.length - 1; i >= 0; i--)
    for (let j = y.length - 1; j >= 0; j--)
      rows[i][j] =
        x[i] === y[j]
          ? rows[i + 1][j + 1] + 1
          : Math.max(rows[i + 1][j], rows[i][j + 1]);
  const old: Token[] = [],
    next: Token[] = [];
  let i = 0,
    j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) {
      old.push({ text: x[i++], changed: false });
      next.push({ text: y[j++], changed: false });
    } else if (
      i < x.length &&
      (j === y.length || rows[i + 1][j] >= rows[i][j + 1])
    )
      old.push({ text: x[i++], changed: true });
    else next.push({ text: y[j++], changed: true });
  }
  return { before: old, after: next };
}
const sections = computed(() => {
  const x = a.value?.content || {},
    y = b.value?.content || {};
  const values: { title: string; before: string; after: string }[] = [];
  for (const [field, title] of Object.entries({
    name: "Имя и фамилия",
    role: "Целевая должность",
    email: "Почта",
    phone: "Телефон",
    city: "Город и формат",
    summary: "О себе",
    skills: "Навыки",
    education: "Образование",
  })) {
    values.push({
      title,
      before: Array.isArray(x[field]) ? x[field].join(", ") : x[field] || "",
      after: Array.isArray(y[field]) ? y[field].join(", ") : y[field] || "",
    });
  }
  const ids = new Set([
    ...(x.facts || []).map((f: any) => f.id),
    ...(y.facts || []).map((f: any) => f.id),
  ]);
  for (const id of ids) {
    const p = x.facts?.find((f: any) => f.id === id),
      q = y.facts?.find((f: any) => f.id === id);
    const text = (f: any) =>
      f
        ? [f.title, f.organization, f.period, f.description]
            .filter(Boolean)
            .join("\n")
        : "";
    values.push({
      title: "Опыт: " + (q?.title || p?.title || "Без названия"),
      before: text(p),
      after: text(q),
    });
  }
  return values.map((v) => ({
    ...v,
    changed: v.before !== v.after,
    tokens: diff(v.before, v.after),
  }));
});
const changes = computed(() => sections.value.filter((s) => s.changed).length);
const visible = computed(() =>
  sections.value.filter((s) => !onlyChanged.value || s.changed),
);
</script>
<template>
  <div class="form-grid comparison-selectors">
    <label
      >Исходная версия<select v-model="left">
        <option v-for="v in sorted" :key="v.id" :value="v.id">
          v{{ v.revision }} · {{ v.label }}
        </option>
      </select></label
    >
    <label
      >Сравнить с версией<select v-model="right">
        <option v-for="v in sorted" :key="v.id" :value="v.id">
          v{{ v.revision }} · {{ v.label }}
        </option>
      </select></label
    >
  </div>
  <label class="check-label"
    ><input type="checkbox" v-model="onlyChanged" />Только изменённые разделы ·
    {{ changes }}</label
  >
  <p class="fine-print">
    Удалённый текст выделен слева, добавленный — справа. Сравниваются
    сохранённые версии.
  </p>
  <p v-if="!visible.length" class="soft-empty">
    Различий нет. Выберите другие версии или покажите все разделы.
  </p>
  <section v-for="s in visible" :key="s.title" class="comparison-section">
    <h3>
      {{ s.title }} <span v-if="!s.changed" class="muted">· без изменений</span>
    </h3>
    <div class="diff-grid">
      <div>
        <small>ВЕРСИЯ {{ a?.revision }}</small>
        <p class="preserve">
          <template v-for="(t, index) in s.tokens.before" :key="index"
            ><del v-if="t.changed">{{ t.text }}</del
            ><span v-else>{{ t.text }}</span></template
          ><span v-if="!s.before" class="muted">Не заполнено</span>
        </p>
      </div>
      <div>
        <small>ВЕРСИЯ {{ b?.revision }}</small>
        <p class="preserve">
          <template v-for="(t, index) in s.tokens.after" :key="index"
            ><ins v-if="t.changed">{{ t.text }}</ins
            ><span v-else>{{ t.text }}</span></template
          ><span v-if="!s.after" class="muted">Не заполнено</span>
        </p>
      </div>
    </div>
  </section>
</template>
