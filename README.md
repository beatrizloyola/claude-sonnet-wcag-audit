# Estudo de acessibilidade de páginas geradas pelo Claude

Material de apoio do artigo *Acessibilidade de Interfaces Web Geradas por Inteligência Artificial a Partir de
Prompts de Usuários Não Especialistas: Um Estudo Exploratório com o Claude Sonnet 5.5* (`artigo.tex`), de
João Euclides Mártires Silva, Beatriz Loyola Gomes de Vasconcelos e Pedro Vitor Chagas Bedor (CESAR School).

Repositório: <https://github.com/beatrizloyola/claude-sonnet-wcag-audit>

24 páginas HTML (`paginas/`), uma por linha de `prompts.csv`. O ID tem o formato `tipo_persona_condicao`
(ex.: `login_padaria_P1`). Os scripts **só leem** `paginas/`; nada nelas é alterado ou gerado.

## Como as páginas foram geradas

| Item | Valor |
|---|---|
| Modelo | Claude Sonnet 5.5 (`claude-sonnet-5-5`), esforço de raciocínio médio |
| Interface | Chat online do Claude (não foi usada API nem ambiente de programação) |
| Data | 26/11/2026 |
| Sessões | Uma sessão nova por prompt, com acesso à internet e memória desativados; nenhuma geração tem contexto de outra |
| Gerações | Uma por prompt; a única saída foi salva, sem seleção entre alternativas |
| Delineamento | 3 tipos (login, cadastro, institucional) × 4 personas (padaria, condomínio, pilates, ONG) × 2 condições = 24 páginas |

- **P0**: prompt de um não especialista, sem menção à acessibilidade.
- **P1**: idêntico a P0, mais a frase "A página deve ser acessível a pessoas com deficiência."
- Os prompts completos estão em `prompts.csv`. Todos terminam com "Gere tudo em um único arquivo HTML".
- As páginas são a saída do modelo, sem edição. Como a geração não é determinística, **não é possível
  recriá-las**; por isso elas fazem parte dos dados. Refazer os prompts produzirá páginas diferentes.

## Escopo executado em relação ao planejamento original

O planejamento (`Unidade1.pdf`) previa 5 geradores, 6 tipos de interface, 3 repetições (180 interfaces) e
avaliação manual por dois especialistas com teclado e leitor de tela. O que foi executado: 1 gerador, 3 tipos,
1 geração por prompt (24 interfaces) e **somente avaliação automática**. Não há avaliação manual, e a comparação
entre geradores (QP4) foi suprimida. Detalhes na Seção 3.4 do artigo.

## Versões usadas (fixadas em `package.json`)

| Ferramenta | Versão |
|---|---|
| axe-core | 4.14.1 |
| Lighthouse | 13.6.0 (embute axe-core 4.14.0) |
| Chrome (Google Chrome for Testing, instalado pelo Playwright) | 159.0.8154.6 |
| Playwright | 1.65.1 |
| Node.js | v25.9.0 |

Cada execução de `npm run avaliar` regrava `resultados/versoes.json` com as versões realmente usadas
(mais data, tags do axe, viewport). Se mudar alguma versão, confira esse arquivo e atualize a tabela acima.

## Como rodar tudo de novo

Requisitos: Node.js ≥ 20 e acesso à internet **apenas** na instalação.

```bash
npm install                      # axe-core, Playwright, Lighthouse (versões exatas)
npx playwright install chromium  # Chrome usado por axe e Lighthouse (precisa bater com o Playwright)

npm run validar   # 1) confere as páginas; sai com erro (código 1) se houver problema
npm run avaliar   # 2) axe-core + Lighthouse em cada página -> resultados/brutos/
npm run tabelas   # 3) gera resultados/violacoes.csv e resultados/resumo.csv
npm run tudo      # as três etapas em sequência (para na primeira que falhar)
```

#### `--permitir-externos`
Por padrão páginas com CDN/fontes/mapas remotos **bloqueiam** o pipeline. Com a flag, esses recursos viram
aviso e a avaliação segue (a validação ainda barra arquivo ausente, vazio ou incompleto):

```bash
npm run validar -- --permitir-externos
npm run avaliar -- --permitir-externos
npm run tabelas
# ou tudo de uma vez:  PERMITIR_EXTERNOS=1 npm run tudo
```
Ressalvas registradas: `resumo.csv` ganha a coluna `dependencias_externas` (nº de URLs externas distintas
encontradas na página), `_estudo.dependenciasExternas` em cada `.axe.json` e `permitirExternos` em `versoes.json`.
Com a flag, o Chrome baixa os recursos da internet: sem rede ou com mudança nas fontes, os resultados podem variar.

`npm run avaliar` leva ~2–3 min para as 24 páginas. Para rodar só algumas, passe trechos do ID:
`npm run avaliar -- login_ong cadastro_pilates_P1`.

### 1. Validação (`scripts/validar.mjs`)
- Todo `id` de `prompts.csv` tem `paginas/<id>.html`; o `id` bate com `tipo_persona_condicao`; sem IDs duplicados.
- Arquivo não vazio e terminando em `</html>`.
- **Sem recursos externos carregados**: `<link>` (stylesheet, preconnect, preload, ícones), `<script src>`,
  `<img>`/`<source>`/`<video>`/`<iframe>`/`<object>`/`<use>`/`<image>`, `srcset`, e `url()`/`@import` em CSS.
  Links de navegação (`<a href>`) e namespaces SVG não contam.
- Avisos (não bloqueiam): `<form action>` para domínio externo; `.html` em `paginas/` sem ID no CSV.

Se houver problema, o relatório é impresso e `avaliar` se recusa a rodar. A validação é refeita dentro de `avaliar`.

### 2. Avaliação (`scripts/avaliar.mjs`)
- Servidor HTTP local (`127.0.0.1`, porta livre) servindo `paginas/`.
- **axe-core** via Playwright, viewport 1280×800, `runOnly` com as tags `wcag2a`, `wcag2aa`, `wcag21aa`, `wcag22aa`.
  Saída completa (violations, passes, incomplete, inapplicable) em `resultados/brutos/<id>.axe.json`;
  o campo `_estudo` registra versões, tags e requisições externas observadas.
- **Lighthouse** só com a categoria `accessibility`, preset desktop (mesmo viewport do axe), mesmo binário de Chrome.
  LHR completo em `resultados/brutos/<id>.lighthouse.json`.

### 3. Tabelas (`scripts/tabelas.mjs`)
- `resultados/violacoes.csv` — uma linha por regra violada por página:
  `id, tipo, persona, condicao, regra, gravidade, nos, criterio_wcag, principio`.
  - `gravidade` = `impact` do axe (`critical`, `serious`, `moderate`, `minor`), sem tradução.
  - `nos` = nº de elementos afetados (`nodes.length`).
  - `criterio_wcag` vem das tags do axe (`wcag143` → `1.4.3`); regra com mais de um critério → separados por `;`.
  - `principio` = Perceptível (1), Operável (2), Compreensível (3), Robusto (4), derivado do critério.
- `resultados/resumo.csv` — uma linha por página:
  `id, tipo, persona, condicao, total_violacoes, critical, serious, moderate, minor, total_nos, lighthouse_pontuacao, dependencias_externas`
  (pontuação Lighthouse de 0 a 100; `dependencias_externas` = URLs externas distintas na página, 0 se autocontida).

## Análise estatística (`analise/`)

Lê `resultados/resumo.csv` e `resultados/violacoes.csv` (rode `npm run tabelas` antes) e gera
`analise/relatorio.md`, `analise/tabelas/*.csv` e `analise/graficos/*.png`, com α = 0,05.

```bash
python3 -m venv .venv
.venv/bin/pip install -r analise/requirements.txt     # pandas, scipy, matplotlib (versões fixadas)
.venv/bin/python analise/analisar.py                  # opções: --resultados <dir> --saida <dir>
```

- QP1 (só P0): descritivas gerais e por tipo; % de páginas com ≥ 1 violação crítica ou séria.
- QP2: frequência por critério WCAG e por princípio, P0 × P1; gráfico dos critérios mais violados.
- QP3: 12 pares (tipo × persona); Wilcoxon pareado exato bilateral, rank-bisserial, melhoraram/pioraram/empataram;
  Holm só nos secundários; gráfico de pares do total de violações.
- Cada pergunta é uma função `(dados, saida) -> Secao` registrada em `SECOES` no fim de `analisar.py`;
  para a avaliação manual, escreva uma função nova e acrescente-a à lista (veja o docstring do arquivo).

## Observações metodológicas
- Violações = regras do axe com falha confirmada. Itens `incomplete` (revisão manual) ficam só nos JSONs brutos.
- O Lighthouse embute a própria cópia do axe-core (4.14.0, contra 4.14.1 do axe avulso): sua pontuação pode divergir do axe-core avulso.
- Ferramentas automáticas cobrem só parte dos critérios WCAG; ausência de violação não é prova de conformidade.
- Resultados dependem do Chrome/fontes instalados; por isso as versões são registradas.
- A avaliação registrada em `resultados/` rodou com `--permitir-externos`. Quatro páginas P0 carregam recursos
  remotos (Google Fonts em `login_padaria_P0`, `login_pilates_P0` e `institucional_pilates_P0`; Google Maps em
  `institucional_padaria_P0`); nenhuma página P1 tem essa dependência. Sem rede, essas quatro podem gerar
  resultados diferentes.
- O viewport é único (1280×800), a execução é estática (sem interação) e o axe roda só com regras ligadas a
  critérios WCAG, sem as regras de boas práticas.

## Estrutura
```
artigo.tex          artigo no template da SBC (usa analise/graficos/ e referencias.bib)
referencias.bib     bibliografia do artigo (BibTeX, estilo sbc.bst)
sbc-template.sty    template da SBC (https://www.sbc.org.br), sem alterações
sbc.bst             estilo bibliográfico da SBC, sem alterações
Unidade1.pdf        planejamento original do estudo
paginas/            24 HTML (entrada, somente leitura)
prompts.csv         prompts e IDs
scripts/            comum.mjs  validar.mjs  avaliar.mjs  tabelas.mjs
resultados/         brutos/*.json  violacoes.csv  resumo.csv  versoes.json   (gerado)
analise/            analisar.py  requirements.txt  relatorio.md  tabelas/  graficos/
LICENSE             MIT (código) e CC BY 4.0 (páginas, dados e texto)
```
Variáveis opcionais: `PAGINAS_DIR` e `RESULTADOS_DIR` apontam para outras pastas (úteis para testes).

## Licença

Código (`scripts/`, `analise/analisar.py`): MIT. Páginas geradas, prompts, resultados, tabelas, gráficos e
texto do artigo: CC BY 4.0. Detalhes em `LICENSE`. `sbc-template.sty` e `sbc.bst` são da Sociedade
Brasileira de Computação e não estão cobertos por essa licença.

## Compilar o artigo

```bash
pdflatex artigo && bibtex artigo && pdflatex artigo && pdflatex artigo
# ou, com tectonic:
tectonic artigo.tex
```

