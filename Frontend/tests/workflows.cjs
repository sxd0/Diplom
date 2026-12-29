const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const base = process.env.FRONTEND_URL || "http://127.0.0.1:5187";
const content = {
  name: "Мария Иванова",
  role: "Специалист по закупкам",
  email: "maria@example.com",
  phone: "",
  city: "Москва",
  summary: "Работаю с поставщиками",
  skills: ["Excel"],
  facts: [
    {
      id: "f1",
      title: "Специалист",
      organization: "Компания",
      period: "2022–2026",
      description: "Закупаю материалы",
    },
  ],
  education: "Высшее образование",
};
const versions = [1, 2, 3].map((n) => ({
  id: "v" + n,
  revision: n,
  label: "Редакция " + n,
  created_at: "2026-10-28T10:00:00Z",
  content: {
    ...content,
    summary:
      n === 1
        ? "Работаю с поставщиками"
        : n === 2
          ? "Веду переговоры с поставщиками"
          : "Веду переговоры и закупки",
  },
}));
let signedIn = false,
  analysisRequests = 0,
  apps = [],
  nextVacancyFails = false;
let resumes = [
  {
    id: "r1",
    title: "Закупки",
    revision: 3,
    current: versions[2],
    versions: [...versions].reverse(),
  },
  {
    id: "r2",
    title: "Продажи",
    revision: 1,
    current: { ...versions[0], id: "other-v" },
    versions: [{ ...versions[0], id: "other-v" }],
  },
];
let analysisFixture = null;
let vacancies = [
  {
    id: "vac1",
    company: "Север",
    title: "Менеджер по закупкам",
    description:
      "Переговоры с поставщиками и контроль поставок. Работа с Excel.",
    salary: "от 90 000 ₽",
    location: "Москва",
    url: "",
  },
];
const user = { id: "user", name: "Мария Иванова", email: "maria@example.com" };
(async () => {
  const browser = await chromium.launch({
    headless: true,
    ...(process.env.PLAYWRIGHT_EXECUTABLE_PATH
      ? { executablePath: process.env.PLAYWRIGHT_EXECUTABLE_PATH }
      : {}),
  });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("**/api/**", async (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname.replace("/api", ""),
      method = req.method();
    let data,
      status = 200;
    const body = () => req.postDataJSON();
    if (path === "/meta")
      data = { demo_available: false, analysis_provider: "demo" };
    else if (path === "/auth/me") {
      data = signedIn ? user : { detail: "Не авторизован" };
      status = signedIn ? 200 : 401;
    } else if (path === "/auth/register") {
      assert.equal(body().name, user.name);
      signedIn = true;
      data = user;
    } else if (path === "/dashboard")
      data = {
        counts: { resumes: 2, vacancies: 1, applications: 0, interviews: 0 },
        recent_applications: [],
        next_actions: [],
        recent_analyses: [],
      };
    else if (path === "/resumes" && method === "GET") data = resumes;
    else if (/^\/resumes\/[^/]+$/.test(path) && method === "GET")
      data = resumes.find((r) => r.id === path.split("/")[2]);
    else if (/^\/resumes\/[^/]+$/.test(path) && method === "PATCH") {
      const resume = resumes.find((r) => r.id === path.split("/")[2]);
      resume.title = body().title;
      data = resume;
    } else if (/^\/resumes\/[^/]+$/.test(path) && method === "DELETE") {
      resumes = resumes.filter((r) => r.id !== path.split("/")[2]);
      data = {};
    } else if (/^\/resumes\/[^/]+\/versions$/.test(path) && method === "POST") {
      const r = resumes.find((r) => r.id === path.split("/")[2]);
      const v = {
        id: "v" + (r.revision + 1),
        revision: ++r.revision,
        label: body().label,
        content: body().content,
        created_at: "2026-10-28T10:00:00Z",
      };
      r.current = v;
      r.versions.unshift(v);
      data = v;
    } else if (path === "/vacancies" && method === "GET") {
      if (nextVacancyFails) {
        nextVacancyFails = false;
        data = { detail: "Временно недоступно" };
        status = 503;
      } else data = vacancies;
    } else if (path === "/vacancies" && method === "POST") {
      data = { id: "vac2", ...body() };
      vacancies.unshift(data);
    } else if (path === "/applications" && method === "GET") data = apps;
    else if (path === "/applications" && method === "POST") {
      const vacancy = vacancies.find((v) => v.id === body().vacancy_id);
      const v = resumes
        .flatMap((r) => r.versions)
        .find((v) => v.id === body().version_id);
      data = {
        id: "app1",
        status: "saved",
        note: body().note,
        next_action_at: null,
        created_at: "2026-10-28T10:00:00Z",
        vacancy_snapshot: vacancy,
        resume_snapshot: { content: v.content },
        version_id: v.id,
      };
      apps.push(data);
    } else if (path === "/applications/app1/events") data = [];
    else if (path === "/analyses" && method === "GET") data = [];
    else if (path === "/analyses" && method === "POST") {
      analysisRequests++;
      const r = resumes[0];
      analysisFixture = {
        vacancy_snapshot: vacancies.find((v) => v.id === body().vacancy_id),
        id: "a1",
        status: "completed",
        version_id: r.current.id,
        vacancy_id: body().vacancy_id,
        result: {
          provider: "stub",
          summary: "Проверка источников",
          warnings: [],
          checks: [],
          matches: [
            {
              requirement: "Закупки",
              status: "documented",
              explanation: "Пример в опыте",
              evidence: [
                {
                  fact_id: "f1",
                  quote: r.current.content.facts[0].description,
                },
              ],
            },
          ],
          suggestions: [
            {
              id: "summary-change",
              type: "summary",
              before: r.current.content.summary,
              after: "Организую закупки материалов",
              fact_ids: ["f1"],
              reason: "Выделить существующий опыт",
            },
            {
              id: "fact-change",
              type: "fact",
              fact_id: "f1",
              before: r.current.content.facts[0].description,
              after: "Организую закупки материалов",
              fact_ids: ["f1"],
              reason: "Уточнить описание существующей задачи",
            },
          ],
        },
      };
      data = analysisFixture;
    } else if (path === "/analyses/a1" && method === "GET")
      data = analysisFixture;
    else if (path === "/analyses/a1/apply" && method === "POST") {
      assert.deepEqual(body().suggestion_ids.sort(), [
        "fact-change",
        "summary-change",
      ]);
      const r = resumes[0],
        c = JSON.parse(JSON.stringify(r.current.content));
      c.summary = "Организую закупки материалов";
      c.facts[0].description = "Организую закупки материалов";
      const version = {
        id: "v5",
        revision: ++r.revision,
        label: "Адаптация",
        created_at: "2026-10-28T10:00:00Z",
        content: c,
      };
      r.current = version;
      r.versions.unshift(version);
      data = {};
    } else {
      data = { detail: "Unexpected fixture request: " + method + " " + path };
      status = 500;
    }
    await route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify(data),
    });
  });
  try {
    await page.goto(base + "/resumes");
    await page
      .getByRole("button", { name: "Создать аккаунт", exact: true })
      .click();
    await page.getByLabel("Как вас зовут").fill(user.name);
    await page.getByLabel("Электронная почта").fill(user.email);
    await page.getByLabel("Пароль", { exact: true }).fill("LongPassword2026!");
    await page
      .getByRole("button", { name: "Создать аккаунт", exact: true })
      .click();
    await page.getByLabel("Целевая должность").waitFor();
    assert.equal(
      await page.getByText("Локальная модель", { exact: true }).count(),
      0,
    );
    await page.getByLabel("Целевая должность").fill("Несохранённая должность");
    assert.ok(
      await page.evaluate(() => {
        const event = new Event("beforeunload", { cancelable: true });
        window.dispatchEvent(event);
        return event.defaultPrevented;
      }),
    );
    await page.getByRole("button", { name: "Переименовать резюме" }).click();
    const rename = page.getByRole("dialog", { name: "Название резюме" });
    await rename
      .getByLabel("Название", { exact: true })
      .fill("Закупки и снабжение");
    await rename.getByRole("button", { name: "Сохранить название" }).click();
    await rename.waitFor({ state: "hidden" });
    assert.equal(
      await page.getByLabel("Целевая должность").inputValue(),
      "Несохранённая должность",
    );
    page.once("dialog", (dialog) => dialog.dismiss());
    await page.getByRole("link", { name: "Вакансии", exact: true }).click();
    assert.match(page.url(), /\/resumes$/);
    assert.equal(
      await page.getByLabel("Целевая должность").inputValue(),
      "Несохранённая должность",
    );
    page.once("dialog", (dialog) => dialog.dismiss());
    await page.getByRole("button", { name: /Продажи v1/ }).click();
    assert.equal(
      await page.getByLabel("Целевая должность").inputValue(),
      "Несохранённая должность",
    );
    await page.getByRole("button", { name: /История ·/ }).click();
    await page.getByRole("button", { name: "Сравнить версии" }).click();
    const modal = page.getByRole("dialog", { name: "Сравнение версий резюме" });
    await modal.getByLabel("Исходная версия").selectOption("v1");
    await modal.getByLabel("Сравнить с версией").selectOption("v3");
    assert.ok(
      (await modal.locator("del").allTextContents())
        .join("")
        .includes("Работаю"),
    );
    assert.ok(
      (await modal.locator("ins").allTextContents())
        .join("")
        .includes("закупки"),
    );
    await page.screenshot({
      path: "/private/tmp/careerflow-version-comparison.png",
      fullPage: true,
    });
    await modal.getByRole("button", { name: "Закрыть", exact: true }).click();
    await page.getByRole("button", { name: "Редактор", exact: true }).click();
    assert.equal(
      await page.getByLabel("Целевая должность").inputValue(),
      "Несохранённая должность",
    );
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByText("Сохранена новая версия резюме", { exact: true })
      .waitFor();
    nextVacancyFails = true;
    await page.getByRole("link", { name: "Вакансии", exact: true }).click();
    await page.getByRole("button", { name: "Повторить загрузку" }).click();
    await page
      .getByRole("button", { name: "Добавить вакансию", exact: true })
      .click();
    const vacancyModal = page.getByRole("dialog", { name: "Новая вакансия" });
    await vacancyModal.getByLabel("Компания", { exact: true }).fill("Орион");
    await vacancyModal
      .getByLabel("Должность", { exact: true })
      .fill("Специалист по снабжению");
    await vacancyModal
      .getByLabel("Полный текст вакансии")
      .fill("Работа с договорами, поставщиками и закупками. Опыт от двух лет.");
    await vacancyModal
      .getByRole("button", { name: "Сохранить вакансию" })
      .click();
    await page
      .getByRole("button", { name: "Создать отклик", exact: true })
      .click();
    const appModal = page.getByRole("dialog", { name: "Новый отклик" });
    await appModal.getByLabel("Какое резюме приложить?").selectOption("r1");
    await appModal
      .getByLabel("Заметка", { exact: true })
      .fill("Связаться в пятницу");
    await appModal
      .getByRole("button", { name: "Создать карточку отклика" })
      .click();
    await page.waitForURL("**/applications?open=app1");
    await page.getByRole("dialog").waitFor();
    assert.equal(apps[0].version_id, "v4");
    assert.equal(apps[0].vacancy_snapshot.company, "Орион");
    assert.equal(analysisRequests, 0);
    assert.deepEqual(errors, []);
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Закрыть", exact: true })
      .click();
    await page.getByRole("link", { name: "Вакансии", exact: true }).click();
    await page.screenshot({
      path: "/private/tmp/careerflow-vacancies-desktop.png",
      fullPage: true,
    });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({
      path: "/private/tmp/careerflow-vacancies-mobile.png",
      fullPage: true,
    });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
      "No horizontal overflow on mobile",
    );
    await page.goto(base + "/analysis");
    await page.getByText(/не выполняет полноценный ИИ-анализ/).waitFor();
    await page
      .getByRole("button", { name: "Разобрать вакансию", exact: true })
      .click();
    await page
      .getByRole("heading", { name: "Предложения для резюме", exact: true })
      .waitFor();
    const suggestions = page.locator(".suggestion");
    assert.equal(await suggestions.count(), 2);
    await suggestions.first().getByText("Источники предложения · 1").click();
    assert.equal(
      await suggestions
        .first()
        .locator(".suggestion-sources blockquote strong")
        .innerText(),
      "Специалист",
    );
    assert.equal(
      await suggestions
        .first()
        .locator(".suggestion-sources blockquote p")
        .innerText(),
      "Закупаю материалы",
    );
    for (const checkbox of await suggestions
      .locator("input[type=checkbox]")
      .all())
      await checkbox.check();
    await page.getByRole("button", { name: "Применить выбранное" }).click();
    await page
      .getByText(
        "Создана адаптированная версия. Она выбрана для нового отклика.",
        { exact: true },
      )
      .waitFor();
    assert.equal(
      resumes[0].current.content.summary,
      "Организую закупки материалов",
    );
    assert.equal(
      resumes[0].current.content.facts[0].description,
      "Организую закупки материалов",
    );
    assert.equal(
      resumes[0].versions[1].content.facts[0].description,
      "Закупаю материалы",
    );
    assert.equal(
      await suggestions
        .first()
        .locator(".suggestion-sources blockquote p")
        .innerText(),
      "Закупаю материалы",
    );
    assert.deepEqual(errors, []);
    console.log(
      "PASS: registration, unsaved route/switch/unload guards, rename keeps draft, history keeps draft, arbitrary version diff, save, vacancy error/retry/create, application without analysis, snapshots, mobile overflow, truthful trial-analysis notice, summary/fact apply with immutable source facts, no browser exceptions.",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
