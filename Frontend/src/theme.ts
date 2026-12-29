import { computed, ref } from "vue";
export type Theme = "system" | "light" | "dark";
const media = window.matchMedia("(prefers-color-scheme: dark)");
function saved(): Theme {
  try {
    const value = localStorage.getItem("careerflow.theme");
    return value === "light" || value === "dark" ? value : "system";
  } catch {
    return "system";
  }
}
export const theme = ref<Theme>(saved());
const systemDark = ref(media.matches);
export const dark = computed(
  () =>
    theme.value === "dark" || (theme.value === "system" && systemDark.value),
);
function apply() {
  document.documentElement.dataset.theme = dark.value ? "dark" : "light";
}
export function setTheme(value: Theme) {
  theme.value = value;
  try {
    localStorage.setItem("careerflow.theme", value);
  } catch {}
  apply();
}
media.addEventListener("change", (e) => {
  systemDark.value = e.matches;
  apply();
});
window.addEventListener("storage", (e) => {
  if (e.key === "careerflow.theme") {
    theme.value = saved();
    apply();
  }
});
apply();
