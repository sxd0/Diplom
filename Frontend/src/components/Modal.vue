<script setup lang="ts">
import { onMounted, onUnmounted, ref, nextTick } from "vue";
import { X } from "lucide-vue-next";
defineProps<{ title: string; wide?: boolean }>();
const emit = defineEmits(["close"]);
const panel = ref<HTMLElement>();
let previous: Element | null = null;
function key(e: KeyboardEvent) {
  if (e.key === "Escape") emit("close");
  if (e.key === "Tab" && panel.value) {
    const els = Array.from(
      panel.value.querySelectorAll<HTMLElement>(
        "button,input,textarea,select,a[href]",
      ),
    ).filter((e) => !e.hasAttribute("disabled"));
    const first = els[0],
      last = els.at(-1);
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last?.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first?.focus();
    }
  }
}
onMounted(async () => {
  previous = document.activeElement;
  document.body.style.overflow = "hidden";
  document.addEventListener("keydown", key);
  await nextTick();
  panel.value?.querySelector<HTMLElement>("input,textarea,button")?.focus();
});
onUnmounted(() => {
  document.body.style.overflow = "";
  document.removeEventListener("keydown", key);
  (previous as HTMLElement)?.focus();
});
</script>
<template>
  <Teleport to="body"
    ><div class="modal-shade" @click.self="emit('close')">
      <section
        ref="panel"
        class="modal"
        :class="{ wide }"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
      >
        <header class="modal-head">
          <h2>{{ title }}</h2>
          <button class="icon-btn" aria-label="Закрыть" @click="emit('close')">
            <X :size="21" />
          </button>
        </header>
        <slot />
      </section></div
  ></Teleport>
</template>
