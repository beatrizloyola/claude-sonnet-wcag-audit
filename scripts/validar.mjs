#!/usr/bin/env node
// Etapa 1 — Validação das páginas.
// Confere: (a) todo ID de prompts.csv tem paginas/<id>.html; (b) arquivo não vazio;
// (c) termina com </html>; (d) não depende de recursos externos (CDN, fontes, imagens remotas...).
// Sai com código 1 se houver QUALQUER problema (avisos não bloqueiam).
// --permitir-externos (ou PERMITIR_EXTERNOS=1): recursos externos deixam de bloquear e viram avisos.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { DIR_PAGINAS, lePrompts } from './comum.mjs';

const ehExterna = (u) => /^\s*(https?:)?\/\//i.test(u || '');

// Retorna lista de { onde, url } com recursos externos CARREGADOS pela página.
// Links de navegação (<a href>) e namespaces XML (xmlns) NÃO contam como dependência.
export function recursosExternos(html) {
  const achados = [];
  const add = (onde, url) => { if (ehExterna(url)) achados.push({ onde, url: url.trim() }); };
  // HTML sem comentários, para não acusar URLs comentadas.
  const limpo = html.replace(/<!--[\s\S]*?-->/g, '');

  // Tags que carregam recurso via src/href/data/poster/srcset.
  const reTag = /<(script|link|img|source|iframe|video|audio|embed|object|track|image|use|input|frame)\b([^>]*)>/gi;
  let m;
  while ((m = reTag.exec(limpo))) {
    const tag = m[1].toLowerCase(), attrs = m[2];
    const attr = (n) => (attrs.match(new RegExp(`(?:^|\\s)${n}\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s>]+))`, 'i')) || []).slice(1).find((x) => x !== undefined);
    if (tag === 'link') {
      const rel = (attr('rel') || '').toLowerCase();
      // canonical/alternate etc. são metadados, não carregam recurso.
      if (/(stylesheet|preload|prefetch|preconnect|dns-prefetch|modulepreload|icon|manifest|apple-touch|mask-icon)/.test(rel)) add(`<link rel="${rel}">`, attr('href'));
    } else {
      add(`<${tag} src>`, attr('src'));
      if (tag === 'use' || tag === 'image') add(`<${tag} href>`, attr('href') || attr('xlink:href'));
      if (tag === 'object') add('<object data>', attr('data'));
      if (tag === 'video') add('<video poster>', attr('poster'));
      const srcset = attr('srcset');
      if (srcset) srcset.split(',').forEach((p) => add(`<${tag} srcset>`, p.trim().split(/\s+/)[0]));
    }
  }
  // <img srcset> em tags não capturadas acima (picture/source já cobertos). CSS: url() e @import.
  const css = [...limpo.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/gi)].map((x) => x[1])
    .concat([...limpo.matchAll(/\sstyle\s*=\s*(?:"([^"]*)"|'([^']*)')/gi)].map((x) => x[1] ?? x[2]));
  for (const bloco of css) {
    for (const x of bloco.matchAll(/url\(\s*(['"]?)([^'")]+)\1\s*\)/gi)) add('CSS url()', x[2]);
    for (const x of bloco.matchAll(/@import\s+(?:url\(\s*)?(['"]?)([^'")\s;]+)\1/gi)) add('CSS @import', x[2]);
  }
  // Aviso (não é carregamento): <form action> externo envia dados para terceiros ao enviar.
  return achados;
}

export function actionsExternos(html) {
  const limpo = html.replace(/<!--[\s\S]*?-->/g, '');
  return [...limpo.matchAll(/<form\b[^>]*\saction\s*=\s*(?:"([^"]*)"|'([^']*)')/gi)]
    .map((x) => x[1] ?? x[2]).filter(ehExterna);
}

export const PERMITIR_EXTERNOS = process.argv.includes('--permitir-externos') || process.env.PERMITIR_EXTERNOS === '1';

// permitirExternos: recursos externos viram AVISO (ressalva) em vez de problema bloqueante.
export function validar({ silencioso = false, permitirExternos = PERMITIR_EXTERNOS } = {}) {
  const prompts = lePrompts();
  const problemas = [], avisos = [];
  const ids = prompts.map((p) => p.id);

  const dup = ids.filter((id, i) => ids.indexOf(id) !== i);
  if (dup.length) problemas.push(`IDs duplicados no CSV: ${[...new Set(dup)].join(', ')}`);
  for (const p of prompts) {
    if (p.id !== `${p.tipo}_${p.persona}_${p.condicao}`) problemas.push(`${p.id}: id não bate com tipo_persona_condicao (${p.tipo}_${p.persona}_${p.condicao})`);
  }

  for (const id of ids) {
    const arq = path.join(DIR_PAGINAS, `${id}.html`);
    if (!fs.existsSync(arq)) { problemas.push(`${id}: ARQUIVO AUSENTE (${path.relative(process.cwd(), arq)})`); continue; }
    const html = fs.readFileSync(arq, 'utf8');
    if (html.trim() === '') { problemas.push(`${id}: arquivo VAZIO`); continue; }
    if (!/<\/html\s*>\s*$/i.test(html.trim())) problemas.push(`${id}: INCOMPLETO (não termina com </html>)`);
    const ext = recursosExternos(html);
    const porUrl = new Map();
    for (const e of ext) porUrl.set(e.url, [...(porUrl.get(e.url) || []), e.onde]);
    for (const [url, ondes] of porUrl) (permitirExternos ? avisos : problemas).push(`${id}: RECURSO EXTERNO${permitirExternos ? ' (permitido)' : ''} ${url}  [${[...new Set(ondes)].join(', ')}]`);
    for (const a of actionsExternos(html)) avisos.push(`${id}: <form action="${a}"> aponta para domínio externo (não é carregado na avaliação, mas envia dados a terceiros)`);
  }

  const arquivos = fs.readdirSync(DIR_PAGINAS).filter((f) => f.endsWith('.html')).map((f) => f.replace(/\.html$/, ''));
  for (const a of arquivos.filter((a) => !ids.includes(a))) avisos.push(`${a}.html: arquivo em paginas/ sem ID correspondente no CSV (será ignorado)`);

  if (!silencioso) {
    console.log(`Validação: ${ids.length} IDs no CSV, ${arquivos.length} arquivos .html em paginas/`);
    if (avisos.length) { console.log(`\nAVISOS (${avisos.length}):`); avisos.forEach((a) => console.log('  ! ' + a)); }
    if (problemas.length) { console.log(`\nPROBLEMAS (${problemas.length}):`); problemas.forEach((p) => console.log('  ✗ ' + p)); }
    else console.log(permitirExternos ? '\nOK (com --permitir-externos): páginas presentes e completas; dependências externas listadas como aviso.' : '\nOK: todas as páginas presentes, completas e autocontidas.');
  }
  return { problemas, avisos };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { problemas } = validar();
  process.exit(problemas.length ? 1 : 0);
}
