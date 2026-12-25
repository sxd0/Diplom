let playwright;
try { playwright = require('playwright'); } catch { playwright = require('../Frontend/node_modules/playwright'); }
const { chromium } = playwright;
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
(async()=>{
 const root=path.resolve(__dirname,'..');
 const out=path.join(root,'docs/development/report/images');fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.PLAYWRIGHT_EXECUTABLE_PATH?{executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH}:{})});
 const page=await browser.newPage({viewport:{width:1440,height:1000},deviceScaleFactor:1});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(process.env.WEB_URL||'http://127.0.0.1:5173/');
 await page.getByLabel('Электронная почта').waitFor();
 await page.screenshot({path:path.join(out,'01-login.png')});
 await page.getByLabel('Электронная почта').fill('demo@careerflow.local');
 await page.getByLabel('Пароль',{exact:true}).fill('DemoCareer2026!');
 await page.getByRole('button',{name:'Войти в пространство',exact:true}).click();
 await page.getByRole('heading',{name:'Последние отклики'}).waitFor();
 if(await page.getByRole('status').count())await page.getByRole('status').getByRole('button').click();
 await page.screenshot({path:path.join(out,'02-dashboard.png'),fullPage:true});
 await page.getByRole('link',{name:'Мои резюме',exact:true}).click();
 await page.getByLabel('Имя и фамилия',{exact:true}).waitFor();
 assert.equal(await page.getByLabel('Имя и фамилия',{exact:true}).inputValue(),'Александр Смирнов');
 await page.screenshot({path:path.join(out,'03-resume-editor.png'),fullPage:true});
 await page.getByRole('link',{name:'Разбор вакансии',exact:true}).click();
 await page.locator('.vacancy-option').filter({hasText:'Север Технологии'}).click();
 const meta=await page.evaluate(()=>fetch('/api/meta',{credentials:'include'}).then(r=>r.json()));
 if(['demo','stub'].includes(meta.analysis_provider)) {
   await page.getByRole('button',{name:'Разобрать вакансию',exact:true}).click();
   await page.getByRole('heading',{name:'Требования и примеры'}).waitFor({timeout:30000});
 } else if(await page.locator('.history-option').count()) {
   await page.locator('.history-option').first().click();
   await page.getByRole('heading',{name:'Требования и примеры'}).waitFor({timeout:30000});
 }

 await page.screenshot({path:path.join(out,'04-analysis.png'),fullPage:true});
 await page.getByRole('link',{name:'Мои отклики',exact:true}).click();
 await page.getByRole('heading',{name:'Каждая возможность на виду.'}).waitFor();
 await page.screenshot({path:path.join(out,'05-applications.png'),fullPage:true});
 await page.locator('.application-card').first().click();
 await page.getByRole('dialog').waitFor();
 await page.getByRole('button',{name:'Сохранённое резюме',exact:true}).click();
 await page.getByRole('dialog').locator('.resume-paper').waitFor();
 await page.screenshot({path:path.join(out,'06-application-snapshot.png'),fullPage:true});
 await page.getByRole('button',{name:'Закрыть',exact:true}).click();
 await page.getByRole('link',{name:'Вакансии',exact:true}).click();
 await page.getByRole('button',{name:'Создать отклик',exact:true}).waitFor();
 await page.screenshot({path:path.join(out,'08-vacancies.png'),fullPage:true});
 await page.setViewportSize({width:390,height:844});
 await page.goto((process.env.WEB_URL||'http://127.0.0.1:5173/')+'resumes');
 await page.getByLabel('Имя и фамилия',{exact:true}).waitFor();
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1));
 await page.screenshot({path:path.join(out,'07-mobile.png'),fullPage:true});
 assert.deepEqual(errors,[]);
 console.log('PASS: ordinary login, dashboard, editor, analysis, application snapshot, vacancies, mobile layout; no browser exceptions');
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
