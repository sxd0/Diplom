const assert = require("node:assert/strict");
const fs = require("node:fs");
const { chromium } = require("playwright");
const base = (process.env.FRONTEND_URL || "http://127.0.0.1:5173").replace(
  /\/$/,
  "",
);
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
  const errors = [],
    analysisPosts = [];
  let registered = false;
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (r.method() === "POST" && /\/api\/analyses$/.test(r.url()))
      analysisPosts.push(r.url());
  });
  const email = `qa.frontend.${Date.now()}@example.com`;
  try {
    await page.goto(base + "/");
    await page
      .getByRole("button", { name: "Создать аккаунт", exact: true })
      .click();
    await page.getByLabel("Как вас зовут").fill("Мария Иванова");
    await page.getByLabel("Электронная почта").fill(email);
    await page.getByLabel("Пароль", { exact: true }).fill("BrowserQA2026!safe");
    await page
      .getByRole("button", { name: "Создать аккаунт", exact: true })
      .click();
    await page.getByRole("link", { name: "Мои резюме", exact: true }).waitFor();
    registered = true;
    await page.getByLabel("Тема оформления").selectOption("dark");
    await page.getByRole("link", { name: "Мои резюме", exact: true }).click();
    await page
      .getByRole("button", { name: "Новое резюме", exact: true })
      .click();
    const newResume = page.getByRole("dialog", { name: "Новое резюме" });
    await newResume.getByLabel("Название", { exact: true }).fill("Закупки");
    await newResume
      .getByRole("button", { name: "Создать резюме", exact: true })
      .click();
    await page.getByLabel("Целевая должность").fill("Специалист по закупкам");
    await page
      .getByLabel("О себе", { exact: true })
      .fill("Согласовываю договоры и веду переговоры с поставщиками.");
    await page
      .getByLabel("Навыки через запятую")
      .fill("Excel, Переговоры, Закупки");
    await page.getByRole("button", { name: "Добавить", exact: true }).click();
    await page
      .getByLabel("Название проекта или должность")
      .fill("Специалист по снабжению");
    await page
      .getByLabel("Организация", { exact: true })
      .fill("Учебная компания");
    await page.getByLabel("Период", { exact: true }).fill("2022–2026");
    await page
      .getByLabel("Задачи и результаты")
      .fill(
        "Вёл закупки материалов, согласовывал договоры и контролировал поставки. Использовал Excel для отчётности. Вёл переговоры на английском языке.",
      );
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByText("Сохранена новая версия резюме", { exact: true })
      .waitFor();
    await page
      .getByLabel("О себе", { exact: true })
      .fill("ЧЕРНОВИК ПОСЛЕ 401: Веду закупки и переговоры с поставщиками.");
    await page.context().clearCookies();
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .waitFor();
    await page.getByLabel("Электронная почта").fill(email);
    await page.getByLabel("Пароль", { exact: true }).fill("BrowserQA2026!safe");
    await page
      .getByRole("button", { name: "Войти в пространство", exact: true })
      .click();
    await page
      .getByText(/Восстановлен несохранённый черновик этой вкладки/)
      .waitFor();
    assert.equal(
      await page.getByLabel("О себе", { exact: true }).inputValue(),
      "ЧЕРНОВИК ПОСЛЕ 401: Веду закупки и переговоры с поставщиками.",
    );

    await page
      .getByLabel("О себе", { exact: true })
      .fill(
        "Веду закупки и переговоры с поставщиками. Контролирую договоры и сроки поставок.",
      );
    page.once("dialog", (d) => d.dismiss());
    await page.getByRole("link", { name: "Вакансии", exact: true }).click();
    assert.match(page.url(), /\/resumes$/);
    await page
      .getByRole("button", { name: "Сохранить версию", exact: true })
      .click();
    await page
      .getByText("Сохранена новая версия резюме", { exact: true })
      .waitFor();
    const ownResumes = await page.request
      .get(base + "/api/resumes")
      .then((r) => r.json());
    const head = await page.request
      .get(base + "/api/resumes/" + ownResumes[0].id)
      .then((r) => r.json());
    for (const format of ["pdf", "docx"]) {
      const exported = await page.request.get(
        base + "/api/versions/" + head.current.id + "/export?format=" + format,
      );
      assert.ok(exported.ok());
      await page.locator("input[type=file]").setInputFiles({
        name: "own-resume." + format,
        mimeType:
          format === "pdf"
            ? "application/pdf"
            : "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        buffer: await exported.body(),
      });
      const preview = page.getByRole("dialog", {
        name: "Проверка полей документа",
      });
      await preview.getByLabel("Распознано: Имя и фамилия").waitFor();
      assert.equal(
        await preview.locator("input[type=checkbox]:checked").count(),
        0,
      );
      await preview
        .getByRole("button", { name: "Закрыть", exact: true })
        .click();
    }
    fs.mkdirSync("/private/tmp/careerflow-fixes-qa", { recursive: true });
    await page.screenshot({
      path: "/private/tmp/careerflow-fixes-qa/dark-theme.png",
    });
    await page.getByRole("button", { name: /История ·/ }).click();
    await page.getByRole("button", { name: "Сравнить версии" }).click();
    const comparison = page.getByRole("dialog", {
      name: "Сравнение версий резюме",
    });
    await comparison.locator("ins").first().waitFor();
    await comparison
      .getByRole("button", { name: "Закрыть", exact: true })
      .click();
    await page.getByRole("link", { name: "Вакансии", exact: true }).click();
    await page
      .getByRole("button", { name: "Добавить вакансию", exact: true })
      .click();
    const vacancy = page.getByRole("dialog", { name: "Новая вакансия" });
    await vacancy.getByLabel("Компания", { exact: true }).fill("Учебный Север");
    await vacancy
      .getByLabel("Должность", { exact: true })
      .fill("Менеджер по закупкам");
    await vacancy
      .getByLabel("Полный текст вакансии")
      .fill(
        "Требуется специалист по закупкам. Задачи: переговоры с поставщиками, согласование договоров, контроль поставок. Требования: Excel, английский язык и опыт закупок.",
      );
    await vacancy.getByRole("button", { name: "Сохранить вакансию" }).click();
    await page
      .getByRole("button", { name: "Создать отклик", exact: true })
      .click();
    const application = page.getByRole("dialog", { name: "Новый отклик" });
    await application
      .getByLabel("Заметка", { exact: true })
      .fill("Связаться с рекрутером в пятницу");
    await application
      .getByRole("button", { name: "Создать карточку отклика" })
      .click();
    await page.waitForURL("**/applications?open=*");
    assert.equal(
      analysisPosts.length,
      0,
      "Manual application must not run analysis",
    );
    const card = page.getByRole("dialog", { name: "Учебный Север" });
    await card.getByLabel("Текущий этап").selectOption("applied");
    await card
      .getByRole("button", { name: "Сохранить изменения", exact: true })
      .click();
    await page.getByText("Карточка обновлена", { exact: true }).waitFor();
    await card
      .getByRole("button", { name: "Сохранённое резюме", exact: true })
      .click();
    await card.locator(".resume-paper").waitFor();
    assert.ok(
      (await card.locator(".resume-paper").innerText()).includes(
        "Специалист по закупкам",
      ),
    );
    await card.getByRole("button", { name: "Закрыть", exact: true }).click();
    const meta = await page.request
      .get(base + "/api/meta")
      .then((r) => r.json());
    if (["stub", "demo"].includes(meta.analysis_provider)) {
      await page
        .getByRole("link", { name: "Разбор вакансии", exact: true })
        .click();
      await page.getByText(/не выполняет полноценный ИИ-анализ/).waitFor();
      await page
        .getByRole("button", { name: "Разобрать вакансию", exact: true })
        .click();
      await page
        .getByRole("heading", { name: "Требования и примеры", exact: true })
        .waitFor({ timeout: 60000 });
      const before = await page.request
        .get(base + "/api/resumes")
        .then((r) => r.json());
      const beforeResume = await page.request
        .get(base + "/api/resumes/" + before[0].id)
        .then((r) => r.json());
      const suggestion = page.locator(".suggestion").first();
      await suggestion.waitFor();
      await suggestion.getByText("Источники предложения · 1").click();
      assert.ok(
        (
          await suggestion.locator(".suggestion-sources blockquote").innerText()
        ).includes("Специалист по снабжению"),
      );
      const proposed = await suggestion
        .locator(".diff-grid > div")
        .nth(1)
        .locator("p")
        .innerText();
      await suggestion.locator("input[type=checkbox]").check();
      await page.getByRole("button", { name: "Применить выбранное" }).click();
      await page
        .getByText(
          "Создана адаптированная версия. Она выбрана для нового отклика.",
          { exact: true },
        )
        .waitFor();
      const afterResume = await page.request
        .get(base + "/api/resumes/" + before[0].id)
        .then((r) => r.json());
      assert.equal(afterResume.current.content.summary, proposed);
      assert.equal(afterResume.revision, beforeResume.revision + 1);
      assert.equal(
        afterResume.versions.find((v) => v.id === beforeResume.current.id)
          .content.summary,
        beforeResume.current.content.summary,
      );
    }
    await page.getByRole("link", { name: "Мои резюме", exact: true }).click();
    await page.getByRole("button", { name: "Переименовать резюме" }).click();
    const rename = page.getByRole("dialog", { name: "Название резюме" });
    await rename
      .getByLabel("Название", { exact: true })
      .fill("Закупки и снабжение");
    await rename.getByRole("button", { name: "Сохранить название" }).click();
    await rename.waitFor({ state: "hidden" });
    await page.getByRole("button", { name: "Удалить резюме" }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Убрать резюме", exact: true })
      .click();
    await page
      .getByRole("heading", { name: "Начните с вашего опыта", exact: true })
      .waitFor();
    await page.getByRole("link", { name: "Мои отклики", exact: true }).click();
    await page.locator(".application-card").first().click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Сохранённое резюме", exact: true })
      .click();
    assert.ok(
      (
        await page.getByRole("dialog").locator(".resume-paper").innerText()
      ).includes("Специалист по закупкам"),
    );
    assert.deepEqual(errors, []);
    console.log(
      "PASS live API: browser registration, 401 reauthentication restores draft, PDF/DOCX structured preview, resume edit/version/history/diff/guard, manual vacancy/application without AI, application status and immutable snapshot, free stub summary apply and immutable sources, rename, soft-delete preserves application document, no browser exceptions.",
    );
  } finally {
    if (registered) {
      let cleanup = await page.request.delete(base + "/api/account");
      if (cleanup.status() === 401) {
        await page.request.post(base + "/api/auth/login", {
          data: { email, password: "BrowserQA2026!safe" },
        });
        cleanup = await page.request.delete(base + "/api/account");
      }
      if (!cleanup.ok()) {
        console.error(
          "Failed to remove disposable test account:",
          email,
          cleanup.status(),
        );
        process.exitCode = 1;
      }
    }
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
