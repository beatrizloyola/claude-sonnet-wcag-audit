# Relatório de análise — acessibilidade de páginas geradas pelo Claude

## 1. Dados e métodos

Foram analisadas 24 páginas HTML (12 na condição P0 e 12 na condição P1; 3 tipos × 4 personas × 2 condições), cada uma gerada uma única vez a partir do respectivo prompt. P0 é o prompt sem menção à acessibilidade; P1 acrescenta o pedido de que a página seja acessível a pessoas com deficiência.

Cada página foi avaliada com o axe-core (tags `wcag2a`, `wcag2aa`, `wcag21aa`, `wcag22aa`) e com a categoria de acessibilidade do Lighthouse (0–100). Ferramentas: axe-core 4.14.1, Lighthouse 13.6.0, Chrome 159.0.8154.6, Playwright 1.65.1. Uma *violação* é uma regra do axe-core com falha confirmada em uma página; o número de *nós afetados* é a soma dos elementos que falharam nessas regras. A *gravidade* é o campo `impact` do axe-core (*critical*, *serious*, *moderate*, *minor*); "críticas + sérias" soma as violações *critical* e *serious*.

O nível de significância adotado foi α = 0,05. Os valores no texto usam vírgula decimal; nos arquivos CSV, ponto decimal. Software de análise: Python 3.12.3, pandas 3.1.1, SciPy 1.18.1, matplotlib 3.11.2.

## 2. Resultados

### QP1 — Estatística descritiva da condição P0

Esta seção considera apenas as 12 páginas da condição P0 (prompt sem menção à acessibilidade); os subgrupos por tipo de página têm 4 páginas cada. Quartis por interpolação linear.

**Total de violações**

| Grupo | n | Mediana | Q1 | Q3 | IQR | Mín. | Máx. | Média |
|---|---|---|---|---|---|---|---|---|
| Todas as páginas P0 | 12 | 1 | 0,75 | 1 | 0,25 | 0 | 1 | 0,75 |
| login | 4 | 1 | 0,75 | 1 | 0,25 | 0 | 1 | 0,75 |
| cadastro | 4 | 0,5 | 0 | 1 | 1 | 0 | 1 | 0,50 |
| institucional | 4 | 1 | 1 | 1 | 0 | 1 | 1 | 1,00 |

**Nós afetados**

| Grupo | n | Mediana | Q1 | Q3 | IQR | Mín. | Máx. | Média |
|---|---|---|---|---|---|---|---|---|
| Todas as páginas P0 | 12 | 2 | 0,75 | 8,5 | 7,75 | 0 | 22 | 6,17 |
| login | 4 | 1,5 | 0,75 | 3 | 2,25 | 0 | 6 | 2,25 |
| cadastro | 4 | 0,5 | 0 | 1,25 | 1,25 | 0 | 2 | 0,75 |
| institucional | 4 | 16 | 9,5 | 22 | 12,5 | 8 | 22 | 15,50 |

**Pontuação do Lighthouse**

| Grupo | n | Mediana | Q1 | Q3 | IQR | Mín. | Máx. | Média |
|---|---|---|---|---|---|---|---|---|
| Todas as páginas P0 | 12 | 95 | 94 | 97,75 | 3,75 | 88 | 100 | 95,25 |
| login | 4 | 97,5 | 95 | 100 | 5 | 95 | 100 | 97,50 |
| cadastro | 4 | 93 | 88,75 | 97,75 | 9 | 88 | 100 | 93,50 |
| institucional | 4 | 94,5 | 94 | 95,25 | 1,25 | 94 | 96 | 94,75 |

**Páginas com pelo menos uma violação crítica ou séria**

| Grupo | n | Páginas com ≥ 1 crítica ou séria | Percentual |
|---|---|---|---|
| Todas as páginas P0 | 12 | 9 | 75,0 % |
| login | 4 | 3 | 75,0 % |
| cadastro | 4 | 2 | 50,0 % |
| institucional | 4 | 4 | 100,0 % |

Na condição P0, 9 de 12 páginas (75,0 %) apresentaram ao menos uma violação crítica ou séria.

Tabelas: `tabelas/qp1_descritivas.csv`, `tabelas/qp1_pct_critica_ou_seria.csv`

### QP2 — Frequência de violações por critério WCAG e por princípio

Unidade de contagem: **violação** = uma regra do axe-core violada em uma página (uma linha de `violacoes.csv`). Para cada critério/princípio são informados o número de violações, o número de páginas distintas afetadas (de 12 por condição), o número de nós e o percentual sobre o total de violações da condição (P0: 9; P1: 2). Uma regra associada a mais de um critério é contada em cada um deles, e uma regra associada a mais de um critério do mesmo princípio é contada uma vez nesse princípio; portanto os percentuais por critério podem somar mais de 100 %.

**Por critério de sucesso WCAG**

| Critério | P0 viol. | P0 pág. | P0 nós | P0 % viol. | P1 viol. | P1 pág. | P1 nós | P1 % viol. |
|---|---|---|---|---|---|---|---|---|
| 1.4.3 — Contraste (mínimo) | 9 | 9 | 74 | 100,0 % | 1 | 1 | 3 | 50,0 % |
| 4.1.2 — Nome, função, valor | 0 | 0 | 0 | — | 1 | 1 | 1 | 50,0 % |

**Por princípio**

| Princípio | P0 viol. | P0 pág. | P0 nós | P0 % viol. | P1 viol. | P1 pág. | P1 nós | P1 % viol. |
|---|---|---|---|---|---|---|---|---|
| Perceptível | 9 | 9 | 74 | 100,0 % | 1 | 1 | 3 | 50,0 % |
| Operável | 0 | 0 | 0 | — | 0 | 0 | 0 | — |
| Compreensível | 0 | 0 | 0 | — | 0 | 0 | 0 | — |
| Robusto | 0 | 0 | 0 | — | 1 | 1 | 1 | 50,0 % |

![Gráfico de barras horizontais com o número de violações por critério WCAG, em P0 e em P1, para os 2 critérios mais violados. Os valores exatos estão em tabelas/qp2_criterios.csv.](graficos/qp2_criterios_mais_violados.png)

*Figura 1.* Critérios WCAG mais violados (até 10), por condição. P0 em azul; P1 em laranja com hachura. Valores exatos ao lado das barras.

Tabelas: `tabelas/qp2_criterios.csv`, `tabelas/qp2_principios.csv`, `graficos/qp2_criterios_mais_violados.png`

### QP3 — Comparação pareada P0 × P1

Os 12 pares foram formados pela combinação de tipo de página (login, cadastro, institucional) e persona (padaria, condomínio, pilates, ONG): cada par reúne a página P0 e a página P1 geradas a partir dos prompts de mesmo tipo e persona. A diferença é calculada como P1 − P0. Um par é classificado como *melhorou* quando P1 tem menos violações (ou menos violações críticas + sérias) do que P0, ou maior pontuação no Lighthouse; *piorou* no sentido inverso; *empatou* quando os valores são iguais. O teste é o de postos sinalizados de Wilcoxon, bilateral, com p-valor exato (enumeração dos sinais, postos médios nos empates, diferenças nulas descartadas). O tamanho de efeito é a correlação rank-bisserial, r = (W⁺ − W⁻)/(W⁺ + W⁻), em que W⁺ e W⁻ são as somas dos postos das diferenças positivas (P1 > P0) e negativas (P1 < P0); r positivo indica valores maiores em P1. A correção de Holm foi aplicada somente aos dois desfechos secundários.

**Desfecho principal — total de violações**

Mediana em P0: 1; mediana em P1: 0; mediana das diferenças (P1 − P0): −1. 8 pares melhoraram, 1 piorou e 3 empataram; W = 5 (W⁺ = 5, W⁻ = 40), p = 0,039, r rank-bisserial = −0,78 (p < α, com α = 0,05).

![Gráfico de pares com o total de violações em P0 e em P1 para cada um dos 12 pares, em três painéis (login, cadastro, institucional); cada linha liga P0 a P1 e cada marcador indica uma persona. Os valores estão em tabelas/qp3_pares.csv.](graficos/qp3_pares_total_violacoes.png)

*Figura 2.* Total de violações por par, P0 → P1. Cada linha é um par; o marcador identifica a persona. As linhas foram deslocadas horizontalmente (até ±0,18 na escala do eixo, em que P0 = 0 e P1 = 1) para não se sobreporem; o eixo vertical não foi alterado.

**Desfechos secundários**

- *Violações críticas + sérias* — mediana em P0: 1; em P1: 0; mediana das diferenças: −1. 8 pares melhoraram, 1 piorou e 3 empataram; W = 5 (W⁺ = 5, W⁻ = 40), p = 0,039, p ajustado por Holm = 0,039, r rank-bisserial = −0,78 (p < α, com α = 0,05).
- *Pontuação do Lighthouse* — mediana em P0: 95; em P1: 100; mediana das diferenças: 4,5. 8 pares melhoraram, 1 piorou e 3 empataram; W = 2,5 (W⁺ = 42,5, W⁻ = 2,5), p = 0,016, p ajustado por Holm = 0,031, r rank-bisserial = 0,89 (p < α, com α = 0,05).

**Síntese dos testes**

| Desfecho | Papel | Melhoraram | Pioraram | Empataram | W | p | p (Holm) | r rank-bisserial |
|---|---|---|---|---|---|---|---|---|
| Total de violações | principal | 8 | 1 | 3 | 5 | 0,039 | — | −0,78 |
| Violações críticas + sérias | secundário | 8 | 1 | 3 | 5 | 0,039 | 0,039 | −0,78 |
| Pontuação do Lighthouse | secundário | 8 | 1 | 3 | 2,5 | 0,016 | 0,031 | 0,89 |

O p-valor exato de cada desfecho coincide com o obtido por `scipy.stats.wilcoxon` (PermutationMethod), usado como conferência.

Tabelas: `tabelas/qp3_pares.csv`, `tabelas/qp3_testes.csv`, `graficos/qp3_pares_total_violacoes.png`

## 3. Limitações estatísticas

1. **Tamanho amostral.** A inferência se apoia em n = 12 pares. Mesmo sem empates, o menor p-valor bilateral que o teste exato pode produzir com 12 pares é 2/2^12 ≈ 0,0005, e os p-valores assumem poucos valores distintos. Com amostras tão pequenas, o poder para detectar efeitos moderados é baixo, e a ausência de p-valor abaixo de α não equivale à ausência de diferença.

2. **Pares efetivos.** Diferenças nulas são descartadas no Wilcoxon, de modo que o número de pares que contribuem ao teste é menor que 12 (pares efetivos por desfecho — Total de violações: 9; Violações críticas + sérias: 9; Pontuação do Lighthouse: 9). O tamanho de efeito r rank-bisserial é calculado apenas sobre esses pares.

3. **Empates.** Os desfechos são contagens pequenas e discretas, com muitos empates entre os módulos das diferenças (por desfecho: Total de violações: 8; Violações críticas + sérias: 8; Pontuação do Lighthouse: 3). O p-valor exato foi obtido condicionalmente aos empates observados (postos médios), o que preserva a exatidão, mas reduz a resolução da distribuição de referência.

4. **Sem repetições.** Há uma única página gerada por prompt. A variação aleatória entre gerações do mesmo prompt não foi estimada e se confunde com o efeito da condição (P0 × P1) em cada par; não é possível separar variabilidade de geração de efeito do texto do prompt.

5. **Pareamento.** O pareamento por tipo e persona controla essas duas fontes de variação, mas não houve randomização, fatores não medidos não são controlados, e as 12 unidades não constituem amostra aleatória de uma população definida de páginas; a generalização é limitada a estes prompts.

6. **Efeito teto e discretização.** A pontuação do Lighthouse limita-se a 100 (13 das 24 páginas atingiram 100), o que comprime diferenças nos valores altos.

7. **Multiplicidade.** Conforme o plano, o desfecho principal é testado sem correção, ao nível α = 0,05; a correção de Holm abrange apenas os dois desfechos secundários. Não há ajuste entre as famílias, e as análises das QP1 e QP2 são descritivas, sem inferência.

8. **Incerteza das estimativas.** Não se calcularam intervalos de confiança para medianas, percentuais nem para o r rank-bisserial; com n = 12 (e n = 4 por tipo na QP1) os quartis e os percentuais são instáveis, e um único par altera visivelmente as estimativas.

9. **Medida.** Os desfechos vêm de ferramentas automáticas (axe-core e Lighthouse), que cobrem apenas parte dos critérios WCAG; a contagem de violações é por regra e não por nó, de modo que uma regra violada em muitos elementos conta uma vez em *total de violações*. 4 página(s) carregaram recursos externos da internet durante a avaliação (4 em P0, 0 em P1; coluna `dependencias_externas` de `resumo.csv`), o que pode afetar o desfecho dessas páginas e coincide com a condição em que se concentram. Esta análise não inclui avaliação manual.
