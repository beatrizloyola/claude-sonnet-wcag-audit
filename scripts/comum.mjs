// Utilitários compartilhados pelos scripts do estudo.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
// PAGINAS_DIR / RESULTADOS_DIR permitem apontar para outras pastas (ex.: testes) sem editar o código.
export const DIR_PAGINAS = path.resolve(process.env.PAGINAS_DIR || path.join(RAIZ, 'paginas'));
export const DIR_RESULTADOS = path.resolve(process.env.RESULTADOS_DIR || path.join(RAIZ, 'resultados'));
export const DIR_BRUTOS = path.join(DIR_RESULTADOS, 'brutos');
export const ARQ_PROMPTS = path.join(RAIZ, 'prompts.csv');

// Tags do axe-core usadas no estudo (WCAG 2.0 A/AA, 2.1 AA, 2.2 AA).
export const TAGS_AXE = ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'];

export const brutoAxe = (id) => path.join(DIR_BRUTOS, `${id}.axe.json`);
export const brutoLighthouse = (id) => path.join(DIR_BRUTOS, `${id}.lighthouse.json`);

// Parser CSV (RFC 4180): aspas duplas, vírgulas e quebras de linha dentro de campos.
export function parseCsv(texto) {
  const linhas = [];
  let campo = '', linha = [], aspas = false;
  texto = texto.replace(/^﻿/, '');
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (aspas) {
      if (c === '"' && texto[i + 1] === '"') { campo += '"'; i++; }
      else if (c === '"') aspas = false;
      else campo += c;
    } else if (c === '"') aspas = true;
    else if (c === ',') { linha.push(campo); campo = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && texto[i + 1] === '\n') i++;
      linha.push(campo); campo = '';
      if (linha.length > 1 || linha[0] !== '') linhas.push(linha);
      linha = [];
    } else campo += c;
  }
  if (campo !== '' || linha.length) { linha.push(campo); linhas.push(linha); }
  const [cab, ...resto] = linhas;
  return resto.map((l) => Object.fromEntries(cab.map((k, i) => [k.trim(), l[i] ?? ''])));
}

export function escreveCsv(arquivo, colunas, registros) {
  const esc = (v) => {
    const s = v == null ? '' : String(v);
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const linhas = [colunas.join(','), ...registros.map((r) => colunas.map((c) => esc(r[c])).join(','))];
  fs.writeFileSync(arquivo, linhas.join('\n') + '\n', 'utf8');
}

// Lê prompts.csv e devolve [{id, tipo, persona, condicao, prompt}]
export function lePrompts() {
  return parseCsv(fs.readFileSync(ARQ_PROMPTS, 'utf8'));
}
