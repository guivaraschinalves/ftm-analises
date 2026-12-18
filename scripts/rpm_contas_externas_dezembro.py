#!/usr/bin/env python3
"""
Monta dados/rpm-contas-externas-dezembro.json, a análise "18/12/26 - Relatório
de Política Monetária e contas externas" (pedido dele em 18/12/2026): as
projeções do Banco Central para o PIB, a incerteza dos participantes do
Questionário Pré-Copom (QPC) para o PIB e o IPCA, as expectativas de inflação
e a trajetória da Selic do Focus que o RPM usa, e as contas externas de
novembro, divulgadas hoje. Liberada aos assinantes (PUBLICAR do lps-ftm) em
18/12/2026.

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
  - Contas externas (pedido dele em 18/12/2026, um gráfico por ponto): a
    tabela BalPagM do BCB lida pelo bp.py do ftm-dados (importado, sem gravar
    nada lá), que também gera as cópias dos gráficos do Chart book (conta
    corrente, IDP por componente com intercompanhia em vermelho, criptos e
    necessidade de capital de curto prazo). A tabela de resultados, a renda
    primária por componente e o texto das reservas batem com a nota do BC de
    18/12/2026 (insumos/.../nota-setor-externo.txt) e as criptos com a
    planilha de tabelas da nota; a renda primária fecha a identidade dos seus
    componentes (22803 a 22835) mês a mês. Qualquer diferença aborta.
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
    return dict(id="focus-selic-trajetoria", titulo="Selic esperada pelo mercado (Focus) por reunião do Copom",
                subtitulo="Mediana da pesquisa Focus usada nas projeções do RPM, em % ao ano",
                fonte="Banco Central do Brasil (Focus) e FtM", unidade="%", categorias=cats,
                categoriasLongas=["%dª reunião de %d" % (n, a) for a, n in ks], categoriasInclinadas=True,
                eixo={"zero": False, "min": 10.5},
                series=[dict(nome="Focus de %s (RPM de setembro)" % br_data(CORTE_SET), cor=AZUL,
                             dados=[[idx[k], s[k]] for k in ks if k in s], rotulo=True),
                        dict(nome="Focus de %s (RPM de dezembro)" % br_data(CORTE_DEZ), cor=BRANCO, largura=3,
                             dados=[[idx[k], d[k]] for k in ks if k in d], rotulo=True)])


# ================================================================ contas externas
#
# Os gráficos do Chart book (Conta Corrente, IDP por componente, criptos e
# necessidade de curto prazo) saem do próprio bp.py do ftm-dados, importado:
# o main dele não roda e nada é gravado lá. Assim ficam iguais aos do ftm
# dados, mas já com novembro (o bp.json de lá ainda estava em outubro).

FTM_DADOS = os.path.join(os.path.dirname(RAIZ), "ftm-dados", "scripts")
# Tabelas da nota do setor externo de novembro (18/12/2026). Trocar na próxima nota.
URL_TABELAS_NOTA = ("https://www.bcb.gov.br/content/estatisticas/hist_estatisticassetorexterno/"
                    "202612_Tabelas_de_estatisticas_do_setor_externo.xlsx")
FONTE_BP = "Banco Central do Brasil (Estatísticas do setor externo)"
ULT = "2026-11"


def sgs_mensal(cod, ini="01/01/2009"):
    return {k[:7]: v for k, v in cn.sgs(cod, ini).items()}


_BP = {}


def bp_ftm():
    if not _BP:
        sys.path.insert(0, FTM_DADOS)
        try:
            import bp                                         # noqa: E402
        finally:
            while FTM_DADOS in sys.path:                      # não esconder os scripts daqui
                sys.path.remove(FTM_DADOS)
        s = bp.ler_tabela(bp.baixar(bp.URL_TABELA))
        ref = max(s[bp.COD["cc"]])
        if ref != ULT:
            raise RuntimeError("BalPagM do BC com último mês %s, esperava %s" % (ref, ULT))
        compra, venda = bp.sgs(bp.DOLAR_COMPRA, bp.INICIO_REAL), bp.sgs(bp.DOLAR_VENDA, bp.INICIO_REAL)
        dolar = {m: (compra[m] + venda[m]) / 2 for m in compra if m in venda and m <= ref}
        secoes = bp.graficos(s, dolar, bp.sgs(bp.PIB_12, "1990-01"), bp.sgs(bp.PIB_MES, "1990-01"),
                             bp.energia_comex(ref))
        _BP.update(mod=bp, s=s, dolar=dolar, g={g["id"]: g for sec in secoes for g in sec["graficos"]})
    return _BP


# O Chart book (ftm.app.br/interno/dados) tem um bp.py mais novo, no lps-ftm: as
# criptos com a revisão do BC de nov/26 e as reservas por composição saem de lá.
CHART_BOOK = os.path.join(os.path.dirname(RAIZ), "lps-ftm", "scripts", "ftm-dados", "scripts")
_CB = {}


def chart_book():
    if not _CB:
        import importlib.util
        b = bp_ftm()
        spec = importlib.util.spec_from_file_location("bp_chart_book", os.path.join(CHART_BOOK, "bp.py"))
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        finally:
            while CHART_BOOK in sys.path:
                sys.path.remove(CHART_BOOK)
        pib12 = mod.sgs(mod.PIB_12, "1990-01")
        secoes = mod.graficos(b["s"], b["dolar"], pib12, mod.sgs(mod.PIB_MES, "1990-01"), mod.energia_comex(ULT))
        _CB.update(mod=mod, pib12=pib12, g={g["id"]: g for sec in secoes for g in sec["graficos"]})
    return _CB


def nota():
    return re.sub(r"\s+", " ", ler("nota-setor-externo.txt"))


def da_nota(padrao):
    m = re.search(padrao, nota())
    if not m:
        raise RuntimeError("a nota do setor externo não tem %r" % padrao)
    return num(m.group(1))


def bate(nome, calc, publicado, folga=0.051):
    if abs(calc - publicado) > folga:
        raise RuntimeError("%s: calculado %.2f, nota do BC %.2f" % (nome, calc, publicado))


def jan_nov(d, ano):
    return sum(d["%d-%02d" % (ano, i)] for i in range(1, 12)) / 1000


# ------------------------------------------------ 1. tabela de resultados

TABELA = [("Transações correntes", "cc", True), ("Balança comercial (bens)", "comercial", False),
          ("Serviços", "servicos", False), ("Renda primária", "renda1", False),
          ("Renda secundária", "renda2", False), ("Conta capital", "ck", False),
          ("Investimento direto no país", "id_pais", True), ("Carteira no mercado doméstico", "dom", False)]


def tabela_resultados():
    b = bp_ftm()
    s, cod = b["s"], b["mod"].COD
    mes = lambda k, m: s[cod[k]][m] / 1000                       # noqa: E731
    # conferência com a nota de 18/12 (novembro e 12 meses)
    bate("TC nov", mes("cc", ULT), -da_nota(r"registraram déficit de US\$(\d+,\d) bilhões em novembro de 2026"))
    bate("bens nov", mes("comercial", ULT),
         da_nota(r"O superávit da balança comercial totalizou US\$(\d+,\d) bilhões em novembro de 2026"))
    bate("serviços nov", mes("servicos", ULT),
         -da_nota(r"O déficit na conta de serviços alcançou US\$(\d+,\d) bilhões em novembro de 2026"))
    bate("renda primária nov", mes("renda1", ULT),
         -da_nota(r"O déficit em renda primária somou US\$(\d+,\d) bilhões em novembro de 2026"))
    bate("IDP nov", mes("id_pais", ULT),
         da_nota(r"\(IDP\) registraram ingressos líquidos de US\$(\d+,\d) bilhões em novembro de 2026"))
    bate("carteira no mercado doméstico nov", mes("dom", ULT),
         -da_nota(r"carteira no país tiveram saídas líquidas de US\$(\d+,\d) bilhões em novembro de 2026"))
    bate("TC 12m", sum(s[cod["cc"]][cf.mes_mais(ULT, -i)] for i in range(12)) / 1000,
         -da_nota(r"acumulado em doze meses até novembro de 2026 somou US\$(\d+,\d) bilhões"))
    meses = [ULT, cf.mes_mais(ULT, -1), cf.mes_mais(ULT, -2)]
    linhas = []
    for nome, k, forte in TABELA:
        vals = [mes(k, m) for m in meses] + [jan_nov(s[cod[k]], 2026), jan_nov(s[cod[k]], 2025)]
        linhas.append([{"t": nome, "forte": forte}] + [{"t": br(v), "forte": True} if forte else br(v) for v in vals])
        print("  %-34s %s" % (nome, " | ".join(br(v) for v in vals)))
    return dict(id="ce-resultados", tipo="tabela", titulo="Contas externas: resultados de novembro de 2026",
                subtitulo="US$ bilhões; saldos e ingressos líquidos no mês e no ano",
                fonte=FONTE_BP + " e FtM",
                colunas=[{"rot": ""}, {"rot": "Nov. 2026", "num": True}, {"rot": "Out. 2026", "num": True},
                         {"rot": "Set. 2026", "num": True}, {"rot": "Jan. a nov. 2026", "num": True},
                         {"rot": "Jan. a nov. 2025", "num": True}],
                linhas=linhas)


# ------------------------------------------------ 2. conta corrente (Chart book) e o petróleo

def comex_petroleo(ano):
    corpo = json.dumps({"flow": "export", "monthDetail": False, "period": {"from": "%d-01" % ano, "to": "%d-11" % ano},
                        "filters": [{"filter": "heading", "values": ["2709", "2710"]}], "details": ["heading"],
                        "metrics": ["metricFOB"]}).encode()
    r = json.loads(baixar("https://api-comexstat.mdic.gov.br/general?language=pt",
                          {"Content-Type": "application/json"}, corpo))
    lst = r["data"]["list"]
    if sorted(x["headingCode"] for x in lst) != ["2709", "2710"]:
        raise RuntimeError("Comex Stat %d: posições %s" % (ano, [x["headingCode"] for x in lst]))
    return sum(int(x["metricFOB"]) for x in lst) / 1e9


def grafico_conta_corrente():
    b = bp_ftm()
    s, cod = b["s"], b["mod"].COD
    exp = s[22708]
    print("  bens jan-nov: 2025 %.1f, 2026 %.1f; exportações %.1f -> %.1f" % (
        jan_nov(s[cod["comercial"]], 2025), jan_nov(s[cod["comercial"]], 2026), jan_nov(exp, 2025), jan_nov(exp, 2026)))
    print("  petróleo e derivados exportados (Comex Stat, jan-nov): 2025 %.1f, 2026 %.1f" % (
        comex_petroleo(2025), comex_petroleo(2026)))
    g = json.loads(json.dumps(b["g"]["bp-cc-12m"]))
    g.update(subtitulo="US$ bilhões, acumulado em 12 meses",
             nota="Saldo sem energia: o saldo menos a balança de combustíveis e energia (capítulo 27: petróleo, "
                  "derivados, gás, carvão e eletricidade, pelo Comex Stat).",
             fonte=FONTE_BP + ", MDIC (Comex Stat) e FtM")
    print("  bp-cc-12m último: %s" % "; ".join("%s %s" % (x["nome"], x["dados"][-1]) for x in g["series"]))
    return g


# ------------------------------------------------ 3. renda primária (só texto) e conta financeira

def renda_primaria():
    """Os números do texto da renda primária (o gráfico saiu a pedido dele, 18/12/2026)."""
    b = bp_ftm()
    s = b["s"]
    total = s[22800]
    desp = {m: s[22814][m] + s[22817][m] + s[22826][m] for m in s[22814] if m in s[22817] and m in s[22826]}
    print("  despesa bruta com lucros e dividendos jan-nov: 2025 %.1f, 2026 %.1f; renda primária %.1f -> %.1f" % (
        jan_nov(desp, 2025), jan_nov(desp, 2026), jan_nov(total, 2025), jan_nov(total, 2026)))
    dol = b["dolar"]
    print("  dólar médio jan-nov: 2025 %.2f, 2026 %.2f; nov/26 %.2f" % (
        sum(dol["2025-%02d" % i] for i in range(1, 12)) / 11, sum(dol["2026-%02d" % i] for i in range(1, 12)) / 11,
        dol[ULT]))


def grafico_conta_financeira():
    """Cópia do "bp-cf-12m" do Chart book (sem reservas; entrada positiva), com o ciano trocado pela paleta."""
    b = bp_ftm()
    s, cod = b["s"], b["mod"].COD
    dom12 = sum(s[cod["dom"]]["%d-%02d" % (a, m)] for a, m in
                [(2025, 12)] + [(2026, i) for i in range(1, 12)]) / 1000
    bate("carteira no mercado doméstico 12m", dom12,
         da_nota(r"mercado doméstico acumulados em doze meses somaram ingressos líquidos de US\$(\d+,\d) bilhões"))
    g = json.loads(json.dumps(b["g"]["bp-cf-12m"]))
    for x in g["series"]:
        if x["cor"].upper() not in (AZUL, VERMELHO, VERDE, AZUL_ESC, BRANCO):
            x["cor"] = AZUL_CL
    g.update(subtitulo="US$ bilhões, acumulado em 12 meses; entradas positivas, sem reservas",
             fonte=FONTE_BP + " e FtM")
    print("  bp-cf-12m último: %s" % "; ".join("%s %s" % (x["nome"], x["dados"][-1]) for x in g["series"]))
    jn = lambda d, a: jan_nov(d, a)                                               # noqa: E731
    neg = lambda d: {m: -v for m, v in d.items()}                                 # noqa: E731
    cart_pais, dom = s[cod["cart_passivo"]], s[cod["dom"]]
    for nome, d in (("ID no exterior", neg(s[cod["id_ext"]])), ("ID no país", s[cod["id_pais"]]),
                    ("carteira no exterior", neg(s[cod["cart_ativo"]])), ("carteira no país", cart_pais),
                    ("  mercado doméstico", dom), ("  ações no mercado doméstico", s[cod["dom_acoes"]]),
                    ("  fora do mercado doméstico", {m: cart_pais[m] - dom[m] for m in dom if m in cart_pais}),
                    ("outros + derivativos", b["mod"].comb((-1, s[cod["deriv"]]), (-1, s[cod["outros"]]))),
                    ("conta financeira", b["mod"].comb((-1, s[cod["cf"]]), (1, s[cod["reservas"]])))):
        print("  %-30s jan-nov 2025 %6.1f, 2026 %6.1f" % (nome, jn(d, 2025), jn(d, 2026)))
    return g


# ------------------------------------------------ 4. IDP por componente (Chart book)

def grafico_idp():
    b = bp_ftm()
    s, cod = b["s"], b["mod"].COD
    reinv, part = s[cod["id_reinv"]], s[cod["id_part"]]
    anos = [a for a in range(1996, 2027) if all("%d-%02d" % (a, i) in reinv for i in range(1, 12))]
    jn = {a: jan_nov(reinv, a) for a in anos}
    if max(jn, key=jn.get) != 2026:
        raise RuntimeError("lucro reinvestido de jan-nov/26 não é o maior: %s" % max(jn, key=jn.get))
    print("  lucro reinvestido jan-nov: 2025 %.1f, 2026 %.1f (maior desde %d; segundo maior %.1f)" % (
        jn[2025], jn[2026], anos[0], sorted(jn.values())[-2]))
    print("  capital novo jan-nov: 2025 %.1f, 2026 %.1f; dez/25: remetido %.1f, reinvestido %.1f" % (
        jan_nov(part, 2025), jan_nov(part, 2026), s[22814]["2025-12"] / 1000, s[22817]["2025-12"] / 1000))
    g = json.loads(json.dumps(b["g"]["bp-ied-componentes-12m"]))
    for x in g["series"]:
        if x["nome"] == "Operações intercompanhia":
            x["cor"] = VERMELHO                                  # pedido dele: intercompanhia em vermelho
    g["fonte"] = FONTE_BP + " e FtM"
    if VERMELHO not in [x["cor"] for x in g["series"]]:
        raise RuntimeError("IDP: série intercompanhia não achada")
    print("  bp-ied-componentes-12m último: %s" % "; ".join("%s %s" % (x["nome"], x["dados"][-1]) for x in g["series"]))
    return g


# ------------------------------------------------ 5. criptos (Chart book) com as tabelas da nota

def tabela_nota(conteudo, aba, rotulo):
    """{(ano, coluna): valor} da linha da tabela da nota cujo texto contém o rótulo."""
    bp = bp_ftm()["mod"]
    cel = bp.celulas_xlsx(conteudo, aba)
    lr = next(r for r in sorted(cel) if any(str(v).strip() == "Jan-Nov" for v in cel[r].values()))
    eh_ano = lambda v: re.fullmatch(r"\d{4}(\.0)?", str(v).strip())          # noqa: E731
    ly = next(r for r in range(lr - 1, lr - 4, -1) if any(eh_ano(v) for v in cel.get(r, {}).values()))
    ano, anos = None, {}
    for col in sorted(cel[lr]):
        v = str(cel[ly].get(col, "")).strip()
        ano = int(float(v)) if re.fullmatch(r"\d{4}(\.0)?", v) else ano
        anos[col] = ano
    achou = [r for r in cel if any(rotulo in str(v) for v in cel[r].values())]
    if len(achou) != 1:
        raise RuntimeError("%s: %d linhas com %r" % (aba, len(achou), rotulo))
    r = achou[0]
    return {(anos[c], str(cel[lr][c]).strip()): float(cel[r][c]) for c in cel[lr] if c in cel[r] and anos.get(c)}


def grafico_cripto():
    # o do Chart book: mensal e 12 meses, com a revisão do BC de nov/26 (jun a set/26) sombreada
    b = bp_ftm()
    g = json.loads(json.dumps(chart_book()["g"]["bp-criptos-mensal"]))
    var = {v["rot"]: v for v in g["variantes"]}
    principais = lambda v: [x for x in v["series"] if "Revis" not in x["nome"]]          # noqa: E731
    conteudo = b["mod"].baixar(URL_TABELAS_NOTA)
    for aba, rot, pedaco in (("Tabela 6", "Criptoativos sem passivo correspondente", "Sem passivo"),
                             ("Tabela 11", "criptoativos com passivo correspondente", "Com passivo")):
        t = tabela_nota(conteudo, aba, rot)
        v12 = (t[(2025, "Ano")] - t[(2025, "Jan-Nov")] + t[(2026, "Jan-Nov")]) / 1000
        x = next(x for x in principais(var["12 meses"]) if pedaco in x["nome"])
        if x["dados"][-1][0] != ULT:
            raise RuntimeError("criptos: último mês %s" % x["dados"][-1][0])
        bate("cripto 12m %s" % pedaco, abs(x["dados"][-1][1]), abs(v12), 0.01)
        print("  cripto %s: 12m %.2f; jan-nov 2025 %.2f, 2026 %.2f" % (pedaco, v12, t[(2025, "Jan-Nov")] / 1000,
                                                                       t[(2026, "Jan-Nov")] / 1000))
    tot = {}
    for x in principais(var["12 meses"]):
        for m, v in x["dados"]:
            tot[m] = tot.get(m, 0) + v
    pico = min(tot, key=tot.get)                                  # saída é negativa
    if pico != ULT:
        raise RuntimeError("criptos: o recorde de 12 meses é %s, não %s" % (pico, ULT))
    print("  cripto total 12m %s: %.2f (recorde da série desde %s)" % (ULT, tot[ULT], min(tot)))
    rev = next(x for x in var["Mensal"]["series"] if "Revis" in x["nome"])
    print("  cripto revisão mensal: %s (soma %.2f)" % (rev["dados"], sum(v for _, v in rev["dados"])))
    # paleta do projeto, legenda que cabe, sem travessão; 12 meses primeiro (é a conta do texto)
    for v in g["variantes"]:
        for x in v["series"]:
            if "Revis" in x["nome"]:
                x["nome"], x["cor"] = "Revisão do BC em nov/26 (jun a set/26)", AZUL
            else:
                x["nome"], x["cor"] = (("Com passivo correspondente (stablecoins)", AZUL)
                                       if "Com passivo" in x["nome"] else ("Sem passivo correspondente", VERMELHO))
        v["subtitulo"] = "US$ bilhões; sombreado: revisão do BC em nov/26"   # o site junta o nome da aba
    # a nota do Chart book fala em US$ 6,5 bi; a soma das diferenças mensais dá outra coisa: vale a conta
    soma = -sum(v for _, v in rev["dados"])
    base = ("Em 26/11/2026, o BC revisou os fluxos de criptoativos com passivo correspondente de junho a "
            "setembro de 2026 (Resolução BCB nº 599): mais US$ %s bilhões em compras no exterior. "
            % ("%.1f" % soma).replace(".", ","))
    var["Mensal"]["nota"] = base + "O sombreado mostra a diferença entre os valores anteriores e os revisados."
    var["12 meses"]["nota"] = base + "O sombreado mostra essa diferença acumulada em 12 meses."
    g["variantes"] = [var["12 meses"], var["Mensal"]]
    g.update(id="bp-criptos-12m", subtitulo=var["12 meses"]["subtitulo"], fonte=FONTE_BP + " e FtM")
    return g


def grafico_reservas():
    # o do Chart book: composição das reservas (qsreservasp), com o total
    b, cb = bp_ftm(), chart_book()
    m = cb["mod"]
    partes, total_tab = m.composicao_reservas(m.baixar(m.URL_RESERVAS))
    sec = m.reservas_internacionais(m.sgs(m.RESERVAS_TOTAL, "1970-01"), partes, total_tab,
                                    m.sgs(m.DIVIDA_BRUTA, "1970-01"), cb["pib12"], m.sgs(m.M2, m.INICIO_REAL),
                                    m.sgs(m.BASE_AMPLIADA, m.INICIO_REAL), b["dolar"], None)
    g = json.loads(json.dumps(next(x for x in sec["graficos"] if x["id"] == "bp-reservas-composicao")))
    tot = next(x for x in g["variantes"][0]["series"] if x["nome"] == "Total")
    print("  reservas (qsreservasp) último: %s" % tot["dados"][-1])
    if tot["dados"][-1][0] != ULT:
        raise RuntimeError("reservas: qsreservasp vai até %s, esperava %s" % (tot["dados"][-1][0], ULT))
    bate("reservas nov", tot["dados"][-1][1],
         da_nota(r"As reservas internacionais totalizaram US\$(\d+,\d) bilhões em novembro de 2026"))
    cores = {"Títulos": AZUL, "Outros BCs, BIS e FMI": AZUL_CL, "Bancos no Brasil": VERDE,
             "Bancos no exterior": AZUL_ESC, "Posição no FMI": VINHO, "DES": VERMELHO, "Ouro": AMARELO,
             "Outros ativos": CINZA, "Total": BRANCO}
    for v in g["variantes"]:
        for x in v["series"]:
            x["cor"] = cores[x["nome"]]
        # os acontecimentos do Chart book vêm como {x, texto}; aqui o site lê {em, rot[, texto]}
        ev = []
        for e in v.get("eventos", []):
            inteiro = e["texto"].replace("\n", " ")
            ev.append(dict(em=e["x"], rot=inteiro) if len(inteiro) <= 35 else
                      dict(em=e["x"], rot=e["texto"].split("\n")[0], texto=inteiro))
        if ev:
            v["eventos"] = ev
    g["fonte"] = "Banco Central do Brasil (Reservas internacionais) e FtM"
    return g


# ------------------------------------------------ 6. reservas (texto) e 7. necessidade de curto prazo

def reservas():
    tot = da_nota(r"As reservas internacionais totalizaram US\$(\d+,\d) bilhões em novembro de 2026")
    queda = da_nota(r"redução de US\$(\d+,\d) bilhões em relação ao mês anterior")
    partes = {k: da_nota(p) for k, p in (("paridades", r"variações por paridades, US\$(\d+,\d) bilhões"),
                                          ("à vista", r"intervenções no mercado à vista, US\$(\d+,\d) bilhão"),
                                          ("linhas", r"linhas com recompra US\$(\d+,\d) bilhões"),
                                          ("juros", r"receitas de juros contribuíram para aumentar o estoque em "
                                                    r"US\$(\d+,\d) bilhão"))}
    resto = -queda + partes["paridades"] + partes["à vista"] + partes["linhas"] - partes["juros"]
    if abs(resto) > 0.2:
        raise RuntimeError("reservas: fatores não fecham a queda (sobra %.1f)" % resto)
    print("  reservas nov: %.1f (queda %.1f): %s" % (tot, queda, partes))


def grafico_necessidade():
    g = json.loads(json.dumps(bp_ftm()["g"]["bp-necessidade-curto-prazo"]))
    if len(g["series"]) != 1:
        raise RuntimeError("necessidade: esperava uma série, veio %d" % len(g["series"]))
    g["series"][0]["nome"] = "Déficit em transações correntes menos IDP"
    g["fonte"] = FONTE_BP + " e FtM"
    d = dict(g["series"][0]["dados"])
    print("  necessidade 12m: %s %.1f; dez/14 %.1f; 2015 de %.1f a %.1f (dez/15 %.1f)" % (
        ULT, d[ULT], d["2014-12"], min(d["2015-%02d" % i] for i in range(1, 13)),
        max(d["2015-%02d" % i] for i in range(1, 13)), d["2015-12"]))
    return g


def graficos_contas_externas():
    print("  BalPagM e gráficos do ftm-dados…")
    bp_ftm()
    renda_primaria()
    reservas()
    return [tabela_resultados(), grafico_conta_corrente(), grafico_conta_financeira(), grafico_idp(),
            grafico_cripto(), grafico_reservas(), grafico_necessidade()]


# ================================================================ seções

SECOES = [
    ("O Relatório de Política Monetária", None),   # slide 13 da apresentação (grafico_pib fica só como conferência)
    ("", "qpc-pib-faixas"),
    ("", "qpc-ipca-faixas"),
    ("", None),                       # a fala do Picchetti (o vídeo já mostra o slide 30)
    ("", "focus-ipca-anos"),
    ("", None),                       # slide 36 da apresentação (grafico_focus_selic fica só como conferência)
    ("As contas externas", "ce-resultados"),
    ("", "bp-cc-12m"),
    ("", None),                       # renda primária: só texto (pedido de 18/12/2026)
    ("", "bp-cf-12m"),
    ("", "bp-ied-componentes-12m"),
    ("", "bp-criptos-12m"),
    ("", "bp-reservas-composicao"),
    ("", "bp-necessidade-curto-prazo"),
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
