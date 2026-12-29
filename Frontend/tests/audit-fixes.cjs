const assert = require("node:assert/strict");
const fs = require("node:fs");
const { chromium } = require("playwright");
const base = process.env.FRONTEND_URL || "http://127.0.0.1:5187";
const qa = process.env.FRONTEND_QA_DIR || "/private/tmp/careerflow-fixes-qa";
fs.mkdirSync(qa, { recursive: true });
const copy = (x) => JSON.parse(JSON.stringify(x));
const blank = {
  name: "Анна",
  role: "Специалист",
  email: "anna@example.com",
  phone: "",
  city: "",
  summary: "Сохранённый текст",
  skills: ["Excel"],
  facts: [
    {
      id: "fact1",
      title: "Закупки",
      organization: "Компания",
      period: "2024–2026",
      description: "Закупала материалы",
    },
  ],
  education: "",
};
const makeResume = (id, title, summary = blank.summary) => {
  const version = {
    id: id + "-v1",
    resume_id: id,
    revision: 1,
    label: "Исходная",
    content: { ...copy(blank), summary },
    created_at: "2026-10-29T00:00:00Z",
  };
  return {
    id,
    title,
    revision: 1,
    row_revision: 1,
    current_version_id: version.id,
    current: version,
    versions: [version],
  };
};
let owner = "a",
  authenticated = true,
  failSave = false,
  hhEnabled = false,
  provider = "stub",
  hhFails = false;
const users = {
  a: {
    id: "owner-a",
    name: "Анна",
    email: "a@example.com",
    hh_agreement_accepted: false,
  },
  b: {
    id: "owner-b",
    name: "Борис",
    email: "b@example.com",
    hh_agreement_accepted: false,
  },
};
const resumes = {
  a: [makeResume("r1", "Первое"), makeResume("r2", "Второе")],
  b: [makeResume("r1", "Первое", "Чужое сохранённое резюме")],
};
let vacancies = [
  {
    id: "vac1",
    row_revision: 1,
    company: "Север",
    title: "Закупки",
    description: "Переговоры с поставщиками и контроль закупок материалов.",
    url: "",
    salary: "",
    location: "Москва",
    source: "manual",
  },
];
const hiddenVersion = {
  id: "hidden-v7",
  resume_id: "hidden-resume",
  revision: 7,
  content: {
    ...copy(blank),
    summary: "Исторический текст скрытого резюме",
    facts: [
      {
        id: "old-fact",
        title: "Старый опыт",
        organization: "Архив",
        period: "2020",
        description: "Подтверждение из старой версии",
      },
    ],
  },
};
const historical = {
  id: "history-a",
  version_id: hiddenVersion.id,
  vacancy_id: "vac1",
  status: "completed",
  created_at: "2026-10-29T00:00:00Z",
  vacancy_snapshot: {
    ...vacancies[0],
    company: "Архивный работодатель",
    title: "Старая вакансия",
  },
  resume_snapshot: hiddenVersion.content,
  result: {
    provider: "stub",
    summary: "Исторический разбор",
    warnings: [],
    checks: [],
    matches: [
      {
        requirement: "Опыт",
        status: "documented",
        explanation: "Исходное основание",
        evidence: [
          { fact_id: "old-fact", quote: "Подтверждение из старой версии" },
        ],
      },
    ],
    suggestions: [],
  },
};
let latestAnalysis = null,
  apps = [],
  versionPosts = [],
  vacancyPuts = [],
  appPatches = [],
  analysisPosts = [],
  hhPreviews = 0,
  hhSaves = 0;
const previewVacancy = {
  company: "HH Компания",
  title: "Специалист hh",
  description: "Исходное описание вакансии из hh.ru. Требуется специалист.",
  url: "https://hh.ru/vacancy/12345",
  salary: "100 000 ₽",
  location: "Москва",
  source: "hh_api",
};
(async () => {
  const browser = await chromium.launch({
    headless: true,
    ...(process.env.PLAYWRIGHT_EXECUTABLE_PATH
      ? { executablePath: process.env.PLAYWRIGHT_EXECUTABLE_PATH }
      : {}),
  });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
    colorScheme: "dark",
  });
  const errors = [],
    unexpected = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("**/api/**", async (route) => {
    const request = route.request(),
      method = request.method(),
      path = new URL(request.url()).pathname.replace("/api", "");
    let status = 200,
      data;
    const body = () => request.postDataJSON();
    if (path === "/meta")
      data = {
        analysis_provider: provider,
        hh_enabled: hhEnabled,
        hh_agreement_version: "hh-offer-v1",
        demo_available: false,
      };
    else if (path === "/auth/me" && method === "GET") {
      status = authenticated ? 200 : 401;
      data = authenticated ? users[owner] : { detail: "Войдите снова" };
    } else if (path === "/auth/login") {
      owner = body().email.startsWith("b@") ? "b" : "a";
      authenticated = true;
      data = users[owner];
    } else if (
      path === "/auth/logout" ||
      (path === "/account" && method === "DELETE")
    ) {
      authenticated = false;
      status = 204;
    } else if (path === "/auth/me" && method === "PATCH") {
      users[owner].name = body().name;
      data = users[owner];
    } else if (path === "/auth/hh-agreement") {
      assert.equal(body().accepted, true);
      users[owner].hh_agreement_accepted = true;
      data = users[owner];
    } else if (path === "/resumes" && method === "GET") data = resumes[owner];
    else if (/^\/resumes\/[^/]+$/.test(path) && method === "GET") {
      data = resumes[owner].find((r) => r.id === path.split("/")[2]);
      if (!data) {
        status = 404;
        data = { detail: "Резюме скрыто" };
      }
    } else if (/^\/resumes\/[^/]+\/versions$/.test(path) && method === "POST") {
      versionPosts.push(copy(body()));
      const r = resumes[owner].find((r) => r.id === path.split("/")[2]);
      if (failSave) {
        failSave = false;
        authenticated = false;
        status = 401;
        data = { detail: "Время входа истекло. Войдите снова." };
      } else if (body().expected_revision !== r.revision) {
        status = 409;
        data = { detail: "Резюме уже изменилось" };
      } else {
        const v = {
          id: r.id + "-v" + ++r.revision,
          resume_id: r.id,
          revision: r.revision,
          label: body().label,
          content: body().content,
          created_at: "2026-10-29T00:00:00Z",
        };
        r.current = v;
        r.current_version_id = v.id;
        r.versions.unshift(v);
        data = v;
      }
    } else if (path === "/versions/hidden-v7") data = hiddenVersion;
    else if (path === "/documents/extract")
      data = {
        text: "Анна Распознанная\nОписание из файла",
        note: "Проверьте поля",
        warnings: ["Поля заполнены эвристически. Проверьте их."],
        preview: {
          ...copy(blank),
          name: "Анна Распознанная",
          summary: "Описание из файла",
          skills: ["Другое"],
          facts: [],
        },
      };
    else if (path === "/vacancies" && method === "GET") data = vacancies;
    else if (path === "/vacancies/import/hh-preview") {
      hhPreviews++;
      if (hhFails) {
        status = 502;
        data = { detail: "Источник временно недоступен" };
      } else
        data = {
          vacancy: previewVacancy,
          source: {
            provider: "hh",
            external_id: "12345",
            url: previewVacancy.url,
          },
          warnings: [
            "Предварительные сведения: проверьте поля перед сохранением.",
          ],
          preview_token: "signed-fixture-token",
        };
    } else if (path === "/vacancies" && method === "POST") {
      if (body().source === "hh_api") {
        assert.equal(body().preview_token, "signed-fixture-token");
        for (const k of Object.keys(previewVacancy))
          assert.equal(body()[k], previewVacancy[k]);
        hhSaves++;
      }
      data = { ...body(), id: "vac" + (vacancies.length + 1), row_revision: 1 };
      vacancies.unshift(data);
    } else if (/^\/vacancies\/[^/]+$/.test(path) && method === "PUT") {
      vacancyPuts.push(copy(body()));
      const v = vacancies.find((v) => v.id === path.split("/")[2]);
      if (body().expected_revision !== v.row_revision) {
        status = 409;
        data = { detail: "Вакансия уже изменена" };
      } else {
        Object.assign(v, body(), { row_revision: v.row_revision + 1 });
        data = v;
      }
    } else if (path === "/analyses" && method === "GET") data = [historical];
    else if (path === "/analyses/history-a") data = historical;
    else if (path === "/analyses/new-a") data = latestAnalysis;
    else if (path === "/analyses" && method === "POST") {
      analysisPosts.push(copy(body()));
      const version = resumes[owner]
        .flatMap((r) => r.versions)
        .find((v) => v.id === body().version_id);
      latestAnalysis = {
        ...copy(historical),
        id: "new-a",
        version_id: version.id,
        vacancy_id: body().vacancy_id,
        vacancy_snapshot: copy(
          vacancies.find((v) => v.id === body().vacancy_id),
        ),
        resume_snapshot: version.content,
        result: {
          provider: provider === "stub" ? "stub" : "deepseek:fixture",
          summary: "Новый разбор",
          warnings: [],
          checks: [],
          matches: [],
          suggestions: [],
        },
      };
      data = latestAnalysis;
    } else if (path === "/applications" && method === "GET") data = apps;
    else if (path === "/applications" && method === "POST") {
      const version =
        body().version_id === hiddenVersion.id
          ? hiddenVersion
          : resumes[owner]
              .flatMap((r) => r.versions)
              .find((v) => v.id === body().version_id);
      data = {
        ...body(),
        id: "app1",
        row_revision: 1,
        status: "saved",
        next_action_at: null,
        created_at: "2026-10-29T00:00:00Z",
        vacancy_snapshot: copy(
          vacancies.find((v) => v.id === body().vacancy_id),
        ),
        resume_snapshot: copy(version.content),
      };
      apps = [data];
    } else if (path === "/applications/app1" && method === "PATCH") {
      appPatches.push(copy(body()));
      if (body().expected_revision !== apps[0].row_revision) {
        status = 409;
        data = { detail: "Карточка уже изменена" };
      } else {
        Object.assign(apps[0], body(), {
          row_revision: apps[0].row_revision + 1,
        });
        data = apps[0];
      }
    } else if (path === "/applications/app1/events") data = [];
    else {
      status = 500;
      data = { detail: "Unexpected " + method + " " + path };
      unexpected.push(method + " " + path);
    }
    await route.fulfill({
      status,
      ...(status === 204
        ? {}
        : { contentType: "application/json", body: JSON.stringify(data) }),
    });
  });
  const nav = async (name) => {
    await page.getByRole("link", { name, exact: true }).click();
  };
  const login = async (email) => {
    await page.getByLabel("Электронная почта").fill(email);
    await page
      .getByLabel("Пароль", { exact: true })
      .fill("FixturePassword2026!");
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .click();
    await page.getByRole("link", { name: "Мои резюме", exact: true }).waitFor();
  };
  const drafts = () =>
    page.evaluate(() =>
      Object.keys(sessionStorage).filter((k) =>
        k.startsWith("careerflow.resume-draft."),
      ),
    );
  try {
    await page.goto(base + "/resumes");
    await page.getByLabel("О себе", { exact: true }).waitFor();
    assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
    await page.getByRole("button", { name: /Второе v1/ }).click();
    await page
      .getByLabel("О себе", { exact: true })
      .fill("ЧЕРНОВИК A ДЛЯ ВТОРОГО ДОКУМЕНТА");
    failSave = true;
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .waitFor();
    assert.equal((await drafts()).length, 1);
    await login("a@example.com");
    await page
      .getByText(/Восстановлен несохранённый черновик этой вкладки/)
      .waitFor();
    assert.equal(
      await page.getByLabel("О себе", { exact: true }).inputValue(),
      "ЧЕРНОВИК A ДЛЯ ВТОРОГО ДОКУМЕНТА",
    );
    assert.equal(
      (await page.locator(".resume-tab.active").innerText()).replace(/\s/g, ""),
      "Второеv1",
    );
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByText("Сохранена новая версия резюме", { exact: true })
      .waitFor();
    assert.equal((await drafts()).length, 0);
    await page.evaluate(() => {
      window.originalSetItem = Storage.prototype.setItem;
      Storage.prototype.setItem = function (key, value) {
        if (this === sessionStorage)
          throw new DOMException("blocked", "QuotaExceededError");
        return window.originalSetItem.call(this, key, value);
      };
    });
    await page
      .getByLabel("О себе", { exact: true })
      .fill("ЧЕРНОВИК БЕЗ ДОСТУПА К STORAGE");
    failSave = true;
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .waitFor();
    await login("a@example.com");
    await page.getByText(/хранилище вкладки недоступно/).waitFor();
    assert.equal(
      await page.getByLabel("О себе", { exact: true }).inputValue(),
      "ЧЕРНОВИК БЕЗ ДОСТУПА К STORAGE",
    );
    await page.evaluate(
      () => (Storage.prototype.setItem = window.originalSetItem),
    );
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByText("Сохранена новая версия резюме", { exact: true })
      .waitFor();
    await page
      .getByLabel("О себе", { exact: true })
      .fill("ПРИВАТНЫЙ ЧЕРНОВИК OWNER A");
    failSave = true;
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .waitFor();
    await login("b@example.com");
    await page.getByLabel("О себе", { exact: true }).waitFor();
    assert.equal(
      await page.getByLabel("О себе", { exact: true }).inputValue(),
      "Чужое сохранённое резюме",
    );
    assert.equal((await drafts()).length, 0);
    await page
      .getByLabel("О себе", { exact: true })
      .fill("ЧЕРНОВИК ДЛЯ ВЫХОДА");
    page.once("dialog", (d) => d.accept());
    await page.getByRole("button", { name: "Выйти", exact: true }).click();
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .waitFor();
    assert.equal((await drafts()).length, 0);
    await login("a@example.com");
    await page.getByLabel("О себе", { exact: true }).waitFor();
    await page.evaluate(() =>
      sessionStorage.setItem(
        "careerflow.resume-draft.v1:owner-a:r1",
        JSON.stringify({
          owner: "owner-a",
          document: "r1",
          revision: 1,
          updated: Date.now() - 3 * 60 * 60 * 1000,
          content: { summary: "ПРОСРОЧЕННЫЙ" },
        }),
      ),
    );
    await page.reload();
    await page.getByLabel("О себе", { exact: true }).waitFor();
    assert.equal(
      await page.getByLabel("О себе", { exact: true }).inputValue(),
      blank.summary,
    );
    assert.equal((await drafts()).length, 0);
    await page
      .getByLabel("О себе", { exact: true })
      .fill("УСТАРЕВШИЙ ЧЕРНОВИК");
    failSave = true;
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .waitFor();
    resumes.a[0].revision = 2;
    resumes.a[0].current = {
      ...resumes.a[0].current,
      id: "r1-v2",
      revision: 2,
      content: { ...copy(blank), summary: "Изменение в другой вкладке" },
    };
    resumes.a[0].versions.unshift(resumes.a[0].current);
    await login("a@example.com");
    await page.getByText(/сохранённая версия уже изменилась/).waitFor();
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page.getByText("Резюме уже изменилось", { exact: true }).waitFor();
    assert.equal(versionPosts.at(-1).expected_revision, 1);
    assert.equal(
      await page.getByLabel("О себе", { exact: true }).inputValue(),
      "УСТАРЕВШИЙ ЧЕРНОВИК",
    );
    page.once("dialog", (d) => d.accept());
    await page
      .getByRole("button", {
        name: "Загрузить сохранённую версию",
        exact: true,
      })
      .click();
    await page.waitForFunction(
      () =>
        document.querySelector('textarea[maxlength="4000"]')?.value ===
        "Изменение в другой вкладке",
    );
    assert.equal(
      await page.getByLabel("О себе", { exact: true }).inputValue(),
      "Изменение в другой вкладке",
    );
    await page.locator("input[type=file]").setInputFiles({
      name: "resume.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF fixture"),
    });
    const imp = page.getByRole("dialog", { name: "Проверка полей документа" });
    await imp.getByText(/Поля заполнены эвристически/).waitFor();
    assert.equal(await imp.locator("input[type=checkbox]:checked").count(), 0);
    const beforeImportPosts = versionPosts.length;
    await page.screenshot({
      path: qa + "/dark-document-preview.png",
      fullPage: true,
    });
    await imp
      .getByRole("checkbox", { name: "Имя и фамилия", exact: true })
      .check();
    await imp.getByRole("checkbox", { name: "О себе", exact: true }).check();
    await imp
      .getByLabel("Распознано: О себе", { exact: true })
      .fill("Проверенное описание из файла");
    await imp
      .getByRole("button", { name: "Перенести выбранные поля в редактор" })
      .click();
    assert.equal(
      await page.getByLabel("Имя и фамилия", { exact: true }).inputValue(),
      "Анна Распознанная",
    );
    assert.equal(
      await page.getByLabel("Навыки через запятую").inputValue(),
      "Excel",
    );
    assert.equal(versionPosts.length, beforeImportPosts);
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByText("Сохранена новая версия резюме", { exact: true })
      .waitFor();
    await page.screenshot({ path: qa + "/dark-resume.png", fullPage: true });
    assert.equal(
      await page
        .locator(".resume-paper")
        .evaluate((e) => getComputedStyle(e).backgroundColor),
      "rgb(255, 255, 255)",
    );
    await nav("Разбор вакансии");
    await page
      .locator(".history-option")
      .filter({ hasText: "Архивный работодатель" })
      .click();
    await page.getByText(/Рабочее резюме скрыто/).waitFor();
    assert.ok((await page.locator(".ready-card").innerText()).includes("v7"));
    await page
      .getByRole("button", { name: "Посмотреть исходное резюме" })
      .click();
    assert.ok(
      (
        await page.getByRole("dialog").locator(".resume-paper").innerText()
      ).includes("Исторический текст скрытого резюме"),
    );
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Закрыть", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Создать карточку отклика" })
      .click();
    await page.waitForURL("**/applications?open=app1");
    assert.equal(apps[0].version_id, "hidden-v7");
    const card = page.getByRole("dialog");
    await card.getByLabel("Рабочая заметка").fill("МОЯ НЕСОХРАНЁННАЯ ЗАМЕТКА");
    apps[0].row_revision = 2;
    apps[0].note = "Сохранено в другой вкладке";
    await card
      .getByRole("button", { name: "Сохранить изменения", exact: true })
      .click();
    await card.getByText(/Карточка изменилась в другой вкладке/).waitFor();
    assert.equal(
      await card.getByLabel("Рабочая заметка").inputValue(),
      "МОЯ НЕСОХРАНЁННАЯ ЗАМЕТКА",
    );
    assert.equal(appPatches.at(-1).expected_revision, 1);
    page.once("dialog", (d) => d.accept());
    await card
      .getByRole("button", { name: "Загрузить актуальную карточку" })
      .click();
    await card.getByLabel("Рабочая заметка").fill("Согласованная заметка");
    await card
      .getByRole("button", { name: "Сохранить изменения", exact: true })
      .click();
    await page.getByText("Карточка обновлена", { exact: true }).waitFor();
    assert.equal(appPatches.at(-1).expected_revision, 2);
    await card.getByRole("button", { name: "Закрыть", exact: true }).click();
    await nav("Вакансии");
    assert.ok(
      await page.getByRole("button", { name: "Импорт с hh.ru" }).isDisabled(),
    );
    await page.getByRole("button", { name: "Изменить вакансию" }).click();
    const vac = page.getByRole("dialog", { name: "Изменить вакансию" });
    await vac
      .getByLabel("Полный текст вакансии")
      .fill("МОЁ описание вакансии, которое нельзя потерять");
    vacancies[0].row_revision = 2;
    vacancies[0].description = "Описание изменено другой вкладкой";
    await vac.getByRole("button", { name: "Сохранить вакансию" }).click();
    await vac.getByText(/Вакансия изменилась в другой вкладке/).waitFor();
    assert.equal(
      await vac.getByLabel("Полный текст вакансии").inputValue(),
      "МОЁ описание вакансии, которое нельзя потерять",
    );
    assert.equal(vacancyPuts.at(-1).expected_revision, 1);
    page.once("dialog", (d) => d.accept());
    await vac
      .getByRole("button", { name: "Загрузить сохранённую версию" })
      .click();
    await vac
      .getByLabel("Полный текст вакансии")
      .fill("Согласованное итоговое описание вакансии");
    await vac.getByRole("button", { name: "Сохранить вакансию" }).click();
    await vac.waitFor({ state: "hidden" });
    assert.equal(vacancyPuts.at(-1).expected_revision, 2);
    hhEnabled = true;
    provider = "deepseek";
    await page.reload();
    await page.getByRole("button", { name: "Импорт с hh.ru" }).click();
    const hh = page.getByRole("dialog", { name: "Импорт вакансии с hh.ru" });
    assert.ok(
      await hh.getByRole("button", { name: "Показать сведения" }).isDisabled(),
    );
    await hh.getByRole("checkbox").check();
    await hh.getByLabel("Ссылка или номер вакансии hh.ru").fill("12345");
    hhFails = true;
    await hh.getByRole("button", { name: "Показать сведения" }).click();
    await hh
      .getByText("Источник временно недоступен", { exact: true })
      .waitFor();
    assert.equal(
      await hh.getByLabel("Ссылка или номер вакансии hh.ru").inputValue(),
      "12345",
    );
    hhFails = false;
    await hh.getByRole("button", { name: "Показать сведения" }).click();
    const hhPreview = page.getByRole("dialog", { name: "Новая вакансия" });
    await hhPreview.getByText(/Предпросмотр hh.ru/).waitFor();
    assert.ok(await hhPreview.getByLabel("Полный текст вакансии").isDisabled());
    assert.equal(hhSaves, 0);
    await page.screenshot({
      path: qa + "/dark-hh-preview.png",
      fullPage: true,
    });
    await hhPreview
      .getByRole("button", { name: "Закрыть", exact: true })
      .click();
    assert.equal(vacancies.length, 1);
    await page.getByRole("button", { name: "Импорт с hh.ru" }).click();
    await hh.getByRole("button", { name: "Показать сведения" }).click();
    await hhPreview.getByRole("button", { name: "Сохранить вакансию" }).click();
    await hhPreview.waitFor({ state: "hidden" });
    assert.equal(hhSaves, 1);
    assert.ok(
      await page
        .getByRole("button", { name: "Изменить вакансию" })
        .isDisabled(),
    );
    await page.getByRole("link", { name: "Разобрать с резюме" }).click();
    await page.getByText(/Описание с hh.ru нельзя передавать/).waitFor();
    assert.ok(
      await page
        .getByRole("button", { name: "Разобрать вакансию", exact: true })
        .isDisabled(),
    );
    assert.equal(analysisPosts.length, 0);
    await page.locator(".vacancy-option").filter({ hasText: "Север" }).click();
    await page
      .getByRole("checkbox", { name: /Разрешаю отправить DeepSeek/ })
      .waitFor();
    assert.ok(
      await page
        .getByRole("button", { name: "Разобрать вакансию", exact: true })
        .isDisabled(),
    );
    await page
      .getByRole("checkbox", { name: /Разрешаю отправить DeepSeek/ })
      .check();
    await page
      .getByRole("button", { name: "Разобрать вакансию", exact: true })
      .click();
    await page.getByRole("heading", { name: "Требования и примеры" }).waitFor();
    assert.equal(analysisPosts.at(-1).external_processing_consent, true);
    assert.ok(
      !(await page
        .getByRole("checkbox", { name: /Разрешаю отправить DeepSeek/ })
        .isChecked()),
    );
    await page.screenshot({ path: qa + "/dark-analysis.png", fullPage: true });
    await nav("Настройки");
    await page.getByLabel("Имя профиля").fill("Анна Новая");
    await page.getByRole("button", { name: "Сохранить имя" }).click();
    await page.getByText("Имя профиля изменено", { exact: true }).waitFor();
    assert.equal(users.a.name, "Анна Новая");
    await page.screenshot({ path: qa + "/dark-settings.png", fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
    );
    await page.screenshot({
      path: qa + "/dark-mobile-settings.png",
      fullPage: true,
    });
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.getByLabel("Тема оформления").selectOption("light");
    assert.equal(
      await page.locator("html").getAttribute("data-theme"),
      "light",
    );
    await page.reload();
    await page.getByLabel("Имя профиля").waitFor();
    assert.equal(
      await page.locator("html").getAttribute("data-theme"),
      "light",
    );
    await page.getByLabel("Тема оформления").selectOption("system");
    await page.emulateMedia({ colorScheme: "light" });
    await page.waitForFunction(
      () => document.documentElement.dataset.theme === "light",
    );
    await page.emulateMedia({ colorScheme: "dark" });
    await page.waitForFunction(
      () => document.documentElement.dataset.theme === "dark",
    );
    assert.deepEqual(await page.evaluate(() => Object.keys(localStorage)), [
      "careerflow.theme",
    ]);
    await page.evaluate(() =>
      sessionStorage.setItem(
        "careerflow.resume-draft.v1:owner-a:r1",
        JSON.stringify({
          owner: "owner-a",
          document: "r1",
          revision: 3,
          updated: Date.now(),
          content: { summary: "ОЧИСТИТЬ ПРИ УДАЛЕНИИ" },
        }),
      ),
    );
    await page
      .getByRole("button", { name: "Удалить аккаунт", exact: true })
      .click();
    await page
      .getByRole("dialog")
      .getByLabel("Введите УДАЛИТЬ")
      .fill("УДАЛИТЬ");
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Удалить без возможности восстановления" })
      .click();
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .waitFor();
    assert.equal((await drafts()).length, 0);
    assert.deepEqual(errors, []);
    assert.deepEqual(unexpected, []);
    console.log(
      "PASS audit fixes: 401 same-owner/document recovery including blocked storage, cross-owner isolation, logout/delete/TTL cleanup, stale recovery revision, manual structured field confirmation, immutable hidden history, 409 forms, HH consent/readonly preview/cancel/save/provider block, external-analysis consent, profile editing, system/light/dark persistence, paper CV, no PII in localStorage, no browser exceptions.",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
