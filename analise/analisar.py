#!/usr/bin/env python3
"""Análise estatística do estudo de acessibilidade (axe-core + Lighthouse).

Lê ``resultados/resumo.csv`` e ``resultados/violacoes.csv`` e gera:

    analise/relatorio.md      relatório em português
    analise/tabelas/*.csv     todas as tabelas do relatório (separador ",", decimal ".")
    analise/graficos/*.png    gráficos

Uso (a partir da raiz do projeto)::

    .venv/bin/python analise/analisar.py
    .venv/bin/python analise/analisar.py --resultados resultados --saida analise

Estrutura
---------
Cada pergunta de pesquisa (QP) é UMA função ``(dados, saida) -> Secao`` registrada em
``SECOES``. Para acrescentar a avaliação manual:

1. leia os novos arquivos em ``carregar_dados`` (campo novo em ``Dados``);
2. escreva ``qp4_avaliacao_manual(dados, saida) -> Secao``;
3. acrescente ``("qp4", qp4_avaliacao_manual)`` em ``SECOES``.

O relatório, a seção de limitações (que usa ``Secao.meta``) e a numeração são montados
automaticamente. As funções estatísticas (``descritivas``, ``wilcoxon_exato``, ``holm``,
``tabela_md``) são reutilizáveis.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import scipy
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

ALFA = 0.05
RAIZ = Path(__file__).resolve().parent.parent

# Rótulos e direção "melhor" de cada desfecho. "menor": valores menores são melhores.
DESFECHOS = {
    "total_violacoes": ("Total de violações", "menor"),
    "total_nos": ("Nós afetados", "menor"),
    "lighthouse_pontuacao": ("Pontuação do Lighthouse", "maior"),
    "criticas_serias": ("Violações críticas + sérias", "menor"),
}
PRINCIPIOS = ["Perceptível", "Operável", "Compreensível", "Robusto"]
SEM_CRITERIO = "(sem critério WCAG)"

# Nomes dos critérios de sucesso WCAG 2.x (A/AA), em português.
NOMES_WCAG = {
    "1.1.1": "Conteúdo não textual", "1.2.1": "Somente áudio e somente vídeo (pré-gravado)",
    "1.2.2": "Legendas (pré-gravado)", "1.2.3": "Audiodescrição ou mídia alternativa (pré-gravado)",
    "1.2.4": "Legendas (ao vivo)", "1.2.5": "Audiodescrição (pré-gravado)",
    "1.3.1": "Informações e relações", "1.3.2": "Sequência significativa",
    "1.3.3": "Características sensoriais", "1.3.4": "Orientação",
    "1.3.5": "Identificar a finalidade da entrada", "1.4.1": "Uso de cor",
    "1.4.2": "Controle de áudio", "1.4.3": "Contraste (mínimo)", "1.4.4": "Redimensionar texto",
    "1.4.5": "Imagens de texto", "1.4.10": "Refluxo", "1.4.11": "Contraste não textual",
    "1.4.12": "Espaçamento de texto", "1.4.13": "Conteúdo em hover ou foco",
    "2.1.1": "Teclado", "2.1.2": "Sem bloqueio de teclado", "2.1.4": "Atalhos de teclado por caractere",
    "2.2.1": "Ajustável por tempo", "2.2.2": "Pausar, parar, ocultar",
    "2.3.1": "Três flashes ou abaixo do limite", "2.4.1": "Ignorar blocos",
    "2.4.2": "Página com título", "2.4.3": "Ordem do foco", "2.4.4": "Finalidade do link (em contexto)",
    "2.4.5": "Várias formas", "2.4.6": "Cabeçalhos e rótulos", "2.4.7": "Foco visível",
    "2.4.11": "Foco não obscurecido (mínimo)", "2.5.1": "Gestos de ponteiro",
    "2.5.2": "Cancelamento de ponteiro", "2.5.3": "Rótulo no nome", "2.5.4": "Atuação por movimento",
    "2.5.7": "Movimentos de arrastar", "2.5.8": "Tamanho do alvo (mínimo)",
    "3.1.1": "Idioma da página", "3.1.2": "Idioma das partes", "3.2.1": "Em foco",
    "3.2.2": "Em entrada de dados", "3.2.3": "Navegação consistente",
    "3.2.4": "Identificação consistente", "3.2.6": "Ajuda consistente",
    "3.3.1": "Identificação do erro", "3.3.2": "Rótulos ou instruções", "3.3.3": "Sugestão de erro",
    "3.3.4": "Prevenção de erros (jurídicos, financeiros, dados)", "3.3.7": "Entrada redundante",
    "3.3.8": "Autenticação acessível (mínimo)", "4.1.1": "Análise sintática",
    "4.1.2": "Nome, função, valor", "4.1.3": "Mensagens de status",
}

DESLOC_PARES = 0.18  # deslocamento horizontal máximo das linhas do gráfico de pares (P0 = 0, P1 = 1)

# Paleta categórica de referência (slots 1-2, validada em modo claro) e tokens de texto.
COR_P0, COR_P1 = "#2a78d6", "#eb6834"
SUPERFICIE, TEXTO, TEXTO_2, GRADE = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"


# ───────────────────────────── estruturas ─────────────────────────────
@dataclass
class Dados:
    resumo: pd.DataFrame
    violacoes: pd.DataFrame
    versoes: dict
    tipos: list[str]
    personas: list[str]


@dataclass
class Saida:
    raiz: Path

    def __post_init__(self):
        self.tabelas = self.raiz / "tabelas"
        self.graficos = self.raiz / "graficos"
        for d in (self.tabelas, self.graficos):
            d.mkdir(parents=True, exist_ok=True)

    def tabela(self, df: pd.DataFrame, nome: str) -> str:
        df.to_csv(self.tabelas / f"{nome}.csv", index=False, encoding="utf-8")
        return f"tabelas/{nome}.csv"


@dataclass
class Secao:
    titulo: str
    corpo: str
    arquivos: list[str] = field(default_factory=list)
    meta: dict = field(default_factory=dict)


# ───────────────────────────── formatação ─────────────────────────────
def br(x, casas: int = 2) -> str:
    """Número no formato brasileiro (vírgula decimal)."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return f"{x:.{casas}f}".replace(".", ",").replace("-", "−")


def num(x, casas: int = 2) -> str:
    """Inteiros sem casas decimais; demais com até `casas`, sem zeros à direita."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    if float(x).is_integer():
        return str(int(x)).replace("-", "−")
    return br(round(float(x), casas), casas).rstrip("0").rstrip(",")


def fmt_p(p) -> str:
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "—"
    return "< 0,001" if p < 0.001 else br(p, 3)


def tabela_md(cabecalho: list[str], linhas: list[list[str]]) -> str:
    sep = "|" + "|".join("---" for _ in cabecalho) + "|"
    corpo = ["| " + " | ".join(str(c) for c in l) + " |" for l in linhas]
    return "\n".join(["| " + " | ".join(cabecalho) + " |", sep, *corpo])


# ───────────────────────────── carga e verificação ─────────────────────────────
def carregar_dados(dir_resultados: Path) -> Dados:
    resumo = pd.read_csv(dir_resultados / "resumo.csv")
    violacoes = pd.read_csv(dir_resultados / "violacoes.csv", dtype={"criterio_wcag": str})
    arq_versoes = dir_resultados / "versoes.json"
    versoes = json.loads(arq_versoes.read_text(encoding="utf-8")) if arq_versoes.exists() else {}

    resumo["criticas_serias"] = resumo["critical"] + resumo["serious"]
    tipos = list(dict.fromkeys(resumo["tipo"]))
    personas = list(dict.fromkeys(resumo["persona"]))

    # Verificações de consistência entre as duas tabelas.
    n_viol = violacoes.groupby("id").size().reindex(resumo["id"]).fillna(0).astype(int).to_numpy()
    n_nos = violacoes.groupby("id")["nos"].sum().reindex(resumo["id"]).fillna(0).astype(int).to_numpy()
    if not (n_viol == resumo["total_violacoes"].to_numpy()).all():
        sys.exit("Inconsistência: nº de linhas em violacoes.csv difere de total_violacoes em resumo.csv.")
    if not (n_nos == resumo["total_nos"].to_numpy()).all():
        sys.exit("Inconsistência: soma de 'nos' em violacoes.csv difere de total_nos em resumo.csv.")
    if resumo["id"].duplicated().any():
        sys.exit("IDs duplicados em resumo.csv.")
    if set(resumo["condicao"]) != {"P0", "P1"}:
        sys.exit(f"Condições inesperadas em resumo.csv: {sorted(set(resumo['condicao']))}")
    return Dados(resumo, violacoes, versoes, tipos, personas)


# ───────────────────────────── estatística reutilizável ─────────────────────────────
def descritivas(serie: pd.Series) -> dict:
    """Mediana, quartis (interpolação linear, método 7), IQR, mínimo, máximo e média."""
    q1, med, q3 = serie.quantile([0.25, 0.5, 0.75])
    return dict(n=int(serie.size), mediana=med, q1=q1, q3=q3, iqr=q3 - q1,
                minimo=serie.min(), maximo=serie.max(), media=serie.mean())


def wilcoxon_exato(p0: np.ndarray, p1: np.ndarray) -> dict:
    """Wilcoxon de postos sinalizados pareado, bilateral, p-valor EXATO.

    d = P1 − P0. Diferenças nulas são descartadas (método de Wilcoxon). O p-valor é a
    distribuição exata condicional: enumeram-se todos os 2^n sinais possíveis sobre os
    postos de |d| (postos médios em caso de empate), o que continua exato com empates.
    Estatística W = min(W⁺, W⁻) (convenção do scipy). Tamanho de efeito: correlação
    rank-bisserial r = (W⁺ − W⁻)/(W⁺ + W⁻); positivo = P1 maior que P0.
    O resultado é conferido com ``scipy.stats.wilcoxon(method=PermutationMethod)``.
    """
    d = np.asarray(p1, float) - np.asarray(p0, float)
    nz = d[d != 0]
    n = nz.size
    if n == 0:
        return dict(n_efetivo=0, W=np.nan, W_mais=0.0, W_menos=0.0, p=1.0, r_rb=np.nan, p_scipy=np.nan)
    if n > 20:
        raise ValueError("Enumeração exata limitada a 20 pares com diferença não nula.")
    postos = stats.rankdata(np.abs(nz))
    w_mais, w_menos = postos[nz > 0].sum(), postos[nz < 0].sum()
    sinais = (np.arange(2 ** n)[:, None] >> np.arange(n)) & 1
    soma_pos = sinais @ postos
    centro = postos.sum() / 2
    p = float(np.mean(np.abs(soma_pos - centro) >= abs(w_mais - centro) - 1e-9))
    try:
        ref = stats.wilcoxon(p0, p1, alternative="two-sided",
                             method=stats.PermutationMethod(n_resamples=2 ** len(d) + 1))  # ≥ nº de permutações ⇒ exato
        p_scipy = float(ref.pvalue)
    except Exception:  # conferência é auxiliar
        p_scipy = np.nan
    return dict(n_efetivo=int(n), W=float(min(w_mais, w_menos)), W_mais=float(w_mais),
                W_menos=float(w_menos), p=p, r_rb=float((w_mais - w_menos) / (w_mais + w_menos)),
                p_scipy=p_scipy)


def holm(ps: list[float]) -> list[float]:
    """p-valores ajustados pelo método de Holm–Bonferroni (mesma ordem da entrada)."""
    m = len(ps)
    ordem = np.argsort(ps)
    aj = np.empty(m)
    maximo = 0.0
    for rank, i in enumerate(ordem):
        maximo = max(maximo, (m - rank) * ps[i])
        aj[i] = min(1.0, maximo)
    return aj.tolist()


# ───────────────────────────── estilo dos gráficos ─────────────────────────────
def _estilo():
    plt.rcParams.update({
        "font.size": 10.5, "axes.facecolor": SUPERFICIE, "figure.facecolor": SUPERFICIE,
        "savefig.facecolor": SUPERFICIE, "text.color": TEXTO, "axes.labelcolor": TEXTO_2,
        "xtick.color": TEXTO_2, "ytick.color": TEXTO_2, "axes.edgecolor": GRADE,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False,
        "hatch.linewidth": 1.4,
    })


# ───────────────────────────── QP1 ─────────────────────────────
def qp1_descritiva(dados: Dados, saida: Saida) -> Secao:
    """QP1 (somente P0): estatística descritiva geral e por tipo de página."""
    p0 = dados.resumo[dados.resumo["condicao"] == "P0"]
    grupos = [("Todas as páginas P0", p0)] + [(t, p0[p0["tipo"] == t]) for t in dados.tipos]
    desf = ["total_violacoes", "total_nos", "lighthouse_pontuacao"]

    linhas, pct = [], []
    for nome, g in grupos:
        for d in desf:
            linhas.append(dict(grupo=nome, desfecho=DESFECHOS[d][0], **descritivas(g[d])))
        n_com = int((g["criticas_serias"] > 0).sum())
        pct.append(dict(grupo=nome, n_paginas=len(g), n_com_critica_ou_seria=n_com,
                        percentual=100 * n_com / len(g)))
    tab, tab_pct = pd.DataFrame(linhas), pd.DataFrame(pct)
    arqs = [saida.tabela(tab, "qp1_descritivas"), saida.tabela(tab_pct, "qp1_pct_critica_ou_seria")]

    blocos = [
        "Esta seção considera apenas as 12 páginas da condição P0 (prompt sem menção à acessibilidade); "
        "os subgrupos por tipo de página têm 4 páginas cada. Quartis por interpolação linear.\n"
    ]
    for d in desf:
        sub = tab[tab["desfecho"] == DESFECHOS[d][0]]
        blocos.append(f"**{DESFECHOS[d][0]}**\n")
        blocos.append(tabela_md(
            ["Grupo", "n", "Mediana", "Q1", "Q3", "IQR", "Mín.", "Máx.", "Média"],
            [[r.grupo, r.n, num(r.mediana), num(r.q1), num(r.q3), num(r.iqr), num(r.minimo),
              num(r.maximo), br(r.media, 2)] for r in sub.itertuples()]))
        blocos.append("")
    blocos.append("**Páginas com pelo menos uma violação crítica ou séria**\n")
    blocos.append(tabela_md(
        ["Grupo", "n", "Páginas com ≥ 1 crítica ou séria", "Percentual"],
        [[r.grupo, r.n_paginas, r.n_com_critica_ou_seria, br(r.percentual, 1) + " %"]
         for r in tab_pct.itertuples()]))
    geral = tab_pct.iloc[0]
    blocos.append(
        f"\nNa condição P0, {int(geral.n_com_critica_ou_seria)} de {int(geral.n_paginas)} páginas "
        f"({br(geral.percentual, 1)} %) apresentaram ao menos uma violação crítica ou séria.")
    blocos.append("\nTabelas: " + ", ".join(f"`{a}`" for a in arqs))
    return Secao("QP1 — Estatística descritiva da condição P0", "\n".join(blocos), arqs)


# ───────────────────────────── QP2 ─────────────────────────────
def _frequencias(viol: pd.DataFrame, coluna: str, n_paginas: dict, n_viol: dict) -> pd.DataFrame:
    """Frequência por valor de `coluna` (lista separada por ';') e condição."""
    v = viol.copy()
    v[coluna] = v[coluna].fillna("").astype(str).str.split(";")
    v = v.explode(coluna)
    v[coluna] = v[coluna].str.strip().replace("", SEM_CRITERIO)
    v = v.drop_duplicates(["id", "regra", coluna])  # uma violação conta 1× por categoria
    g = (v.groupby(["condicao", coluna])
          .agg(n_violacoes=("regra", "size"), n_paginas=("id", "nunique"), n_nos=("nos", "sum"))
          .reset_index())
    g["pct_violacoes"] = g.apply(lambda r: 100 * r.n_violacoes / n_viol[r.condicao]
                                 if n_viol[r.condicao] else np.nan, axis=1)
    g["pct_paginas"] = g.apply(lambda r: 100 * r.n_paginas / n_paginas[r.condicao], axis=1)
    return g


def _grafico_criterios(freq: pd.DataFrame, caminho: Path, topo: int = 10):
    _estilo()
    ordem = (freq.groupby("criterio_wcag")["n_violacoes"].sum()
             .sort_values(ascending=False).head(topo).index.tolist())
    ordem_plot = ordem[::-1]  # barh desenha de baixo para cima
    val = {c: {cond: 0 for cond in ("P0", "P1")} for c in ordem}
    for r in freq[freq["criterio_wcag"].isin(ordem)].itertuples():
        val[r.criterio_wcag][r.condicao] = r.n_violacoes
    rotulos = [f"{c} {NOMES_WCAG[c]}" if c in NOMES_WCAG else c for c in ordem_plot]

    altura = 0.30
    fig, ax = plt.subplots(figsize=(8.4, 1.5 + 0.85 * len(ordem)))
    y = np.arange(len(ordem_plot))
    deslocamento = altura / 2 + 0.02  # 2 px de ar entre as barras
    x_max = max(max(v.values()) for v in val.values())
    for cond, cor, hach, sinal in (("P0", COR_P0, None, +1), ("P1", COR_P1, "////", -1)):
        valores = [val[c][cond] for c in ordem_plot]
        ax.barh(y + sinal * deslocamento, valores, height=altura, color=cor, hatch=hach,
                edgecolor=SUPERFICIE, linewidth=0)
        for yi, v in zip(y + sinal * deslocamento, valores):
            ax.text(v + x_max * 0.015, yi, str(v), va="center", ha="left", color=TEXTO, fontsize=10)
    ax.set_yticks(y, rotulos)
    ax.set_xlim(0, x_max * 1.12)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xlabel("Violações (regra × página)")
    ax.grid(axis="x", color=GRADE, linewidth=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.spines["left"].set_color(GRADE)
    ax.spines["bottom"].set_visible(False)
    fig.legend(handles=[Patch(facecolor=COR_P0, label="P0"),
                        Patch(facecolor=COR_P1, hatch="////", edgecolor=SUPERFICIE, label="P1")],
               loc="upper right", ncol=2, frameon=False, bbox_to_anchor=(0.98, 0.99))
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(caminho, dpi=200)
    plt.close(fig)
    return ordem


def qp2_frequencias(dados: Dados, saida: Saida) -> Secao:
    """QP2: frequência das violações por critério WCAG e por princípio, P0 × P1."""
    viol = dados.violacoes
    n_pag = dados.resumo.groupby("condicao").size().to_dict()
    n_viol = {c: int((viol["condicao"] == c).sum()) for c in ("P0", "P1")}

    crit = _frequencias(viol, "criterio_wcag", n_pag, n_viol)
    crit.insert(2, "nome", crit["criterio_wcag"].map(NOMES_WCAG).fillna(""))
    crit = crit.sort_values(["condicao", "n_violacoes", "criterio_wcag"], ascending=[True, False, True])

    prin = _frequencias(viol, "principio", n_pag, n_viol).rename(columns={"principio": "principio"})
    grade = pd.MultiIndex.from_product([["P0", "P1"], PRINCIPIOS], names=["condicao", "principio"])
    prin = (prin.set_index(["condicao", "principio"]).reindex(grade).reset_index())
    for col in ("n_violacoes", "n_paginas", "n_nos"):
        prin[col] = prin[col].fillna(0).astype(int)
    prin["pct_violacoes"] = prin.apply(lambda r: 100 * r.n_violacoes / n_viol[r.condicao]
                                       if n_viol[r.condicao] else np.nan, axis=1)
    prin["pct_paginas"] = 100 * prin["n_paginas"] / prin["condicao"].map(n_pag)

    arqs = [saida.tabela(crit, "qp2_criterios"), saida.tabela(prin, "qp2_principios")]
    png = "qp2_criterios_mais_violados.png"
    ordem = _grafico_criterios(crit, saida.graficos / png)
    arqs.append(f"graficos/{png}")

    def linhas_md(df, chave):
        piv = {}
        for r in df.itertuples():
            piv.setdefault(getattr(r, chave), {})[r.condicao] = r
        ordem_chaves = sorted(piv, key=lambda k: -(sum(x.n_violacoes for x in piv[k].values())))
        if chave == "principio":
            ordem_chaves = PRINCIPIOS
        out = []
        for k in ordem_chaves:
            linha = [k + (f" — {NOMES_WCAG[k]}" if k in NOMES_WCAG else "")]
            for cond in ("P0", "P1"):
                r = piv[k].get(cond)
                if r is None or r.n_violacoes == 0:
                    linha += ["0", "0", "0", "—"]
                else:
                    linha += [r.n_violacoes, r.n_paginas, r.n_nos, br(r.pct_violacoes, 1) + " %"]
            out.append(linha)
        return out

    cab = ["", "P0 viol.", "P0 pág.", "P0 nós", "P0 % viol.", "P1 viol.", "P1 pág.", "P1 nós", "P1 % viol."]
    corpo = [
        "Unidade de contagem: **violação** = uma regra do axe-core violada em uma página (uma linha de "
        "`violacoes.csv`). Para cada critério/princípio são informados o número de violações, o número "
        f"de páginas distintas afetadas (de {n_pag['P0']} por condição), o número de nós e o percentual sobre o total de "
        f"violações da condição (P0: {n_viol['P0']}; P1: {n_viol['P1']}). Uma regra associada a mais de um "
        "critério é contada em cada um deles, e uma regra associada a mais de um critério do mesmo princípio "
        "é contada uma vez nesse princípio; portanto os percentuais por critério podem somar mais de 100 %.\n",
        "**Por critério de sucesso WCAG**\n",
        tabela_md(["Critério"] + cab[1:], linhas_md(crit, "criterio_wcag")),
        "\n**Por princípio**\n",
        tabela_md(["Princípio"] + cab[1:], linhas_md(prin, "principio")),
        f"\n![Gráfico de barras horizontais com o número de violações por critério WCAG, em P0 e em P1, "
        f"para os {len(ordem)} critérios mais violados. Os valores exatos estão em tabelas/qp2_criterios.csv.]"
        f"({'graficos/' + png})",
        f"\n*Figura 1.* Critérios WCAG mais violados (até 10), por condição. P0 em azul; P1 em laranja com "
        "hachura. Valores exatos ao lado das barras.",
        "\nTabelas: " + ", ".join(f"`{a}`" for a in arqs),
    ]
    return Secao("QP2 — Frequência de violações por critério WCAG e por princípio", "\n".join(corpo), arqs,
                 meta=dict(n_viol=n_viol))


# ───────────────────────────── QP3 ─────────────────────────────
def montar_pares(dados: Dados) -> pd.DataFrame:
    """Um par por (tipo, persona): valores em P0 e P1 e diferença P1 − P0 de cada desfecho."""
    r = dados.resumo
    cols = list(DESFECHOS)
    larg = r.pivot(index=["tipo", "persona"], columns="condicao", values=cols)
    if larg.isna().any().any() or len(larg) != len(dados.tipos) * len(dados.personas):
        sys.exit("Pares P0/P1 incompletos em resumo.csv.")
    pares = pd.DataFrame(index=larg.index)
    for c in cols:
        pares[f"{c}_P0"], pares[f"{c}_P1"] = larg[(c, "P0")], larg[(c, "P1")]
        pares[f"{c}_dif"] = pares[f"{c}_P1"] - pares[f"{c}_P0"]
    pares = pares.reset_index()
    pares["_t"] = pares["tipo"].map({t: i for i, t in enumerate(dados.tipos)})
    pares["_p"] = pares["persona"].map({p: i for i, p in enumerate(dados.personas)})
    return pares.sort_values(["_t", "_p"]).drop(columns=["_t", "_p"]).reset_index(drop=True)


def _grafico_pares(pares: pd.DataFrame, dados: Dados, desfecho: str, caminho: Path):
    _estilo()
    rotulo = DESFECHOS[desfecho][0]
    marcadores = dict(zip(dados.personas, ["o", "s", "^", "D"]))
    desloc = dict(zip(dados.personas, np.linspace(-DESLOC_PARES, DESLOC_PARES, len(dados.personas))))
    topo = max(pares[f"{desfecho}_P0"].max(), pares[f"{desfecho}_P1"].max())
    fig, eixos = plt.subplots(1, len(dados.tipos), figsize=(9.6, 4.3), sharey=True)
    for ax, tipo in zip(np.atleast_1d(eixos), dados.tipos):
        for r in pares[pares["tipo"] == tipo].itertuples():
            v0, v1 = getattr(r, f"{desfecho}_P0"), getattr(r, f"{desfecho}_P1")
            d = desloc[r.persona]
            ax.plot([d, 1 + d], [v0, v1], color=COR_P0, linewidth=2, solid_capstyle="round",
                    marker=marcadores[r.persona], markersize=8.5, markerfacecolor=COR_P0,
                    markeredgecolor=SUPERFICIE, markeredgewidth=2)
        ax.set_title(tipo.capitalize(), color=TEXTO, fontsize=11)
        ax.set_xticks([0, 1], ["P0", "P1"])
        ax.set_xlim(-0.5, 1.5)
        ax.set_ylim(-0.4, topo + 0.4)
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(axis="y", color=GRADE, linewidth=1)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_color(GRADE)
    np.atleast_1d(eixos)[0].set_ylabel(rotulo)
    fig.legend(handles=[Line2D([], [], color=COR_P0, marker=marcadores[p], markersize=8, linewidth=0,
                               markeredgecolor=SUPERFICIE, label=p) for p in dados.personas],
               loc="lower center", ncol=len(dados.personas), frameon=False, title="Persona")
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    fig.savefig(caminho, dpi=200)
    plt.close(fig)


def qp3_pareada(dados: Dados, saida: Saida) -> Secao:
    """QP3: comparação pareada P0 × P1 (12 pares tipo × persona)."""
    pares = montar_pares(dados)
    principal, secundarios = "total_violacoes", ["criticas_serias", "lighthouse_pontuacao"]
    resultados = []
    for papel, desf in [("principal", principal)] + [("secundário", s) for s in secundarios]:
        nome, melhor = DESFECHOS[desf]
        p0, p1 = pares[f"{desf}_P0"].to_numpy(), pares[f"{desf}_P1"].to_numpy()
        dif = p1 - p0
        melhoraram = int((dif < 0).sum() if melhor == "menor" else (dif > 0).sum())
        pioraram = int((dif > 0).sum() if melhor == "menor" else (dif < 0).sum())
        w = wilcoxon_exato(p0, p1)
        abs_nz = np.abs(dif[dif != 0])
        resultados.append(dict(
            desfecho=nome, chave=desf, papel=papel, melhor_quando=melhor, n_pares=len(dif),
            melhoraram=melhoraram, pioraram=pioraram, empataram=int((dif == 0).sum()),
            n_efetivo=w["n_efetivo"], n_empates_em_modulo=int(abs_nz.size - np.unique(abs_nz).size),
            W=w["W"], W_mais=w["W_mais"], W_menos=w["W_menos"], p_valor=w["p"], p_conferencia_scipy=w["p_scipy"],
            r_rank_biserial=w["r_rb"], mediana_P0=float(np.median(p0)), mediana_P1=float(np.median(p1)),
            mediana_diferenca=float(np.median(dif))))
    res = pd.DataFrame(resultados)
    # Holm só nos secundários; o principal é testado isoladamente em α = 0,05.
    res["p_holm"] = np.nan
    sec = res["papel"] == "secundário"
    res.loc[sec, "p_holm"] = holm(res.loc[sec, "p_valor"].tolist())
    res["p_decisao"] = res["p_holm"].fillna(res["p_valor"])
    res["p_abaixo_de_alfa"] = res["p_decisao"] < ALFA
    divergentes = res[(res["p_conferencia_scipy"].notna()) & (~np.isclose(res["p_valor"], res["p_conferencia_scipy"]))]

    tabela_pares = pares.copy()
    tabela_pares.insert(2, "id_P0", [f"{t}_{p}_P0" for t, p in zip(pares.tipo, pares.persona)])
    tabela_pares.insert(3, "id_P1", [f"{t}_{p}_P1" for t, p in zip(pares.tipo, pares.persona)])
    arqs = [saida.tabela(tabela_pares, "qp3_pares"),
            saida.tabela(res.drop(columns=["chave", "melhor_quando"]), "qp3_testes")]
    png = "qp3_pares_total_violacoes.png"
    _grafico_pares(pares, dados, principal, saida.graficos / png)
    arqs.append(f"graficos/{png}")

    def frase(r):
        pad = f"p {'<' if r.p_decisao < ALFA else '≥'} α"
        pl = lambda n, s, p: f"{n} {s if n == 1 else p}"
        return (f"{pl(r.melhoraram, 'par melhorou', 'pares melhoraram')}, "
                f"{pl(r.pioraram, 'piorou', 'pioraram')} e {pl(r.empataram, 'empatou', 'empataram')}; "
                f"W = {num(r.W)} (W⁺ = {num(r.W_mais)}, W⁻ = {num(r.W_menos)}), p = {fmt_p(r.p_valor)}"
                + (f", p ajustado por Holm = {fmt_p(r.p_holm)}" if not np.isnan(r.p_holm) else "")
                + f", r rank-bisserial = {br(r.r_rank_biserial, 2)} ({pad}, com α = {br(ALFA, 2)}).")

    pr = res.iloc[0]
    corpo = [
        "Os 12 pares foram formados pela combinação de tipo de página (login, cadastro, institucional) e persona "
        "(padaria, condomínio, pilates, ONG): cada par reúne a página P0 e a página P1 geradas a partir dos "
        "prompts de mesmo tipo e persona. A diferença é calculada como P1 − P0. Um par é classificado como "
        "*melhorou* quando P1 tem menos violações (ou menos violações críticas + sérias) do que P0, ou maior "
        "pontuação no Lighthouse; *piorou* no sentido inverso; *empatou* quando os valores são iguais. "
        "O teste é o de postos sinalizados de Wilcoxon, bilateral, com p-valor exato (enumeração dos sinais, "
        "postos médios nos empates, diferenças nulas descartadas). O tamanho de efeito é a correlação "
        "rank-bisserial, r = (W⁺ − W⁻)/(W⁺ + W⁻), em que W⁺ e W⁻ são as somas dos postos das diferenças "
        "positivas (P1 > P0) e negativas (P1 < P0); r positivo indica valores maiores em P1. "
        "A correção de Holm foi aplicada somente aos dois desfechos secundários.\n",
        "**Desfecho principal — total de violações**\n",
        f"Mediana em P0: {num(pr.mediana_P0)}; mediana em P1: {num(pr.mediana_P1)}; mediana das diferenças "
        f"(P1 − P0): {num(pr.mediana_diferenca)}. {frase(pr)}\n",
        f"![Gráfico de pares com o total de violações em P0 e em P1 para cada um dos 12 pares, em três painéis "
        f"(login, cadastro, institucional); cada linha liga P0 a P1 e cada marcador indica uma persona. "
        f"Os valores estão em tabelas/qp3_pares.csv.]({'graficos/' + png})",
        "\n*Figura 2.* Total de violações por par, P0 → P1. Cada linha é um par; o marcador identifica a "
        f"persona. As linhas foram deslocadas horizontalmente (até ±{br(DESLOC_PARES, 2)} na escala do eixo, em que P0 = 0 e "
        "P1 = 1) para não se sobreporem; o eixo vertical não foi alterado.\n",
        "**Desfechos secundários**\n",
    ]
    for r in res.iloc[1:].itertuples():
        corpo.append(f"- *{r.desfecho}* — mediana em P0: {num(r.mediana_P0)}; em P1: {num(r.mediana_P1)}; "
                     f"mediana das diferenças: {num(r.mediana_diferenca)}. {frase(r)}")
    corpo += ["", "**Síntese dos testes**\n", tabela_md(
        ["Desfecho", "Papel", "Melhoraram", "Pioraram", "Empataram", "W", "p", "p (Holm)", "r rank-bisserial"],
        [[r.desfecho, r.papel, r.melhoraram, r.pioraram, r.empataram, num(r.W), fmt_p(r.p_valor),
          fmt_p(r.p_holm) if not np.isnan(r.p_holm) else "—", br(r.r_rank_biserial, 2)] for r in res.itertuples()])]
    if len(divergentes):
        corpo.append("\n> **Atenção:** o p-valor exato difere da conferência do `scipy` em: "
                     + ", ".join(divergentes["desfecho"]) + ".")
    else:
        corpo.append("\nO p-valor exato de cada desfecho coincide com o obtido por `scipy.stats.wilcoxon` "
                     "(PermutationMethod), usado como conferência.")
    corpo.append("\nTabelas: " + ", ".join(f"`{a}`" for a in arqs))
    meta = dict(n_pares=len(pares), n_efetivo=res.set_index("desfecho")["n_efetivo"].to_dict(),
                empates=res.set_index("desfecho")["n_empates_em_modulo"].to_dict(),
                lh_100=int((dados.resumo["lighthouse_pontuacao"] == 100).sum()))
    return Secao("QP3 — Comparação pareada P0 × P1", "\n".join(corpo), arqs, meta)


# ───────────────────────────── limitações e relatório ─────────────────────────────
def secao_limitacoes(dados: Dados, secoes: dict[str, Secao]) -> str:
    m = secoes["qp3"].meta
    n_pares = m["n_pares"]
    p_min = 2 / 2 ** n_pares
    efetivos = "; ".join(f"{k}: {v}" for k, v in m["n_efetivo"].items())
    ext = dados.resumo[dados.resumo.get("dependencias_externas", pd.Series(0, index=dados.resumo.index)) > 0]
    n_ext = len(ext)
    onde_ext = ", ".join(f"{(ext['condicao'] == c).sum()} em {c}" for c in ("P0", "P1"))
    itens = [
        f"**Tamanho amostral.** A inferência se apoia em n = {n_pares} pares. Mesmo sem empates, o menor p-valor "
        f"bilateral que o teste exato pode produzir com {n_pares} pares é 2/2^{n_pares} ≈ {br(p_min, 4)}, e os "
        "p-valores assumem poucos valores distintos. Com amostras tão pequenas, o poder para detectar efeitos "
        "moderados é baixo, e a ausência de p-valor abaixo de α não equivale à ausência de diferença.",
        f"**Pares efetivos.** Diferenças nulas são descartadas no Wilcoxon, de modo que o número de pares que "
        f"contribuem ao teste é menor que {n_pares} (pares efetivos por desfecho — {efetivos}). O tamanho de efeito "
        "r rank-bisserial é calculado apenas sobre esses pares.",
        "**Empates.** Os desfechos são contagens pequenas e discretas, com muitos empates entre os módulos das "
        "diferenças (por desfecho: " + "; ".join(f"{k}: {v}" for k, v in m["empates"].items()) + "). O p-valor "
        "exato foi obtido condicionalmente aos empates observados (postos médios), o que preserva a exatidão, "
        "mas reduz a resolução da distribuição de referência.",
        "**Sem repetições.** Há uma única página gerada por prompt. A variação aleatória entre gerações do "
        "mesmo prompt não foi estimada e se confunde com o efeito da condição (P0 × P1) em cada par; não é "
        "possível separar variabilidade de geração de efeito do texto do prompt.",
        "**Pareamento.** O pareamento por tipo e persona controla essas duas fontes de variação, mas não houve "
        "randomização, fatores não medidos não são controlados, e as 12 unidades não constituem amostra "
        "aleatória de uma população definida de páginas; a generalização é limitada a estes prompts.",
        "**Efeito teto e discretização.** A pontuação do Lighthouse limita-se a 100 "
        f"({m['lh_100']} das {len(dados.resumo)} páginas atingiram 100), o que comprime diferenças nos valores altos.",
        "**Multiplicidade.** Conforme o plano, o desfecho principal é testado sem correção, ao nível α = 0,05; "
        "a correção de Holm abrange apenas os dois desfechos secundários. Não há ajuste entre as famílias, e as "
        "análises das QP1 e QP2 são descritivas, sem inferência.",
        "**Incerteza das estimativas.** Não se calcularam intervalos de confiança para medianas, percentuais "
        "nem para o r rank-bisserial; com n = 12 (e n = 4 por tipo na QP1) os quartis e os percentuais são "
        "instáveis, e um único par altera visivelmente as estimativas.",
        "**Medida.** Os desfechos vêm de ferramentas automáticas (axe-core e Lighthouse), que cobrem apenas "
        "parte dos critérios WCAG; a contagem de violações é por regra e não por nó, de modo que uma regra "
        "violada em muitos elementos conta uma vez em *total de violações*. "
        + (f"{n_ext} página(s) carregaram recursos externos da internet durante a avaliação ({onde_ext}; coluna "
           "`dependencias_externas` de `resumo.csv`), o que pode afetar o desfecho dessas páginas e coincide "
           "com a condição em que se concentram. " if n_ext else "")
        + "Esta análise não inclui avaliação manual.",
    ]
    return "\n\n".join(f"{i}. {t}" for i, t in enumerate(itens, 1))


def secao_metodos(dados: Dados) -> str:
    v = dados.versoes
    ferr = (f"axe-core {v.get('axe-core', '?')}, Lighthouse {v.get('lighthouse', '?')}, "
            f"Chrome {v.get('chrome', '?')}, Playwright {v.get('playwright', '?')}"
            if v else "versões não registradas (resultados/versoes.json ausente)")
    return "\n".join([
        f"Foram analisadas {len(dados.resumo)} páginas HTML (12 na condição P0 e 12 na condição P1; "
        f"{len(dados.tipos)} tipos × {len(dados.personas)} personas × 2 condições), cada uma gerada uma única vez "
        "a partir do respectivo prompt. P0 é o prompt sem menção à acessibilidade; P1 acrescenta o pedido de "
        "que a página seja acessível a pessoas com deficiência.",
        "",
        f"Cada página foi avaliada com o axe-core (tags `wcag2a`, `wcag2aa`, `wcag21aa`, `wcag22aa`) e com a "
        f"categoria de acessibilidade do Lighthouse (0–100). Ferramentas: {ferr}. "
        "Uma *violação* é uma regra do axe-core com falha confirmada em uma página; o número de *nós afetados* é a "
        "soma dos elementos que falharam nessas regras. A *gravidade* é o campo `impact` do axe-core "
        "(*critical*, *serious*, *moderate*, *minor*); \"críticas + sérias\" soma as violações *critical* e *serious*.",
        "",
        f"O nível de significância adotado foi α = {br(ALFA, 2)}. Os valores no texto usam vírgula decimal; "
        "nos arquivos CSV, ponto decimal. "
        f"Software de análise: Python {platform.python_version()}, pandas {pd.__version__}, "
        f"SciPy {scipy.__version__}, matplotlib {matplotlib.__version__}.",
    ])


# Registro das perguntas de pesquisa — acrescente novas seções aqui.
SECOES = [("qp1", qp1_descritiva), ("qp2", qp2_frequencias), ("qp3", qp3_pareada)]


def construir_relatorio(dados: Dados, secoes: dict[str, Secao]) -> str:
    partes = ["# Relatório de análise — acessibilidade de páginas geradas pelo Claude\n",
              "## 1. Dados e métodos\n", secao_metodos(dados), "\n## 2. Resultados\n"]
    for chave, s in secoes.items():
        partes += [f"### {s.titulo}\n", s.corpo, ""]
    partes += ["## 3. Limitações estatísticas\n", secao_limitacoes(dados, secoes), ""]
    return "\n".join(partes)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--resultados", type=Path, default=RAIZ / "resultados")
    ap.add_argument("--saida", type=Path, default=RAIZ / "analise")
    args = ap.parse_args(argv)

    dados = carregar_dados(args.resultados)
    saida = Saida(args.saida)
    secoes = {chave: func(dados, saida) for chave, func in SECOES}
    (args.saida / "relatorio.md").write_text(construir_relatorio(dados, secoes), encoding="utf-8")
    print(f"Relatório: {args.saida / 'relatorio.md'}")
    print(f"Tabelas:   {len(list(saida.tabelas.glob('*.csv')))} CSV em {saida.tabelas}")
    print(f"Gráficos:  {len(list(saida.graficos.glob('*.png')))} PNG em {saida.graficos}")


if __name__ == "__main__":
    main()
