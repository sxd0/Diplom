const PREFIX = "careerflow.resume-draft.v1:";
const MAX_AGE = 2 * 60 * 60 * 1000;
const fallback = new Map<string, string>();
export type ResumeDraft = {
  owner: string;
  document: string;
  revision: number;
  content: any;
  updated: number;
};
function keyFor(owner: string, document: string) {
  return PREFIX + owner + ":" + document;
}
function keys() {
  let stored: string[] = [];
  try {
    stored = Object.keys(sessionStorage).filter((k) => k.startsWith(PREFIX));
  } catch {}
  return [...new Set([...stored, ...fallback.keys()])];
}
function raw(key: string) {
  try {
    return fallback.get(key) || sessionStorage.getItem(key) || "null";
  } catch {
    return fallback.get(key) || "null";
  }
}
function remove(key: string) {
  fallback.delete(key);
  try {
    sessionStorage.removeItem(key);
  } catch {}
}
function valid(draft: any) {
  return (
    draft &&
    typeof draft.owner === "string" &&
    typeof draft.document === "string" &&
    draft.document &&
    Number.isInteger(draft.revision) &&
    draft.content &&
    typeof draft.content.summary === "string" &&
    Array.isArray(draft.content.skills) &&
    Array.isArray(draft.content.facts) &&
    Number.isFinite(draft.updated) &&
    Date.now() - draft.updated <= MAX_AGE &&
    draft.updated <= Date.now() + 60000
  );
}
export function clearResumeDrafts(owner?: string) {
  for (const key of keys())
    if (!owner || key.startsWith(PREFIX + owner + ":")) remove(key);
}
export function clearDraft(owner: string, document: string) {
  remove(keyFor(owner, document));
}
export function draftFor(owner: string, document: string): ResumeDraft | null {
  const key = keyFor(owner, document);
  try {
    const draft = JSON.parse(raw(key));
    if (valid(draft) && draft.owner === owner && draft.document === document)
      return draft;
  } catch {}
  remove(key);
  return null;
}
export function rememberDraft(draft: ResumeDraft): boolean {
  const key = keyFor(draft.owner, draft.document),
    text = JSON.stringify(draft);
  try {
    sessionStorage.setItem(key, text);
    fallback.delete(key);
    return true;
  } catch {
    fallback.set(key, text);
    return false;
  }
}
export function draftsFor(owner: string): ResumeDraft[] {
  const found: ResumeDraft[] = [];
  for (const key of keys()) {
    try {
      const candidate = JSON.parse(raw(key));
      if (!valid(candidate) || candidate.owner !== owner) {
        remove(key);
        continue;
      }
      const draft = draftFor(owner, candidate.document);
      if (draft) found.push(draft);
    } catch {
      remove(key);
    }
  }
  return found.sort((a, b) => b.updated - a.updated);
}
export function retainOwnerDrafts(owner: string) {
  draftsFor(owner);
}
function purgeExpiredDrafts() {
  for (const key of keys()) {
    try {
      if (!valid(JSON.parse(raw(key)))) remove(key);
    } catch {
      remove(key);
    }
  }
}
purgeExpiredDrafts();
window.setInterval(purgeExpiredDrafts, 60000);
window.addEventListener("pageshow", purgeExpiredDrafts);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) purgeExpiredDrafts();
});
