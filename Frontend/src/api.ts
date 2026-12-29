import { reactive } from "vue";
import { retainOwnerDrafts } from "./drafts";
export const state = reactive({
  user: null as any,
  meta: null as any,
  toast: "",
  error: false,
  hasUnsavedChanges: false,
});
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}
export function authenticated(user: any) {
  retainOwnerDrafts(user.id);
  state.user = user;
}
let toastTimer: ReturnType<typeof setTimeout>;
export function notify(message: string, error = false) {
  state.toast = message;
  state.error = error;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (state.toast = ""), 6500);
}
export async function api<T = any>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.body instanceof FormData
      ? {}
      : { "Content-Type": "application/json" }),
    ...((options.headers as Record<string, string>) || {}),
  };
  let response: Response;
  try {
    response = await fetch("/api" + path, {
      ...options,
      headers,
      credentials: "include",
    });
  } catch {
    throw new Error(
      "Не удалось связаться с сервисом. Проверьте соединение и повторите попытку.",
    );
  }
  if (!response.ok) {
    const data = await response
      .json()
      .catch(() => ({ detail: "Сервис недоступен" }));
    const text =
      typeof data.detail === "string"
        ? data.detail
        : "Проверьте заполнение полей";
    if (response.status === 401) state.user = null;
    throw new ApiError(text, response.status);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}
export const post = (path: string, data: any) =>
  api(path, { method: "POST", body: JSON.stringify(data) });
export const patch = (path: string, data: any) =>
  api(path, { method: "PATCH", body: JSON.stringify(data) });
export async function download(path: string) {
  try {
    const r = await fetch("/api" + path, { credentials: "include" });
    if (!r.ok) throw new Error("Не удалось скачать файл");
    const blob = await r.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download =
      r.headers.get("content-disposition")?.match(/filename="([^"]+)"/)?.[1] ||
      "document";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (e) {
    notify((e as Error).message, true);
  }
}
export const statuses: Record<string, string> = {
  saved: "Сохранено",
  applied: "Жду ответа",
  interview: "Собеседование",
  offer: "Оффер",
  rejected: "Отказ",
  archived: "Архив",
};
export const date = (s: string) =>
  new Date(s).toLocaleDateString("ru-RU", { day: "numeric", month: "short" });
export const datetime = (s: string) =>
  new Date(s).toLocaleString("ru-RU", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
export const blankContent = () => ({
  name: state.user?.name || "",
  role: "",
  email: state.user?.email || "",
  phone: "",
  city: "",
  summary: "",
  skills: [] as string[],
  facts: [] as any[],
  education: "",
});
