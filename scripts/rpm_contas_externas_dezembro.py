#!/usr/bin/env python3
"""
Monta dados/rpm-contas-externas-dezembro.json, a análise "18/12/26 - Relatório
de Política Monetária e contas externas" (pedido dele em 18/12/2026): as
projeções do Banco Central para o PIB, a incerteza dos participantes do
Questionário Pré-Copom (QPC) para o PIB e o IPCA, as expectativas de inflação
e a trajetória da Selic do Focus que o RPM usa, e as contas externas de
novembro, divulgadas hoje. Fica fora do PUBLICAR do lps-ftm até ele liberar.

Uso:
    python3 scripts/rpm_contas_externas_dezembro.py

Só biblioteca padrão. Rodado à mão: é o retrato de uma data.

OS PDFs DO RPM viram texto em insumos/rpm-contas-externas-dezembro/ (o
extrair_pdf.py de lá, com pypdf fora do projeto). O anexo estatístico em
planilha de dezembro ainda não saiu (17/12), então as tabelas são lidas do
texto dos boxes, pelo rótulo de cada linha.

AS FONTES E AS CONFERÊNCIAS

  - PIB (boxe "Projeções para o PIB"): Tabela 1 (2026) e Tabela 2 (2027). As
    colunas que aparecem nas duas (2025 e 2026 atual) têm de bater, e a
    revisão de 2027 lida na tabela tem de ser a que o texto do boxe escreve.
  - QPC (boxe "Distribuições preditivas agregadas"): Tabelas 1 (IPCA no
    horizonte relevante) e 2 (PIB de 2027). As faixas de probabilidade de
    cada reunião somam 100 (±1, arredondamento), e a última reunião tem de dar
    os 43% (IPCA ≥ 4,5) e 33% (PIB < 0) que o texto do boxe escreve.
  - Focus, IPCA por ano (Olinda, ExpectativasMercadoAnuais, base de cálculo
    0): as medianas nas datas de corte dos dois RPMs (11/09 e 04/12/2026) têm
    de ser as que o RPM escreve (4,90 → 5,18 em 2026; 4,30 → 5,32 em 2027).
  - Focus, Selic por reunião (Olinda, ExpectativasMercadoSelic): a última
    reunião de cada ano tem de bater com a Selic de fim de ano do Focus
    anual, e esta com o que o RPM escreve (12,00 → 13,00 em 2027; 10,50 →
    11,00 em 2028; 10,00 → 10,50 em 2029).
  - Contas externas (SGS do BCB, US$ milhões): transações correntes (22701),
    bens (22707), serviços (22719), renda primária (22800), renda secundária
    (22838); IDP (22885) e carteira no país (22924); PIB em 12 meses em US$
    (4192). Os quatro componentes somam as transações correntes, mês a mês;
    a razão em 12 meses refeita com o PIB bate com a publicada (23079 e
    23080); o realizado de janeiro a outubro de 2026 bate com a coluna do boxe
    de contas externas do RPM.
"""
import datetime
import json
import os
import re
import sys
import urllib.parse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import cenario_fomc as cf                                     # noqa: E402
import cenario_novembro as cn                                 # noqa: E402

NOME = "rpm-contas-externas-dezembro"
SAIDA = os.path.join(RAIZ, "dados", NOME + ".json")
ASSUNTO = "18/12/26 - Relatório de Política Monetária e contas externas"
GRUPO = "Análise de Cenário"
HOJE = datetime.date.today().isoformat()
INSUMOS = os.path.join(RAIZ, "insumos", NOME)

BRANCO, AZUL, VERMELHO, VERDE = "#FFFFFF", "#4F81BD", "#C0504D", "#9BBB59"
AZUL_ESC, AZUL_CL, VINHO, AMARELO, CINZA = "#1F497D", "#8EB4E3", "#632523", "#FFFF00", "#8a8a86"

serie, br, baixar, soma12 = cf.serie, cf.br, cf.baixar, cf.soma12

FONTE_RPM = "Banco Central do Brasil (Relatório de Política Monetária, dez/2026)"
OLINDA = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/"
# Datas de corte do Focus nos dois relatórios (o RPM de dezembro compara as duas). Trocar no próximo RPM.
CORTE_SET, CORTE_DEZ = "2026-09-11", "2026-12-04"


def num(t):
    return float(t.replace(",", "."))


def ler(arq):
    with open(os.path.join(INSUMOS, arq), encoding="utf-8") as f:
        return f.read()


def bloco(txt, inicio, fim="Fontes:"):
    i = txt.index(inicio)
    return txt[i:txt.index(fim, i)]


def linha(bl, rotulo, n):
    """Os n números da linha que começa (sem contar espaços) exatamente pelo rótulo."""
    pad = r"^\s*" + re.escape(rotulo) + r"((?:\s+-?\d+(?:,\d+)?)+)\s*$"
    achou = [m.group(1).split() for m in re.finditer(pad, bl, re.M)]
    if len(achou) != 1 or len(achou[0]) != n:
        raise RuntimeError("linha %r: esperava uma com %d números, achei %r" % (rotulo, n, achou))
    return [num(x) for x in achou[0]]


def no_texto(txt, frase):
    if not re.search(frase, re.sub(r"\s+", " ", txt)):
        raise RuntimeError("o texto do RPM não tem %r" % frase)


# ================================================================ PIB

PIB_LINHAS = [("PIB a preços de mercado", "PIB"), ("Consumo das famílias", None), ("Consumo do governo", None),
              ("Formação bruta de capital fixo", "Investimento (FBCF)"), ("Exportação", "Exportações"),
              ("Importação", "Importações"), ("Agropecuária", None), ("Indústria", None), ("Serviços", None)]


def grafico_pib():
    txt = ler("boxe-pib.txt")
    t1 = bloco(txt, "Tabela 1 – Produto Interno Bruto")
    t2 = bloco(txt, "Tabela 2 – Produto Interno Bruto")
    linhas = []
    for rot, curto in PIB_LINHAS:
        a24, a25, s26, d26 = linha(t1, rot, 4)            # 2024, 2025, 2026 anterior, 2026 atual
        b25, b26, s27, d27 = linha(t2, rot, 4)            # 2025, 2026 atual, 2027 anterior, 2027 atual
        if (a25, d26) != (b25, b26):
            raise RuntimeError("PIB %s: Tabela 1 dá %s/%s, Tabela 2 %s/%s" % (rot, a25, d26, b25, b26))
        destaque = rot in ("PIB a preços de mercado", "Consumo das famílias")
        cel = [{"t": curto or rot, "forte": destaque}] + [br(v) for v in (a25, s26, d26, s27)]
        cel.append({"t": br(d27), "forte": True} if destaque else br(d27))
        linhas.append(cel)
        if rot == "PIB a preços de mercado":
            pib27 = (s27, d27)
        if rot == "Consumo das famílias":
            cons27 = (s27, d27)
    no_texto(txt, r"revisada de %s%% para %s%%" % (br(pib27[0]), br(pib27[1])))
    no_texto(txt, r"revisadas de %s%%, [\d,]+%%(?: e [\d,]+%%)? para %s%%" % (br(cons27[0]), br(cons27[1])))
    print("  PIB 2027: %s -> %s; consumo das famílias %s -> %s" % (pib27 + cons27))
    return dict(id="rpm-pib-projecoes", tipo="tabela", titulo="Projeções do Banco Central para o PIB",
                subtitulo="Variação no ano, em %; RPM de setembro e de dezembro de 2026",
                fonte=FONTE_RPM,
                colunas=[{"rot": "Componente"}, {"rot": "2025", "num": True},
                         {"rot": "2026, set.", "num": True}, {"rot": "2026, dez.", "num": True},
                         {"rot": "2027, set.", "num": True}, {"rot": "2027, dez.", "num": True}],
                linhas=linhas)


# ================================================================ QPC

def qpc(tabela, faixas, reunioes):
    txt = ler("boxe-qpc.txt")
    bl = bloco(txt, tabela, "UnidadeVariável")
    cab = re.search(r"^\s*(\d{3}(?:\s+\d{3})+)\s*$", bl, re.M).group(1).split()
    if cab != reunioes:
        raise RuntimeError("%s: reuniões %s, esperava %s" % (tabela, cab, reunioes))
    vals = [linha(bl, f + " %", len(reunioes)) for f, _ in faixas]
    for k, r in enumerate(reunioes):
        s = sum(v[k] for v in vals)
        if abs(s - 100) > 1:
            raise RuntimeError("%s, Copom %s: faixas somam %s" % (tabela, r, s))
    return txt, vals


def grafico_qpc_ipca():
    faixas = [("IPCA < 3", "Abaixo de 3%"), ("3 ≤ IPCA < 4,5", "De 3% a 4,5%"), ("IPCA ≥ 4,5", "4,5% ou mais")]
    reun = ["281", "282", "283"]
    txt, vals = qpc("Tabela 1 – Estatísticas das projeções e da distribuição preditiva para o IPCA", faixas, reun)
    no_texto(txt, r"é de %d%%, ante %d%% no Copom passado" % (vals[2][2], vals[2][1]))
    print("  QPC IPCA ≥ 4,5: %s" % vals[2])
    cores = [CINZA, AZUL, BRANCO]
    return dict(id="qpc-ipca-faixas", titulo="Probabilidade do IPCA no horizonte relevante, por faixa",
                subtitulo="Média das probabilidades dos participantes do QPC, em %; IPCA em 4 trimestres até o "
                          "2º tri. de 2028",
                fonte=FONTE_RPM, unidade="pct0", categorias=[r for _, r in faixas], agrupadas=True, valores=True,
                series=[dict(nome="Copom %s%s" % (r, " (dez.)" if r == "283" else ""), cor=cores[k], tipo="barra",
                             dados=[[str(i), v[k]] for i, v in enumerate(vals)]) for k, r in enumerate(reun)])


def grafico_qpc_pib():
    faixas = [("PIB < 0", "Abaixo de 0%"), ("0 ≤ PIB < 1", "De 0% a 1%"), ("1 ≤ PIB < 2", "De 1% a 2%"),
              ("PIB ≥ 2", "2% ou mais")]
    reun = ["282", "283"]
    txt, vals = qpc("Tabela 2 – Estatísticas das projeções e da distribuição preditiva para o PIB", faixas, reun)
    no_texto(txt, r"é de %d%%, piorando em relação ao Copom passado, quando era %d%%" % (vals[0][1], vals[0][0]))
    print("  QPC PIB < 0: %s" % vals[0])
    cores = [AZUL, BRANCO]
    return dict(id="qpc-pib-faixas", titulo="Probabilidade do crescimento do PIB de 2027, por faixa",
                subtitulo="Média das probabilidades dos participantes do QPC, em %",
                fonte=FONTE_RPM, unidade="pct0", categorias=[r for _, r in faixas], agrupadas=True, valores=True,
                series=[dict(nome="Copom %s%s" % (r, " (dez.)" if r == "283" else ""), cor=cores[k], tipo="barra",
                             dados=[[str(i), v[k]] for i, v in enumerate(vals)]) for k, r in enumerate(reun)])


# ================================================================ Focus

def olinda(recurso, filtro, campos):
    url = OLINDA + recurso + "?$filter=%s&$format=json&$select=%s" % (urllib.parse.quote(filtro), campos)
    return json.loads(baixar(url))["value"]


def focus_anual(indicador, ini):
    out = {}
    for l in olinda("ExpectativasMercadoAnuais",
                    "Indicador eq '%s' and Data ge '%s' and baseCalculo eq 0" % (indicador, ini),
                    "Data,DataReferencia,Mediana"):
        out.setdefault(l["DataReferencia"], {})[l["Data"]] = l["Mediana"]
    return out


def grafico_focus_ipca():
    f = focus_anual("IPCA", "2025-01-01")
    rpm = ler("rpm.txt")
    for ano, frase in (("2026", r"Para 2026, a expectativa de inflação mediana na pesquisa Focus aumentou de "
                                r"%s%% para %s%%"),
                       ("2027", r"de %s%% para %s%%")):
        a, b = f[ano][CORTE_SET], f[ano][CORTE_DEZ]
        no_texto(rpm, frase % (br(a, 2), br(b, 2)))
    for ano in ("2028", "2029", "2030"):
        if abs(f[ano][CORTE_DEZ] - 4.0) > 0.05:          # o RPM: "subiram para cerca de 4,00%"
            raise RuntimeError("Focus %s em %s: %s, o RPM fala em cerca de 4,00" % (ano, CORTE_DEZ, f[ano][CORTE_DEZ]))
    ult = max(f["2026"])
    print("  Focus IPCA em %s: %s" % (ult, ", ".join("%s %s" % (a, f[a][ult]) for a in ("2026", "2027", "2028", "2029", "2030"))))
    cores = {"2026": BRANCO, "2027": AZUL, "2028": VERMELHO, "2029": VERDE, "2030": AZUL_CL}
    datas = sorted(f["2026"])
    return dict(id="focus-ipca-anos", titulo="Expectativas de inflação do Focus, por ano",
                subtitulo="Mediana das projeções para o IPCA de cada ano, em %",
                fonte="Banco Central do Brasil (Focus)", unidade="%", diario=True, buracoMax=6,
                eixo={"zero": False},
                eventos=[dict(em=CORTE_SET, rot="RPM de setembro"), dict(em=CORTE_DEZ, rot="RPM de dezembro")],
                series=[serie(a, cores[a], f[a], 2, rotulo=True, largura=3 if a == "2026" else 2)
                        for a in ("2026", "2027", "2028", "2029", "2030")]
                       + [serie("Limite superior da meta", CINZA, {datas[0]: 4.5, datas[-1]: 4.5}, 2, traco=True,
                                legenda=False),
                          serie("Meta", CINZA, {datas[0]: 3.0, datas[-1]: 3.0}, 2, traco=True, legenda=False)])


def grafico_focus_selic():
    def por_reuniao(data):
        out = {}
        for l in olinda("ExpectativasMercadoSelic", "Data eq '%s' and baseCalculo eq 0" % data, "Reuniao,Mediana"):
            n, a = re.match(r"R(\d)/(\d{4})$", l["Reuniao"]).groups()
            out[(int(a), int(n))] = l["Mediana"]
        return out
    s, d = por_reuniao(CORTE_SET), por_reuniao(CORTE_DEZ)
    anual = focus_anual("Selic", CORTE_SET)
    for data, traj in ((CORTE_SET, s), (CORTE_DEZ, d)):
        for ano in (2027, ):
            if abs(traj[(ano, 8)] - anual[str(ano)][data]) > 1e-9:
                raise RuntimeError("Selic %d em %s: reunião R8 %s, anual %s" % (ano, data, traj[(ano, 8)],
                                                                               anual[str(ano)][data]))
    rpm = ler("rpm.txt")
    no_texto(rpm, "Selic alcança %s%% no final de 2027, %s%% em 2028 e %s%% em 2029 – ante os respectivos patamares "
                  "de %s%%, %s%% e %s%%" % tuple(br(anual[a][x], 2) for x in (CORTE_DEZ, CORTE_SET)
                                                 for a in ("2027", "2028", "2029")))
    ks = sorted(k for k in set(s) | set(d) if k >= (2026, 6))
    cats = ["R%d/%02d" % (n, a % 100) for a, n in ks]
    idx = {k: str(i) for i, k in enumerate(ks)}
    print("  Selic Focus R8/27: %s -> %s; reuniões %s a %s" % (s[(2027, 8)], d[(2027, 8)], cats[0], cats[-1]))

    def br_data(x):
        return "%s/%s" % (x[8:], x[5:7])
    return dict(id="focus-selic-trajetoria", titulo="Trajetória da Selic do Focus usada no RPM",
                subtitulo="Mediana das projeções para cada reunião do Copom (R1 a R8 de cada ano), em % ao ano",
                fonte="Banco Central do Brasil (Focus) e FtM", unidade="%", categorias=cats,
                categoriasLongas=["%dª reunião de %d" % (n, a) for a, n in ks], categoriasInclinadas=True,
                eixo={"zero": False, "min": 10.5},
                series=[dict(nome="RPM de setembro (Focus de %s)" % br_data(CORTE_SET), cor=AZUL,
                             dados=[[idx[k], s[k]] for k in ks if k in s], rotulo=True),
                        dict(nome="RPM de dezembro (Focus de %s)" % br_data(CORTE_DEZ), cor=BRANCO, largura=3,
                             dados=[[idx[k], d[k]] for k in ks if k in d], rotulo=True)])


# ================================================================ contas externas

def sgs_mensal(cod, ini="01/01/2009"):
    return {k[:7]: v for k, v in cn.sgs(cod, ini).items()}


CE = [(22707, "Bens", AZUL), (22719, "Serviços", VERMELHO), (22800, "Renda primária", VERDE),
      (22838, "Renda secundária", AZUL_CL)]


def graficos_contas_externas():
    tc = sgs_mensal(22701)
    comp = {c: sgs_mensal(c) for c, _, _ in CE}
    for m, v in tc.items():
        if m >= "2010-01" and abs(sum(comp[c][m] for c in comp) - v) > 2:
            raise RuntimeError("contas externas %s: componentes somam %.1f, TC %.1f" %
                               (m, sum(comp[c][m] for c in comp), v))
    idp, cart = sgs_mensal(22885), sgs_mensal(22924)
    pib12 = sgs_mensal(4192)
    tc_pib, idp_pib = sgs_mensal(23079), sgs_mensal(23080)
    tc12, idp12 = soma12(tc), soma12(idp)
    for nome, s12, pub in (("TC", tc12, tc_pib), ("IDP", idp12, idp_pib)):
        for m in pub:
            if m >= "2015-01" and m in s12 and m in pib12 and abs(100 * s12[m] / pib12[m] - pub[m]) > 0.06:
                raise RuntimeError("%s %s: %% do PIB refeito %.2f, publicado %.2f" % (nome, m, 100 * s12[m] / pib12[m],
                                                                                    pub[m]))
    ult = max(tc)
    if ult < "2026-11":
        raise RuntimeError("SGS ainda sem novembro de 2026 (último %s)" % ult)
    m_ant = cf.mes_mais(ult, -12)
    abaixo = max((m for m in tc_pib if m < ult and tc_pib[m] >= tc_pib[ult]), default=None)
    print("  TC %s: %.0f (um ano antes %.0f); 12m %.1f bi = %.2f%% do PIB (último mês com déficit menor ou "
          "igual: %s)" % (ult, tc[ult], tc[m_ant], tc12[ult] / 1000, tc_pib[ult], abaixo))
    print("  IDP %s: %.0f; 12m %.1f bi = %.2f%% do PIB" % (ult, idp[ult], idp12[ult] / 1000, idp_pib[ult]))

    # o boxe do RPM: projeções e o realizado até outubro
    txt = ler("boxe-contas-externas.txt")
    bl = bloco(txt, "Tabela 1 –  Projeções das contas externas", "Projeção 2027")
    rot = [("Transações correntes", "Transações correntes", 22701), ("Balança comercial", "Balança comercial", 22707),
           ("Exportações", "Exportações", None), ("Importações", "Importações", None),
           ("Serviços", "Serviços", 22719), ("Renda primária", "Renda primária", 22800),
           ("IDP", "Investimento direto no país", 22885), ("Inv. Carteira", "Investimento em carteira", 22924)]
    linhas = []
    for r, nome, cod in rot:
        v = linha(bl, r, 6)          # 2025, jan-out 2026, 2026 anterior, 2026 atual, 2027 anterior, 2027 atual
        if cod:
            s = sgs_mensal(cod) if cod not in comp and cod != 22701 else (tc if cod == 22701 else comp[cod])
            jo = sum(s["2026-%02d" % i] for i in range(1, 11)) / 1000
            jn = sum(s["2026-%02d" % i] for i in range(1, 12)) / 1000
            if abs(jo - v[1]) > 1.5:
                raise RuntimeError("%s jan-out 2026: boxe %s, SGS %.1f" % (r, v[1], jo))
            jn_t = br(jn, 0)
        else:
            jn_t = "-"
        principal = r in ("Transações correntes", "IDP")
        linhas.append([{"t": nome, "forte": principal}, br(v[0], 0), br(v[1], 0), jn_t,
                       br(v[2], 0), {"t": br(v[3], 0), "forte": principal}, br(v[4], 0),
                       {"t": br(v[5], 0), "forte": principal}])
    tc_lin = linha(bl, "Transações correntes", 6)
    no_texto(txt, r"reduzido de US\$%d bilhões para US\$%d bilhões" % (-tc_lin[4], -tc_lin[5]))
    tabela = dict(id="ce-projecoes-bc", tipo="tabela", titulo="Contas externas: realizado e projeções do Banco Central",
                  subtitulo="US$ bilhões; projeções do RPM de setembro e de dezembro de 2026",
                  fonte="Banco Central do Brasil (RPM, dez/2026, e Estatísticas do setor externo) e FtM",
                  colunas=[{"rot": ""}, {"rot": "2025", "num": True}, {"rot": "Jan. a out. 2026", "num": True},
                           {"rot": "Jan. a nov. 2026", "num": True}, {"rot": "2026, set.", "num": True},
                           {"rot": "2026, dez.", "num": True}, {"rot": "2027, set.", "num": True},
                           {"rot": "2027, dez.", "num": True}],
                  linhas=linhas,
                  nota="Jan. a nov. 2026: soma dos meses no SGS do Banco Central, com novembro divulgado em 18/12.")

    ini = "2015-01"
    g_pib = dict(id="ce-tc-idp-pib", titulo="Transações correntes e investimento direto no país",
                 subtitulo="Acumulado em 12 meses, em % do PIB", fonte="Banco Central do Brasil (Estatísticas do setor "
                                                                        "externo)",
                 unidade="%",
                 series=[serie("Investimento direto no país", AZUL, cf.desde(idp_pib, ini), 2, rotulo=True),
                         serie("Transações correntes", BRANCO, cf.desde(tc_pib, ini), 2, rotulo=True, largura=3)])
    g_comp = dict(id="ce-tc-componentes", titulo="Transações correntes por componente",
                  subtitulo="Acumulado em 12 meses, em US$ bilhões",
                  fonte="Banco Central do Brasil (Estatísticas do setor externo) e FtM", unidade="usd-bi",
                  series=[serie(n, cor, cf.desde({m: v / 1000 for m, v in soma12(comp[c]).items()}, ini), 2,
                                tipo="barra") for c, n, cor in CE]
                         + [serie("Transações correntes", BRANCO, cf.desde({m: v / 1000 for m, v in tc12.items()}, ini),
                                  2, rotulo=True, largura=3)])
    return [g_pib, g_comp, tabela]


# ================================================================ seções

SECOES = [
    ("O Relatório de Política Monetária", "rpm-pib-projecoes"),
    ("", "qpc-pib-faixas"),
    ("", "qpc-ipca-faixas"),
    ("", None),                       # a fala do Picchetti e a associação PIB x IPCA (slide 30)
    ("", "focus-ipca-anos"),
    ("", "focus-selic-trajetoria"),
    ("As contas externas", "ce-tc-idp-pib"),
    ("", "ce-tc-componentes"),
    ("", "ce-projecoes-bc"),
]


def _ids_secao(i):
    return [] if i is None else list(i) if isinstance(i, tuple) else [i]


def _ids_secoes():
    return [x for _, i in SECOES for x in _ids_secao(i)]


def engrossar(grafico):
    """Linhas grossas, como nas outras análises de cenário: 7 na principal (largura 3 no script), 6 nas demais."""
    for s in grafico.get("series", []):
        if s.get("tipo") in ("barra", "faixa", "pontos") or s.get("traco") or grafico.get("tipo") == "tabela":
            continue
        s["largura"] = 7 if (s.get("largura") or 2) >= 3 else 6


def main():
    g = {}
    for nome, fs in (("PIB", (grafico_pib,)), ("QPC", (grafico_qpc_pib, grafico_qpc_ipca)),
                     ("Focus", (grafico_focus_ipca, grafico_focus_selic)), ("Contas externas", (graficos_contas_externas,))):
        print(nome + "…")
        for f in fs:
            r = f()
            for x in (r if isinstance(r, list) else [r]):
                g[x["id"]] = x
    faltam = [i for i in _ids_secoes() if i not in g]
    if faltam:
        raise SystemExit("gráficos que ninguém gerou: %s" % ", ".join(faltam))
    for x in g.values():
        engrossar(x)
    secoes = [dict(titulo=t, texto="", fontes=[], figuras=[], graficos=[g[x] for x in _ids_secao(i)])
              for t, i in SECOES]
    doc = dict(atualizado=HOJE, referencia=HOJE, formato="artigo", grupo=GRUPO, assunto=ASSUNTO,
               fonte="Banco Central do Brasil (Relatório de Política Monetária, Focus e Estatísticas do setor externo)",
               secoes=secoes)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print("gravado %s (%.0f KB, %d seções)" % (SAIDA, os.path.getsize(SAIDA) / 1024, len(secoes)))
    import aplicar_texto
    if os.path.exists(os.path.join(RAIZ, "textos", NOME + ".md")):
        if aplicar_texto.aplicar(NOME + ".md", NOME + ".json"):
            raise SystemExit("aplicar_texto avisou de problema (acima)")
        with open(SAIDA, encoding="utf-8") as f:
            ids = [x["id"] for s in json.load(f)["secoes"] for x in s["graficos"]]
        if ids != _ids_secoes():
            raise SystemExit("textos/%s.md fora do lugar: saiu %s" % (NOME, ids))


if __name__ == "__main__":
    main()
