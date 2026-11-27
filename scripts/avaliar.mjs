#!/usr/bin/env node
// Etapa 2 — Avaliação automática: axe-core (via Playwright) + Lighthouse (só acessibilidade).
// Serve paginas/ em http://127.0.0.1:<porta>/ e salva JSONs brutos em resultados/brutos/.
// Uso: node scripts/avaliar.mjs [--permitir-externos] [filtro ...]   (filtro = trecho do ID; sem filtro roda os 24)
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { createRequire } from 'node:module';
import { chromium } from 'playwright';
import * as chromeLauncher from 'chrome-launcher';
import lighthouse from 'lighthouse';
import desktopConfig from 'lighthouse/core/config/desktop-config.js';
import { DIR_PAGINAS, DIR_BRUTOS, DIR_RESULTADOS, TAGS_AXE, brutoAxe, brutoLighthouse, lePrompts } from './comum.mjs';
import { validar, recursosExternos, PERMITIR_EXTERNOS } from './validar.mjs';

const require = createRequire(import.meta.url);
const axeFonte = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const versaoAxe = require('axe-core/package.json').version;
const versaoLighthouse = require('lighthouse/package.json').version;
const versaoPlaywright = require('playwright/package.json').version;
const VIEWPORT = { width: 1280, height: 800 }; // mesmo tamanho para axe e Lighthouse (desktop)

// 1) Nunca avalia se a validação falhar.
const { problemas } = validar({ permitirExternos: PERMITIR_EXTERNOS });
if (problemas.length) {
  console.error('\nValidação falhou — avaliação NÃO executada. Resolva os problemas acima e rode de novo.');
  process.exit(1);
}

const filtros = process.argv.slice(2).filter((a) => !a.startsWith('--'));
const paginas = lePrompts().filter((p) => !filtros.length || filtros.some((f) => p.id.includes(f)));
fs.mkdirSync(DIR_BRUTOS, { recursive: true });
if (PERMITIR_EXTERNOS) console.log('Atenção: --permitir-externos ativo; recursos externos serão carregados da internet (resultados podem variar com a rede).');

// 2) Servidor estático local (somente leitura, somente loopback).
const servidor = http.createServer((req, res) => {
  const nome = path.basename(decodeURIComponent(req.url.split('?')[0]));
  const arq = path.join(DIR_PAGINAS, nome);
  if (!nome.endsWith('.html') || !fs.existsSync(arq)) { res.writeHead(404).end('not found'); return; }
  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }).end(fs.readFileSync(arq));
});
await new Promise((ok) => servidor.listen(0, '127.0.0.1', ok));
const origem = `http://127.0.0.1:${servidor.address().port}`;
console.log(`\nServindo ${path.relative(process.cwd(), DIR_PAGINAS) || '.'} em ${origem}`);

// Mesmo binário de Chrome para axe e Lighthouse (o que o Playwright instalou).
const chromePath = chromium.executablePath();
const navegador = await chromium.launch({ executablePath: chromePath, headless: true });
const versaoChrome = navegador.version();
const falhas = [];

// 3) axe-core
async function rodaAxe(p) {
  const ctx = await navegador.newContext({ viewport: VIEWPORT, locale: 'pt-BR' });
  const pagina = await ctx.newPage();
  const externas = [];
  pagina.on('request', (r) => { if (!r.url().startsWith(origem) && !/^(data|blob|about):/.test(r.url())) externas.push(r.url()); });
  try {
    await pagina.goto(`${origem}/${p.id}.html`, { waitUntil: 'load' });
    await pagina.evaluate(() => document.fonts && document.fonts.ready);
    await pagina.addScriptTag({ content: axeFonte });
    const resultado = await pagina.evaluate((tags) => axe.run(document, { runOnly: { type: 'tag', values: tags } }), TAGS_AXE);
    const dependenciasExternas = [...new Set(recursosExternos(fs.readFileSync(path.join(DIR_PAGINAS, `${p.id}.html`), 'utf8')).map((e) => e.url))];
    resultado._estudo = { id: p.id, permitirExternos: PERMITIR_EXTERNOS, dependenciasExternas, axe: versaoAxe, tags: TAGS_AXE, chrome: versaoChrome, playwright: versaoPlaywright, viewport: VIEWPORT, requisicoesExternas: externas };
    fs.writeFileSync(brutoAxe(p.id), JSON.stringify(resultado, null, 2));
    return resultado.violations.length;
  } finally { await ctx.close(); }
}

// 4) Lighthouse — só categoria accessibility, preset desktop.
async function rodaLighthouse(p) {
  const chrome = await chromeLauncher.launch({ chromePath, chromeFlags: ['--headless=new', '--disable-gpu', `--window-size=${VIEWPORT.width},${VIEWPORT.height}`] });
  try {
    const r = await lighthouse(`${origem}/${p.id}.html`, { port: chrome.port, output: 'json', logLevel: 'error', onlyCategories: ['accessibility'], locale: 'pt-BR' }, desktopConfig);
    fs.writeFileSync(brutoLighthouse(p.id), JSON.stringify(r.lhr, null, 2));
    return r.lhr.categories.accessibility.score;
  } finally { await chrome.kill(); }
}

for (const [i, p] of paginas.entries()) {
  const rotulo = `[${String(i + 1).padStart(2)}/${paginas.length}] ${p.id}`;
  try {
    const v = await rodaAxe(p);
    const s = await rodaLighthouse(p);
    console.log(`${rotulo}  axe: ${v} regras violadas | lighthouse: ${s == null ? 'n/d' : Math.round(s * 100)}`);
  } catch (e) {
    falhas.push(p.id);
    console.error(`${rotulo}  ERRO: ${e.message.split('\n')[0]}`);
  }
}

await navegador.close();
servidor.close();
fs.writeFileSync(path.join(DIR_RESULTADOS, 'versoes.json'), JSON.stringify({
  data: new Date().toISOString(), 'axe-core': versaoAxe, lighthouse: versaoLighthouse, chrome: versaoChrome,
  playwright: versaoPlaywright, node: process.version, tagsAxe: TAGS_AXE, viewport: VIEWPORT, lighthousePreset: 'desktop', permitirExternos: PERMITIR_EXTERNOS,
}, null, 2) + '\n');
if (falhas.length) { console.error(`\n${falhas.length} página(s) com erro: ${falhas.join(', ')}`); process.exit(1); }
console.log(`\nBrutos salvos em ${path.relative(process.cwd(), DIR_BRUTOS)}/`);
