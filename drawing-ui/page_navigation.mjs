import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { chromium } from 'playwright';

const folder = await mkdtemp(path.join(tmpdir(), 'ds-arkusze-'));
const paths = ['stary.pdf', 'nowy.pdf'].map(name => path.join(folder, name));
const browser = await chromium.launch();
try {
  execFileSync('python', ['-c', `
import pymupdf, sys
for file, order in zip(sys.argv[1:], [(1, 2), (2, 1)]):
    with pymupdf.open() as pdf:
        for i in order:
            page = pdf.new_page(width=320, height=200)
            page.insert_text((30, 40), f'Arkusz testowy {i}')
            page.draw_rect((25, 55, 85 + i * 5, 95))
        pdf.save(file)
`, ...paths]);
  const page = await browser.newPage();
  const compared = [];
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    if (!request.url().endsWith('/api/engine')) return;
    const data = request.postDataJSON();
    if (data.op === 'compare_page') compared.push(data.docs.map(doc => doc.page));
  });
  await page.route('**/api/startup', route => route.fulfill({ json: paths }));
  await page.goto(process.env.DS_TEST_URL || 'http://127.0.0.1:8765');
  await page.getByRole('button', { name: 'Porównaj cały PDF' }).click();
  const dialog = page.getByRole('dialog', { name: 'Przegląd stron' });
  await dialog.getByText('Porównano 2 par stron.', { exact: true }).waitFor();
  assert.deepEqual(compared, [[0, 1], [1, 0]]);
  await dialog.getByRole('button', { name: 'Zamknij · Esc' }).click();
  const selectors = page.getByRole('combobox', { name: 'Strona lub układ' });
  await selectors.first().selectOption('1');
  await page.getByText('Wczytano wybrane strony.', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'Wyniki wszystkich stron' }).click();
  const reports = dialog.getByRole('img', { name: 'Różnice na arkuszu poza osobno porównanymi rzutami' });
  assert.equal(await reports.count(), 2);
  await dialog.getByRole('button', { name: 'Otwórz parę do analizy' }).first().click();
  await page.waitForFunction(() => [...document.querySelectorAll('select[aria-label="Strona lub układ"]')].map(s=>s.value).join() === '0,1');
  assert.equal(compared.length, 2);
  await page.getByRole('button', { name: 'Usuń plik B' }).click();
  assert.equal(await page.getByRole('button', { name: 'Wyniki wszystkich stron' }).count(), 0);
  await page.getByRole('button', { name: 'Nowe porównanie' }).click();
  assert.equal(await selectors.count(), 0);
  assert.deepEqual(errors, []);
  console.log('PASS: reordered sheets, report retention, open pair, remove file, new comparison');
} finally {
  await browser.close();
  await rm(folder, { recursive: true, force: true });
}
