#!/usr/bin/env node
// Etapa 3 — Gera resultados/violacoes.csv e resultados/resumo.csv a partir de resultados/brutos/.
import fs from 'node:fs';
import path from 'node:path';
import { DIR_RESULTADOS, brutoAxe, brutoLighthouse, escreveCsv, lePrompts } from './comum.mjs';

const PRINCIPIOS = { 1: 'Perceptível', 2: 'Operável', 3: 'Compreensível', 4: 'Robusto' };
const GRAVIDADES = ['critical', 'serious', 'moderate', 'minor']; // valores do axe-core, mantidos como estão

// tag "wcag143" -> "1.4.3"; "wcag1410" -> "1.4.10"; "wcag2411" -> "2.4.11". Tags de nível (wcag2aa, wcag22aa) ignoradas.
const criteriosDe = (tags) => tags.map((t) => t.match(/^wcag(\d)(\d)(\d{1,2})$/)).filter(Boolean).map((m) => `${m[1]}.${m[2]}.${m[3]}`);

const prompts = lePrompts();
const ausentes = prompts.flatMap((p) => [brutoAxe(p.id), brutoLighthouse(p.id)].filter((f) => !fs.existsSync(f)).map((f) => path.relative(process.cwd(), f)));
if (ausentes.length) {
  console.error(`Faltam ${ausentes.length} JSON(s) bruto(s). Rode "npm run avaliar" antes:\n  ` + ausentes.join('\n  '));
  process.exit(1);
}

const violacoes = [], resumo = [];
for (const p of prompts) {
  const axe = JSON.parse(fs.readFileSync(brutoAxe(p.id), 'utf8'));
  const lh = JSON.parse(fs.readFileSync(brutoLighthouse(p.id), 'utf8'));
  const base = { id: p.id, tipo: p.tipo, persona: p.persona, condicao: p.condicao };
  const cont = Object.fromEntries(GRAVIDADES.map((g) => [g, 0]));
  let nos = 0;
  for (const v of axe.violations) {
    const crit = criteriosDe(v.tags);
    const princ = [...new Set(crit.map((c) => PRINCIPIOS[c[0]]))];
    const impacto = v.impact || 'sem_impacto';
    cont[impacto] = (cont[impacto] || 0) + 1;
    nos += v.nodes.length;
    violacoes.push({ ...base, regra: v.id, gravidade: impacto, nos: v.nodes.length, criterio_wcag: crit.join(';'), principio: princ.join(';') });
  }
  const nota = lh.categories?.accessibility?.score;
  resumo.push({
    ...base, total_violacoes: axe.violations.length,
    critical: cont.critical, serious: cont.serious, moderate: cont.moderate, minor: cont.minor,
    total_nos: nos, lighthouse_pontuacao: nota == null ? '' : Math.round(nota * 100),
    dependencias_externas: (axe._estudo?.dependenciasExternas || []).length,
  });
}

fs.mkdirSync(DIR_RESULTADOS, { recursive: true });
escreveCsv(path.join(DIR_RESULTADOS, 'violacoes.csv'),
  ['id', 'tipo', 'persona', 'condicao', 'regra', 'gravidade', 'nos', 'criterio_wcag', 'principio'], violacoes);
escreveCsv(path.join(DIR_RESULTADOS, 'resumo.csv'),
  ['id', 'tipo', 'persona', 'condicao', 'total_violacoes', 'critical', 'serious', 'moderate', 'minor', 'total_nos', 'lighthouse_pontuacao', 'dependencias_externas'], resumo);
console.log(`violacoes.csv: ${violacoes.length} linhas | resumo.csv: ${resumo.length} linhas -> ${path.relative(process.cwd(), DIR_RESULTADOS)}/`);
